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
_EXTERNAL_HTTP_ERROR_MARKERS = (
    "400 bad request",
    "401 unauthorized",
    "403 forbidden",
    "404 not found",
    "429 too many requests",
    "500 internal server error",
    "502 bad gateway",
    "503 service unavailable",
    "504 gateway timeout",
    "httpstatuserror",
    "client error",
    "server error",
)


class OllamaServiceError(RuntimeError):
    """Raised when LLM/Ollama cannot be reached or returns an invalid response."""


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
    """Fallback parser when model emits <tool_call>{...}</tool_call> or raw tool JSON in content."""
    if not content:
        return []
    candidates = _TOOL_CALL_TAG_RE.findall(content)
    if not candidates and '"name"' in content and '"arguments"' in content:
        stripped = content.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            candidates = [stripped]

    parsed_calls: list[dict[str, Any]] = []
    for idx, raw in enumerate(candidates):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("name"), str):
            parsed_calls.append(
                {
                    "id": obj.get("id") or f"call_text_{idx}",
                    "function": {
                        "name": obj["name"],
                        "arguments": obj.get("arguments") or {},
                    },
                }
            )
    return parsed_calls


def _is_external_api_error(error_text: str | None) -> bool:
    if not error_text:
        return False
    lowered = error_text.lower()
    return any(marker in lowered for marker in _EXTERNAL_HTTP_ERROR_MARKERS)


def _infer_location_hint(
    request: ChatRequest,
    collector: ProposalCollector,
    traces: list[ToolTrace],
    active_date: str,
) -> str:
    """Resolve location_hint from request, prior tool traces, or events on active_date."""
    if request.location_hint and request.location_hint.strip():
        return request.location_hint.strip()

    for trace in reversed(traces):
        if trace.tool_name == "get_hourly_weather":
            hint = str((trace.arguments or {}).get("location_hint") or "").strip()
            if hint:
                return hint

    for ev in collector.known_events.values():
        loc = (getattr(ev, "location", None) or "").strip()
        start = str(getattr(ev, "start_time", "") or "")
        if loc and start.startswith(active_date):
            return loc

    return ""


def _use_openai_compatible(settings: Any) -> bool:
    provider = (getattr(settings, "llm_provider", "") or "").strip().lower()
    llm_base = (getattr(settings, "llm_base_url", "") or "").strip().lower()
    ollama_base = (getattr(settings, "ollama_base_url", "") or "").strip().lower()
    if provider == "ollama":
        return False
    return (
        provider in {"openai_compatible", "openrouter"}
        or "openrouter.ai" in llm_base
        or "openrouter.ai" in ollama_base
        or bool(getattr(settings, "llm_api_key", "").strip())
    )


async def _call_llm_chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    settings = get_settings()
    use_oai = _use_openai_compatible(settings)

    async with httpx.AsyncClient(timeout=settings.ollama_timeout_seconds) as client:
        if use_oai:
            raw_base = (
                settings.llm_base_url.strip()
                or (
                    settings.ollama_base_url.strip()
                    if "openrouter.ai" in settings.ollama_base_url.lower()
                    else "https://openrouter.ai/api/v1"
                )
            ).rstrip("/")
            if raw_base.endswith("/api/v1"):
                raw_base = raw_base[:-7] + "/v1"
            url = f"{raw_base}/chat/completions"

            api_key = (settings.llm_api_key or settings.ollama_api_key or "").strip()
            model = (settings.llm_model or settings.ollama_model or "openrouter/free").strip()

            headers: dict[str, str] = {
                "Content-Type": "application/json",
                "HTTP-Referer": "https://move-forward-beta.vercel.app/",
                "X-OpenRouter-Title": "MoveForward",
            }
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": settings.ollama_temperature,
            }
            if tools:
                payload["tools"] = tools

            try:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            except httpx.HTTPError as exc:
                raise OllamaServiceError(
                    f"Không thể kết nối tới LLM ({url}, model={model}): {exc}"
                ) from exc

            choice = ((data.get("choices") or [{}])[0]) or {}
            msg = choice.get("message") or {}
            norm_calls: list[dict[str, Any]] = []
            for idx, tc in enumerate(msg.get("tool_calls") or []):
                fn = tc.get("function") or {}
                norm_calls.append(
                    {
                        "id": tc.get("id") or f"call_{idx}",
                        "type": "function",
                        "function": {
                            "name": fn.get("name", ""),
                            "arguments": fn.get("arguments") or "{}",
                        },
                    }
                )
            return {
                "message": {
                    "role": "assistant",
                    "content": msg.get("content") or "",
                    "tool_calls": norm_calls,
                }
            }

        url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
        headers = {}
        ollama_key = (settings.ollama_api_key or "").strip()
        if ollama_key:
            headers["Authorization"] = f"Bearer {ollama_key}"

        payload = {
            "model": settings.ollama_model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": settings.ollama_temperature},
        }
        if tools:
            payload["tools"] = tools

        try:
            resp = await client.post(url, headers=headers, json=payload)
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
    failed_external_tools: set[str],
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
            if _is_external_api_error(error_text):
                failed_external_tools.add(tool_name)
        else:
            executed_tools.add(tool_name)
    except Exception as exc:
        error_text = str(exc)
        result = {"error": error_text}
        if _is_external_api_error(error_text):
            failed_external_tools.add(tool_name)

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
    use_oai = _use_openai_compatible(settings)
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
    failed_external_tools: set[str] = set()
    final_reply = ""

    for step in range(1, settings.max_steps + 1):
        data = await _call_llm_chat(messages=messages, tools=TOOL_DEFINITIONS)
        assistant_msg = data.get("message") or {}
        tool_calls = assistant_msg.get("tool_calls") or _extract_text_tool_calls(
            assistant_msg.get("content") or ""
        )

        if not tool_calls:
            candidate_reply = (assistant_msg.get("content") or "").strip()
            raw_missing = missing_required_tools(request.message, executed_tools)
            missing = [t for t in raw_missing if t not in failed_external_tools]
            hallucinated = is_hallucinated_response(candidate_reply, executed_tools)

            if (missing and (step < settings.max_steps or not executed_tools)) or (
                hallucinated and not failed_external_tools
            ):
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

                active_date = request.date or datetime.now().strftime("%Y-%m-%d")
                resolved_location = _infer_location_hint(request, collector, traces, active_date)
                for tool_name in target_missing:
                    if tool_name in failed_external_tools:
                        continue
                    args: dict[str, Any] = {"date": active_date}
                    if tool_name == "get_hourly_weather":
                        if not resolved_location:
                            continue
                        args["location_hint"] = resolved_location
                    if tool_name == "search_places":
                        args = {"query": request.message, "location_hint": resolved_location}
                    result = await _execute_tool_call(
                        step=step,
                        tool_name=tool_name,
                        arguments=args,
                        request=request,
                        collector=collector,
                        traces=traces,
                        executed_tools=executed_tools,
                        failed_external_tools=failed_external_tools,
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

        assistant_entry: dict[str, Any] = {
            "role": "assistant",
            "content": assistant_msg.get("content") or "",
            "tool_calls": tool_calls,
        }
        messages.append(assistant_entry)

        for idx, tc in enumerate(tool_calls):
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
                failed_external_tools=failed_external_tools,
            )
            tool_msg: dict[str, Any] = {
                "role": "tool",
                "content": json.dumps(result, ensure_ascii=False),
            }
            if use_oai:
                tool_msg["tool_call_id"] = tc.get("id") or f"call_{step}_{idx}"
            messages.append(tool_msg)

    if not final_reply:
        data = await _call_llm_chat(messages=messages, tools=None)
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
