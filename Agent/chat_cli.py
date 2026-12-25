import asyncio
from datetime import datetime, timedelta

from src.agent_loop import OllamaServiceError, run_agent_turn
from src.schemas import ChatMessage, ChatRequest, EventItem


async def main() -> None:
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    sample_events = [
        EventItem(
            id="evt_1",
            title="Chạy bộ",
            start_time=f"{tomorrow}T17:00:00",
            end_time=f"{tomorrow}T18:00:00",
            location="Công viên Thống Nhất, Hà Nội",
            is_outdoor=True,
        )
    ]
    history: list[ChatMessage] = []

    print(f"Smart Timetable Agent CLI (date={tomorrow}). Gõ 'exit' để thoát.\n")
    while True:
        user_text = input("Bạn: ").strip()
        if not user_text:
            continue
        if user_text.lower() in {"exit", "quit"}:
            break

        req = ChatRequest(
            message=user_text,
            date=tomorrow,
            history=history,
            timetable_context=sample_events,
        )
        try:
            resp = await run_agent_turn(req)
        except OllamaServiceError as exc:
            print(f"\n[Lỗi Ollama] {exc}\n")
            continue

        history.append(ChatMessage(role="user", content=user_text))
        history.append(ChatMessage(role="assistant", content=resp.reply))

        print(f"\nAgent: {resp.reply}")
        if resp.proposed_actions:
            print("\n--- Proposed Actions ---")
            for act in resp.proposed_actions:
                print(act.model_dump_json(indent=2))
        if resp.tool_traces:
            print("\n--- Tool Traces ---")
            for tr in resp.tool_traces:
                print(f"  [step {tr.step}] {tr.tool_name}({tr.arguments}) -> {tr.result_summary} ({tr.duration_ms}ms)")
        print()


if __name__ == "__main__":
    asyncio.run(main())
