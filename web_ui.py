from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import uvicorn
import asyncio
import json
import logging
from typing import Optional

# --- Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("web_ui")

app = FastAPI()
templates = Jinja2Templates(directory="templates")


class AdvicePayload(BaseModel):
    type: str = "advice"
    enemy_name: str
    advice: str
    image_id: str
    patch_version: str
    threat_level: str = "Medium"
    suggested_counter: str = ""


class AllyUpdatePayload(BaseModel):
    type: str = "ally_update"
    allies: list
    patch_version: str


class ManualQueryPayload(BaseModel):
    enemy_name: str


class LiveEventPayload(BaseModel):
    type: str = "live_event"
    message: str
    color: str = "Yellow"


# Store the latest advice
advice_history: list[dict] = []

# Queue for Server-Sent Events (SSE)
subscribers: list[asyncio.Queue] = []


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/advice")
async def receive_advice(payload: AdvicePayload) -> dict:
    new_advice: dict = {
        "type": payload.type,
        "enemy_name": payload.enemy_name,
        "advice": payload.advice,
        "image_id": payload.image_id,
        "patch_version": payload.patch_version,
        "threat_level": payload.threat_level,
        "suggested_counter": payload.suggested_counter
    }
    advice_history.insert(0, new_advice)

    if len(advice_history) > 10:
        advice_history.pop()

    dead_subscribers: list[asyncio.Queue] = []
    for sub in subscribers:
        try:
            await sub.put(new_advice)
        except Exception:
            dead_subscribers.append(sub)

    for sub in dead_subscribers:
        subscribers.remove(sub)

    return {"status": "success"}


@app.post("/api/manual-query")
async def receive_manual_query(payload: ManualQueryPayload) -> dict:
    import advisor  # Lazy load to prevent circular imports on startup
    enemy_name: str = payload.enemy_name.strip().lower()
    if not enemy_name:
        return {"error": "No enemy name provided"}

    enemy_data: Optional[dict] = None
    for champ_id, info in advisor.KNOWLEDGE_BASE.items():
        if str(champ_id) == "metadata":
            continue
        if info.get("name", "").lower() == enemy_name:
            enemy_data = info
            break

    if not enemy_data:
        return {"error": f"Champion '{enemy_name}' not found."}

    logger.info("Manual query received for: %s", enemy_data.get('name'))
    asyncio.create_task(advisor.advise_against(enemy_data, []))
    return {"status": "Sent to LLM"}


@app.post("/api/ally-update")
async def receive_ally_update(payload: AllyUpdatePayload) -> dict:
    new_update: dict = {
        "type": payload.type,
        "allies": payload.allies,
        "patch_version": payload.patch_version
    }

    dead_subscribers: list[asyncio.Queue] = []
    for sub in subscribers:
        try:
            await sub.put(new_update)
        except Exception:
            dead_subscribers.append(sub)

    for sub in dead_subscribers:
        subscribers.remove(sub)

    return {"status": "success", "event_type": "ally_update"}


@app.post("/api/live-event")
async def receive_live_event(payload: LiveEventPayload) -> dict:
    event_data: dict = {
        "type": payload.type,
        "message": payload.message,
        "color": payload.color
    }
    for sub in subscribers:
        await sub.put(json.dumps(event_data))

    return {"status": "success", "event_type": "live_event"}


@app.get("/api/stream")
async def stream_advice(request: Request):
    from fastapi.responses import StreamingResponse

    async def event_generator():
        queue: asyncio.Queue = asyncio.Queue()
        subscribers.append(queue)

        try:
            for item in reversed(advice_history):
                yield f"data: {json.dumps(item)}\n\n"

            while True:
                if await request.is_disconnected():
                    break

                new_item = await queue.get()
                yield f"data: {json.dumps(new_item)}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            if queue in subscribers:
                subscribers.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


if __name__ == "__main__":
    logger.info("Starting AI Draft Advisor Dashboard on http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
