from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from src.agent_loop import OllamaServiceError, run_agent_turn
from src.config import get_settings
from src.schemas import ChatRequest, ChatResponse
from tools.registry import TOOL_DEFINITIONS

settings = get_settings()
CHAT_UI_PATH = Path(__file__).resolve().parent / "static" / "chat.html"

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Smart Timetable Assistant - Agent Service (FastAPI + Ollama qwen2.5:7b)",
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
async def chat_ui() -> FileResponse:
    return FileResponse(CHAT_UI_PATH)


@app.get("/health")
async def health_check() -> dict[str, str | int]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "model": settings.ollama_model,
        "max_steps": settings.max_steps,
    }


@app.get("/tools")
async def list_tools() -> dict[str, object]:
    return {
        "count": len(TOOL_DEFINITIONS),
        "tools": [t["function"]["name"] for t in TOOL_DEFINITIONS],
    }


@app.post("/chat", response_model=ChatResponse)
@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest) -> ChatResponse:
    try:
        return await run_agent_turn(request)
    except OllamaServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
