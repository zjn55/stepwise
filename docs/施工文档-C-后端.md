# 施工手册 · 成员 C：后端、数据与部署

> **v1.3 最新状态（2026-12-19）**：后端已按 `docs/接口契约.md` v1.3 完成 23 个接口与统一输入链路：新增 `POST /api/files`（txt/docx/pdf 解析）、`POST /api/projects` 统一输入（`userInput` / `fileIds` / `templateId`）、学习统计 `GET /api/me/learning-stats`、成就 `GET /api/achievements`、复习 `GET /api/review/questions` 与 `POST /api/review/attempts`、模板 `GET /api/plan-templates`、热门目标 `GET /api/goals/popular` 与 `POST /api/goals/track`；`merge-guest` 同步迁移附件/事件/复习题/成就；新增 `uploaded_files`、`study_events`、`user_achievements`、`review_items`、`goal_popularity` 五张表并兼容旧库 `learning_projects.file_ids` 迁移；`requirements.txt` 新增 `python-multipart==0.0.20`、`pypdf==5.1.0`；`pytest -q` 160 passed、`ruff check` 通过。**下面“9 个接口 / 12 passed / 旧需求文档”等为历史记录，最新以 `docs/接口契约.md` v1.3 与 `docs/v1.3-后端与AI改造需求.md` 为准。**

> 你负责 **M2 技能课程与单元**、**M3 学习与测验进度**、持久化；跨模块工程任务「构建部署」。
> 上游依据：`docs/接口契约.md`（对外唯一标准）、`docs/施工文档.md` 第 5 节（数据模型）。
> 你只改 `backend/app/{api,services,db,models,schemas}`、`backend/tests`、`Dockerfile`、`.github/`。
> **不要动 `backend/app/ai/`**——那是 B 的地盘，你只调用它的三个函数。

---

## 本地交付状态

新增 `GET /api/projects`、可重复执行的离线演示脚本、Docker Compose、GitHub Actions 和 Render 配置。运行命令及 Pages 构建参数见 [运行与部署指南](../deploy/README.md)。

- SQLite 与 PostgreSQL 16 各通过 129 项测试。Ruff 检查、格式检查、前端类型检查、前端构建和 Compose 配置校验通过。
- 本地 Uvicorn 冒烟已验证。完成第一个单元后重启服务，进度仍为 33%，最高分为 100，当前单元为第二级。
- 待验收项包括 Docker 容器启动、GitHub Actions 实跑、线上跨域、公开地址及模型调用。前端当前没有 Vitest 用例。

## 0. 原始骨架与任务要求（2026-12-17）

后端已经**跑通并通过 13 个测试**（`pytest -q` → 13 passed），也做过一次真服务冒烟（起 8010 端口跑完整链：建项目 → 建课程 → 取文档 → 100 分交卷 → 完成 → 进度 33%）。C0—C7 的主体不用再写，你要做的是"补缝隙 + 上线"：

| 已存在 | 现状 | 你要做的 |
|---|---|---|
| `app/{config,db,models,schemas,errors,main}.py` | 六表、统一错误体、lifespan 建表 | Postgres 兼容性检查（`JSON`→`Text` 已避免） |
| `app/api/{projects,courses,deps}.py` | 9 个接口全实现 | 加 `GET /api/projects`（"我的项目列表"，A 的续学需要） |
| `app/services/{grading,readers,locks,utils}.py` | 判分、出参剔除答案、内存锁 | 锁换 Redis 或加进程内 TTL（可选） |
| `tests/conftest.py` + `test_api_flow.py` + `test_grading.py` | 7 条端到端 + 6 条判分 | 补 3 条：并发 409、`regenerate` 版本 +1、跨用户写 404 |
| `Makefile` / `.env.example` | 已有 | 换成 `docker compose up` 一键起 |

**最小路径（时间不够就只做这 4 步，也能交）**

