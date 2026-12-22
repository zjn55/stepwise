# 云阶 · Stepwise（原名拾级）

> 输入一个学习目标——一段岗位 JD，或一项想达到的技能——AI 把它拆成互不包含的技能科目与阶梯单元，逐单元生成「讲解 → 示例 → 测验」；考过一级才进下一级，进度自动保存、随时续学。

课程：Web 编程 · 期末大作业（AI 协作的 Web 应用开发）
类别：题目Ⅰ 完整型 · 团队 3 人
仓库：`https://github.com/zjn55/stepwise`（公开仓库，功能分支通过 PR 集成）
支持使用 Docker Compose 在 Ubuntu 云服务器上部署。服务器启动、真实模型配置和公网访问见 [运行与部署指南](deploy/README.md)。

> 名字取自《礼记·曲礼上》“拾级聚足，连步以上”（拾级读 **shè jí**）：一级一级踏稳，再登上一级。仓库名用 `stepwise`，避开 `shiji` 与“世纪、史记”同音。设计语言与界面词汇见 `docs/施工文档.md` 第 2.7 节。

---

## 1. 解决什么问题

想学一项新技能、或者想够到某个岗位的人，真实卡点往往不是"没地方找资料"，而是**有了目标之后不知道自己缺什么、下一步该学什么**。资料聚合站解决"内容在哪"，解决不了"我该按什么顺序学"。

云阶将一段学习目标拆成有先后顺序的单元，完成后记录进度和成就。

- 不承诺岗位匹配度、不预测录用概率
- 不做真实招聘数据爬取，岗位信息由用户输入
- 不做开放式实战环境，测验题在服务端判分

## 2. 目标用户

有明确学习目标、但不知道按什么顺序补齐的人：想够到某个岗位的求职者与转行者，想系统学一门技能的在校学生与自学者。按"有目标的学习"划分，不限定身份与年龄。
单一角色：学习者。第一版不做教师端与管理员端。

## 3. 核心使用流程

```
① 写一段学习目标或选择预设计划，可附 TXT、DOCX、PDF
      ↓
② AI 生成技能树（分类分组，技能叶节点互不包含）
      ↓
③ 点一个技能 → AI 生成单元目录（2—5 个单元，有顺序与学习目标）
      ↓
④ 进入单元 → AI 生成学习流水线（lesson → example → quiz）
      ↓
⑤ 做测验 → 服务端判分 → 达到通过线并完成必做内容后，记录完成状态和数量成就
      ↓
⑥ 在首页续学或打开学习记录与成就，登录后可合并访客进度
      ↓
⑦ 从「我的路径」进入某条路径的复习，提交后查看逐题解析和新解锁的徽章
```

**两条核心业务流程**（答辩按这两条演示）：

- 流程 A · 规划链：一段话或模板 → 技能树 → 选择技能 → 单元目录
- 流程 B · 学习链：进入单元 → 组件学习 → 测验判分 → 单元完成 → 续学恢复

## 4. 三个模块

| 模块 | 职责 | 关键页面 |
| --- | --- | --- |
| M1 目标与技能树 | 学习项目创建、技能树生成与展示、选择技能 | 录入页、技能树页 |
| M2 技能课程与单元 | 单元目录生成、课程版本、单元流水线文档生成与读取 | 单元列表页、学习页 |
| M3 学习与测验进度 | 组件状态、作答与判分、通过线、游标推进、续学恢复 | 学习页进度、技能完成度 |

三者共享同一份课程数据（课程 → 单元 → 组件 → 作答），这是"相互关联"的落点。

## 5. 技术架构

```
React 18 + TS + Vite + React Router
        │  fetch  /api/*   JSON（附件用 multipart/form-data）
        ▼
FastAPI
 ├ api/       路由、参数校验、错误码
 ├ services/  业务流程、判分、进度、版本
 ├ ai/        提示词 → 模型调用 → 协议解析 → 校验 → 修复重试
 └ db/        SQLAlchemy + SQLite(dev) / Postgres(prod)
```

核心原则：**AI 只负责生成与规划，应用负责校验、保存、渲染、判分与恢复。** 读取题面时隐藏答案与解析，交卷后返回判分反馈。

## 6. 目录说明

