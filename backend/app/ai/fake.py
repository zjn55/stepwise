"""预置的合法文档：AI_MODE=fake 时直接返回，用于
1) C 在真模型就绪前联调（交接点 B→C）
2) 答辩演示兜底（模型超时/断网也能演）
内容按 docs/AI输出协议.md 的样例改写，结构与真实生成结果一致。
"""

from .models import (
    Component,
    Option,
    Question,
    ResourceLink,
    SkillTreeDoc,
    UnitLessonDoc,
    UnitPlanDoc,
    UnitPlanItem,
)

TREE_TEMPLATE = {
    "tree_id": "tree_demo",
    "nodes": [
        {
            "id": "cat_system",
            "kind": "category",
            "name": "系统管理",
            "parent_id": None,
            "children": [
                {
                    "id": "sk_permissions",
                    "kind": "skill",
                    "name": "Linux 文件权限管理",
                    "description": "理解所有者、所属组、其他人三类权限位并正确修改",
                    "parent_id": "cat_system",
                    "job_relevance": "岗位要求日常维护服务器文件权限",
                    "priority": 1,
                },
                {
                    "id": "sk_process",
                    "kind": "skill",
                    "name": "Linux 进程管理",
                    "description": "查看、定位并处理异常进程",
                    "parent_id": "cat_system",
                    "job_relevance": "岗位要求基础故障排查",
                    "priority": 2,
                    "prerequisites": ["sk_permissions"],
                },
            ],
        },
        {
            "id": "cat_network",
            "kind": "category",
            "name": "网络与服务",
            "parent_id": None,
            "children": [
                {
                    "id": "sk_sshd",
                    "kind": "skill",
                    "name": "SSH 远程登录与配置",
                    "description": "配置密钥登录并排查连接失败",
                    "parent_id": "cat_network",
                    "job_relevance": "岗位要求服务器远程维护",
                    "priority": 3,
                },
            ],
        },
    ],
}

UNITS = [
    UnitPlanItem(
        unit_id="unit_01",
        title="用户、组与权限模型",
        order=1,
        learning_objectives=[
            "区分文件所有者、所属组和其他用户",
            "解释读、写、执行三类权限",
        ],
        scope=["owner", "group", "other", "rwx"],
        estimated_minutes=20,
        assessment_criteria=["能正确判断权限串代表的访问权限"],
    ),
    UnitPlanItem(
        unit_id="unit_02",
        title="查看与修改权限",
        order=2,
        learning_objectives=["读懂 ls -l 输出的权限串", "根据目标选择 chmod 模式"],
        scope=["ls -l", "chmod", "符号模式", "数字模式"],
        estimated_minutes=25,
        assessment_criteria=["能根据要求写出正确的 chmod 命令"],
    ),
    UnitPlanItem(
        unit_id="unit_03",
        title="权限场景排错",
        order=3,
        learning_objectives=["根据报错定位是权限还是属主问题"],
        scope=["umask", "chown", "Permission denied"],
        estimated_minutes=20,
        assessment_criteria=["能说出三类常见权限报错的成因"],
    ),
]


def fake_skill_tree() -> SkillTreeDoc:
    return SkillTreeDoc(
        tree_id="tree_demo",
        title="Linux 运维实习生（演示）",
        summary="演示数据：围绕 Linux 服务器维护、文件权限、进程与 SSH 配置组织的基础技能树。",
        nodes=SkillTreeDoc.model_validate(
            {"tree_id": "tree_demo", "nodes": TREE_TEMPLATE["nodes"]}
        ).nodes,
    )


def fake_unit_plan(skill_id: str, skill_name: str) -> UnitPlanDoc:
    return UnitPlanDoc(skill_id=skill_id, skill_name=skill_name, units=UNITS)


def fake_unit_lesson(skill_id: str, unit_id: str, unit_title: str) -> UnitLessonDoc:
    return UnitLessonDoc(
        skill_id=skill_id,
        unit_id=unit_id,
        unit_title=unit_title,
        components=[
            Component(
                component_id="comp_01",
                type="lesson",
                title="Linux 权限的三个对象",
                body="## 先认识三类主体\n\n"
                "Linux 的每个文件都有三类主体：**所有者（owner）**、**所属组（group）**、**其他人（other）**。\n\n"
                "每个主体拥有 **读（r）**、**写（w）**、**执行（x）** 三种权限，依次对应数字 `4`、`2`、`1`。\n\n"
                "### 关键点\n\n"
                "1. 权限是**三组**，不是一组\n2. 每组三位，顺序固定 `rwx`\n3. 谁在哪个组，决定谁能做什么\n\n"
                "> 小提示：先判断“是谁”，再看“能做什么”。",
                resource=ResourceLink(
                    title="Linux 文件权限详解 - 菜鸟教程",
                    url="https://www.runoob.com/linux/linux-file-permissions.html",
                ),
            ),
            Component(
                component_id="comp_02",
                type="example",
                title="读一个权限串",
                body="## 读一个权限串\n\n"
                "```bash\n-rwxr-x---\n```\n\n"
                "- 第 1 位 `-`：普通文件\n- 2—4 位 `rwx`：所有者可读写执行\n"
                "- 5—7 位 `r-x`：所属组可读可执行\n- 8—10 位 `---`：其他人无权限",
                resource=ResourceLink(
                    title="chmod 命令 - GNU Coreutils 手册",
                    url="https://www.gnu.org/software/coreutils/manual/html_node/chmod-invocation.html",
                ),
            ),
            Component(
                component_id="comp_03",
                type="quiz",
                title="权限模型小测",
                pass_score=80,
                questions=[
                    Question(
                        question_id="q_01",
                        type="single_choice",
                        difficulty="easy",
                        prompt="权限串 -rw-r----- 中，所属组拥有什么权限？",
                        options=[
                            Option(id="A", text="读取和写入"),
                            Option(id="B", text="仅读取"),
                            Option(id="C", text="读取、写入和执行"),
                            Option(id="D", text="没有任何权限"),
                        ],
                        answer=["B"],
                        explanation="所属组对应第二组三位 r--，只有读取权限。",
                        knowledge_points=["所属组", "权限位"],
                    ),
                    Question(
                        question_id="q_02",
                        type="multiple_choice",
                        difficulty="medium",
                        prompt="以下哪些权限位组合是合法写法？",
                        options=[
                            Option(id="A", text="rwx"),
                            Option(id="B", text="rw-"),
                            Option(id="C", text="rwxr"),
                            Option(id="D", text="---"),
                        ],
                        answer=["A", "B", "D"],
                        explanation="每组必须三位，rwxr 只有四位而缺组，不合法。",
                        knowledge_points=["权限位"],
                    ),
                    Question(
                        question_id="q_03",
                        type="fill_blank",
                        difficulty="easy",
                        prompt="查看文件的详细权限信息，常用命令是 ls ____ 。",
                        blank_count=1,
                        accepted_answers=["-l", "-al"],
                        case_sensitive=False,
                        explanation="ls -l 以长格式输出权限、属主、时间等信息。",
                        knowledge_points=["ls -l"],
                    ),
                ],
            ),
        ],
    )
