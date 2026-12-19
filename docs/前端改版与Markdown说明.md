# 拾级 · 前端改版与 Markdown 渲染说明

> 适用范围：`frontend/**` 云阶 Cloudstep 改版、学习日历、个人中心、复习页面、学习路径回收展示、Markdown 教程渲染，以及 `ai-format v1.4` 课堂内容格式约定。
> 相关文档：`docs/接口契约.md`（v1.5，25 个接口）、`docs/AI输出协议.md`（v1.4，课堂正文与字数限制）。

---

## 1. 前端视觉改版（云阶 Cloudstep）

按参考设计图重做前端视觉：蓝色雪山云雾背景、深蓝侧栏、玻璃卡片、蓝黄点缀。

| 文件 | 说明 |
| --- | --- |
| `frontend/src/redesign.css` | 全站改版样式（在 `main.tsx` 最后导入），覆盖侧栏、首页、登录、路径、技能树、课程、记录、个人中心、学习日历、Markdown 富文本与移动端适配 |
| `frontend/public/cloudstep.png` | 侧栏与课程头部使用的雪山石阶插画 |
| `frontend/src/components/Layout.tsx` | 移除左侧「新建目标」入口；增加侧栏标语「Keep going higher / 每一步，都算数。」；点击「本周已学习」打开学习日历 |
| `frontend/src/pages/JobPage.tsx`（`/`） | 首页增加「推荐方向」3 张卡片与推荐起点图标网格；继续使用统一学习输入 |
| `frontend/src/pages/PathsPage.tsx`（`/paths`） | 「我的路径」改为带山景封面的双列卡片，展示学习进度条与特点条 |
| `frontend/src/pages/SkillTreePage.tsx`（`/projects/:projectId`） | 技能节点增加技能图标块与奖牌统计卡 |
| `frontend/src/pages/CoursePage.tsx`（`/courses/:courseId/units/:unitId`） | 内容头增加山景插画条；保留页签、资料链接「也许对你有帮助？」与翻页操作 |
| `frontend/src/pages/LoginPage.tsx`（`/login`） | 登录 / 注册页按新版视觉调整 |

## 2. 学习记录与成就

`frontend/src/pages/HistoryPage.tsx`（`/history`）接入两个后端接口：

- `GET /api/me/learning-stats`：展示本月、当年、累计、连续等统计卡
- `GET /api/achievements`：按单元、技能、学习足迹分组展示 16 枚徽章。详见 [数量成就决策](adr/ADR-006-数量成就.md)

下方继续展示本地学习记录卡片，可跳回对应课程。相关类型、请求封装与 mock 同步更新在 `frontend/src/api/types.ts`、`client.ts`、`mock.ts`。

## 3. 学习日历

`frontend/src/components/StudyCalendar.tsx`，由 `Layout.tsx` 以 portal 渲染：

- 点击侧栏「本周已学习」打开
- 月视图：前后切换月份、回到今天、点击日期查看当天学习课程并跳转课程
- 年视图：12 个月迷你日历，点击月份进入该月
- 顶部展示本月 / 当年 / 累计 / 连续学习统计
- 按 `Esc` 或点击遮罩关闭

## 4. 个人中心

`frontend/src/pages/ProfilePage.tsx`，路由 `/profile`：

- 已登录：展示用户名、账号类型、注册时间、最近学习、学习概况（连续、累计、单元、小测、课程、记录数）
- 访客：展示访客身份与登录 / 注册入口；访客态侧栏仍进入 `/login` 以兼容旧 e2e

## 5. Markdown 教程渲染

### 5.1 前端渲染器

`frontend/src/components/RichBody.tsx` 负责把 AI 返回的 `body` 渲染为富文本，支持：

- 标题 `##` / `###` / `####`
- 加粗、斜体、加粗斜体、删除线、行内代码
- 无序列表、有序列表、任务列表
- 引用块、表格、分隔线、链接（仅允许 `http(s)://`、`mailto:`、站内路径）
- 带语言标签的围栏代码块，代码块右上角带「复制代码」按钮

样式在 `frontend/src/redesign.css` 的 Markdown 富文本部分。后端解析器继续原样保存 `BODY` 文本，不做 HTML 转换。

### 5.2 AI 输出格式（ai-format v1.4）

`docs/AI输出协议.md` 已更新为 `ai-format v1.4`：`UNIT_LESSON` 的 `lesson` / `example` 组件 `BODY` 必须使用标准 Markdown 排版，所有代码必须放进带语言标记的围栏代码块；禁止用代码围栏包住整份协议。

字数限制（`backend/app/ai/prompts.py` + `backend/app/ai/validators.py` L5）：

| 项目 | 建议 | 硬上限 |
| --- | --- | --- |
| `lesson` BODY | 1200—2100 字 | 2700 字 |
| `example` BODY | 600—1200 字 | 1800 字 |
| 单个 `##` 小章节 | 240—540 字 | 540 字 |
| 每页 `##` 小章节数 | 3—4 个 | 4 个 |
| 单个代码块 | 10—20 行 | 45 行 |

超过硬上限时按 L5 截断并记录 warning。`backend/app/ai/fake.py` 与 `frontend/src/api/mock.ts` 的示例正文也已改为 Markdown 示例。

## 6. 已修复：Markdown 渲染导致浏览器 OOM

**现象**：打开包含 Markdown 加粗内容的课堂页时，页面停留在「AI 正在准备这一级的学习内容」加载画面，随后 Chrome 报 `Out of Memory`。

