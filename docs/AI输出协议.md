# 拾级 · AI 输出协议与校验规则（ai-format v1.4）

> 负责人：B（成员 B 的专属交付物）
> 相关文件：`backend/app/ai/parser.py`、`backend/app/ai/validators.py`、`backend/app/ai/prompts.py`、`backend/app/ai/models.py`、`backend/app/ai/fake.py`
> 变更规则：协议一改，解析器、校验器、单测、提示词四处必须同一 PR 内更新。
>
> **v1.1 变更（2026-12-19）**：`UNIT_LESSON` 的每个 `lesson` / `example` 组件新增 `RESOURCE_TITLE` 与 `RESOURCE_URL` 两个字段（对应模型 `Component.resource: ResourceLink | None`），并在校验规则中新增 **L13 / L14**；`quiz` 组件不得携带资料字段。
>
> **v1.4 变更（2026-12-20，上界已调整为当前上限 ×3）**：明确课堂内容篇幅与小章节字数限制：`lesson` 的 `BODY` 建议 1200—2100 字、硬上限 2700 字；`example` 的 `BODY` 建议 600—1200 字、硬上限 1800 字；每个 `##` 小章节正文控制在 240—540 字，每页最多 4 个 `##` 小节，每个代码块不超过 45 行。L5 的截断上限按组件类型执行（lesson 2700 / example 1800）。
>
> **v1.3 变更（2026-12-20）**：明确 `UNIT_LESSON` 的 `lesson` / `example` 的 `BODY` 使用**标准 Markdown 排版**（标题 `##`/`###`、`**加粗**`、`*斜体*`、列表、引用、表格、链接和带语言标记的围栏代码块），协议外层仍保持段落式文本，禁止用代码围栏包裹整份协议。解析器继续原样保存 `BODY` 文本，前端 `RichBody` 负责渲染为带代码框、引用块、表格的富文本。校验规则 L1—L14 不变。
>
> **v1.2 变更（v1.3 产品 / 2026-12-19）**：
> 1. 输入不再是「岗位名称 + 岗位描述」两段，而是**统一学习输入**（用户一段话 `USER_INPUT` + 可选附件解析文本 `ATTACHMENTS`）。后端把两者拼成统一上下文传给 AI，由 AI 自行判断用户最可能想学什么、当前基础如何。
> 2. `SKILL_TREE` 的 `JOB_TITLE` 字段语义改为 **AI 推断出的学习目标名称**（≤30 字，写入数据库 `Project.jobTitle`）；`JOB_SUMMARY` 改为 AI 对「想学什么 / 当前基础 / 学习路线」的 1—2 句判断摘要。**字段名保持 `JOB_TITLE` / `JOB_SUMMARY` 不变，避免破坏解析器兼容性**；`SkillTreeDoc` 新增 `title`、`summary` 保存这两个字段。
> 3. 三段任务提示词均改为消费统一上下文；`UNIT_LESSON` 重点强化**课堂内容质量**：循序渐进、基础薄弱也看得懂、思路清晰、讲练一致；正文长度建议从 ≤400 字调整为 lesson 600—1200 字、example 300—800 字（校验上限仍为 1500 字，见 L5）。
> 4. `MAX_TOKENS` 调整为：`skill_tree=1800`、`unit_plan=1200`、`unit_lesson=4096`。协议字段与校验规则编号（T/U/L）其余保持兼容。

---

## 0. 为什么不用 JSON

| 方案 | 优点 | 问题 |
| --- | --- | --- |
| JSON | 标准、有现成 Schema | 大量引号/转义，中文长正文 token 开销大；模型容易少一个括号整份报废 |
| Markdown | 可读 | 结构不固定，正则解析脆弱 |
| **段落式协议（本方案）** | 省 token、可逐行解析、易做增量校验、错误定位到行 | 必须自己写解析器与校验器，且必须防"正文里混入保留标记" |

结论：采用段落式协议，代价由 B 承担——**解析器与校验器就是本项目的核心工程工作之一**，也是 ACU 的主要素材来源。

---

## 1. 词法与行级规则

