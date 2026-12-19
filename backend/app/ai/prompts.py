"""提示词装配 —— B 负责。

三段提示词按 docs/AI输出协议.md 第 6 节组织：
    SYSTEM（通用系统提示） + 任务描述（含用户传入的文本） + 少样本（协议文档里的完整样例）

每个函数返回一个完整的 prompt 字符串，交给 client.call_llm 发给模型。
函数名与参数是红线（service.py 按这个调用），只许改内容，不许改签名。
"""

SYSTEM = """你是一个课程内容结构化生成器，擅长把任何学习需求拆成循序渐进、零基础也能看懂的学习路线和课堂内容。你的唯一任务是把给定信息转换成指定的纯文本协议文档。

硬性要求：
1. 只输出协议文档本身，不要任何解释、前言、结语；不要用 Markdown 代码围栏（```）包裹整份协议文档。
2. 第一条非空行必须是 DOC: <类型>，最后一条非空行必须是 END_DOC。
3. 字段一律写成 KEY: value，一行一个字段，不要缩进，冒号必须是半角。
4. 多行文本只能放在 BODY: 与 END_BODY 之间；BODY 内部请使用标准 Markdown 排版（标题、加粗、斜体、列表、引用、表格、链接和带语言标记的围栏代码块）。正文中禁止出现任何独占一行的保留标记
   （DOC:、END_DOC、NODE:、END_NODE、UNIT:、END_UNIT、COMPONENT:、END_COMPONENT、
     QUESTION:、END_QUESTION、BODY:、END_BODY）。若确需出现，请在行首加反斜杠 \\ 转义。
5. 严格遵守给定字段顺序与取值范围，不要新增字段。
6. 全部使用简体中文（命令、代码、英文术语可保留原文）。
7. 不要编造与用户学习意图无关的技能或题目；不确定的内容要写得保守、可验证。
8. 用户可能只给出一段自然语言（例如“帮我看看这两份简历”“我要背 1000 个单词”“想学数学基础”），
   也可能附带资料文本。你必须自己判断用户最可能想学什么、当前基础如何，不要要求用户补充岗位、目标或基础。
"""


CONTEXT_MAX_CHARS = 20000
ATTACHMENT_MAX_CHARS = 12000


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "\n……（资料过长，已截断）"


def unified_context(user_input: str, attachments: list | None = None) -> str:
    """把用户输入与附件文本拼成统一上下文，供三段提示词共用。

    Args:
        user_input: 用户输入的一段话；若来自预设模板则为模板的完整学习描述。
        attachments: 附件列表，元素为 AttachmentText（name: str, text: str）或同形状对象；None 表示无附件。
    Returns:
        包含 USER_INPUT 和可选 ATTACHMENTS 的纯文本字符串，总长受 CONTEXT_MAX_CHARS 限制。
    """
    parts = [f"USER_INPUT:\n{(user_input or '').strip()}"]
    items = list(attachments or [])
    if items:
        remaining = CONTEXT_MAX_CHARS - len(parts[0])
        blocks: list[str] = []
        for index, item in enumerate(items, 1):
            name = getattr(item, "name", "") or f"附件{index}"
            text = getattr(item, "text", "") or ""
            clipped = _clip(text, min(ATTACHMENT_MAX_CHARS, max(remaining, 0)))
            block = f"=== 附件 {index}: {name} ===\n{clipped}"
            blocks.append(block)
            remaining -= len(block)
            if remaining <= 0:
                break
        parts.append("ATTACHMENTS:\n" + "\n\n".join(blocks))
    return "\n\n".join(parts)


# --------------------------------------------------------------------------
# 少样本（取自 docs/AI输出协议.md 的完整示例，改协议时同一 PR 同步这里）
# --------------------------------------------------------------------------

SKILL_TREE_FEWSHOT = """DOC: SKILL_TREE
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
END_DOC"""

UNIT_PLAN_FEWSHOT = """DOC: UNIT_PLAN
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
END_DOC"""

UNIT_LESSON_FEWSHOT = """DOC: UNIT_LESSON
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
END_DOC"""


# --------------------------------------------------------------------------
# 三段任务提示：用户传入的文本 + 提示词拼成一个完整字符串
# --------------------------------------------------------------------------