| 步 | 做什么 | 判据 |
|---|---|---|
| 1 | 补 `GET /api/projects`（列表，按 `created_at desc`） | A 刷新后能找回历史项目；加 1 个测试 |
| 2 | 占位数据：`scripts/seed_demo.py` 造 1 个项目 + 1 门课 | 演示时不用现场等生成 |
| 3 | Dockerfile + `docker compose up`（api + 前端静态） | 本机一条命令起，`/healthz` 通 |
| 4 | 部署到 Render/Fly + 前端 Cloudflare Pages，改 `VITE_API_BASE` | **公网 URL 能打开并走完一遍**（课程硬性要求） |

第 4 步是评分表里的"在线可访问"，别留到最后一天。

---

## 0.1 你要守住的四条底线

1. **AI 调用在事务外。** 先拿到校验通过的对象，再开事务写库。事务里发网络请求，等于给自己埋锁。
2. **答案不下发。** 接口 5 返回前必须剔除 `answer` / `explanation`，只留题干与选项。
3. **幂等。** 同一个单元重复点"生成"不能产生两份内容。
4. **归属校验。** 每个带 `course_id` / `project_id` 的请求都要校验属于当前 `X-User-Id`，否则越权读。

---

## 1. 任务清单

### C0 服务骨架

`backend/app/main.py`：FastAPI 实例、CORS（读 `CORS_ORIGINS`）、全局异常处理器（把异常转成契约 1.3 的错误结构）、`/healthz`。配置用 `pydantic-settings` 读 `.env`。

- **判据**：`uvicorn app.main:app --reload` 起来，`/docs` 能打开，`/healthz` 返回 200；随便抛一个未捕获异常，返回的是 500 + `INTERNAL_ERROR` 而不是 HTML 堆栈

### C1 六张表

按 `施工文档.md` 5.3 的 DDL 建 SQLAlchemy 2.0 模型 + `init_db()`：`users` / `learning_projects` / `skill_courses` / `unit_lessons` / `unit_progress` / `quiz_attempts`。

- **判据**：空库启动自动建表；SQLite 连接带 `check_same_thread=False`；`parsed_document` 存 `model_dump_json()` 字符串
- **注意**：`UNIQUE (course_id, unit_id, lesson_version)` 这类约束必须真在库里，别只靠代码判断

### C2 schemas

请求/响应 Pydantic 模型，字段名与 `接口契约.md` 第 2 节**一字不差**；枚举用 `Literal`，不用裸 `str`。

- **判据**：`/docs` 里的 schema 与契约逐字段对得上；前端 `src/api/types.ts` 能直接照抄

### C3 用户中间件

读 `X-User-Id`，不存在则建 `users` 行；缺失该头返回 `401 USER_ID_REQUIRED`。

- **判据**：不带头发请求拿到 401；带新 uuid 自动建行；带别人的 id 读不到别人的项目（404）

### C4 接口 1、2（项目与技能树）

`POST /api/projects` 调 `generate_skill_tree`，成功落库返回 `Project`；失败返回 422 `AI_FORMAT_INVALID`，**不落库半成品**。
`GET /api/projects/{id}` 有技能树就直接返回，**不重新调 AI**。

- **判据**：连续 GET 两次，AI 调用次数为 0（用 monkeypatch 断言）

### C5 接口 3、4（课程与单元目录）

`POST /api/projects/{pid}/skills/{sid}/course`：已有且 `regenerate=false` → 直接返回；`regenerate=true` → `course_version + 1`，旧版本保留。
`GET /api/courses/{id}`：返回单元目录 + 进度 + 百分比。

- **判据**：同一技能连点 3 次只产生 1 条 `skill_courses`；`regenerate` 后变 2 条且旧的可查

### C6 接口 5（单元文档）

先查 `unit_lessons` 有没有 `(course_id, unit_id, lesson_version)`：有就返回，没有才调 `generate_unit_lesson` → 校验 → 事务写。

- **判据**：
  - 响应 JSON 里搜不到 `answer` / `explanation` 字段（写单测断言）
  - `unit_id` 不属于该课程 → 409 `COURSE_STATE_INVALID`
  - 并发生成 → 409 `GENERATION_IN_PROGRESS`，不产生两条