1. 编码 UTF-8，行分隔 `\n`（解析前统一把 `\r\n`、`\r` 归一）。
2. 一条字段行格式：`KEY: value`，`KEY` 为大写字母与下划线，`: ` 之后到行尾为值（右侧空白去除，内部空格保留）。
3. **保留标记**（必须独占一行，忽略行首尾空白后精确匹配）：

```
DOC: <TYPE>   END_DOC
NODE: <KIND>  END_NODE
UNIT: <id>    END_UNIT
COMPONENT: <type>  END_COMPONENT
QUESTION: <id>     END_QUESTION
BODY:         END_BODY
```

4. 值里不允许出现裸换行；需要多行文本只能用 `BODY:` 块。
5. 转义：一行若以反斜杠开头（如 `\DOC: xxx`），解析时去掉反斜杠并按普通文本处理。仅用于正文，不用于字段行。
6. 解析器忽略空行；但**空行不能出现在 `KEY: value` 中间**（否则该行判为非法行，记一条 warning）。
7. 未知 `KEY` → 记 warning 并忽略，不失败（容许模型多写字段）。
8. 缺失必需 `KEY` → 失败。
9. 出现未闭合块（有 `QUESTION:` 无 `END_QUESTION`）→ 失败，错误定位到起始行号。

---

## 2. 文档一：SKILL_TREE（统一学习输入 → 学习目标与技能树）

### 2.1 结构

```
DOC: SKILL_TREE
VERSION: 1
JOB_TITLE: <AI 推断出的学习目标名称，≤30 字>
JOB_SUMMARY: <1—2 句判断摘要：想学什么 / 当前基础 / 学习路线，≤120 字>
NODE: CATEGORY
ID: <唯一 id>
NAME: <分类名>
PARENT: -                 # 顶层分类写 -
END_NODE
NODE: SKILL
ID: <唯一 id>
NAME: <技能名>
PARENT: <所属 CATEGORY 的 id>
DESCRIPTION: <这个技能能做什么，≤80 字>
RELEVANCE: <如何服务用户输入中的具体需求或附件内容>
PRIORITY: 1               # 1 最优先
PREREQUISITES: -          # 或 "skill_a, skill_b"
END_NODE
...
END_DOC
```

> 说明：字段名 `JOB_TITLE` / `JOB_SUMMARY` 为兼容解析器而保留，实际语义是**学习目标名称**与**AI 判断摘要**；用户输入可以是岗位 JD、考试/背单词/数学/计算机基础等任意一段话，也可以是简历或实验指导书等附件资料。不再要求前端拆成岗位、目标描述、当前基础多个输入框。

### 2.2 完整示例（可直接作为少样本）

```
DOC: SKILL_TREE
VERSION: 1
JOB_TITLE: Linux 运维实习生
JOB_SUMMARY: 负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化。
NODE: CATEGORY
ID: cat_system
NAME: 系统管理
PARENT: -
END_NODE
NODE: CATEGORY
ID: cat_network
NAME: 网络与服务
PARENT: -
END_NODE
NODE: SKILL
ID: sk_permissions
NAME: Linux 文件权限管理
PARENT: cat_system
DESCRIPTION: 理解所有者、所属组、其他人三类权限位并正确修改
RELEVANCE: 岗位要求“日常维护服务器目录与文件访问”
PRIORITY: 1
PREREQUISITES: -
END_NODE
NODE: SKILL
ID: sk_process
NAME: Linux 进程管理
PARENT: cat_system
DESCRIPTION: 查看、定位并处理异常进程
RELEVANCE: 岗位要求“基础故障排查”
PRIORITY: 2
PREREQUISITES: sk_permissions
END_NODE
NODE: SKILL
ID: sk_sshd
NAME: SSH 远程登录与配置
PARENT: cat_network
DESCRIPTION: 配置密钥登录并排查连接失败
RELEVANCE: 岗位要求“服务器远程维护”
PRIORITY: 3
PREREQUISITES: -
END_NODE
END_DOC
```

### 2.3 校验规则（业务层）

