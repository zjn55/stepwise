# 拾级 · C 组运行与部署指南

## Ubuntu 云服务器部署

安装 Docker 和 Compose 后，在服务器的项目根目录运行。若当前账号有 Docker 访问权限，可省略 `sudo`。

```bash
sudo docker compose up -d --build --wait
curl -fsS http://127.0.0.1:8080/healthz
```

默认使用 SQLite 持久卷和模拟 AI。若启用真实模型，在项目根目录创建权限为 `600` 的 `.env`。以 DeepSeek 为例，填写以下配置并替换密钥占位符。[DeepSeek API 文档](https://api-docs.deepseek.com/zh-cn/quick_start/your_first_api_call/)

```dotenv
AI_MODE=real
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_API_KEY=替换为服务商提供的密钥
```

保存后执行 `sudo docker compose up -d --wait`。健康检查中的 `aiMode` 应显示 `real`。打开首页新建一条路径，确认真实模型能生成技能树。

正式公网访问可用 Nginx 或 Caddy 将 HTTPS 请求反向代理到 `127.0.0.1:8080`。若临时用公网 IP 验收，将 `compose.yaml` 中 `web` 的端口映射改为 `"0.0.0.0:8080:80"`，再运行 `sudo docker compose up -d --wait web`。云防火墙只需对测试来源放行 TCP 8080，访问地址为 `http://<服务器公网 IP>:8080/`。独立的后端端口 `8000` 保留本机绑定。

更新源码后重新构建容器。只改前端时，在后端已运行的情况下可执行 `sudo docker compose up -d --build --no-deps web`。

## 本机启动

安装带 Compose v2 的 Docker 后，从仓库根目录执行以下命令。

```powershell
docker compose up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8080/healthz
docker compose exec -T api python scripts/seed_demo.py
```

打开 [拾级](http://127.0.0.1:8080/) 或 [接口文档](http://127.0.0.1:8000/docs)。健康检查应返回 `status=ok` 和 `aiMode=fake`。Web 容器用 Nginx 提供静态页面，把 API 转发到容器内的 8000 端口，并为前端路由提供刷新回退。API 容器以单个 Uvicorn worker 运行，生成锁在进程内生效。

SQLite 保存在命名卷 `db` 的 `/data/stepwise.db`。执行 `docker compose down` 可停机并保留数据。不要给停机命令加 `-v`，该参数会删除数据卷。更新代码后重新执行启动命令。

没有 Docker 时，在仓库根目录打开 PowerShell，先启动后端。

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/seed_demo.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

从根目录打开第二个终端启动前端。需要 Node.js 20 或更高版本及 npm。

```powershell
cd frontend
npm ci --replace-registry-host=always
npm run dev
```

打开 [开发页面](http://localhost:5173/)。开发模式使用 Vite 代理，确保 `VITE_USE_MOCK=false`。

## 使用演示课程

脚本默认给 `stepwise-demo` 创建一个项目、一门 Linux 文件权限课程和三个单元的文档。重复执行保留相同 ID、已读状态和分数。脚本在独立进程中强制使用离线数据。

- **浏览器已有进度**时，在页面开发者工具的本地存储中读取 `stepwise.userId`，把该值传给脚本的 `--user-id` 参数。随后打开脚本输出的 `/courses/…` 路径。请使用同一个浏览器和站点地址。
- **使用默认演示账号**时，打开单独的隐私窗口访问前端，在该站点的本地存储写入 `stepwise.userId`，值设为 `stepwise-demo`。将脚本输出的课程路径接在前端域名后打开。
- **直接检查 API** 时，执行以下 PowerShell 请求。

```powershell
$headers = @{ "X-User-Id" = "stepwise-demo" }
Invoke-RestMethod http://127.0.0.1:8000/api/projects -Headers $headers
```

新增的 `GET /api/projects` 复用 `Project[]` 响应，按创建时间降序排列，时间相同时按项目 ID 降序。无项目时返回空数组，缺少用户头时返回 401。读取已存的技能树、课程和单元不会再次调用生成函数。前端“我的路径”使用此列表，首页按当前身份过滤本机最近访问记录。

## 配置环境变量

| 变量 | 用途 |
| --- | --- |
| `DATABASE_URL` | 本地 Compose 默认使用持久卷。托管环境填写 PostgreSQL 连接串，支持 `postgres://`、`postgresql://` 和 `postgresql+psycopg://`，保留供应商要求的 SSL 参数。 |
| `CORS_ORIGINS` | 前端完整来源，多项用逗号分隔，不带路径和尾部斜杠。 |
| `AI_MODE` | 默认 `fake`，本地验收无需密钥。 |
| `LLM_BASE_URL`、`LLM_MODEL`、`LLM_API_KEY` | 已选用模型服务时在后端配置，密钥仅写入平台的私密变量。 |
| `VITE_USE_MOCK`、`VITE_API_BASE` | 前端构建变量。前者设为 `false`。同源代理时后者留空，分站部署时填写后端 HTTPS 来源，不带 `/api` 或尾部斜杠。 |

Compose 从仓库根目录的环境或本地 `.env` 读取变量。直接运行后端时使用 `backend/.env`。切换数据库连接不会自动搬迁旧库数据。匿名用户 ID 用于划分课程数据，公开演示请使用样例资料，不要录入敏感信息。

## 托管部署

以下为 Render 和 Cloudflare Pages 的配置示例。

1. 在 Render 用根目录的 [render.yaml](../render.yaml) 创建 Blueprint。设置 `DATABASE_URL` 指向持久 PostgreSQL 实例，`CORS_ORIGINS` 填写前端生产域名。使用单实例，健康检查路径为 `/healthz`。配置指定 `main` 的 CI 通过后触发构建。见 [Render Blueprint 参数](https://render.com/docs/blueprint-spec)。
2. Cloudflare Pages 使用 Git 集成，生产分支选 `main`，根目录选 `frontend`，构建命令填 `npm run build`，输出目录填 `dist`。设置 `NODE_VERSION=22`、`VITE_USE_MOCK=false`、`VITE_API_BASE` 为实际 Render 地址。可设 `NPM_CONFIG_REPLACE_REGISTRY_HOST=always` 以使用构建机的 npm 源。见 [Pages 构建配置](https://developers.cloudflare.com/pages/configuration/build-configuration/)。
3. 将 Pages 实际来源同步到 Render 的 `CORS_ORIGINS`。后端地址有变化时更新 Pages 的构建变量并重新构建。用浏览器检查 `/healthz`、跨域预检、创建项目、选课、交卷、刷新课程深链接及重启后的进度。
4. 线上模型验收需另行配置所选服务、切换后端 `AI_MODE` 并验证新生成的项目。仓库和前端构建产物均不存放密钥。

## 自检

在装好依赖的 `backend` 目录执行以下命令。

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
```

默认测试库为本地 `test_stepwise.db`。CI 还会在独立 PostgreSQL 16 服务上复跑全部测试。`STEPWISE_TEST_DATABASE_URL` 仅用于空的本机 `stepwise_test` 测试库，测试结束后清理测试表。

[CI 工作流](../.github/workflows/ci.yml) 还执行前端类型检查、Vitest、生产构建和 Compose 冒烟检查。Playwright 用例单独运行。Vitest 已覆盖 Markdown 多段粗体和链接渲染。浏览器流程请运行 `npx playwright test e2e/cloudstep.spec.ts`，使用独立测试库与 AI_MODE=fake。
