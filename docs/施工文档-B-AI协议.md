# 施工手册 · 成员 B：AI 生成与文档协议

> **v1.3 最新状态（2026-12-19）**：AI 层已升级到 **ai-format v1.2**：`generate_skill_tree(user_input, attachments=None)`、`generate_unit_plan(..., context="")`、`generate_unit_lesson(..., context="")`；三段提示词改用统一上下文（`USER_INPUT + ATTACHMENTS`），由 AI 自行判断学习目标；`SkillTreeDoc` 新增 `title/summary`；课堂内容提示词强化循序渐进/看得懂/思路清晰/讲练一致，`MAX_TOKENS` 更新为 1800/1200/4096。**以下 v1.1 旧签名与旧提示词描述已过时，最新以 `docs/AI输出协议.md` ai-format v1.2 与 `docs/接口契约.md` v1.3 为准。**
>
> **v1.1 协议更新（2026-12-19）**：`UNIT_LESSON` 的 `lesson` / `example` 组件新增 `RESOURCE_TITLE` / `RESOURCE_URL`（模型 `Component.resource: ResourceLink | None`），新增校验规则 **L13 / L14**；`quiz` 禁止携带资料字段。`docs/AI输出协议.md`、`parser.py`、`validators.py`、`prompts.py`、`fake.py` 与 `tests/test_ai_*.py` 已同步更新，详见 `docs/AI输出协议.md`。
>
> 你负责 AI 生成全链路：三段提示词、协议解析器、校验器、修复重试；跨模块工程任务「测试设施」。
> 上游依据：`docs/AI输出协议.md`（你的主文档，改动必须同步它）、`docs/施工文档.md` 第 3.3 节（时序）。
> 你只改 `backend/app/ai/`、`backend/tests/test_ai_*.py`。**不要动 `api/`、`db/`、`models/`。**

---

## 0. 骨架已就位（2026-12-17 更新，先读这一节）

`backend/app/ai/` 已经能跑：`service.py` 三个函数可用、`fake.py` 有预置数据、`client.py` 封装了 httpx 重试、`models.py` 已定契约。**空着的是解析器、校验器、提示词的"真活"**：

| 文件 | 现状 | 你要做的 |
|---|---|---|
| `app/ai/models.py` | 完整，字段即契约 | 只加不改（加要让 C 知道） |
| `app/ai/fake.py` | 有 1 套预置数据 | 再补 2 套不同领域（非 IT），用于 B8 评测 |
| `app/ai/client.py` | 401/403 不重试、429/5xx/超时退避 | 按需加日志与耗时统计 |
| `app/ai/parser.py` | `parse_*` 三个都直接抛 `AIGenerationError` | **B1—B2 的主战场** |
| `app/ai/validators.py` | `validate_*` 返回空列表（等于不校验） | **B3 的主战场**（T/U/L 规则见协议文档） |
| `app/ai/prompts.py` | 三份最小提示词 | 补少样本与字段说明（B4） |
| `app/ai/service.py` | fake 直返、real 走重试链 | 基本不用动，改它要先问 C |

**最小路径（时间不够就只做这 4 步，也能交）**