| 编号 | 规则 | 失败后处理 |
| --- | --- | --- |
| T1 | 至少 1 个 `CATEGORY`、至少 3 个 `SKILL` | 重试；仍失败则报 `SKILL_TREE_TOO_SMALL` |
| T2 | 所有 `ID` 全局唯一 | 重试 |
| T3 | `CATEGORY` 的 `PARENT` 必须为 `-` 或另一个 `CATEGORY` | 重试 |
| T4 | `SKILL` 的 `PARENT` 必须是存在的 `CATEGORY`，且不为 `-` | 重试 |
| T5 | **叶节点互斥**：任意两个 `SKILL` 的 `NAME` 不得存在包含关系（去空格、去"Linux/基础/入门"等修饰后做子串判定） | 重试，错误信息点名两技能 |
| T6 | 不允许一个 `SKILL` 的 `DESCRIPTION` 完整包含另一个 `SKILL` 的 `NAME` | 重试 |
| T7 | `PREREQUISITES` 里的 id 必须存在且不是自己 | 重试 |
| T8 | `PRIORITY` 为 1—5 的整数 | 越界则截断取最近值（不失败） |

> T5 是整个协议最容易出问题的地方。模型天然爱输出"Linux 基础 → Linux 文件权限"这类父子技能，必须在提示词里明确禁止，并在校验器里兜底。这一条建议直接做成 ACU-01。

---

## 3. 文档二：UNIT_PLAN（技能 → 单元目录）

### 3.1 结构

```
DOC: UNIT_PLAN
VERSION: 1
SKILL_ID: <技能 id>
SKILL_NAME: <技能名>
UNIT_COUNT: <单元数量，必须等于下面 UNIT 块个数>
UNIT: <unit_id，如 unit_01>
TITLE: <单元标题>
ORDER: 1                  # 从 1 递增
ESTIMATED_MINUTES: 20
OBJECTIVE: <学习目标，可重复多行，2—3 条>
SCOPE: <知识点，逗号分隔>
PASS_RULE: 正确完成至少 80% 的单元测试
END_UNIT
...
END_DOC
```

### 3.2 完整示例

```
DOC: UNIT_PLAN
VERSION: 1
SKILL_ID: sk_permissions
SKILL_NAME: Linux 文件权限管理
UNIT_COUNT: 3
UNIT: unit_01
TITLE: 用户、组与权限模型
ORDER: 1
ESTIMATED_MINUTES: 20
OBJECTIVE: 区分文件所有者、所属组和其他用户
OBJECTIVE: 解释读、写、执行三类权限位
SCOPE: owner, group, other, rwx
PASS_RULE: 正确完成至少 80% 的单元测试
END_UNIT
UNIT: unit_02
TITLE: 查看与修改权限
ORDER: 2
ESTIMATED_MINUTES: 25
OBJECTIVE: 读懂 ls -l 输出的权限串
OBJECTIVE: 根据目标选择 chmod 的符号模式或数字模式
SCOPE: ls -l, chmod, 符号模式, 数字模式
PASS_RULE: 正确完成至少 80% 的单元测试
END_UNIT
UNIT: unit_03
TITLE: 权限场景排错
ORDER: 3
ESTIMATED_MINUTES: 20
OBJECTIVE: 根据报错定位是权限还是属主问题
SCOPE: umask, chown, 常见 Permission denied
PASS_RULE: 正确完成至少 80% 的单元测试
END_UNIT
END_DOC
```

### 3.3 校验规则

| 编号 | 规则 |
| --- | --- |
| U1 | `SKILL_ID` 必须等于请求里的技能 id，否则失败（防串题） |
| U2 | `UNIT_COUNT` 必须等于实际 `UNIT` 块数 |
| U3 | `UNIT` 数量 2—6；少于 2 视为规划不完整 → 重试 |
| U4 | `unit_id` 唯一，`ORDER` 从 1 连续递增无跳号 |
| U5 | 每单元至少 1 条 `OBJECTIVE`、非空 `SCOPE`、`ESTIMATED_MINUTES` 为 5—120 整数 |
| U6 | 单元标题去重（相似度 > 0.9 视为重复） |

---

## 4. 文档三：UNIT_LESSON（单元 → 学习流水线）

### 4.1 结构

