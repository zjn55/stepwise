# 拾级 · Stepwise

> 输入一个学习目标——一段岗位 JD，或一项想达到的技能——AI 把它拆成互不包含的技能科目与阶梯单元，逐单元生成「讲解 → 示例 → 测验」；考过一级才进下一级，进度自动保存、随时续学。

课程：Web 编程 · 期末大作业（AI 协作的 Web 应用开发）
类别：题目Ⅰ 完整型 · 团队 3 人
仓库：`https://github.com/<org>/stepwise`（待创建）
在线演示：`https://stepwise.pages.dev`（部署后补）

> 名字取自《礼记·曲礼上》“拾级聚足，连步以上”（拾级读 **shè jí**）：一级一级踏稳，再登上一级。仓库名用 `stepwise`，避开 `shiji` 与“世纪、史记”同音。设计语言与界面词汇见 `docs/施工文档.md` 第 2.7 节。

---

## 1. 解决什么问题

想学一项新技能、或者想够到某个岗位的人，真实卡点往往不是"没地方找资料"，而是**有了目标之后不知道自己缺什么、下一步该学什么**。资料聚合站解决"内容在哪"，解决不了"我该按什么顺序学"。

拾级 只做一件事：把"一个岗位"翻译成"一条能今天就开始学、并且能看见进度的路径"。

- 不承诺岗位匹配度、不预测录用概率
- 不做真实招聘数据爬取，岗位信息由用户输入
- 不做开放式实战环境，测验题在服务端判分

## 2. 目标用户

有明确学习目标、但不知道按什么顺序补齐的人：想够到某个岗位的求职者与转行者，想系统学一门技能的在校学生与自学者。按"有目标的学习"划分，不限定身份与年龄。
单一角色：求职学生。第一版不做教师端与管理员端。

## 3. 核心使用流程

```
① 填岗位（名称 + JD）
      ↓
② AI 生成技能树（分类分组，技能叶节点互不包含）
      ↓
③ 点一个技能 → AI 生成单元目录（2—5 个单元，有顺序与学习目标）
      ↓
④ 进入单元 → AI 生成学习流水线（lesson → example → quiz）
      ↓
⑤ 做测验 → 服务端判分 → 达到通过线则单元完成
      ↓
⑥ 进度保存：关掉浏览器再回来，从上次的单元继续，内容一字不变
```

**两条核心业务流程**（答辩按这两条演示）：

- 流程 A · 规划链：岗位输入 → 技能树 → 选择技能 → 单元目录
- 流程 B · 学习链：进入单元 → 组件学习 → 测验判分 → 单元完成 → 续学恢复

## 4. 三个模块

| 模块 | 职责 | 关键页面 |
| --- | --- | --- |
| M1 岗位与技能树 | 岗位项目创建、技能树生成与展示、选择技能 | 录入页、技能树页 |
| M2 技能课程与单元 | 单元目录生成、课程版本、单元流水线文档生成与读取 | 单元列表页、学习页 |
| M3 学习与测验进度 | 组件状态、作答与判分、通过线、游标推进、续学恢复 | 学习页进度、技能完成度 |

三者共享同一份课程数据（课程 → 单元 → 组件 → 作答），这是"相互关联"的落点。

## 5. 技术架构

```
React 18 + TS + Vite (Tailwind, Zustand, react-router)
        │  fetch  /api/*   只认 JSON
        ▼
FastAPI
 ├ api/       路由、参数校验、错误码
 ├ services/  业务流程、判分、进度、版本
 ├ ai/        提示词 → 模型调用 → 协议解析 → 校验 → 修复重试
 └ db/        SQLAlchemy + SQLite(dev) / Postgres(prod)
```

核心原则：**AI 只负责生成与规划，应用负责校验、保存、渲染、判分与恢复。** 前端永远拿不到 AI 原始文本，也拿不到测验答案。

## 6. 目录说明