| 步 | 做什么 | 判据 |
|---|---|---|
| 1 | 写 `strip_code_fence` + 行扫描器（`KEY:` / `BODY:` / `END_BODY`） | 喂带 ``` 围栏、带多余空行的文本能正确切段 |
| 2 | 三段解析器各认 1 份固定样例（不追求容错） | `parse_*` 对 `fake.py` 的输出往返一致 |
| 3 | 最关键的 5 条校验：叶节点互斥、组件数 3—8、有且一个 quiz、答案命中选项、填空非空 | 故意造 5 份坏文档各报一条针对性错误 |
| 4 | `tests/test_ai_parser.py` + `test_ai_validators.py` 各 6 个用例 | `pytest tests/test_ai_parser.py -q` 全绿 |

这 4 步做完，`AI_MODE=real` 才真的可用；**在此之前演示一律用 `AI_MODE=fake`**，这是设计好的兜底，不是作弊。

---

## 0.1 你交付的"产品"是什么

三个函数，签名固定，C 直接调用；返回 Pydantic 对象，不返回原始文本：

```python
# ai-format v1.2（v1.3 产品）
async def generate_skill_tree(user_input: str, attachments: list[AttachmentText] | None = None) -> SkillTreeDoc
async def generate_unit_plan(skill_id: str, skill_name: str, skill_description: str, context: str = "") -> UnitPlanDoc
async def generate_unit_lesson(skill_id: str, unit: UnitPlanItem, skill_name: str, context: str = "") -> UnitLessonDoc
```

失败统一抛 `AIGenerationError(message: str, errors: list[str] | None = None)`（见 `app/ai/models.py`），由 C 的异常处理器转成 `422 AI_FORMAT_INVALID`（`details.errors` 就是这里的 `errors`）。**不要自己定义异常类型，也不要返回 HTTP 状态码。**

> **接口红线（B 不许改，要改先走 `docs/模块交接与接口定义.md` 第 8 节的改契约流程并在 PR 里通知 C）**
> 1. 上面三个 `generate_*` 的**函数名、参数顺序与类型、返回类型不许改**——C 的 `api/` 已经按这个签名调用。
> 2. 参数**只增不改**：确实要加新参数，只能加在末尾并带默认值，否则 C 的调用直接报错。
> 3. `models.py` 的**字段名不许改名、不许删字段**，只能加字段；加完要同步告诉 C 和 A（`schemas.py` 与 `types.ts` 都要跟）。
> 4. `parser.py` / `validators.py` / `prompts.py` 里现有函数的**名字与参数也不许改**——`service.py` 的 `_generate` 按它们调用（`service.py` 本身尽量不动，动要先问 C）。
> 5. 异常**只抛 `AIGenerationError`**，不新增异常类型、不返回状态码。

**一句话原则**：模型输出永远不可信，你的价值在于"把不可信的文本变成可信的对象，或者明确报错"。

---

## 1. 任务清单

### B0 模块骨架（**已就位，只核对**）

```
backend/app/ai/
├─ __init__.py
├─ models.py        # Pydantic 结构模型（SkillTreeDoc / UnitPlanDoc / UnitLessonDoc 及各子结构）——契约，只加不改
├─ fake.py          # 预置假数据（AI_MODE=fake 时 service 直接返回它）
├─ parser.py        # ★ 待写：parse_skill_tree / parse_unit_plan / parse_unit_lesson / strip_code_fence
├─ validators.py    # ★ 待写：RuleError / validate_skill_tree / validate_unit_plan / validate_unit_lesson
├─ prompts.py       # 提示词：SYSTEM + skill_tree_prompt / unit_plan_prompt / unit_lesson_prompt（待补少样本）
├─ client.py        # 已写：call_llm（httpx、401/403 不重试、429/5xx/超时退避、LLMResult）
├─ service.py       # 已写：三个 generate_* + _generate（截断重试、带错误重试 1 次）
└─ （待建）eval.py  # 离线评测脚本
```

- 注意：提示词是 **`prompts.py` 里的字符串常量/函数**，不是 `prompts/` 目录下的 txt；`parser.py` 里的 `TODO` 常量就是给你留的坑位。
- **判据**：`cd backend; .venv\Scripts\python.exe -c "from app.ai.service import generate_skill_tree"` 不报错（现状已满足）

### B1 词法与行规则

实现 `docs/AI输出协议.md` 第 1 节：换行归一、`KEY: value`、保留标记表、`BODY` 块原样保留、`\` 转义还原、空行忽略。

- **判据**：单测覆盖 6 条行规；`BODY` 内的缩进与空行一字不丢

### B2 三段状态机解析器

显式 `state` 变量：`TOP` → `NODE` / `UNIT` / `COMPONENT` → `QUESTION` / `BODY`，遇 `END_*` 闭合。每个结构对象记起始行号。

- **判据**：
  - 三段各 1 个正常样例解析成功
  - 缺 `END_DOC`、块未闭合、`BODY` 内出现独占一行的 `QUESTION:` → 全部报错且带行号
- **坑**：不要用嵌套正则硬啃，后面加字段会崩

### B3 业务校验器

按 `AI输出协议.md` 的规则表逐条实现，`RuleError{rule, message, path}`。

优先级最高的两条：

- **T5 叶节点互斥**：两个 `SKILL` 的 `NAME` 存在包含关系就失败（先去空格、去"基础/入门"等修饰词）
- **L7/L8**：`ANSWER` 必须命中 `OPTION` id，单选恰 1 个、多选 ≥2 个

- **判据**：每条规则至少 1 个反例单测；错误信息能让 C 直接返回给前端
- **注意**：T5 是模型最爱犯的错（"Linux 基础"包住"Linux 文件权限"），提示词里要写死禁止，校验器里兜底

### B4 提示词模块

系统提示 + 三份任务提示 + 各一份少样本，全部从协议文档抽出来做成**文件常量**，运行时拼装。

- **判据**：同一输入跑 3 次，结构合法率 ≥ 2/3（温度 0.3）
- **纪律**：提示词改动要在 PR 里写"改了什么、为什么、通过率怎么变"，这就是 ACU 的素材

### B5 模型调用封装 `client.py`（**已写好，别重写**）

现状：`call_llm(prompt, *, max_tokens, temperature=0.3, timeout_s=None) -> LLMResult{text, finish_reason, latency_ms, model}`；401/403 直接抛错不重试，429/5xx/超时按 `llm_max_attempts`（默认 2）退避重试；未配 `LLM_API_KEY` 时抛 `AIGenerationError`。

你只需补两处：

- 每次调用打一行日志（`call_id / doc_type / attempt / latency_ms / finish_reason / parse_ok / rule_errors / content_hash`）——当前只有 `log` 对象，没落日志
- 若 `finish_reason=="length"` 的截断处理想细调，改 `service._generate` 之前先告诉 C（那文件算共管）

- **判据**：本地起一个返回固定文本的假服务，跑通"成功 / 格式错→重试 / 截断→重试 / 两次都错→抛错"四条路径

### B6 service 三函数（**已写好**）

`generate_skill_tree` / `generate_unit_plan` / `generate_unit_lesson` 与 `_generate` 均在 `service.py`。`AI_MODE=fake` 走 `fake.py`，`AI_MODE=real` 走 `_generate`（解析失败/校验失败/截断都带错误信息重试 1 次，仍失败抛 `AIGenerationError`）。**不碰数据库、不生成 id、不做权限。**

- **判据**：`AI_MODE=fake` 下 C 的 13 个测试全绿（已满足）；`AI_MODE=real` 下等你把 `parser.py` / `validators.py` 补完才能跑通

### B7 测试（你的跨模块工程任务：测试设施）

- 解析器：三段 × (正常 1 + 缺字段 1 + 非法枚举 1 + 畸形 2)
- 校验器：每条规则 1 个反例
- 畸形样例必含：缺 `END_DOC`、`BODY` 内含 `END_BODY` 之外的保留标记、```` ``` ```` 包裹、字段乱序、全角冒号、超长 `BODY`
- 提供 `pytest` 夹具：`fake_llm`（按文本返回）、`fixtures/*.txt`（合法与畸形样例各一套）
- 现有设施可复用：`tests/conftest.py`（设 `AI_MODE=fake` + `DATABASE_URL=sqlite:///./test_stepwise.db`，session 级 `client`）；你的解析器用例直接 `pytest tests/test_ai_parser.py` 跑

