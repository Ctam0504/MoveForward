import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from main import app
from src.config import get_settings
from src.schemas import EventItem
from tools.places import search_places
from tools.propose import ProposalCollector
from tools.show import get_timetable
from tools.weather import get_hourly_weather

AUTH_HEADERS = {"X-Agent-Secret": get_settings().agent_internal_secret}


def test_chat_ui_and_health() -> None:
    client = TestClient(app)
    res_ui = client.get("/")
    assert res_ui.status_code == 200
    assert "Timetable Agent Tester" in res_ui.text

    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["model"] == "qwen2.5:7b"
    assert res_health.json()["max_steps"] == 3

    # External caller without X-Agent-Secret is rejected
    assert client.get("/tools").status_code == 401
    assert client.post("/chat", json={"message": "hi"}).status_code == 401

    res_tools = client.get("/tools", headers=AUTH_HEADERS)
    assert res_tools.status_code == 200
    assert set(res_tools.json()["tools"]) == {
        "get_timetable",
        "get_hourly_weather",
        "search_places",
        "propose_create_event",
        "propose_update_event",
        "propose_delete_event",
    }


def test_weather_requires_location_hint() -> None:
    res = asyncio.run(get_hourly_weather(date="2026-12-26", location_hint=""))
    assert res["hours"] == []
    assert "location_hint" in res["error"]


def test_get_timetable_from_context_and_propose() -> None:
    known: dict[str, EventItem] = {}
    ctx = [
        EventItem(
            id="evt_1",
            title="Chạy bộ",
            start_time="2026-12-26T17:00:00",
            end_time="2026-12-26T18:00:00",
            location="Công viên",
            is_outdoor=True,
        )
    ]
    res = asyncio.run(
        get_timetable(
            date="2026-12-26",
            start_hour=16,
            end_hour=19,
            timetable_context=ctx,
            known_events=known,
        )
    )
    assert res["count"] == 1
    assert "evt_1" in known

    collector = ProposalCollector(known_events=known)
    upd = collector.propose_update_event(
        target_event_id="evt_1",
        start_time="2026-12-26T18:30:00",
        end_time="2026-12-26T19:30:00",
        location="Phòng gym",
        is_outdoor=False,
    )
    assert upd["status"] == "proposed"
    assert collector.proposed_actions[0].action_id == "act_01"
    assert collector.proposed_actions[0].before.location == "Công viên"
    assert collector.proposed_actions[0].after.location == "Phòng gym"


def test_search_places_fallback_without_key() -> None:
    res = asyncio.run(search_places(query="phòng gym", location_hint="Quận 1, TP.HCM"))
    assert res["source"] == "fallback"
    assert res["count"] == 1
    assert "google.com/maps/search" in res["places"][0]["maps_url"]


def test_chat_loop_with_mocked_ollama() -> None:
    client = TestClient(app)

    step1_response = {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "get_timetable",
                        "arguments": {"date": "2026-12-26"},
                    }
                },
                {
                    "function": {
                        "name": "search_places",
                        "arguments": {"query": "phòng gym", "location_hint": "Quận 1"},
                    }
                },
            ],
        }
    }
    step2_response = {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "propose_update_event",
                        "arguments": json.dumps(
                            {
                                "target_event_id": "evt_1",
                                "start_time": "2026-12-26T18:30:00",
                                "end_time": "2026-12-26T19:30:00",
                                "location": "Phòng gym",
                                "is_outdoor": False,
                            }
                        ),
                    }
                }
            ],
        }
    }
    step3_response = {
        "message": {
            "role": "assistant",
            "content": "Mình đề xuất dời lịch chạy bộ sang Phòng gym lúc 18:30-19:30. Bạn xác nhận giúp mình nhé.",
        }
    }

    with patch(
        "src.agent_loop._call_ollama_chat",
        new=AsyncMock(side_effect=[step1_response, step2_response, step3_response]),
    ):
        resp = client.post(
            "/chat",
            headers=AUTH_HEADERS,
            json={
                "message": "Chiều mai có mưa không, đổi lịch chạy bộ sang trong nhà giúp mình",
                "date": "2026-12-26",
                "location_hint": "Quận 1, TP.HCM",
                "timetable_context": [
                    {
                        "id": "evt_1",
                        "title": "Chạy bộ",
                        "start_time": "2026-12-26T17:00:00",
                        "end_time": "2026-12-26T18:00:00",
                        "location": "Công viên",
                        "is_outdoor": True,
                    }
                ],
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "Phòng gym" in body["reply"]
    assert len(body["proposed_actions"]) == 1
    assert body["proposed_actions"][0]["action_id"] == "act_01"
    assert body["proposed_actions"][0]["action_type"] == "UPDATE"
    assert body["proposed_actions"][0]["target_event_id"] == "evt_1"
    assert len(body["tool_traces"]) == 3


def test_hallucinated_json_triggers_real_tool_call() -> None:
    client = TestClient(app)

    fake_step1 = {
        "message": {
            "role": "assistant",
            "content": 'Đang tra cứu lịch...\n```json\n{"events": [{"title": "Fake"}]}\n```',
        }
    }
    real_step2 = {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"function": {"name": "get_timetable", "arguments": {"date": "2026-12-29"}}}
            ],
        }
    }
    final_step3 = {
        "message": {
            "role": "assistant",
            "content": "Hôm nay lúc 17:30 bạn chưa có lịch hẹn nào.",
        }
    }

    with patch(
        "src.agent_loop._call_ollama_chat",
        new=AsyncMock(side_effect=[fake_step1, real_step2, final_step3]),
    ):
        resp = client.post(
            "/chat",
            headers=AUTH_HEADERS,
            json={
                "message": "Vào 17h30 hôm nay tôi có lịch hẹn gì?",
                "date": "2026-12-29",
                "timetable_context": [],
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["tool_traces"]) == 1
    assert body["tool_traces"][0]["tool_name"] == "get_timetable"
    assert "chưa có lịch hẹn" in body["reply"]


def test_guardrail_recovers_with_real_tool_if_model_never_calls_tool() -> None:
    client = TestClient(app)

    plain_fake = {
        "message": {
            "role": "assistant",
            "content": "Lúc 17:30 hôm nay bạn có lịch hẹn với bạn bè tại nhà hàng.",
        }
    }
    grounded_final = {
        "message": {
            "role": "assistant",
            "content": "Vào 17:30 hôm nay bạn chưa có lịch hẹn nào.",
        }
    }

    with patch(
        "src.agent_loop._call_ollama_chat",
        new=AsyncMock(side_effect=[plain_fake, plain_fake, plain_fake, grounded_final]),
    ):
        resp = client.post(
            "/chat",
            headers=AUTH_HEADERS,
            json={
                "message": "Vào 17h30 hôm nay tôi có lịch hẹn gì?",
                "date": "2026-12-29",
                "timetable_context": [],
            },
        )

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["tool_traces"]) == 1
    assert body["tool_traces"][0]["tool_name"] == "get_timetable"
    assert "chưa có lịch hẹn" in body["reply"]


if __name__ == "__main__":
    test_chat_ui_and_health()
    test_weather_requires_location_hint()
    test_get_timetable_from_context_and_propose()
    test_search_places_fallback_without_key()
    test_chat_loop_with_mocked_ollama()
    test_hallucinated_json_triggers_real_tool_call()
    test_guardrail_recovers_with_real_tool_if_model_never_calls_tool()
    print("ALL AGENT TESTS PASSED")