```
DOC: UNIT_LESSON
VERSION: 1
SKILL_ID: <技能 id>
UNIT_ID: <单元 id>
TITLE: <单元标题>
COMPONENT: lesson        # lesson | example | quiz
ID: <comp_id，全局唯一>
TITLE: <组件标题>
RESOURCE_TITLE: <推荐资料/视频/帖子的标题，仅 lesson / example>
RESOURCE_URL: <该资料的公开链接，仅 lesson / example>
BODY:
<多行 Markdown 正文>
END_BODY
END_COMPONENT
COMPONENT: quiz
ID: comp_03
TITLE: 权限模型小测
PASS_SCORE: 80
ALLOW_RETRY: true
QUESTION: <q_id>
TYPE: single_choice     # single_choice | multiple_choice | fill_blank
DIFFICULTY: easy        # easy | medium | hard
PROMPT: <题干，单行>
OPTION: A | <选项文本>
OPTION: B | <选项文本>
ANSWER: B               # 多选写 "A, B"；填空不用此行
EXPLANATION: <解析，单行，≤120 字>
KNOWLEDGE: <知识点，逗号分隔>
END_QUESTION
END_COMPONENT
END_DOC
```

填空题专用字段：

```
QUESTION: q_03
TYPE: fill_blank
DIFFICULTY: easy
PROMPT: 使用 ____ 命令查看当前所在目录。
BLANK_COUNT: 1
ACCEPT: pwd
ACCEPT: print working directory
CASE_SENSITIVE: false
EXPLANATION: pwd 是 print working directory 的缩写。
KNOWLEDGE: 工作目录
END_QUESTION
```

### 4.2 完整示例

```
DOC: UNIT_LESSON
VERSION: 1
SKILL_ID: sk_permissions
UNIT_ID: unit_01
TITLE: 用户、组与权限模型
COMPONENT: lesson
ID: comp_01
TITLE: Linux 权限的三个对象
RESOURCE_TITLE: Linux 文件权限详解 - 菜鸟教程
RESOURCE_URL: https://www.runoob.com/linux/linux-file-permissions.html
BODY:
Linux 的每个文件都有三类主体：所有者（owner）、所属组（group）、其他人（other）。

每个主体拥有读（r）、写（w）、执行（x）三种权限，依次对应 4、2、1 的数值。
END_BODY
END_COMPONENT
COMPONENT: example
ID: comp_02
TITLE: 读一个权限串
RESOURCE_TITLE: chmod 命令 - GNU Coreutils 手册
RESOURCE_URL: https://www.gnu.org/software/coreutils/manual/html_node/chmod-invocation.html
BODY:
`-rwxr-x---` 从左到右：第 1 位是文件类型（- 表示普通文件），随后每 3 位一组。

- 所有者：rwx → 可读写执行
- 所属组：r-x → 可读可执行
- 其他人：--- → 无权限
END_BODY
END_COMPONENT
COMPONENT: quiz
ID: comp_03
TITLE: 权限模型小测
PASS_SCORE: 80
ALLOW_RETRY: true
QUESTION: q_01
TYPE: single_choice
DIFFICULTY: easy
PROMPT: 权限串 -rw-r----- 中，所属组拥有什么权限？
OPTION: A | 读取和写入
OPTION: B | 仅读取
OPTION: C | 读取、写入和执行
OPTION: D | 没有任何权限
ANSWER: B
EXPLANATION: 所属组对应第二组三位 r--，只有读取权限。
KNOWLEDGE: 所属组, 权限位
END_QUESTION
QUESTION: q_02
TYPE: multiple_choice
DIFFICULTY: medium
PROMPT: 以下哪些权限位组合是合法写法？
OPTION: A | rwx
OPTION: B | rw-
OPTION: C | rwxr
OPTION: D | ---
ANSWER: A, B, D
EXPLANATION: 每组必须是三位，rwxr 只有四位而缺组，不合法。
KNOWLEDGE: 权限位
END_QUESTION
QUESTION: q_03
TYPE: fill_blank
DIFFICULTY: easy
PROMPT: 查看文件的详细权限信息，常用命令是 ls ____ 。
BLANK_COUNT: 1
ACCEPT: -l
ACCEPT: -al
CASE_SENSITIVE: false
EXPLANATION: ls -l 以长格式输出权限、属主、时间等信息。
KNOWLEDGE: ls -l
END_QUESTION
END_COMPONENT
END_DOC
```

### 4.3 校验规则