- **判据**：`pytest -q` 全绿；覆盖率 ≥ 80%（`pytest --cov=app.ai`）

### B8 离线评测脚本 `eval.py`

跑 5 个岗位 × 3 类文档，输出：一次通过率、重试后通过率、失败规则 Top3、平均耗时。

- **判据**：能出表格；一次通过率 ≥ 80%（低于就回去改提示词，别改校验器放水）

### B9 给 C 的 stub（**已被 `AI_MODE=fake` 取代，本条作废**）

原来设计是 `class FakeAIService` 加依赖注入。落地时改成了更简单的一套：**`settings.ai_mode` 一个开关**——`fake` 时三个 `generate_*` 直接返回 `fake.py` 的预置数据，`real` 时走真模型。C 的代码一行都不用改，只改 `.env` 的 `AI_MODE`。

所以这一条你**不用做**，只需保证：改 `fake.py` 的预置数据时，它仍然能通过你自己写的 `validate_*`（否则 `AI_MODE=fake` 演示时会出现"假数据自己不合法"的尴尬）。

### B10 给 A 的 Playwright 骨架

`frontend/e2e/` 下按 E2E-01 ~ 06 建空测试文件与 `playwright.config.ts`，选择器用 A 定的 `data-testid`。

- **判据**：`npx playwright test` 能跑起来（用例可以是 pending）

---

## 2. 你欠别人的 / 别人欠你的

| 方向 | 内容 | 没有时怎么办 |
| --- | --- | --- |
| 你等 C | 无。你的入参都是普通字段 | — |
| 你等 B？ | 你就是 B | — |
| 你给 C | 三个函数 + `AIGenerationError` + `AI_MODE=fake` 假数据 | 都已就位，C 已在用 |
| 你给 A | `data-testid` 清单对应的 E2E 文件 | 与 A 对齐命名后即可写 |

---

## 3. 交付判据（PR 合并前自查）

- [ ] `pytest -q` 全绿，覆盖率 ≥ 80%
- [ ] `ruff check .` / `ruff format --check .` 通过
- [ ] 每条协议规则都有对应反例单测（对照 `AI输出协议.md` 表格逐条打勾）
- [ ] `eval.py` 能跑出通过率表
- [ ] `docs/AI输出协议.md` 与实际实现无偏差（改了协议就同一 PR 改文档）

## 4. 三个最容易翻车的点

1. **裸信模型输出**：少一个 `END_DOC` 就整份报废，必须有明确报错与一次重试
2. **放水让校验通过**：通过率低就去改提示词；把 T5 关掉等于项目最核心的创新点没了
3. **在 `ai/` 里写数据库**：一旦写了，回滚和重试逻辑会跟事务纠缠，必然出事
