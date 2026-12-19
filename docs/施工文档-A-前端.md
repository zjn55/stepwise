# 施工手册 · 成员 A：前端与学习体验

> **v1.3 最新契约提示（2026-12-19）**：本文档中的旧表单「岗位名称 + 岗位描述」、9 个接口等属于 v1.1 历史记录。最新前端对接口径以 `docs/接口契约.md` v1.3 为准：首页改为**一段话 `userInput` + 可选附件上传 `POST /api/files` + 可选预设模板 `GET /api/plan-templates`**，统一调用 `POST /api/projects`；另需对接登录/访客合并、学习统计、成就、复习、热门目标气泡与资料链接。
>
> **v1.4 前端改版提示（2026-12-20）**：前端已按参考设计图完成云阶 Cloudstep 改版，新增学习日历、个人中心、学习记录统计与成就、Markdown 富文本渲染（`RichBody.tsx`，配合 `docs/AI输出协议.md` ai-format v1.4），并修复了 Markdown 行内渲染导致的浏览器 OOM。详见 `docs/前端改版与Markdown说明.md`；本文档其余内容仅作前端历史参考。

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

### A0—A4 工程初始化 / 类型 / 请求 / mock / 路由（**骨架已交付，只做核对**）

这五步已经随骨架提交（commit `5372396`），**不要再按旧写法从零创建**。你只需核对现状，然后进入 A5：

| 旧任务 | 现状（真实路径） | 你还要补的 |
|---|---|---|
| A0 工程初始化 | `frontend/` 已有：`package.json`、`vite.config.ts`（`/api` 代理到 8000）、`tailwind.config.js`、`tsconfig.json` | 装 `vitest` 相关依赖与 `eslint` / `prettier`（见 A11） |
| A1 类型层 | **`src/api/types.ts`**（不是 `src/types/api.ts`） | 后端加字段时同步 |
| A2 请求层 | **`src/api/client.ts`**：`userId()` / `lastCourseId()` / `ApiError` / `call()` / 9 个函数都在这个文件里 | 加 `AbortSignal.timeout`（生成类 60s，其余 10s）；可选：拆出 `errors.ts` |
| A3 Mock 层 | **`src/api/mock.ts`**（单文件，含判分），开关 `VITE_USE_MOCK=true` | 目前 mock 的 `submitAttempt` 判分是硬编码答案，够用；后端接上后以真后端为准 |
| A4 路由与页面骨架 | `src/App.tsx`：`/`→`/projects/:projectId`→`/courses/:courseId`→`/courses/:courseId/units/:unitId`，四页在 `src/pages/{JobPage,SkillTreePage,CoursePage,UnitPage}.tsx` | 补 404 页与错误边界（当前是路由 `*` 占位） |

**核对命令**（30 秒）：

```powershell
cd D:\Projects\AI\拾级\frontend
npm install
npx tsc --noEmit          # 应为 0 错
npm run dev               # 打开 5173 应看到「拾级 Stepwise」首页
```

### A5 岗位录入页（骨架已有：`JobPage.tsx`）

表单两个字段：岗位名称（1—80 字）、岗位描述（10—4000 字）。三个状态：提交中（按钮禁用 + loading）、失败（保留用户输入 + 显示 `error.message`）、成功（跳技能树页）。

- **判据**：提交中重复点按钮不会发第二次请求；`AI_FORMAT_INVALID` 时页面出现「重新生成」按钮且文本不丢。
- **界面用词**：主按钮写「拆成台阶」（**白话**，按总纲 2.7「文言只用在标题/状态印章/空状态/成就提示」的纪律，按钮不上文言）。

### A6 技能树页（骨架已有：`SkillTreePage.tsx`）

分类（category）分组展示，科目（skill）是可点的卡片：名称、描述、对应 JD 的那一句、「开始学习」按钮。

- **判据**：只渲染 `kind === "skill"` 的为可点；category 不可点（协议规定它只分组）；超过 8 个科目时布局不乱。
- **失败态**：`getProject` 404 时给「回首页重填」的出口，不是白屏。

### A7 单元列表页（骨架已有：`CoursePage.tsx`）

显示 `第 N 级 · 标题 · 预计 X 分钟 · 状态标签`，顶部进度条 + `已完成/总数 级 · percent%`。