| 编号 | 规则 |
| --- | --- |
| L1 | `SKILL_ID` / `UNIT_ID` 必须与请求一致 |
| L2 | `COMPONENT` 类型只允许 `lesson` / `example` / `quiz`，其他类型 → 失败 |
| L3 | 组件数量 3—8；至少 1 个 `lesson` 且至少 1 个 `quiz` |
| L4 | `comp_id` 唯一；`TITLE` 非空 |
| L5 | `lesson`/`example` 必须有非空 `BODY`；超出上限截断并 warning（lesson ≤2700 字，example ≤1800 字） |
| L6 | `quiz` 必须含 2—6 道题；`PASS_SCORE` 为 60/70/80/90 之一（其他值取最近档） |
| L7 | `single_choice`：`OPTION` 恰为 4 个，`ANSWER` 恰好 1 个且命中某选项 id |
| L8 | `multiple_choice`：`OPTION` 3—5 个，`ANSWER` 至少 2 个且全部命中选项 id；不能全选（全选说明区分度为零，warning） |
| L9 | `fill_blank`：`ACCEPT` 至少 1 条且非空；`PROMPT` 中 `____` 数量应等于 `BLANK_COUNT`（不等只 warning） |
| L10 | `EXPLANATION` 非空；`KNOWLEDGE` 至少 1 项 |
| L11 | 题干、选项文本内不得出现保留标记（出现 → 视为正文逃逸，失败） |
| L12 | 题干不含"以上都对/都不对"以外的歧义表述（仅提示，不做硬校验） |
| L13 | **资料链接必填规则**：每个 `lesson` / `example` 组件必须同时提供非空的 `RESOURCE_TITLE`（2—80 字，不含保留标记）和 `RESOURCE_URL`；`quiz` 组件不得出现 `RESOURCE_TITLE` / `RESOURCE_URL`。缺失或出现在 quiz → 失败并触发重试 |
| L14 | **资料链接格式与域名规则**：`RESOURCE_URL` 必须是绝对 URL（`http://` 或 `https://`），长度 ≤ 500，不能含空白；主机名必须带点且顶级域为 2—24 位字母，不能是 `localhost`、IP 地址、带账号密码的 URL；拒绝占位域名（`example.com/org/net`、`yourdomain.*`、`yoursite.*`、`website.*`、`test.com`、`.local`、`.test`、`.invalid`、`.example`）→ 失败并触发重试 |

---

## 5. 解析器实现要求（B 的交付物）

### 5.1 接口

```python
# backend/app/ai/parser.py
class ParseError(Exception):
    def __init__(self, message: str, line: int | None = None): ...

def detect_doc_type(text: str) -> Literal["SKILL_TREE", "UNIT_PLAN", "UNIT_LESSON"]

def parse_skill_tree(text: str) -> SkillTreeDoc       # 只做词法/结构，不做业务规则
def parse_unit_plan(text: str) -> UnitPlanDoc
def parse_unit_lesson(text: str) -> UnitLessonDoc
```

### 5.2 处理顺序

```
normalize(换行) → 逐行扫描 → 状态机（顶层 / NODE / UNIT / COMPONENT / QUESTION / BODY）
→ 收集字段 → 遇到 END_* 闭合块 → 产出结构对象
```

要点：

- 状态机用显式 `state` 变量，不要用多层正则嵌套。
- 每个结构对象记录 `line_no` 起始行，错误信息必须带行号——否则 B 的 ACU 写不出"怎么定位"。
- `BODY:` 之后到 `END_BODY` 之间**原样保留**（保留内部缩进和空行），只做 `\` 转义还原。
- 解析结果直接是 Pydantic 模型，便于下一步校验与落库（`parsed_document` 存 `model_dump_json()`）。

### 5.3 校验器

**词法/结构校验在 parser，业务规则在 validators**，两层分开，各写单测：

```python
# backend/app/ai/validators.py
def validate_skill_tree(doc: SkillTreeDoc) -> list[RuleError]   # 空列表 = 通过
def validate_unit_plan(doc: UnitPlanDoc, *, skill_id: str) -> list[RuleError]
def validate_unit_lesson(doc: UnitLessonDoc, *, skill_id: str, unit_id: str, plan_unit_ids: set[str]) -> list[RuleError]
```

`RuleError` 至少含 `rule`（如 `T5`）、`message`、`path`（如 `nodes[3].name`）。

### 5.4 修复重试（只重试 1 次）

装配第二次提示时追加：

```
你上一次的输出没有通过校验，请只修正下列问题后重新输出完整文档，不要输出解释文字。

