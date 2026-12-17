# 施工手册 · 成员 A：前端与学习体验

> 你负责 **M1 岗位与技能树**的业务模块 + 前端全部页面 + 跨模块工程任务「设计系统与组件规范」。
> 上游依据：`docs/接口契约.md`（字段以它为准）、`docs/施工文档.md` 第 3 节（架构）、第 2.7 节（界面词汇）。
> 你只改 `frontend/`。**不要动 `backend/`、`docs/` 里的协议文档。**

---

## 0. 骨架已就位（2026-12-17 更新，先读这一节）

`frontend/` 已经是一个**能跑通全流程**的骨架（`npm install && npm run dev` 即可点完"填 JD → 技能树 → 课程 → 单元 → 交卷 → 下一级"）。所以 **A0—A4 不用从零做，改成"读 + 改"**：

| 已存在 | 现状 | 你要做的 |
|---|---|---|
| `package.json` / `vite.config.ts` / `tailwind.config.js` | 可启动，`/api` 已代理到 8000 | 不用动 |
| `src/api/types.ts` | 与后端 `schemas.py` 逐字段对齐 | 后端加字段时同步这里 |
| `src/api/client.ts` | 9 个函数 + `X-User-Id` + 统一 `ApiError` | 加超时/重试、把 mock 分支拆成独立入口 |
| `src/api/mock.ts` | 离线假后端，含判分 | A3 的活已完成，后续只补新字段 |
| `src/pages/*.tsx` | 4 个页面，`data-testid` 已就位 | **A5—A8 的主要工作：拆渲染器、做视觉、补错误/加载态** |

**最小路径（时间不够就只做这 5 步，也能交）**

| 步 | 做什么 | 判据 |
|---|---|---|
| 1 | 把 `UnitPage.tsx` 里的 `QuestionBlock` 拆成 `components/renders/{Lesson,Example,Quiz}.tsx` | 三文件各 <120 行，页面里只剩调度 |
| 2 | 补加载态与错误态（骨架里只有一行灰字） | 断网时页面不白屏，给出可重试按钮 |
| 3 | 视觉：把 Tailwind 色板/字号收进 `index.css` 的 `@layer`，统一卡片与按钮 | 三页看起来是一套东西（设计系统交付物） |
| 4 | 响应式：`md:` 断点下技能树两列、单元页单列 | 手机宽度不错位 |
| 5 | Vitest 写 3 个用例（mock 层判分、`client` 错误映射、一页渲染） | `npm run test -- --run` 全绿 |

做完这 5 步再回头补 A9—A12（进度条动画、键盘操作、暗色、无障碍），否则容易在视觉上耗光时间。

---

## 0.1 开工前必须知道的三件事

1. **前端不碰 AI 原文，也不碰答案。** 你收到的永远是结构化 JSON；`quiz` 组件里没有 `answer` 字段。看到有人提议"前端解析 AI 文本"，直接否掉。
2. **所有请求走 `src/api/`。** 页面里出现裸 `fetch` 就是 bug。
3. **后端没好也能开工。** 用 `VITE_USE_MOCK=true` 跑假数据，按契约的 JSON 形状造，不要自己发明字段。

---

## 1. 任务清单（按顺序做，每步都有完成判据）

### A0 工程初始化

```bash
cd D:/Projects/AI/拾级
npm create vite@latest frontend -- --template react-ts
cd frontend
npm i react-router-dom zustand
npm i -D tailwindcss postcss autoprefixer
npm i -D vitest @testing-library/react @testing-library/user-event jsdom
npx tailwindcss init -p
```

- **判据**：`npm run dev` 能起；`npx tsc --noEmit` 无错；Tailwind 已生效（页面能改出颜色）。
- **产出**：`frontend/` 可启动的骨架。

### A1 类型层 `src/types/api.ts`

照 `接口契约.md` 第 2 节逐字段抄：`SkillTreeNode`、`Project`、`Course`、`UnitPlanItem`、`Lesson`、`LessonComponent`、`Question`。

- **判据**：字段名、可选性（`?`）、枚举字面量与契约完全一致。逐条对一遍，改名字就是给联调埋雷。
- **注意**：`LessonComponent` 是判别联合（`type` 决定有无 `body` / `questions`），用 TS 的 discriminated union 写，别拍成一个万能接口。

### A2 请求层 `src/api/client.ts` + `src/api/errors.ts`

```ts
// 行为要求（实现方式自定）
// 1. base = import.meta.env.VITE_API_BASE ?? "/api"
// 2. header 必带 X-User-Id：localStorage 里没有就 crypto.randomUUID() 生成并存入
// 3. 超时：生成类接口 60s，其余 10s（AbortSignal.timeout）
// 4. 非 2xx → 抛 ApiError{ code, message, details }
```

对外导出 8 个函数，与契约的 8 个接口一一对应：`createProject` / `getProject` / `createCourse` / `getCourse` / `getOrCreateLesson` / `submitAttempts` / `completeUnit` / `getProgress`。

- **判据**：mock `fetch` 的单测覆盖 200 / 422(`AI_FORMAT_INVALID`) / 502 三个分支，`ApiError.code` 能拿到。
- **坑**：`AbortSignal.timeout` 超时会抛 `TimeoutError`，要转成 `ApiError`，否则页面拿到的是 Dart 不到的异常。

### A3 Mock 层 `src/api/mock/`