```
stepwise/
├─ docs/                施工总纲 + 三本个人施工手册 / 接口契约 / AI 输出协议 / adr / acu
├─ frontend/
│  ├─ src/pages/        4 个页面
│  ├─ src/components/   lesson / example / quiz 三类渲染器
│  ├─ src/api/          统一请求层
│  ├─ src/stores/       zustand
│  ├─ src/types/        与接口契约一一对应
│  ├─ tests/            Vitest
│  └─ e2e/              Playwright
├─ backend/
│  ├─ app/api|services|ai|db|models|schemas/
│  └─ tests/            pytest
├─ .env.example
└─ Makefile
```

## 7. 本地启动

前置：Node ≥ 20、Python ≥ 3.11。

```bash
# 后端
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                                # 填入 LLM_API_KEY
uvicorn app.main:app --reload --port 8000
# 打开 http://127.0.0.1:8000/docs 看接口

# 前端（另开终端）
cd frontend
npm install
npm run dev
# 打开 http://127.0.0.1:5173
```

一键命令（`Makefile`）：`make dev` / `make lint` / `make test` / `make e2e`

## 8. 环境变量

| 变量 | 作用 | 位置 |
| --- | --- | --- |
| `LLM_API_KEY` | 模型密钥，**只放服务端** | backend `.env` |
| `LLM_BASE_URL` | 兼容 OpenAI 的接口地址 | backend `.env` |
| `LLM_MODEL` | 模型名 | backend `.env` |
| `DATABASE_URL` | 默认 `sqlite:///./stepwise.db` | backend `.env` |
| `CORS_ORIGINS` | 允许的前端域名，逗号分隔 | backend `.env` |
| `VITE_API_BASE` | 后端地址，开发为 `http://127.0.0.1:8000/api` | frontend `.env.local` |

`.env` 一律进 `.gitignore`；线上通过平台环境变量注入。**任何密钥不得出现在前端产物或提交记录里。**

## 9. Git 与协作

- 分支：`main`（可部署）+ `feat/frontend-*` / `feat/ai-format-*` / `feat/backend-*` / `fix/*`
- 流程：从最新 `main` 切分支 → 只改自己负责目录 → 本地自检 → push → PR → 至少一人 review → 合并
- 合并前必须：`tsc --noEmit`、`eslint`、`ruff check`、`pytest` 全绿，且 `main` 能启动
- 整合规则：`types/` 与 `schemas/` 由 C 维护，改动需 PR 说明

## 10. 关键文档

| 文档 | 内容 |
| --- | --- |
| [`docs/施工文档.md`](docs/施工文档.md) | 共用总纲：需求、架构、数据模型、总流程、测试、部署、验收 |
| [`docs/施工文档-A-前端.md`](docs/施工文档-A-前端.md) | A 的个人施工手册（12 个任务 + 判据 + 自查） |
| [`docs/施工文档-B-AI协议.md`](docs/施工文档-B-AI协议.md) | B 的个人施工手册（11 个任务 + 判据 + 自查） |
| [`docs/施工文档-C-后端.md`](docs/施工文档-C-后端.md) | C 的个人施工手册（12 个任务 + 判据 + 自查） |
| [`docs/接口契约.md`](docs/接口契约.md) | 8 个接口的请求响应、错误码、幂等规则 |
| [`docs/AI输出协议.md`](docs/AI输出协议.md) | 三段文本协议、校验规则、提示词模板 |
| [`docs/分工与任务清单.md`](docs/分工与任务清单.md) | 分工表、WBS 勾选、PR 模板、周节奏 |
| `docs/adr/` | ADR-001 ~ ADR-005 |
| `docs/acu/` | ACU-01 ~ ACU-05 |

## 11. 当前进度

| 状态 | 内容 |
| --- | --- |
| 已完成 | 选题与类别判定、需求与模块划分、接口契约、AI 协议文档、施工文档 |
| 进行中 | 骨架工程、数据库、协议解析器 |
| 计划 | 三条链路联调 → 两类测试 → 在线部署 → 答辩材料 |

## 12. 已知限制

- 第一版无账号体系，用匿名本地用户 id 区分数据
- 岗位信息由用户输入，平台不保证信息新鲜度
- 技能树的"互不包含"由规则校验保证，极端情况下仍可能有语义重叠
- 线上若无法出网调模型，演示退化为"读取已生成课程"的只读模式