```
stepwise/
├─ docs/                总纲 + A/B/C 三本手册 + 接口契约 + AI 协议 + 模块交接
├─ frontend/
│  ├─ src/pages/        JobPage / PathsPage / SkillTreePage / CoursePage / ReviewPage / HistoryPage / ProfilePage / LoginPage
│  ├─ src/components/   Layout / RichBody（Markdown 渲染）/ StudyCalendar（学习日历）/ QuizFlow / Hiker
│  ├─ src/api/          client.ts（唯一出入口）、types.ts、mock.ts（离线假后端）
│  └─ src/redesign.css  云阶 Cloudstep 改版样式（含 Markdown 富文本样式）
├─ backend/
│  ├─ app/api/          25 个接口（认证、文件、模板、项目、课程、复习、目标、统计、成就）
│  ├─ app/services/     判分、出参、幂等锁
│  ├─ app/ai/           提示词 → 调用 → 解析 → 校验 → 重试（fake 模式可离线）
│  └─ tests/            pytest（含 C 组验收用例）
├─ backend/.env.example
├─ frontend/.env.example
└─ Makefile
```

## 7. 本地启动

安装 Docker Compose 后，在项目根目录运行 `docker compose up -d --build --wait`，打开 [本地页面](http://127.0.0.1:8080/)。运行 `docker compose exec -T api python scripts/seed_demo.py` 可预置课程。演示账号、历史项目接口和托管环境设置见 [运行与部署指南](deploy/README.md)。

### 直接运行开发服务

前置：Node ≥ 20、Python ≥ 3.11。**默认 `AI_MODE=fake`，不需要任何密钥就能跑完整个流程。**

```powershell
# 后端（终端 1）
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
# 打开 http://127.0.0.1:8000/docs 看 25 个接口

# 前端（终端 2）
cd frontend
npm ci --replace-registry-host=always
npm run dev
# 打开 http://localhost:5173（vite 只监听 localhost；用 127.0.0.1 会连不上）
```

一键命令（`Makefile`）：`make dev` / `make lint` / `make test` / `make e2e`

想接真模型：把 `backend/.env` 里 `AI_MODE=real` 并填 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`（任何 OpenAI 兼容接口都行，DeepSeek、通义、本地 Ollama 均可）。

## 8. 环境变量

Docker Compose 读取仓库根目录的 `.env`。直接启动 FastAPI 时使用 `backend/.env`。配置真实模型的示例见 [Ubuntu 部署指南](deploy/README.md#ubuntu-云服务器部署)。

| 变量 | 作用 | 位置 |
| --- | --- | --- |
| `AI_MODE` | `fake`（默认，离线假数据）/ `real`（真调模型） | backend `.env` |
| `LLM_API_KEY` | 模型密钥，**只放服务端** | backend `.env` |
| `LLM_BASE_URL` | 兼容 OpenAI 的接口地址 | backend `.env` |
| `LLM_MODEL` | 模型名 | backend `.env` |
| `DATABASE_URL` | 默认 `sqlite:///./stepwise.db` | backend `.env` |
| `CORS_ORIGINS` | 允许的前端域名，逗号分隔 | backend `.env` |
| `VITE_USE_MOCK` | `true` 用前端假数据（离线开发页面） | frontend `.env.local` |
| `VITE_API_BASE` | 后端地址。留空时请求同源，由 Vite 或 Nginx 转发 | frontend `.env.local`（开发）或前端构建参数（容器） |

模型密钥存放在服务器项目根目录的 `.env` 或托管平台的私密环境变量中。前端和提交记录中不得包含密钥。

## 9. Git 与协作

分支分三层：`main`（稳定版） ← `dev`（集成分支） ← `feat/*`（每人自己的分支）。

- 分支：`main`（只放稳定版，可部署、可答辩）+ `dev`（集成分支）+ `feat/frontend-*` / `feat/ai-format-*` / `feat/backend-*` / `fix/*`
- 流程：从最新 `dev` 切自己的分支 → 只改自己负责目录 → 本地自检 → push → PR 合进 `dev` → 至少一人 review → 规则见下
- **`main` 只接收来自 `dev` 的合并**：`dev` 上验证稳定（测试全绿、能启动、两条流程走得通）后才由仓库所有者从 `dev` 合入 `main`；任何人不得直接向 `main` 提交或推送
- `dev` 也不直接提交功能代码：一律经 PR/分支合入；PR 合并前必须 `tsc --noEmit`、`eslint`、`ruff check`、`pytest` 全绿，且 `dev` 能启动
- 整合规则：`frontend/src/api/types.ts` 与 `backend/app/schemas.py` 由 C 维护，改动需 PR 说明

## 10. 关键文档

| 文档 | 内容 |
| --- | --- |
| [`docs/施工文档.md`](docs/施工文档.md) | 共用总纲：需求、架构、数据模型、总流程、测试、部署、验收 |
| [`docs/施工文档-A-前端.md`](docs/施工文档-A-前端.md) | A 的个人施工手册（13 个任务 + 判据 + 自查；§0 说明哪些已就位） |
| [`docs/施工文档-B-AI协议.md`](docs/施工文档-B-AI协议.md) | B 的个人施工手册（11 个任务 + 判据 + 自查） |
| [`docs/施工文档-C-后端.md`](docs/施工文档-C-后端.md) | C 的个人施工手册（12 个任务 + 判据 + 自查） |
| [`docs/接口契约.md`](docs/接口契约.md) | v1.6 接口契约，含 25 个接口、按路径复习和复习成就响应 |
| [`docs/前端改版与Markdown说明.md`](docs/前端改版与Markdown说明.md) | 云阶 Cloudstep 前端改版、学习日历、个人中心、Markdown 渲染与 OOM 修复说明 |
| [`docs/模块交接与接口定义.md`](docs/模块交接与接口定义.md) | **三人交接的唯一依据**：逐接口 JSON 示例、B→C 函数签名、A→B 的 testid、文件归属、联调命令 |
| [`docs/AI输出协议.md`](docs/AI输出协议.md) | 三段文本协议（ai-format v1.4，含 Markdown 排版与字数限制）、校验规则、提示词模板 |
| [`docs/分工与任务清单.md`](docs/分工与任务清单.md) | **数据通路图**（最初的模块接口与 AI 函数，最新字段以接口契约为准，标了负责人）、交接点环图、分工表、WBS 勾选、PR 模板、周节奏 |
| [`docs/adr/`](docs/adr/) | ADR 决策记录：ADR-001 段落式文本协议、ADR-002 内容固化、ADR-003 技能树叶节点互斥（含 ADR-004 至 ADR-006） |
| `docs/acu/` | [早期协作记录](docs/acu/C组协作记录.md) 与 [测试证据](docs/evidence/README.md) |

## 11. 当前进度与验收

| 状态 | 内容 |
| --- | --- |
| 已完成 | 后端 25 接口、判分、进度、幂等锁、离线演示脚本、Docker 和 CI 配置 |
| 已完成 | 前端云阶 Cloudstep 改版：首页 / 我的路径 / 技能树 / 课程页 / 复习巩固 / 学习记录 / 个人中心 / 登录页，含学习日历、Markdown 富文本渲染与移动端适配 |
| 已完成 | 认证与访客合并、文件解析与累计上传配额（100 MB / 500,000 字符）、统一学习输入、技能树 / 单元 / 课堂内容生成、学习统计、成就、复习、预设模板、热门目标 |
| 已完成 | 学习路径回收：按进度阶梯设置保留期、每日后台检查、过期/手动软删除归档、已完成路径浓缩卡片 |
| 已完成（B 部分） | AI 生成链路：三段提示词、解析器、校验器、client/service、结构化日志、Markdown 输出协议（ai-format v1.4）、字数限制与测试 |
| 已验证 | Ubuntu 22.04 下启动 Compose，并通过公网访问前端和后端健康检查 |

- [项目文档与演示路线](docs/期末项目文档.md)涵盖八部分，列出界面入口、协作证据及验证边界。
- 前端已接入学习日历、个人中心与 Markdown 教程，AI 输出协议为 v1.4。访客或账号可建课。提交一段话、附件或预设计划后，服务端推断标题。讲解与示例打开后自动记读。测验通过且必做内容完成后，首页登山者根据课程进度移动。
- “学习记录与成就”展示 17 枚徽章。用户首次提交复习可解锁「温故知新」，首次答对一整组复习题可解锁「复习满分」，结果页会立即提示。徽章只发一次，已有满分记录会在打开成就页时补发。单元和技能的成就规则见 [ADR-006](docs/adr/ADR-006-数量成就.md)。
- 访客首次从公网 HTTP 页面访问时也可创建访客标识。刷新后沿用同一个浏览器保存的标识。正式访问建议使用 HTTPS。
- 后端运行 `python -m pytest -q`、`ruff check .`、`ruff format --check .`。前端运行 `npm run build`、`npm test -- --run --exclude 'e2e/**'`。另在独立测试库和模拟 AI 后端运行 `npx playwright test e2e/cloudstep.spec.ts`。首次运行需安装 Chromium。
- [本次回归记录](docs/evidence/achievements/验收记录.md)与 [AI 协作增量](docs/acu/学习进度协作.md)。

## 12. 已知限制

- 最近访问的课程入口依赖当前浏览器记录。登录账号可通过“我的路径”重新选课并读取服务端进度。
- 热门目标已有服务端接口，前端热度联动待接入。
- 进程内生成锁只适用于单实例。健康检查可以确认服务状态和 AI 模式，真实模型调用需通过新建学习路径验证。
