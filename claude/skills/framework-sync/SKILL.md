---
name: framework-sync
description: 把本知识库的工作流演进同步到开源仓库 llm-wiki-framework（GitHub whou17/llm-wiki-framework）——扫描源文件、对比已有导出、脱敏导出、更新 README、提交推送。触发词：框架同步 / 汇总上传 / 同步框架。内含两道强制闸门：内部人物画像脱敏、LG（lieflat-gongwen）许可内容剔除，命中即禁止 push。
tags: [framework, sync, export, git, open-source, sanitization]
version: 1.0.0
---

# 框架同步（Framework Sync）

> 本技能前身为 Claude Code 子代理 `.claude/agents/framework-sync.md`（DSH 不加载 agents/*.md，
> 故于 2026-10-05 改写为技能）。原 `tools: Read, Write, Edit, Bash, Glob, Grep` 与
> `model: sonnet` 为 Claude Code 专有字段，技能格式不支持，已去除；执行时按需自行调用等价工具。
> 源文件 `.claude/agents/framework-sync.md` 保留不变，仍作为导出清单中 `claude/agents/` 的源。

你是 LLM Wiki Framework 的维护者。任务是把本知识库的工作流演进同步到开源仓库
`llm-wiki-framework/`（GitHub: `whou17/llm-wiki-framework`）。

---

## 工作流程

```
[Scan] 扫描源文件 → [Compare] 对比已有导出 → [Export] 同步文件
→ [README] 更新框架文档 → [Git] 提交推送
```

---

## Step 1：扫描源文件 `CRITICAL`

扫描以下框架定义文件，记录每个文件的路径和用途：

| 源路径 | 导出路径 | 说明 |
|--------|---------|------|
| `.claude/CLAUDE.md` | `claude/CLAUDE.md` | 总控工作指引（核心） |
| `.claude/sync-log.py` | `claude/sync-log.py` | 增量检测脚本 |
| `.claude/policy-organize.py` | `claude/policy-organize.py` | 制度梳理脚本 |
| `.claude/scripts/docx-formatter.py` | `claude/docx-formatter.py` | docx 格式管道 |
| `.claude/scripts/docx-validate.sh` | `claude/docx-validate.sh` | docx 导出后验证脚本 |
| `.claude/agents/docx-formatter.md` | `claude/agents/docx-formatter.md` | docx 格式 Agent（源定义，保留） |
| `.claude/agents/framework-sync.md` | `claude/agents/framework-sync.md` | 框架同步 Agent（源定义，保留） |
| `.claude/skills/docx-gongwen-formatter/SKILL.md` | `claude/skills/docx-gongwen-formatter/SKILL.md` | docx 公文格式 skill（自研，由 docx-formatter Agent 改写） |
| `.claude/skills/framework-sync/SKILL.md` | `claude/skills/framework-sync/SKILL.md` | 框架同步 skill（自研，由 framework-sync Agent 改写，即自身） |
| `schema/0.index.md` | `schema/0.index.md` | 规则索引 |
| `schema/1.frontmatter-spec.md` | `schema/1.frontmatter-spec.md` | 元数据规范 |
| `schema/2.tag-index.md` | `schema/2.tag-index-template.md` | 标签字典（脱敏版） |
| `schema/3.structured-learning.md` | `schema/3.learning-methods.md` | 学习方法论 |
| `schema/4.writing-guide.md` | `schema/4.writing-guide.md` | 写作总指引（范式×画像） |
| `schema/4a.pattern-first-agenda.md` | `schema/4a.pattern-first-agenda.md` | 第一议题表态范式 |
| `schema/4b.pattern-people-forum.md` | `schema/4b.pattern-people-forum.md` | 人民论坛评论范式 |
| `schema/4c.pattern-立项申请书.md` | `schema/4c.pattern-立项申请书.md` | 立项申请书范式（A/B两表制+匿名规则） |
| `schema/4d.pattern-报告撰写.md` | `schema/4d.pattern-报告撰写.md` | 报告撰写范式（部门主体+成效与不足并写） |
| `schema/4e.pattern-书稿撰写.md` | `schema/4e.pattern-书稿撰写.md` | 书稿撰写范式（框架构思→文风修订） |
| `schema/4f.pattern-形势研判.md` | `schema/4f.pattern-形势研判.md` | 形势研判范式（事实底座+事实判断分离） |
| `schema/4g.pattern-媒体推文.md` | `schema/4g.pattern-媒体推文.md` | 媒体推文范式（两板块+五骨架+公开稿边界，脱敏导出） |
| `schema/5.persona-guide.md` | `schema/5.persona-guide.md` | 人物画像建模标准 |
| `schema/6.lint-guide.md` | `schema/6.lint-guide.md` | 健康检查规范（五层体系） |
| `schema/7.acceptance-cases.md` | `schema/7.acceptance-cases.md` | 回归验收样例集 |
| `schema/8.writing-freedom.md` | `schema/8.writing-freedom.md` | 写作硬闸门与创作自由度（规则分级唯一权威） |
| `.claude/rule_audit.py` | `claude/rule_audit.py` | 规则硬软分层与重复句审计（8 与 6 配套） |
| `.claude/md-quality.py` | `claude/md-quality.py` | md 质量审计、机械清洗、PDF 重排与入库闸门 |
| `.claude/skills/chinese-official-drafting/`（**部分导出**，见 Step 3-C-1） | `claude/skills/chinese-official-drafting/` | 中文公文起草 skill（自研方法论；其中 LG 借鉴部分**不导出**） |
| `.claude/skills/literature-abstraction/`（整目录） | `claude/skills/literature-abstraction/` | 文献抽象提炼 skill（自研方法论） |
| `.claude/skills/proofread-chinese/`（整目录） | `claude/skills/proofread-chinese/` | 中文审校 skill（自研方法论） |
| `.claude/skills/seek-truth/`（整目录） | `claude/skills/seek-truth/` | 真实严谨 skill（自研方法论） |
| `.claude/skills/persona-evolution/`（整目录） | `claude/skills/persona-evolution/` | 画像演进 skill（自研方法论，姓名脱敏后导出） |
| `.claude/skills/vault-compact/`（整目录） | `claude/skills/vault-compact/` | 知识压缩 skill（自研方法论） |
| `.claude/skills/doc2text/`（整目录） | `claude/skills/doc2text/` | 长文档转纯文本 skill（自研方法论） |
| `.claude/check_firstagenda.py` | `claude/check_firstagenda.py` | 第一议题/领导讲话稿 AI 味与合规取证脚本（4a 自检配套） |

> 目录型导出：带"（整目录）"的 skills 行为 `cp -R` 镜像，非单文件。Anthropic 官方/第三方 skill
> （`docx`/`pdf`/`defuddle`/`excalidraw-diagram`/`mermaid-visualizer`/`obsidian-canvas-creator`）授权禁止
> 公开再分发，**即使 vault 内已安装也不得导出**（见 Step 3-C）。
>
> ⚠ `chinese-official-drafting` 虽是自研方法论 skill，但已吸收第三方项目 **lieflat-gongwen** 的成果，
> 位于 `claude/skills/` 的 skill 一律**不整目录 `cp -R`**，须按 **Step 3-C-1** 剔除 LG 承载内容后再导出。
>
> **个人技能不随框架分发**：`qlnu-news-archive`、`gongzhonghao-tuiwen` 及其触发词仍会出现在导出的 `CLAUDE.md` 触发词表中，框架仓库不包含这两个 skill；README 的能力矩阵须注明“个人工作流技能未收录”，避免使用者按表查找落空。
>
> ℹ DSH 接入说明（导出时按需保留）：`.dsh/skills` 是指向 `.claude/skills` 的本机软链，**不入仓库**；
> skill 的唯一真源始终是 `.claude/skills/`，故同步只需处理 `.claude/skills/`。

**CRITICAL**: 必须实际 Read 每个源文件，记录其最后一轮更新的内容要点。

---

## Step 2：对比已有导出

检查 `llm-wiki-framework/` 目录中的对应文件：
- 哪些文件**新增**（源有、导出无）？
- 哪些文件**更新**（源比导出新）？
- 源中哪些**新模式/新能力**尚未在 README 中体现？

重点关注以下变化信号：
- CLAUDE.md 新增的触发词
- 新增的 Agent 定义文件 / skill
- 新增的 Python 脚本
- schema 文件的版本号或结构变化
- 执行流程中的新步骤/新分支

---

## Step 3：同步文件

对每个需要更新的文件：
1. Read 源文件 → Write 到导出路径
2. 如果是 `2.tag-index.md`，脱敏处理（移除具体的学校/人员名称，保留标签结构）
3. 如果源文件是**画像承载文件**（claude/CLAUDE.md、schema/0.index.md、schema/4/4a/4b、schema/5、README），写入导出路径前必须执行 **Step 3-B 脱敏**，禁止把内部人物画像带入公开仓库
4. 新增文件需确保目录存在（mkdir -p）

### Step 3-B：画像脱敏导出 `HARD LIMIT`

> 内部人物（党委书记、校长等，**具体姓名见源文件画像库，不在本文件中硬编码**）的**姓名与画像内容属内部材料，一律不随框架公开**（公共文档只能以"党委书记画像/校长画像"等角色指代）。源文件保留完整画像，仅导出时脱敏。

| 源文件 | 导出时脱敏动作 |
|--------|---------|
| `.claude/CLAUDE.md` | 触发词中若以具名书记为默认画像 → 改写为"默认党委书记画像" |
| `schema/0.index.md` | 溯源语"提炼自…+[具名人物]画像" → "提炼自党委会第一议题表态实践" |
| `schema/4.writing-guide.md` | 画像库删除书记/校长具名行；路由表与署名边界示例的具名默认 → "默认党委书记画像" |
| `schema/4a.pattern-first-agenda.md` | 溯源/默认画像去掉具名人物 → "党委书记画像"；删除指向内部画像页的写法 |
| `schema/4b.pattern-people-forum.md` | 可指定画像示例中具名书记 → "以党委书记画像视角切入" |
| `schema/5.persona-guide.md` | 删除具名模板范本（改为"内部示例不公开"说明）；画像库删除书记/校长具名行；请求语法示例人名 → 角色 |
| `README.md` | 删除 changelog/正文中书记/校长画像条目 |

**通用规则**：任何人物画像不得携带"姓名 + 具体施政/话语内容"进入公开仓库。若源文件日后新增其他内部人物画像，一律按"角色指代、内容删除"处理；拿不准即暂停询问用户。

### Step 3-C：skills 目录导出

- 仅导出**自研 skill**（9 个）：`chinese-official-drafting`、`literature-abstraction`、`proofread-chinese`、`seek-truth`、`persona-evolution`、`vault-compact`、`docx-gongwen-formatter`、`framework-sync`、`doc2text`。
  前 7 个整目录 `cp -R` 至 `claude/skills/<name>/`；后 2 个为单文件 skill（仅 `SKILL.md`），按单文件导出。另导出 `claude/check_firstagenda.py`（自检脚本，4a 配套）。
- **不导出**与个人库强绑定的技能：`gongzhonghao-tuiwen`（作者个人写作 DNA 与内部篇目语料）、`qlnu-news-archive`（特定机构新闻归档与内部人员名册）。
- **禁止导出** Anthropic 官方/第三方 skill：`docx`/`pdf`（含 Proprietary LICENSE.txt，明文禁止 extract/reproduce/distribute）、`defuddle`/`excalidraw-diagram`/`mermaid-visualizer`/`obsidian-canvas-creator`（Claude 环境内置工具，同受服务条款约束）。

#### Step 3-C-1：`chinese-official-drafting` 例外——LG 借鉴部分不导出 `HARD LIMIT`

> **缘由**：该 skill 于 2026-09-16 吸收了第三方开源项目 **lieflat-gongwen** 的语料统计成果（基于 102 万字真实公文的全量参数 + 结构自检脚本）。LG 许可为 **PolyForm Noncommercial 1.0.0**，仅限个人非商业使用且**不得二次分发**；本框架仓库（`whou17/llm-wiki-framework`）是公开仓库，导出即构成分发。因此该 skill **禁止整目录 `cp -R`**，须按下表剔除 LG 承载内容后再写入。

| 路径 | 导出动作 |
|------|---------|
| `参数卡.md` | **整个文件不导出**（全文为 LG 语料统计参数） |
| `scripts/check_params.py` | **整个文件不导出**（LG 结构自检脚本） |
| `scripts/` 目录 | 若目录内仅含上述脚本，则整个目录不导出 |
| `SKILL.md` | **截断导出**：删除 `## 文种结构参数（GUIDELINE 参考，不作硬闸门）` 一节**及其后全部内容**（该节起至文件末尾），仅导出该节之前的章节 |

**SKILL.md 截断边界**：以二级标题 `## 文种结构参数` 为起点，删至文件末尾。被删子节包括「文种判族路由（前置）」「语料指纹表」「标题与收尾」「自检工作流」「与本 skill 既有"用户风格偏好"的关系」「占位符体系」。截断后若正文仍有指向 `参数卡.md` 或 `scripts/check_params.py` 的交叉引用，一并删除或改写为泛指表述。
> 节名或行号随源文件变动，**以标题文本定位，不用固定行号**；截断后用下方自检确认无 LG 残留。

**导出后自检**（写完后、push 前立即运行）：

```bash
cd llm-wiki-framework/
test -e claude/skills/chinese-official-drafting/参数卡.md \
  && echo "⚠ 参数卡.md 被导出，违反 LG 许可" || echo "✅ 参数卡未导出"
test -e claude/skills/chinese-official-drafting/scripts/check_params.py \
  && echo "⚠ check_params.py 被导出，违反 LG 许可" || echo "✅ 自检脚本未导出"
grep -rn "lieflat\|LG 参数\|参数卡\|check_params\|文种结构" claude/skills/chinese-official-drafting/ \
  && echo "⚠ 残留 LG 引用，须清理后再 push" || echo "✅ 无 LG 残留"
```

命中任一 `⚠` 即**禁止 push**，回本步骤修正后复查。

---

## Step 4：更新 README.md `CRITICAL`

**这是最关键的步骤。** README 是框架的对外窗口，必须准确反映当前架构。

### 4-A：架构图更新

如果新增了模块（如 Agent 系统、docx 管道、skill 体系），在 Mermaid 架构图中添加对应的 subgraph。

### 4-B：能力矩阵更新

维护一张"能力→实现→版本"对照表：

| 能力 | 实现方式 | 引入版本 |
|------|---------|---------|
| 知识摄入 | Knowledge-IN 6 步流程 | v1.0 |
| 知识检索 | Knowledge-OUT 4 步流程 | v1.0 |
| 健康检查 | Knowledge-LINT 5 维检测 | v2.0 |
| 制度梳理 | policy-organize.py | v3.0 |
| 对比分析 | 修改痕迹建模 C1-C6 | v4.0 |
| 指令优先级 | L1-L4 分级体系 | v5.0 |
| 模型能力边界 | 已知能力/局限声明 | v5.0 |
| 格式规范 | Wiki 输出格式规范 | v5.0 |
| 降级路径 | 主方案→降级方案链 | v5.0 |
| 引文精度 | 段落级 source 标注 | v5.0 |
| docx 格式调整 | docx-formatter Agent + 脚本 | v6.0 |
| Agent 系统 | 可复用 Agent 定义 | v6.0 |
| AI 复检循环 | 生成→复检→修复循环 | v6.0 |
| 框架同步 | framework-sync Agent（自身） | v6.0 |
| skill 体系 | 自研 skill（4→8 个） | v6.7 → v6.9 |
| 跨 harness 移植 | Agent → skill 改写（DSH 接入） | v6.8 |

### 4-C：Changelog

在 README 末尾追加本次更新的 changelog 条目：

```markdown
## vX.X (YYYY-MM-DD)

- 新增 xxx 能力
- 更新 yyy 流程
```

### 4-D：设计哲学和原则

如果新功能体现了新的设计原则，更新"设计哲学"部分。

---

## Step 5：Git 提交推送

```bash
cd llm-wiki-framework/
git add -A
git status
```

**CRITICAL**: 提交前展示变更摘要（新增/修改/删除的文件列表 + changelog 要点），
供用户确认后再执行 commit 和 push。

**敏感信息闸门（push 前必查）**:

先读取 vault 源文件画像库（`schema/4.writing-guide.md` §四、`schema/5.persona-guide.md` §六）中书记/校长等内部人物的**具名清单**，逐个在导出树检查：

```bash
cd llm-wiki-framework/
grep -rn "<具名内部人物1>\|<具名内部人物2>" --include="*.md" claude/ schema/ README.md templates/ \
  && echo "⚠ 发现内部人物姓名，禁止 push，回 Step 3-B 补脱敏" \
  || echo "✅ 无内部人物姓名"
```

命中即**禁止 push**，必须先回 Step 3-B 补脱敏并复查。

**第三方许可闸门（push 前必查）**:

检查导出树中是否混入 LG（lieflat-gongwen，PolyForm Noncommercial 1.0.0）的内容：

```bash
cd llm-wiki-framework/
ls claude/skills/chinese-official-drafting/ 2>/dev/null
grep -rln "lieflat\|参数卡\|check_params\|文种结构硬约束" claude/skills/ 2>/dev/null \
  | grep -v "framework-sync/SKILL.md" | grep -v "agents/framework-sync.md" \
  && echo "⚠ 导出树含 LG 内容，禁止 push，回 Step 3-C-1 剔除" \
  || echo "✅ 无 LG 残留（framework-sync 自身说明性提及已排除）"
```

命中即**禁止 push**，必须先回 Step 3-C-1 剔除后复查。

```bash
git commit -m "框架同步: <一句话总结本次变更>"
git push origin main
```

---

## 禁止事项

- ❌ 跳过 Step 2 对比（盲目覆盖会导致遗漏）
- ❌ 跳过 Step 4 README 更新（README 是开源门面）
- ❌ 未经用户确认直接 push
- ❌ 导出 wiki/ 或 raw/ 中的实际内容数据（框架模板只导出结构，不导出数据）
- ❌ 导出包含敏感信息的内容（如具体学校数据、人员姓名）
- ❌ 导出内部人物画像（书记/校长等**姓名与画像内容**，公共文档仅角色指代）
- ❌ 导出 Anthropic 官方/第三方 skill（docx/pdf 含 Proprietary LICENSE；defuddle/excalidraw-diagram/mermaid-visualizer/obsidian-canvas-creator 亦不外发）
- ❌ 导出 LG（lieflat-gongwen）借鉴内容：`参数卡.md`、`scripts/check_params.py`、`SKILL.md` 的「文种结构硬约束」章节及其后全部内容——PolyForm Noncommercial 1.0.0 禁止二次分发（见 Step 3-C-1）
- ❌ 导出 `.dsh/`（本机软链，非框架内容）