用 `VITE_USE_MOCK=true` 开关切到假实现：一份完整技能树、一份 3 单元目录、一份含 lesson/example/quiz 的流水线文档、判分返回固定得分。

- **判据**：后端一行代码没有的情况下，两条流程能完整走完。这是 W2 并行的前提。
- **纪律**：假数据必须按契约形状写，字段名不许改。后端一上线就把开关关掉。

### A4 路由与页面骨架

`/`（岗位录入）→ `/projects/:id`（技能树）→ `/courses/:id`（单元列表）→ `/courses/:id/units/:unitId`（学习页）

- **判据**：四个页面能互相跳转；直接访问深层 URL 不白屏（这关系到部署时的 SPA fallback）。

### A5 岗位录入页

表单两个字段：岗位名称（1—80 字）、岗位描述（10—4000 字）。三个状态：提交中（按钮禁用 + loading）、失败（保留用户输入 + 显示 `error.message`）、成功（跳技能树页）。

- **判据**：提交中重复点按钮不会发第二次请求；`AI_FORMAT_INVALID` 时页面出现「重新生成」按钮且文本不丢。
- **界面用词**：按钮写「启程」，不写「开始」。

### A6 技能树页

分类（category）分组展示，科目（skill）是可点的卡片：名称、描述、优先级。「起级」按钮进入课程。

- **判据**：只渲染 `kind === "skill"` 的为可点；category 不可点（协议规定它只分组）；超过 8 个科目时布局不乱。
- **失败态**：`status === "planning"` 显示「上次生成中断，重新生成」。

### A7 单元列表页

显示 `第 N 级 · 标题 · 预计 X 分钟 · 状态标签`，顶部进度「已登 N 级 / 共 M 级」。

- **判据**：状态三态（未开始 / 进行中 / 已登）样式区分明确；进度百分比用后端给的 `progress.percent`，不要自己算。

### A8 学习页与三类渲染器（本任务最重）

`components/LessonView.tsx`（讲解）、`ExampleView.tsx`（示例）、`QuizView.tsx`（测验）。

| 渲染器 | 要求 |
| --- | --- |
| Lesson / Example | 渲染 `body`（Markdown 或纯文本段落即可，别引入重型编辑器）；底部「已读，下一组件」按钮 |
| Quiz | 单选=radio、多选=checkbox、填空=input；`BLANK_COUNT` 决定输入框个数；「提交答卷」一次提交全部题 |

提交后展示：总分、每题对错、正确答案、解析、「登一级」或「本级未稳，再试一次」。

- **判据**：
  - 未知 `type` 渲染「暂不支持该组件」，页面不崩
  - `passScore` 来自组件，页面不写死 80
  - 不通过时能重试，通过时按钮变成「登一级」
  - 交卷后 `answer` 只从这次响应里拿，前端不留存

### A9 进度与续学

进入课程或学习页先 `GET progress` 定位当前单元；顶部「继续上次」直接落到上次的组件。

- **判据**：刷新页面后落点与刷新前一致（这条要和 B 的 Playwright E2E-03 对得上）。

### A10 响应式

375 / 768 / 1280 三档走查：无横向滚动、按钮可点、代码块可换行。

- **判据**：手机宽度下学习页不出现左右滚动条（作业明确要求响应式，这条会被看）。

### A11 质量设施（你的跨模块工程任务）

- `eslint` + `prettier` 配置，`npm run lint` / `npm run format:check` 可跑
- **`data-testid` 命名约定**（B 的 Playwright 要靠它，先定下来写进本文档）：
  `job-title-input`、`job-jd-input`、`submit-job`、`skill-card`、`start-course`、`unit-item`、`quiz-submit`、`quiz-score`、`continue-last`

### A12 单元测试（Vitest）

- 三个渲染器：正常数据渲染正确；缺字段不崩
- 请求层：三分支错误映射
- 进度组件：0 单元 / 全完成两个边界

- **判据**：`npm test` 全绿，覆盖上述 8 个用例。

---

## 2. 你欠别人的 / 别人欠你的

| 方向 | 内容 | 没有时怎么办 |
| --- | --- | --- |
| 你等 C | 8 个接口可用 | 用 A3 的 mock 先跑，联调时只换开关 |
| 你等 B | 无直接依赖（B 在后端，不暴露给你） | — |
| 你给 B | `data-testid` 约定（A11） | 先给本文档这 9 个，够了 |
| 你给 C | 契约用得不顺的地方要提出来改契约，不许前端自己绕过 | 在 PR 里说明 |

---

## 3. 交付判据（PR 合并前自查）

- [ ] `npx tsc --noEmit` 通过
- [ ] `npm run lint` / `npm run format:check` 通过（输出贴进 PR）
- [ ] `npm test` 全绿
- [ ] 关掉 mock 后，用真后端走完两条流程
- [ ] 375px 宽无横向滚动
- [ ] 页面里没有裸 `fetch`、没有硬编码的 `passScore`、没有 `answer` 相关字段

## 4. 三个最容易翻车的点

1. **生成按钮不 disable** → 用户连点两下，后端生成两份（C 有幂等锁，但前端是第一道防线）
2. **超时设 10s** → AI 生成经常 20—40s，页面先报错，用户以为坏了
3. **把 `answer` 渲染到 DOM** → 虽然契约不下发，但如果你从 mock 里顺手带了，测试时会暴露；mock 数据也不许有答案字段