校验错误：
- [T5] 技能「Linux 基础」包含技能「Linux 文件权限」，叶节点不允许互相包含
- [L7] q_02 的 ANSWER 为 C，但该题不存在 id 为 C 的选项

上次输出（仅作参考，不要原样重复错误）：
<<<
<原始文本>
>>>
```

- 第二次仍失败 → 抛 `AI_FORMAT_INVALID`，`details.errors` 带回全部 `RuleError.message`
- **两轮原始文本都写入日志**（`ai_calls` 日志文件或 `raw_document` 字段），这是可追溯性的证据
- 重试次数写死为 1，不做无限重试（成本与延迟都不可控）

---

## 6. 提示词模板

### 6.1 通用系统提示（三个文档共用）

```
你是课程内容结构化生成器，擅长把任何学习需求拆成循序渐进、零基础也能看懂的学习路线和课堂内容。你的唯一任务是把给定信息转换成指定的纯文本协议文档。

硬性要求：
1. 只输出协议文档本身，不要任何解释、前言、结语；不要用 Markdown 代码围栏（```）包裹整份协议文档。
2. 第一条非空行必须是 DOC: <类型>，最后一条非空行必须是 END_DOC。
3. 字段一律写成 KEY: value，一行一个字段，不要缩进，冒号必须是半角。
4. 多行文本只能放在 BODY: 与 END_BODY 之间；BODY 内部请使用标准 Markdown 排版（标题、加粗、斜体、列表、引用、表格、链接和带语言标记的围栏代码块）。正文中禁止出现任何独占一行的保留标记
   （DOC:、END_DOC、NODE:、END_NODE、UNIT:、END_UNIT、COMPONENT:、END_COMPONENT、
     QUESTION:、END_QUESTION、BODY:、END_BODY）。若确需出现，请在行首加反斜杠 \ 转义。
5. 严格遵守给定字段顺序与取值范围，不要新增字段。
6. 全部使用简体中文（命令、代码、英文术语可保留原文）。
7. 不要编造与用户学习意图无关的技能或题目；不确定的内容要写得保守、可验证。
8. 用户可能只给出一段自然语言，也可能附带资料文本；你必须自己判断用户最可能想学什么、当前基础如何，不要要求用户补充岗位、目标或基础。
```

统一上下文由后端 `prompts.unified_context(user_input, attachments)` 拼装，最大约 20000 字符，单附件最多截取 12000 字符：

```
USER_INPUT:
<用户输入原文，或预设模板的完整学习描述>

ATTACHMENTS:
=== 附件 1: <文件名> ===
<解析后的纯文本>
```

### 6.2 SKILL_TREE 任务提示

```
下面是一段用户学习输入（可能包含附件资料）。用户不一定明确说出要学什么，请你先判断其最可能的学习意图和当前基础，再输出一份技能树文档。

{统一上下文：USER_INPUT + ATTACHMENTS}

判断与结构要求：
- JOB_TITLE 写你根据输入推断出的「学习目标名称」，不超过 30 字。
- JOB_SUMMARY 用 1—2 句话说明：你判断用户想学什么、当前基础如何、整体学习路线怎么安排（不超过 120 字）。
- 输入是简历、实验指导书或其他资料时，学习目标应围绕这份资料对应的能力或知识来定；不要做与学习无关的评测或打分模块。
- 2—4 个分类（CATEGORY），每个分类下 2—4 个技能（SKILL），技能总数 4—10 个。
- CATEGORY 只做分组，本身不是可学习内容；真正学习的是 SKILL。
- 关键约束：不同 SKILL 之间不允许互相包含；请把技能拆成并列、互不覆盖的能力项。
- 每个 SKILL 的 RELEVANCE 必须说明它如何服务用户输入中的具体需求或附件内容。
- PREREQUISITES 只表示学习先后，不是树结构，可以为空(-)。

字段与顺序：DOC: SKILL_TREE / VERSION / JOB_TITLE / JOB_SUMMARY / NODE 块 / END_DOC
参考样例：{skill_tree_fewshot}
```

