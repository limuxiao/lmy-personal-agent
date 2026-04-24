from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class DeepSeekConfig(BaseModel):
    api_key: str = ""
    base_url: str = "https://api.deepseek.com/v1"
    model: str = "deepseek-chat"


class DatabaseConfig(BaseModel):
    url: str = "sqlite+aiosqlite:///./data/chat.db"


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )


class AppConfig(BaseModel):
    deepseek: DeepSeekConfig = Field(default_factory=DeepSeekConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)


def _default_config_path() -> Path:
    env = os.environ.get("CHAT_APP_CONFIG")
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parent.parent / "config.yaml"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_app_config() -> AppConfig:
    path = _default_config_path()
    data: dict[str, Any] = {}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError("config.yaml 根节点必须是对象（YAML mapping）")
        data = loaded

    env_nested = os.environ.get("CHAT_APP_CONFIG_JSON")
    if env_nested:
        import json

        extra = json.loads(env_nested)
        if isinstance(extra, dict):
            data = _deep_merge(data, extra)

    cfg = AppConfig.model_validate(data)

    if key := os.environ.get("DEEPSEEK_API_KEY"):
        cfg.deepseek.api_key = key
    if v := os.environ.get("DEEPSEEK_BASE_URL"):
        cfg.deepseek.base_url = v.rstrip("/")
    if v := os.environ.get("DEEPSEEK_MODEL"):
        cfg.deepseek.model = v
    if v := os.environ.get("DATABASE__URL") or os.environ.get("DATABASE_URL"):
        cfg.database.url = v

    if raw := os.environ.get("CORS_ORIGINS"):
        parts = [x.strip() for x in raw.split(",") if x.strip()]
        if parts:
            cfg.server.cors_origins = parts

    return cfg


def resolve_database_url(url: str, server_root: Path) -> str:
    """将 SQLite 相对路径解析到 server 目录下，并确保父目录存在。"""
    prefix = "sqlite+aiosqlite:///./"
    if url.startswith(prefix):
        rel = url[len(prefix) :]
        db_path = (server_root / rel).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite+aiosqlite:///{db_path}"
    return url
