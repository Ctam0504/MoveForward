import json
import logging
import re
import time
from datetime import datetime
from typing import Any
import httpx

from src.config import get_settings
from src.guardrail import (
    build_guardrail_correction,
    is_hallucinated_response,
    missing_required_tools,
)
from src.prompt import build_system_prompt
from src.schemas import ChatRequest, ChatResponse, ToolTrace
from tools.propose import ProposalCollector
from tools.registry import TOOL_DEFINITIONS, dispatch_tool, summarize_tool_result

logger = logging.getLogger(__name__)
_TOOL_CALL_TAG_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL)


class OllamaServiceError(RuntimeError):
    """Raised when Ollama cannot be reached or returns an invalid response."""


def _parse_arguments(raw_args: Any) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str):
        try:
            parsed = json.loads(raw_args)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _extract_text_tool_calls(content: str) -> list[dict[str, Any]]:
    """Fallback parser when qwen2.5 emits <tool_call>{...}</tool_call> or raw tool JSON in content."""
    if not content:
        return []
    candidates = _TOOL_CALL_TAG_RE.findall(content)
    if not candidates and '"name"' in content and '"arguments"' in content:
        stripped = content.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            candidates = [stripped]

    parsed_calls: list[dict[str, Any]] = []
    for raw in candidates:
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("name"), str):
            parsed_calls.append(
                {
                    "function": {
                        "name": obj["name"],
                        "arguments": obj.get("arguments") or {},
                    }
                }
            )
    return parsed_calls


async def _call_ollama_chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload: dict[str, Any] = {
        "model": settings.ollama_model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": settings.ollama_temperature},
    }
    if tools:
        payload["tools"] = tools

    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise OllamaServiceError(
            f"Không thể kết nối tới Ollama ({settings.ollama_base_url}, model={settings.ollama_model}): {exc}"
        ) from exc


async def _execute_tool_call(
    step: int,
    tool_name: str,
    arguments: dict[str, Any],
    request: ChatRequest,
    collector: ProposalCollector,
    traces: list[ToolTrace],
    executed_tools: set[str],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    error_text: str | None = None
    try:
        result = await dispatch_tool(
            tool_name=tool_name,
            arguments=arguments,
            request=request,
            collector=collector,
        )
        if isinstance(result, dict) and result.get("error"):
            error_text = str(result["error"])
        else:
            executed_tools.add(tool_name)
    except Exception as exc:
        result = {"error": str(exc)}
        error_text = str(exc)

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    traces.append(
        ToolTrace(
            step=step,
            tool_name=tool_name,
            arguments=arguments,
            result_summary=summarize_tool_result(tool_name, result),
            duration_ms=duration_ms,
            error=error_text,
        )
    )
    return result


async def run_agent_turn(request: ChatRequest) -> ChatResponse:
    settings = get_settings()
    collector = ProposalCollector()

    if request.timetable_context:
        for ev in request.timetable_context:
            if ev.id:
                collector.known_events[ev.id] = ev

    system_prompt = build_system_prompt(
        current_date=request.date,
        location_hint=request.location_hint,
    )
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for msg in request.history[-10:]:
        messages.append({"role": msg.role, "content": msg.content})
    messages.append({"role": "user", "content": request.message})

    traces: list[ToolTrace] = []
    executed_tools: set[str] = set()
    final_reply = ""

    for step in range(1, settings.max_steps + 1):
        data = await _call_ollama_chat(messages=messages, tools=TOOL_DEFINITIONS)
        assistant_msg = data.get("message") or {}
        tool_calls = assistant_msg.get("tool_calls") or _extract_text_tool_calls(
            assistant_msg.get("content") or ""
        )

        if not tool_calls:
            candidate_reply = (assistant_msg.get("content") or "").strip()
            missing = missing_required_tools(request.message, executed_tools)
            hallucinated = is_hallucinated_response(candidate_reply, executed_tools)

            if (missing and (step < settings.max_steps or not executed_tools)) or hallucinated:
                target_missing = missing or ["get_timetable"]
                logger.warning(
                    "Guardrail caught ungrounded reply at step %s (missing=%s)",
                    step,
                    target_missing,
                )
                if step < settings.max_steps:
                    messages.append({"role": "assistant", "content": candidate_reply})
                    messages.append(
                        {
                            "role": "user",
                            "content": build_guardrail_correction(target_missing, request.date),
                        }
                    )
                    continue

                # Final guardrail fallback: deterministically run missing read tools so answer is 100% grounded.
                active_date = request.date or datetime.now().strftime("%Y-%m-%d")
                for tool_name in target_missing:
                    args: dict[str, Any] = {"date": active_date}
                    if tool_name == "get_hourly_weather" and request.location_hint:
                        args["location_hint"] = request.location_hint
                    if tool_name == "search_places":
                        args = {"query": request.message, "location_hint": request.location_hint or ""}
                    result = await _execute_tool_call(
                        step=step,
                        tool_name=tool_name,
                        arguments=args,
                        request=request,
                        collector=collector,
                        traces=traces,
                        executed_tools=executed_tools,
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )
                break

            final_reply = candidate_reply
            break

        messages.append(
            {
                "role": "assistant",
                "content": assistant_msg.get("content") or "",
                "tool_calls": tool_calls,
            }
        )

        for tc in tool_calls:
            fn = tc.get("function") or {}
            tool_name = fn.get("name", "")
            arguments = _parse_arguments(fn.get("arguments"))
            result = await _execute_tool_call(
                step=step,
                tool_name=tool_name,
                arguments=arguments,
                request=request,
                collector=collector,
                traces=traces,
                executed_tools=executed_tools,
            )
            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    if not final_reply:
        data = await _call_ollama_chat(messages=messages, tools=None)
        assistant_msg = data.get("message") or {}
        final_reply = (assistant_msg.get("content") or "").strip()

    if not final_reply:
        final_reply = (
            "Mình đã kiểm tra thông tin và chuẩn bị các đề xuất bên dưới. "
            "Bạn vui lòng xem và tích Xác nhận hoặc Không xác nhận từng mục nhé."
        )

    return ChatResponse(
        reply=final_reply,
        proposed_actions=collector.proposed_actions,
        tool_traces=traces,
    )