### 6.3 UNIT_PLAN 任务提示

```
请为技能「{skill_name}」（id: {skill_id}）规划学习单元目录，要符合用户的学习背景、基础与目标。

技能定位：{skill_description}
用户学习背景与资料（统一上下文）：
{context}

结构要求：
- 2—5 个单元，严格按「先基础、再应用、后综合」的顺序排列，像教材的单元一样有明确边界；后一个单元只能默认学生已经掌握前面单元的内容。
- 每个单元学完必须能用题目测出来，所以 OBJECTIVE 要具体、可验证，写出学生“能做什么”。
- 单个单元学习量控制在 15—35 分钟，内容太多就拆成更多单元。
- 单元之间不重复。若技能很简单，就少给单元，不要硬凑。
- 若用户基础薄弱或资料是入门材料，第一单元要从最直观的概念和例子起步，不要一上来就讲抽象定义。
- SKILL_ID 必须原样写 {skill_id}，SKILL_NAME 必须原样写 {skill_name}。

字段与顺序：DOC: UNIT_PLAN / VERSION / SKILL_ID / SKILL_NAME / UNIT_COUNT / 每个 UNIT 块
UNIT 块内顺序：UNIT / TITLE / ORDER / ESTIMATED_MINUTES / OBJECTIVE(可多行) / SCOPE / PASS_RULE / END_UNIT
UNIT_COUNT 必须等于 UNIT 块个数。
参考样例：{unit_plan_fewshot}
```

### 6.4 UNIT_LESSON 任务提示

```
请为「{skill_name}」的单元「{unit_title}」生成课堂学习文档。这是整个产品最重要的部分：必须让基础薄弱的学生也能看懂，并且看完后思路清晰。

学习背景与资料（统一上下文，用于举例、控制难度，不要把资料原文整段照抄进正文）：
{context}

单元标题：{unit_title}
学习目标：{objectives}
知识点范围：{scope}
学习量：约 {estimated_minutes} 分钟

课堂内容质量要求（最重要）：
- 循序渐进：每个 lesson 只引入 2—3 个新概念；先用生活化或熟悉的具体例子建立直觉，再给定义、步骤和结论；后一个组件只能依赖前面已经讲过的内容，不能跳步。
- 思路清晰：lesson 建议按「为什么学 → 核心概念/原理 → 一步一步的例子 → 常见错误 → 一句话小结」展开；example 要带学生逐行读一个完整例子或演示一次解题过程。
- 看得懂：短句和口语化解释，术语第一次出现时解释；不要堆砌空话，不要只给结论。
- 讲练一致：quiz 只考本单元 BODY 讲过的内容；至少有一题是直接应用型，题目难度从易到难排列。
- 篇幅：lesson BODY 建议 1200—2100 字（最多 2700 字）；example BODY 建议 600—1200 字（最多 1800 字）。
- 小章节字数限制：每个 `##` 小章节正文控制在 240—540 字，每页最多 4 个 `##` 小节；每个代码块不超过 45 行；一节只讲 1 个要点，不要把扩展知识、历史背景、多个例子全塞进同一页。
- Markdown 排版：BODY 内必须用 Markdown 美化结构：用 `##` / `###` 分小节，用 `**加粗**` 标出重点、`*斜体*` 强调，用 `- ` 或 `1. ` 列步骤，用 `> ` 写提示/易错点，必要时用 Markdown 表格总结；所有代码必须放在带语言标记的围栏代码块中（例如 ```python、```bash、```javascript 单独成块），不要写成普通段落。不要用 Markdown 标题重复组件 TITLE 作为大标题。
- 每个 lesson / example 必须带 RESOURCE_TITLE（2—80 字）+ RESOURCE_URL（可公开访问的具体内容页；禁止占位域名、搜索页、带账号密码链接）；quiz 不得带资料字段。
- 3—6 个组件：1 个 lesson → 1—2 个 example → 1 个 quiz；quiz 3—5 题，题型可混合 single_choice / multiple_choice / fill_blank；单选 4 个选项，多选 3—5 个选项且正确答案 ≥2 个；每题写 EXPLANATION。
- 头部 SKILL_ID / UNIT_ID / TITLE 必须原样照抄传入值；不要照抄样例里的 sk_permissions / unit_01。

字段与顺序：DOC: UNIT_LESSON / VERSION / SKILL_ID / UNIT_ID / TITLE
COMPONENT: lesson|example → ID / TITLE / RESOURCE_TITLE / RESOURCE_URL / BODY: ... END_BODY / END_COMPONENT
COMPONENT: quiz → ID / TITLE / PASS_SCORE / ALLOW_RETRY / 多个 QUESTION 块 / END_COMPONENT
QUESTION 块内顺序：QUESTION / TYPE / DIFFICULTY / PROMPT / OPTION(A 起) / ANSWER 或 ACCEPT / EXPLANATION / KNOWLEDGE / END_QUESTION
END_DOC
参考样例：{unit_lesson_fewshot}
```

