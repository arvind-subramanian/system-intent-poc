from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import db as db_module
from app.api.artifacts import router as artifacts_router
from app.api.intent import router as intent_router
from app.api.prompts import router as prompts_router
from app.api.proposals import router as proposals_router
from app.services.baseline_service import ensure_baseline_seeded


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db_module.init_db()
    with db_module.SessionLocal() as session:
        ensure_baseline_seeded(session)
    yield


app = FastAPI(title="System Intent PoC", version="0.1.0", lifespan=lifespan)
app.include_router(intent_router)
app.include_router(artifacts_router)
app.include_router(proposals_router)
app.include_router(prompts_router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