def skill_tree_prompt(user_input: str, attachments: list | None = None) -> str:
    """统一学习输入 → 技能树（DOC: SKILL_TREE）的完整提示词。

    Args:
        user_input: 用户输入的一段话（岗位、考试、单词、数学、计算机基础、资料分析等均可），
            或预设模板的完整学习描述；str。
        attachments: 后端已解析的附件列表（AttachmentText，含 name 与 text）；可选，None 表示无附件。
    Returns:
        拼好的 prompt 字符串，交给 call_llm 发给模型。
    """
    context = unified_context(user_input, attachments)
    return f"""{SYSTEM}
下面是一段用户学习输入（可能包含附件资料）。用户不一定明确说出要学什么，请你先判断其最可能的学习意图和当前基础，再输出一份技能树文档。

{context}

判断与结构要求：
- JOB_TITLE 写你根据输入推断出的「学习目标名称」，不超过 30 字（例如“大学英语四级核心词汇”“大学数学基础”“简历项目优化与面试准备”）。
- JOB_SUMMARY 用 1—2 句话说明：你判断用户想学什么、当前基础如何、整体学习路线怎么安排（不超过 120 字）。
- 输入是简历、实验指导书或其他资料时，学习目标应围绕这份资料对应的能力或知识来定；不要做与学习无关的评测或打分模块。
- 2—4 个分类（CATEGORY），每个分类下 2—4 个技能（SKILL），技能总数 4—10 个。
- CATEGORY 只做分组，本身不是可学习内容；真正学习的是 SKILL。
- 关键约束：不同 SKILL 之间不允许互相包含。例如不允许出现「Linux 基础」和「Linux 文件权限」
  这样的组合，因为它们会重复学习。请把技能拆成并列、互不覆盖的能力项。
- 每个 SKILL 的 RELEVANCE 必须说明它如何服务用户输入中的具体需求或附件内容。
- PREREQUISITES 只表示学习先后，不是树结构，可以为空(-)。

字段与顺序（严格遵守）：
DOC: SKILL_TREE
VERSION: 1
JOB_TITLE:
JOB_SUMMARY:
NODE: CATEGORY / ID / NAME / PARENT / END_NODE
NODE: SKILL / ID / NAME / PARENT / DESCRIPTION / RELEVANCE / PRIORITY / PREREQUISITES / END_NODE
END_DOC

参考样例：
{SKILL_TREE_FEWSHOT}
"""


def unit_plan_prompt(
    skill_id: str,
    skill_name: str,
    skill_description: str,
    context: str = "",
) -> str:
    """技能 → 单元目录（DOC: UNIT_PLAN）的完整提示词。

    Args:
        skill_id: 技能 id（会原样写回 SKILL_ID 字段，供校验 U1 防串题）；str。
        skill_name: 技能名称；str。
        skill_description: 技能说明（该技能在整体学习目标中的定位）；str。
        context: 统一学习上下文（用户原文 + 附件解析文本，由后端 build_learning_context 生成）；str，可为空。
    Returns:
        拼好的 prompt 字符串，交给 call_llm 发给模型。
    """
    ctx = _clip(context, CONTEXT_MAX_CHARS) or "无额外背景（仅按技能本身规划）"
    return f"""{SYSTEM}
请为技能「{skill_name}」（id: {skill_id}）规划学习单元目录，要符合用户的学习背景、基础与目标。

技能定位：{skill_description}
用户学习背景与资料：
{ctx}

结构要求：
- 2—5 个单元，严格按「先基础、再应用、后综合」的顺序排列，像教材的单元一样有明确边界；后一个单元只能默认学生已经掌握前面单元的内容。
- 每个单元学完必须能用题目测出来，所以 OBJECTIVE 要具体、可验证，写出学生“能做什么”。
- 单个单元学习量控制在 15—35 分钟，内容太多就拆成更多单元，不要在一个单元里塞太多概念。
- 单元之间不重复。若技能很简单，就少给单元，不要硬凑。
- 若用户基础薄弱或资料是入门材料，第一单元要从最直观的概念和例子起步，不要一上来就讲抽象定义。
- SKILL_ID 必须原样写 {skill_id}，SKILL_NAME 必须原样写 {skill_name}。

字段与顺序：
DOC: UNIT_PLAN / VERSION: 1 / SKILL_ID / SKILL_NAME / UNIT_COUNT / 每个 UNIT 块
UNIT 块内顺序：UNIT / TITLE / ORDER / ESTIMATED_MINUTES / OBJECTIVE(可多行) / SCOPE / PASS_RULE / END_UNIT
UNIT_COUNT 必须等于 UNIT 块个数。

参考样例：
{UNIT_PLAN_FEWSHOT}
"""