### 6.5 调用参数建议

| 参数 | 值 | 理由 |
| --- | --- | --- |
| temperature | 0.3（lesson 可 0.5） | 结构化输出要稳 |
| max_tokens | 技能树 1800 / 单元目录 1200 / 单元文档 4096 | 按 v1.3 课堂内容篇幅要求留足余量，超了会被截断导致缺 `END_DOC` |
| 超时 | 45s | 超过就让前端重试 |
| 截断检测 | 响应 `finish_reason == "length"` 或解析缺 `END_DOC` | 一律走重试，不要当格式错误 |

---

## 7. 错误与可观测性

每次 AI 调用记一条结构化日志（文件或表都行）：

```json
{
  "call_id": "call_9f1",
  "doc_type": "UNIT_LESSON",
  "prompt_version": "lesson-v1",
  "model_id": "gpt-4o-mini",
  "attempt": 1,
  "latency_ms": 8421,
  "finish_reason": "stop",
  "parse_ok": false,
  "rule_errors": ["[L7] q_02 ANSWER 未命中选项"],
  "content_hash": "sha256:..."
}
```

用途：第 5 章"测试与质量"里可以出统计（三种文档的一次通过率、最常见的失败规则），比空口说"我们做了校验"有说服力得多；也是 ACU 的验证材料。

---

## 8. 交付给 A 与 C 的边界

- **给 A**：只需要 `接口契约.md` 里的字段；A 不需要知道协议长什么样。任何"前端要自己解析 AI 文本"的提议一律否决。
- **给 C**：`ai` 层暴露三个函数，签名固定，返回值是 Pydantic 模型：

```python
# backend/app/ai/service.py（ai-format v1.2 / v1.3）
async def generate_skill_tree(
    user_input: str,
    attachments: list[AttachmentText] | None = None,
) -> SkillTreeDoc
async def generate_unit_plan(
    skill_id: str,
    skill_name: str,
    skill_description: str,
    context: str = "",
) -> UnitPlanDoc
async def generate_unit_lesson(
    skill_id: str,
    unit: UnitPlanItem,
    skill_name: str,
    context: str = "",
) -> UnitLessonDoc
```

- `AttachmentText` 定义在 `backend/app/ai/models.py`，字段为 `name: str`、`text: str`（后端解析后的附件纯文本）。
- `SkillTreeDoc` 新增 `title: str` 与 `summary: str`，分别承接 `JOB_TITLE` / `JOB_SUMMARY`。
- `context` 由后端 `services.files.build_learning_context(db, project)` 生成：`USER_INPUT`（项目保存的用户原文或模板描述）+ `ATTACHMENTS`（项目引用的附件纯文本）。

- `ai` 层不碰数据库、不做权限、不生成 id（id 由模型给，服务层校验唯一后原样使用）。
- 失败统一抛 `AIGenerationError(message, errors=[...])`（`app/ai/models.py`），由 C 的异常处理器转成 `422 AI_FORMAT_INVALID`。
- `AI_MODE=fake` 时三个函数直接返回 `app/ai/fake.py` 的预置文档，不经过解析器；**因此 B 写完 parser/validators 后要顺手跑一遍 `AI_MODE=fake` 的数据，确认它能通过自己的校验**。
