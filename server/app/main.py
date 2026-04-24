from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import load_app_config
from .database import create_engine, create_session_factory, init_db
from .routers import chat, conversations


@asynccontextmanager
async def lifespan(app: FastAPI):
    server_root = Path(__file__).resolve().parent.parent
    cfg = load_app_config()
    app.state.config = cfg
    engine = create_engine(cfg, server_root)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    await init_db(engine)
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    cfg = load_app_config()
    app = FastAPI(title="Personal AI Chat", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.server.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(chat.router)
    app.include_router(conversations.router)
    return app


app = create_app()