**根因**：`RichBody.tsx` 的 `renderInline` 递归渲染粗体 / 斜体 / 链接内部文本时，共用同一个带 `/g` 的全局正则 `INLINE_RE`。递归调用会把 `lastIndex` 重置为 0，外层返回后重复匹配同一段 `**加粗**`，无限向数组塞 React 节点，内存持续上涨直至渲染进程 OOM。

**修复**：改为每次调用 `renderInline` 使用独立局部正则，不再共享 `lastIndex`。

**验证**：

- 真实课堂内容：正常渲染加粗、标题、代码块，页面 JS 堆约 4.2MB
- 重复 20 次的混合 Markdown / 未闭合代码块压测：JS 堆约 4.8MB，未崩溃
- `cd frontend && npm run build` 通过（`tsc --noEmit && vite build`）
- `cd backend && .\.venv\Scripts\python.exe -m pytest -q`：改版时 160 passed, 1 warning。数量成就增量见 [回归记录](evidence/achievements/验收记录.md)

## 7. v1.5 前端新增：复习页面与路径回收展示

- **复习页面 `/paths/:projectId/review`**（`pages/ReviewPage.tsx`）：每条学习路径拥有独立复习范围，入口在「我的路径」路径卡片的「复习」按钮（已完成的路径同样有入口），侧栏不提供全局复习入口；调用 `GET /api/review/questions?projectId=...&count=5|10|20` 抽取该路径下已完成单元的小测题，支持逐题作答（单选/多选/填空）、上一题/下一题切换、全部作答后调用 `POST /api/review/attempts`（带 `projectId`）提交，提交成功会刷新该路径保留期；结果页展示得分、答对题数、逐题对错、你的答案、正确答案与解析，并可「再练一组」；该路径没有已完成单元时显示空状态引导。旧 `/review` 地址重定向到 `/paths`。`api/{types,client,mock}.ts` 补充了路径级复习参数与离线 mock。
- **我的路径回收展示**（`pages/PathsPage.tsx`）：改用后端返回的 `progressPercent` / `completed` / `expiresAt`；未完成路径卡片底部展示保留期提示（如「保留 7 天，回来学可续期」）与「归档路径」按钮（确认后调用 `DELETE /api/projects/{id}`，软删除归档）；已完成路径单独放在「已完成的路径」区域，以浓缩卡片展示（✓ 图标、技能数、100%、创建日期），点击仍可进入技能树回顾。
- **样式**（`redesign.css` 末尾）：新增 `.path-card-wrap`、`.path-card-tools`、`.completed-paths`、`.completed-path-grid`、`.review-*` 等类，并补充 760px 以下移动端单列/按钮自适应。
- **后端联动**：`ProjectOut` 增加生命周期字段；访问路径（`GET /api/projects/{id}`、课程/课堂/组件/交卷/完成单元/进度）刷新保留期；每日 03:00 UTC 后台任务归档过期未完成路径；新增归档与恢复接口。
- **验收入口（v1.5）**：`pytest -q` 165 passed；`npm run build` 通过（55 modules transformed）。

## 8. v1.5 移动端适配（360px / 390px）

`redesign.css` 末尾的「移动端最终适配（v1.5）」在原有 ≤760px 抽屉侧栏基础上补齐手机宽度细节：

- **我的路径**：≤980px 起路径卡片改为单列占满屏宽，避免 `.paths-page .path-cards` 特异性压过旧媒体查询导致卡片只占半屏。
- **技能树**：≤760px 隐藏横向 SVG 连线画布，学习顺序改为单列纵向卡片 + 「↓」步骤箭头；覆盖 `.graph-col-stack .skill-card` 的 `flex-basis: 320px`，卡片按内容自适应高度，不再出现大块空白。
- **复习页面**：题面解析改用 `RichBody` 渲染（行内代码正确显示为代码块样式）；选项按钮至少 48px 高，结果页得分环与解析卡片紧凑排布。
- **移动端顶部栏与弹窗**：顶部栏 sticky 固定并带阴影，汉堡按钮 40×40；学习日历弹窗在手机上最大高度 92dvh、内部滚动，宽度自适应并保留 10px 外边距。
- **登录页**：≤760px 将 `.auth-page::before` 装饰层 `inset` 收回为 0，消除移动端布局视口被撑宽的问题。
- **验证**：Playwright 在 390×844 与 360×844 两档宽度走通 首页→技能树→课程→我的路径→复习→复习结果→学习记录→个人中心，以及抽屉导航、学习日历弹窗；所有页面 `scrollWidth == innerWidth`、无横向溢出、无 JS 报错；`npm run build` 通过。

## 8.1 v1.6 复习改为按学习路径组织

- 「我的路径」每条路径卡片（未完成路径工具栏与已完成路径浓缩卡片）新增「复习」按钮，进入 `/paths/:projectId/review`。
- 侧栏移除「复习巩固」入口；`/review` 重定向回 `/paths`。
- 复习页标题下方显示当前复习路径名称，空状态与错误状态都提供返回「我的路径」的链接。
- 前端请求自动携带 `projectId`，离线 mock 也按路径校验复习题归属。

## 9. 相关文件清单

- 前端：`src/redesign.css`、`src/components/{RichBody,StudyCalendar,Layout}.tsx`、`src/pages/{ProfilePage,HistoryPage,PathsPage,ReviewPage,JobPage,SkillTreePage,CoursePage,LoginPage}.tsx`、`src/api/{types,client,mock}.ts`、`src/App.tsx`、`src/main.tsx`
- 后端 / AI：`app/ai/{prompts,validators,fake}.py`、`app/services/recycling.py`、`tests/{test_ai_validators,test_v13_features,test_v15_features}.py`
- 文档：`docs/AI输出协议.md`、`docs/接口契约.md`、`README.md`、`docs/施工文档-A-前端.md`、本文档