def unit_lesson_prompt(
    skill_id: str,
    skill_name: str,
    unit_id: str,
    unit_title: str,
    objectives: list[str],
    scope: list[str],
    estimated_minutes: int,
    *,
    context: str = "",
) -> str:
    """单元 → 学习流水线文档（DOC: UNIT_LESSON）的完整提示词。

    Args:
        skill_id: 所属技能 id（会原样写回 SKILL_ID 字段，供校验 L1 防串题）；str。
        skill_name: 所属技能名称；str。
        unit_id: 本单元 id（会原样写回 UNIT_ID 字段，供校验 L1 防串题）；str。
        unit_title: 本单元标题；str。
        objectives: 学习目标列表（来自单元目录的 OBJECTIVE）；list[str]。
        scope: 知识点范围列表（来自单元目录的 SCOPE）；list[str]。
        estimated_minutes: 预计学习时长（分钟）；int。
        context: 统一学习上下文（用户原文 + 附件解析文本），用于匹配用户基础与资料；str，可为空。
    Returns:
        拼好的 prompt 字符串，交给 call_llm 发给模型。
    """
    objs = "；".join(objectives) or "无"
    scopes = ", ".join(scope) or "无"
    ctx = _clip(context, CONTEXT_MAX_CHARS) or "无额外背景"
    return f"""{SYSTEM}
请为「{skill_name}」的单元「{unit_title}」生成课堂学习文档。这是整个产品最重要的部分：必须让基础薄弱的学生也能看懂，并且看完后思路清晰。

学习背景与资料（用于举例、控制难度；不要把资料原文整段照抄进正文）：
{ctx}

单元标题：{unit_title}
学习目标：{objs}
知识点范围：{scopes}
学习量：约 {estimated_minutes} 分钟

课堂内容质量要求（最重要）：
- 循序渐进：每个 lesson 只引入 2—3 个新概念；先用生活化或熟悉的具体例子建立直觉，再给定义、步骤和结论；后一个组件只能依赖前面已经讲过的内容，不能跳步。
- 思路清晰：lesson 的正文建议按「为什么学 → 核心概念/原理 → 一步一步的例子 → 常见错误 → 一句话小结」展开；example 要带学生逐行读一个完整例子或演示一次解题过程。
- 看得懂：用短句和口语化解释，术语第一次出现时用括号或一句话解释；不要堆砌空话（如“在本节中我们将……”“综上所述”），不要只给结论。
- 讲练一致：quiz 只考本单元 BODY 讲过的内容；至少有一题是直接应用型，题目难度从易到难排列。
- 篇幅：lesson BODY 建议 1200—2100 字（最多 2700 字）；example BODY 建议 600—1200 字（最多 1800 字）；宁可分步骤写清楚，也不要为了简短省略推导。
- 小章节字数限制：每个 `##` 小章节正文控制在 240—540 字，每页最多 4 个 `##` 小节；每个代码块不超过 45 行；一节只讲 1 个要点，不要把扩展知识、历史背景、多个例子全塞进同一页。
- Markdown 排版：BODY 内必须用 Markdown 美化结构，方便前端渲染：用 `##` / `###` 分小节，用 `**加粗**` 标出重点、`*斜体*` 强调，用 `- ` 或 `1. ` 列步骤，用 `> ` 写提示/易错点，必要时用 Markdown 表格总结；所有代码必须放在带语言标记的围栏代码块中（例如 ```python、```bash、```javascript 单独成块），不要写成普通段落。不要用 Markdown 标题重复组件 TITLE 作为大标题。
- 每个 lesson / example 都必须带一条推荐资料：RESOURCE_TITLE（2—80 字）+ RESOURCE_URL（可公开访问的具体内容页）；优先官方文档、知名教程、技术社区帖子或视频，必须写成 https://... 或 http://... 完整链接；禁止占位域名、搜索页、带账号密码的链接，不确定时宁可选官方文档首页，也不要编造不存在的深层路径。
- quiz 组件不得输出 RESOURCE_TITLE / RESOURCE_URL。

结构要求：
- 头部字段必须原样照抄：SKILL_ID 写 {skill_id}，UNIT_ID 写 {unit_id}，TITLE 写 {unit_title}；
  不要照抄参考样例里的 sk_permissions / unit_01，也不要自己改写编号。
- 3—6 个组件，按以下顺序：1 个 lesson（讲解）→ 1—2 个 example（示例）→ 1 个 quiz（测验）。
- quiz 放 3—5 道题，题型可混合 single_choice / multiple_choice / fill_blank。
- 单选恰好 4 个选项；多选 3—5 个选项且正确答案 ≥2 个。
- 每题都要写 EXPLANATION（1—2 句话说明为什么，帮助复习）。
- 不要输出 ANSWER 之外的答案信息，不要在 PROMPT 里泄露答案。

字段与顺序：
DOC: UNIT_LESSON / VERSION: 1 / SKILL_ID / UNIT_ID / TITLE
COMPONENT: lesson|example → ID / TITLE / RESOURCE_TITLE / RESOURCE_URL / BODY: ... END_BODY / END_COMPONENT
COMPONENT: quiz → ID / TITLE / PASS_SCORE / ALLOW_RETRY / 多个 QUESTION 块 / END_COMPONENT
QUESTION 块内顺序：QUESTION / TYPE / DIFFICULTY / PROMPT / OPTION(A 起) / ANSWER 或 ACCEPT / EXPLANATION / KNOWLEDGE / END_QUESTION
END_DOC

参考样例（只示范协议结构，正文需要按上面的课堂质量要求展开写清楚）：
{UNIT_LESSON_FEWSHOT}
"""
