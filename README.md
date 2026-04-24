# 个人 AI 聊天

自用对话应用：后端 **FastAPI + Python**，前端 **Vite + Vue 3 + TypeScript**，大模型通过 **DeepSeek**（OpenAI 兼容接口）调用。支持会话持久化（SQLite 或 PostgreSQL）。

## 目录结构

| 目录 | 说明 |
|------|------|
| `server/` | Python 后端 API |
| `client/` | Vue 前端 |
| `test/` | 测试（预留，暂未使用） |

## 环境要求

- **后端**：Python 3.9+（推荐 3.12）；本地开发建议使用虚拟环境。
- **前端**：Node.js 20+（与 Dockerfile 中 Node 22 接近即可），包管理使用 **npm**。
- **Docker**（可选）：用于容器化部署前后端。

## 配置说明

### 后端 `server/config.yaml`

1. 复制示例配置：`cp server/config.example.yaml server/config.yaml`
2. 编辑 `server/config.yaml`，至少填写 `deepseek.api_key`。
3. 默认数据库为 SQLite，数据文件在 `server/data/`（该目录已在 `.gitignore` 中）。

### 环境变量覆盖（可选）

在运行后端的 shell 中导出，或在 Docker 的 `.env` 中填写，可覆盖 `config.yaml` 中的对应项：

| 变量 | 说明 |
|------|------|
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | 接口 Base URL，默认 `https://api.deepseek.com/v1` |
| `DEEPSEEK_MODEL` | 模型名，默认 `deepseek-chat` |
| `DATABASE__URL` 或 `DATABASE_URL` | 数据库连接串 |
| `CORS_ORIGINS` | 逗号分隔的跨域来源列表 |
| `CHAT_APP_CONFIG` | 自定义配置文件绝对路径 |

---

## 本地开发

### 1. 启动后端

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp -n config.example.yaml config.yaml   # 若尚未存在
# 编辑 config.yaml 填写 deepseek.api_key
python dev.py
```

默认监听 **`config.yaml`** 中的 `server.host` / `server.port`（一般为 `http://0.0.0.0:8000`）。开发模式下启用 **热重载**。

也可直接使用 uvicorn（需自行指定端口时）：

```bash
cd server && source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. 启动前端

```bash
cd client
npm install
npm run dev
```

Vite 默认 **http://localhost:5173**。`vite.config.ts` 已将 **`/api`** 代理到 **http://127.0.0.1:8000**，因此本地只需后端在 8000 端口运行，前端即可正常调用接口。

### 3. 健康检查

浏览器或命令行访问：`http://127.0.0.1:8000/api/health`  
返回 JSON 中含 `deepseek_configured`，表示是否已检测到 API Key。

---

## 打包与构建

### 前端生产构建

```bash
cd client
npm ci          # 或 npm install
npm run build
```

产物输出到 **`client/dist/`**，为静态文件，可交由任意 Web 服务器（如 Nginx）托管。

本地预览构建结果：

```bash
cd client
npm run preview
```

### 后端「打包」说明

后端为源码 + 依赖安装，无单独可执行二进制。部署时在目标环境执行：

```bash
cd server
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

生产环境建议关闭 `--reload`，由进程管理器（systemd、supervisor 等）或容器保持进程常驻。

---

## Docker 部署

在项目**根目录**操作。

### 1. 准备环境变量

```bash
cp .env.example .env
# 编辑 .env，至少填写 DEEPSEEK_API_KEY
```

常用变量见根目录 **`.env.example`**（如 `WEB_PORT`、`CORS_ORIGINS`、`DATABASE__URL`）。

### 2. 构建并启动

```bash
docker compose up -d --build
```

- **前端 + 反代**：浏览器访问 **http://localhost:8080**（若修改了 `.env` 中的 `WEB_PORT`，则使用对应端口）。
- Nginx 将 **`/api`** 转发到容器内的后端服务；SQLite 数据保存在 Docker 卷 **`server_data`** 中。

### 3. 常用命令

```bash
docker compose logs -f       # 查看日志
docker compose down          # 停止并删除容器（默认保留卷）
docker compose down -v       # 同时删除卷（会清空容器内 SQLite 数据）
```

### 4. 单独构建镜像（可选）

```bash
docker build -t personal-chat-server ./server
docker build -t personal-chat-web ./client
```

---

## 主要 HTTP 接口（简要）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 服务与 DeepSeek 配置状态 |
| POST | `/api/chat/stream` | 流式对话（SSE） |
| GET / POST | `/api/conversations` | 会话列表 / 新建会话 |
| GET | `/api/conversations/{id}/messages` | 某会话的消息列表 |

---

## 许可证

私有个人项目，按需自行补充许可证说明。
