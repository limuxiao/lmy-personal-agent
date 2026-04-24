"""本地开发入口：读取 config.yaml 中的 host/port 并启动 uvicorn。"""

import uvicorn

from app.config import load_app_config

if __name__ == "__main__":
    cfg = load_app_config()
    uvicorn.run(
        "app.main:app",
        host=cfg.server.host,
        port=cfg.server.port,
        reload=True,
    )
