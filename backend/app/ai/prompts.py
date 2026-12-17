"""提示词装配 —— 【B 负责完善】。

现在只放最小可用版本：系统约束 + 任务描述。
B 要把 docs/AI输出协议.md 第 6 节的完整模板与少样本搬进来（每段一份 fewshot 文件）。
"""

SYSTEM = """你是一个课程内容结构化生成器，只输出指定的纯文本协议文档。
硬性要求：
1. 只输出协议文档本身，不要任何解释、前言、结语，不要使用 Markdown 代码围栏。
2. 第一条非空行必须是 DOC: <类型>，最后一条非空行必须是 END_DOC。
3. 字段一律写成 KEY: value，一行一个字段，不要缩进。
4. 多行文本只能放在 BODY: 与 END_BODY 之间；正文中禁止出现任何独占一行的保留标记。
5. 全部使用简体中文，严格遵守字段顺序与取值范围，不要新增字段。
"""


def skill_tree_prompt(job_title: str, job_description: str) -> str:
    return f"""{SYSTEM}
任务：输出一份技能树文档（DOC: SKILL_TREE）。
岗位名称：{job_title}
岗位描述：
{job_description}

要求：
- 2—4 个分类（CATEGORY），每个分类 2—4 个技能（SKILL），技能总数 4—10 个。
- 不同 SKILL 之间不允许互相包含（不许出现「Linux 基础」与「Linux 文件权限」这类父子重复）。
- 每个 SKILL 的 RELEVANCE 引用岗位描述里的具体说法。
字段顺序：DOC / VERSION / JOB_TITLE / JOB_SUMMARY / NODE 块 … / END_DOC
"""


def unit_plan_prompt(skill_id: str, skill_name: str, skill_description: str, job_description: str) -> str:
    return f"""{SYSTEM}
任务：为技能规划学习单元目录（DOC: UNIT_PLAN）。
技能：{skill_name}（id: {skill_id}）
技能说明：{skill_description}
岗位描述：
{job_description}

要求：
- 2—5 个单元，从基础到应用，单个单元 15—35 分钟。
- 每单元至少 1 条 OBJECTIVE，SCOPE 写清这级学什么（也就是不学什么）。
- UNIT_COUNT 必须等于 UNIT 块个数。
字段顺序：DOC / VERSION / SKILL_ID / SKILL_NAME / UNIT_COUNT / UNIT 块 … / END_DOC
"""


def unit_lesson_prompt(skill_name: str, unit_title: str, objectives: list[str],
                       scope: list[str], estimated_minutes: int) -> str:
    objs = "；".join(objectives) or "无"
    scopes = ", ".join(scope) or "无"
    return f"""{SYSTEM}
任务：为一个学习单元生成学习流水线文档（DOC: UNIT_LESSON）。
技能：{skill_name}
单元：{unit_title}
学习目标：{objs}
知识点范围：{scopes}
学习量：约 {estimated_minutes} 分钟

要求：
- 3—6 个组件，顺序为 1 个 lesson → 1—2 个 example → 1 个 quiz。
- lesson/example 的 BODY 用简洁 Markdown，不超过 400 字。
- quiz 放 3—5 道题，题型可混合；单选恰 4 个选项，多选 3—5 个且正确答案 ≥2 个。
- 每题必须带 EXPLANATION；题目不得超出本单元范围。
字段顺序：DOC / VERSION / SKILL_ID / UNIT_ID / TITLE / COMPONENT 块 … / END_DOC
"""