### C7 接口 6（判分）——本项目业务核心

服务端判分，三种题型：

| 题型 | 规则 |
| --- | --- |
| `single_choice` | 集合相等且大小 1 |
| `multiple_choice` | 集合完全相等（乱序不影响），漏选/多选都算错 |
| `fill_blank` | `strip()` + 按 `case_sensitive` 归一，命中任一 `ACCEPT` 即对 |

写 `quiz_attempts`（每次提交都写），`best_score` 取历史最高；返回 `explanation` 与 `correctAnswer`。

- **判据**：单测覆盖 79 分不通过 / 80 分通过 / 重复提交取最高 / 未答题算错 / 多选乱序判对

### C8 接口 7、8（完成推进与进度快照）

`complete`：`best_score < pass_score` → 409 `NOT_PASSED`；必做组件未完成 → `REQUIRED_COMPONENT_PENDING`；通过则 `unit_progress.status=completed`、返回 `nextUnitId`、全部完成则 `skillCompleted=true`。
`progress`：只读快照，供前端刷新恢复。

- **判据**：单元全完成后 `nextUnitId` 为 null；游标只前进不倒退

### C9 幂等锁

内存字典或「状态字段置 generating」，包住 C4/C5/C6 的生成动作；同资源并发第二个请求返回 409。

- **判据**：两个并发请求打同一单元，只有一个真的调了 AI

### C10 后端单测

判分、幂等、归属校验、去答案（`services/readers.py` 的 `lesson_out`：quiz 组件不带 `answer`）、恢复不重生成（AI 调用计数为 0）。

- **判据**：`pytest -q` 全绿；AI 层一律 `AI_MODE=fake`（`conftest.py` 已设），不打真模型

### C11 构建部署（你的跨模块工程任务）

- `Dockerfile`（python:3.11-slim，`uvicorn app.main:app --host 0.0.0.0 --port $PORT`）
- `.github/workflows/ci.yml`：`ruff check` + `pytest`；前端 job 跑 `tsc --noEmit` + `npm test`
- 线上：Render Web Service（或 Fly.io）+ 持久磁盘 SQLite（不可持久就换托管 Postgres，只改 `DATABASE_URL`）
- CORS 白名单加前端域名；密钥全部走平台环境变量

- **判据**：CI 绿；线上 `/healthz` 可访问；线上能真调一次模型（有些平台出网受限，要提前验）

---

## 2. 你欠别人的 / 别人欠你的

| 方向 | 内容 | 没有时怎么办 |
| --- | --- | --- |
| 你等 B | 三个生成函数 + `AIGenerationError` | 用 `AI_MODE=fake` 顶着，别停（`app/ai/fake.py` 已提供假数据） |
| 你给 A | 9 个接口的真实响应（已可用） | 契约已冻结，A 用 mock 先跑 |
| 你给 B | 无（B 不需要数据库） | — |
| 你给全员 | 线上地址、环境变量说明、CI 结果 | W3 交付 |

---

## 3. 交付判据（PR 合并前自查）

- [x] `pytest -q` 全绿
- [x] `ruff check .` / `ruff format --check .` 通过
- [x] 契约 9 个接口和新增的项目列表在 `/docs` 里全部可调
- [x] 响应里没有 `answer` / `explanation`（接口 5）
- [x] 越权读别人的 course 返回 404
- [x] 重复点击生成只落一条数据
- [x] `.env` 没进仓库（`git status` 检查过）

## 4. 三个最容易翻车的点

1. **事务里调 AI**：模型 40s，数据库锁 40s，并发直接卡死；而且 AI 失败时事务回滚，重试逻辑会变复杂
2. **`best_score` 被低分覆盖**：要 `max(old, new)`，不是直接赋值
3. **忘了归属校验**：`GET /api/courses/{id}` 不查 user_id，别人猜个 id 就能读你的课程——这是漏洞，不是小问题