- **判据**：状态三态（未开始 / 进行中 / 已踏稳）样式区分明确；进度百分比用后端给的 `progress.percent`，不要自己算。
- **门禁**（v1.1 拍板：顺序解锁）：未完成且不是 `currentUnitId` 的单元按钮禁用，`completed` 的单元可「再走一遍」。

### A8 学习页与三类渲染器（本任务最重）

骨架里的 `UnitPage.tsx` 把三类组件写在同一个文件里（`QuestionBlock` 内联）。**你的第一件事是拆成三个渲染器**：`components/LessonView.tsx`、`ExampleView.tsx`、`QuizView.tsx`，`UnitPage.tsx` 只负责按 `components[]` 顺序调度。

| 渲染器 | 要求 |
| --- | --- |
| Lesson / Example | 渲染 `body`（Markdown 或纯文本段落即可，别引入重型编辑器）；底部「已读完，下一张」按钮 → 调接口 9 |
| Quiz | 单选=radio、多选=checkbox、填空=input；`blankCount` 决定输入框个数；「交卷」一次提交全部题 |

提交后展示：总分、每题对错、正确答案、解析、「踏下一级」或「再考一次」。

- **判据**：
  - 未知 `type` 渲染「暂不支持该组件」，页面不崩
  - `passScore` 来自组件，页面不写死 80
  - 不通过时能重试，通过时按钮变成「踏下一级」
  - 交卷后 `correctAnswer` 只从这次响应里拿，前端不留存

### A9 进度与续学

`GET /api/courses/{id}` 返回的 `progress` 与 `GET .../progress` 同源（后者更轻），刷新后靠它定位当前单元；首页「继续上次学习」读 `localStorage` 的 `stepwise.lastCourseId` 直接落到上次的课程。

- **判据**：刷新页面后落点与刷新前一致（这条要和 B 的 Playwright E2E-03 对得上）。

### A10 响应式

375 / 768 / 1280 三档走查：无横向滚动、按钮可点、代码块可换行。

- **判据**：手机宽度下学习页不出现左右滚动条（作业明确要求响应式，这条会被看）。

### A11 质量设施（你的跨模块工程任务）

- `eslint` + `prettier` 配置，`npm run lint` / `npm run format:check` 可跑（**尚未安装**，见 `package.json`）
- **`data-testid` 约定**（已写进骨架，B 的 Playwright 只认这 9 个）：
  `job-title-input`、`job-jd-input`、`submit-job`、`skill-card`、`start-course`、`unit-item`、`quiz-submit`、`quiz-score`、`continue-last`

### A12 单元测试（Vitest）

- 三个渲染器：正常数据渲染正确；缺字段不崩
- 请求层：三分支错误映射
- 进度组件：0 单元 / 全完成两个边界

- **判据**：`npm test -- --run` 全绿，覆盖上述 8 个用例。**当前 `frontend/` 下还没有任何 `.test.tsx`，`npm test` 会报 "No test files found"——这也是你的待办。**

---

## 2. 你欠别人的 / 别人欠你的

| 方向 | 内容 | 没有时怎么办 |
| --- | --- | --- |
| 你等 C | 9 个接口可用（已可用） | 用 `src/api/mock.ts` 先跑，联调时只换开关 |
| 你等 B | 无直接依赖（B 在后端，不暴露给你） | — |
| 你给 B | `data-testid` 约定（A11，已就位） | 9 个，够了 |
| 你给 C | 契约用得不顺的地方要提出来改契约，不许前端自己绕过 | 在 PR 里说明 |

---

## 3. 交付判据（PR 合并前自查）

- [ ] `npx tsc --noEmit` 通过
- [ ] `npm run lint` / `npm run format:check` 通过（输出贴进 PR）
- [ ] `npm test -- --run` 全绿
- [ ] 关掉 mock（`VITE_USE_MOCK=false`）后，用真后端走完两条流程
- [ ] 375px 宽无横向滚动
- [ ] 页面里没有裸 `fetch`、没有硬编码的 `passScore`、没有 `answer` 相关字段

## 4. 三个最容易翻车的点

1. **生成按钮不 disable** → 用户连点两下，后端生成两份（C 有幂等锁，但前端是第一道防线）
2. **超时没设或设太短** → AI 生成经常 20—40s，页面先报错，用户以为坏了；骨架目前**还没加超时**，要补
3. **把答案渲染到 DOM** → 虽然契约不下发，但如果你从 mock 里顺手带了，测试时会暴露；mock 数据也不许有答案字段
