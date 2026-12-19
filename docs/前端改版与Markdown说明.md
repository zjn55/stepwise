# 拾级 · 前端改版与 Markdown 渲染说明

> 适用范围：`frontend/**` 云阶 Cloudstep 改版、学习日历、个人中心、Markdown 教程渲染，以及 `ai-format v1.4` 课堂内容格式约定。
> 相关文档：`docs/接口契约.md`（v1.3，23 个接口）、`docs/AI输出协议.md`（v1.4，课堂正文与字数限制）。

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

## 7. 相关文件清单

- 前端：`src/redesign.css`、`src/components/{RichBody,StudyCalendar,Layout}.tsx`、`src/pages/{ProfilePage,HistoryPage,PathsPage,JobPage,SkillTreePage,CoursePage,LoginPage}.tsx`、`src/api/{types,client,mock}.ts`、`src/App.tsx`、`src/main.tsx`
- 后端 / AI：`app/ai/{prompts,validators,fake}.py`、`tests/{test_ai_validators,test_v13_features}.py`
- 文档：`docs/AI输出协议.md`、`README.md`、`docs/施工文档-A-前端.md`、本文档