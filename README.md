# LLM Wiki Framework

> 一套经过实战验证的 **LLM 驱动知识库管理框架**。用自然语言工作指引替代传统代码逻辑，让 Claude（或其他 LLM）按标准化流程摄入、检索和维护你的 Markdown 知识库。

**适用场景**: 机构知识管理、个人笔记体系化、政策研究、案例库建设。虽然脱胎于高校管理场景，但框架本身与领域无关。

---

## 设计哲学

三条原则贯穿始终：

| 原则 | 含义 |
|------|------|
| **标签是地基** | 所有知识页通过统一的标签体系组织，禁止 LLM 凭空捏造标签，确保检索一致性 |
| **进出有记录** | 每次知识入库必须更新 source 和 last-updated，形成可追溯的知识演化链 |
| **方法标准化** | 不同文件类型对应固定的提取方法论，LLM 只需按路由选择，不自行发挥 |

---

## 系统架构

```mermaid
flowchart TD
    subgraph User["👤 用户"]
        T1["说 '同步检测'"]
        T2["说 '学习新增'"]
        T3["说 '查/关于XXX'"]
        T4["说 '健康检查'"]
        T5["说 '对比分析'"]
        T6["说 '调整格式'"]
        T7["说 '框架同步'"]
        T8["说 '撰写评论/第一议题'"]
    end

    subgraph Control["🧠 控制层 (claude/)"]
        CLAUDE["CLAUDE.md<br/>总控工作指引"]
        SYNC["sync-log.py<br/>增量检测脚本"]
        POLICY["policy-organize.py<br/>制度梳理脚本"]
        DOCX["docx-formatter.py<br/>公文格式管道"]
        DOCXV["docx-validate.sh<br/>导出验证脚本"]
        SPEC["check-spec-sync.py<br/>规范一致性校验"]
        ACC["run-acceptance-cases.sh<br/>回归验收跑分"]
        MDQ["md-quality.py<br/>md 质量闸门"]
        RULE["rule_audit.py<br/>规则硬软分层审计"]
        VAULT["vault_check.py<br/>统一机械门禁"]
        IDX["rebuild_index.py<br/>索引自动维护"]
    end

    subgraph Agents["🤖 Agent 层 (claude/agents/)"]
        AG_DOCX["docx-formatter<br/>公文格式调整+修订"]
        AG_SYNC["framework-sync<br/>框架同步→GitHub"]
    end

    subgraph Skills["🛠️ 技能层 (claude/skills/)"]
        SK_DRAFT["chinese-official-drafting<br/>公文/讲话稿起草"]
        SK_LIT["literature-abstraction<br/>文献抽象提炼"]
        SK_PRF["proofread-chinese<br/>中文审校"]
        SK_TRUTH["seek-truth<br/>真实严谨守则"]
        SK_PERS["persona-evolution<br/>画像演进"]
        SK_COMP["vault-compact<br/>知识压缩"]
        SK_DLT["doc2text<br/>长文档转纯文本"]
        AGENT4A["check_firstagenda.py<br/>第一议题 AI 味/合规取证"]
    end

    subgraph Schema["📐 规范层 (schema/)"]
        S0["0.index.md<br/>规则索引"]
        S1["1.frontmatter-spec.md<br/>元数据规范"]
        S2["2.tag-index-template.md<br/>标签字典"]
        S3["3.learning-methods.md<br/>学习方法论"]
        S4["4.domain-extension-example.md<br/>领域扩展模板"]
        S5["4.writing-guide.md<br/>写作总指引"]
        S6["4a-4g.pattern-*.md<br/>体裁边界卡（七体裁）"]
        S7["5.persona-guide.md<br/>人物画像建模"]
        S8["6.lint-guide.md<br/>健康检查规范"]
        S9["7.acceptance-cases.md<br/>回归验收样例集"]
        S10["8.writing-freedom.md<br/>写作底线与写法自由"]
    end

    subgraph Pipeline["⚙️ 工作流"]
        K_IN["Knowledge-IN<br/>6步摄入流水线"]
        K_OUT["Knowledge-OUT<br/>检索三通道 4a/4b/4c"]
        K_LINT["Knowledge-LINT<br/>五层健康检查 L0-L4"]
        K_CMP["对比模式<br/>C1-C6 修改痕迹建模"]
        K_WRITE["写作体系<br/>内容事实＋体裁边界×画像"]
    end

    subgraph Data["📦 数据层"]
        RAW["raw/<br/>原始语料(不可变)"]
        WIKI["wiki/<br/>知识萃取"]
        WIKI_E["entities/ 实体页"]
        WIKI_C["concepts/ 概念页"]
        WIKI_S["synthesis/ 综合分析"]
    end

    T1 --> SYNC
    T2 --> K_IN
    T3 --> K_OUT
    T4 --> K_LINT
    T5 --> K_CMP
    T6 --> AG_DOCX
    T7 --> AG_SYNC
    T8 --> K_WRITE

    CLAUDE --> K_IN
    CLAUDE --> K_OUT
    CLAUDE --> K_LINT
    CLAUDE --> K_CMP
    CLAUDE --> K_WRITE
    CLAUDE --> AG_DOCX
    CLAUDE --> AG_SYNC
    CLAUDE --> SK_LIT
    CLAUDE --> SK_DRAFT

    K_WRITE --> SK_PRF
    K_WRITE --> SK_TRUTH
    K_WRITE --> SK_PERS
    K_LINT --> SK_COMP

    K_IN --> K_CMP
    K_IN --> SK_DLT
    K_IN --> S2
    K_IN --> S3
    K_IN --> S1
    K_WRITE --> S5
    K_WRITE --> S6
    K_WRITE --> S7
    K_WRITE --> S10
    K_LINT --> S8
    K_LINT --> S9
    K_IN --> MDQ
    MDQ --> K_IN
    RULE --> S10
    RULE --> S8
    ACC --> S9
    SPEC --> S8
    AG_DOCX --> DOCXV
    VAULT --> IDX
    VAULT --> RULE
    VAULT --> SPEC

    SYNC --> RAW
    K_IN --> RAW
    K_IN --> WIKI
    K_OUT --> WIKI
    K_LINT --> WIKI
    K_CMP --> WIKI
    K_WRITE --> WIKI

    WIKI --> WIKI_E
    WIKI --> WIKI_C
    WIKI --> WIKI_S
```

### 架构分层

| 层 | 目录 | 职责 | 关键文件 |
|---|------|------|---------|
| **控制层** | `claude/` | 定义 LLM 行为的自然语言工作指引 + 工具脚本 | `CLAUDE.md`, `sync-log.py`, `policy-organize.py`, `docx-formatter.py`, `docx-validate.sh`, `check-spec-sync.py`, `run-acceptance-cases.sh`, `md-quality.py`, `rule_audit.py`, `check_firstagenda.py`, `vault_check.py`, `rebuild_index.py` |
| **Agent 层** | `claude/agents/` | 可复用的领域 Agent 定义，每个 Agent 封装完整工作流 | `docx-formatter.md`, `framework-sync.md` |
| **技能层** | `claude/skills/` | 自研方法论技能（公文起草/文献抽象/中文审校/真实严谨/画像演进/知识压缩/长文档转纯文本）＋工作流技能 | `chinese-official-drafting`, `literature-abstraction`, `proofread-chinese`, `seek-truth`, `persona-evolution`, `vault-compact`, `docx-gongwen-formatter`, `framework-sync`, `doc2text` |
| **规范层** | `schema/` | 规则标准，不包含知识内容 | 17 个 .md 规范文件（含七体裁边界卡/画像/健康检查/回归验收/写作底线与写法自由） |
| **数据层** | `raw/` + `wiki/` | 原始语料（不可变）+ 知识萃取（可写）| 用户按需填充 |

核心思路：**控制层告诉 LLM 做什么，Agent 层封装怎么做，规范层约束标准，数据层是操作对象。**

> 注：`gongzhonghao-tuiwen`（公众号推文）、`qlnu-news-archive`（特定机构新闻归档）等**个人工作流技能不随框架分发**；`miyo-search`（本机 Miyo 语义检索封装，绑定 `~/.miyo/bin/miyo` 与本库目录名）属本地环境接入，亦不随框架分发；`CLAUDE.md` 触发词表中仍保留其入口，仅供个人环境参考，按本仓库目录查找会落空。Anthropic 官方/第三方 skill（docx/pdf/defuddle 等）因授权限制亦不随框架导出。

---

## 能力矩阵

每项核心能力对应的实现方式与首次引入版本（版本号指框架演进批次）：

| 能力 | 实现方式 | 引入版本 |
|------|---------|---------|
| 知识摄入 | Knowledge-IN 6 步流程（诊断→转换→确认→提取→存储→记录） | v1.0 |
| 知识检索 | Knowledge-OUT 4 步流程 | v1.0 |
| 健康检查 | Knowledge-LINT 五层体系 L0-L4（快检/深检两档） | v2.0 → v6.3 |
| 制度梳理 | `policy-organize.py` | v3.0 |
| 对比分析 | 修改痕迹反向建模 C1-C6 | v4.0 |
| 指令优先级 | L1-L4 分级体系 | v5.0 |
| 模型能力边界 | 已知能力/局限声明 | v5.0 |
| 格式规范 | Wiki 输出格式规范 | v5.0 |
| 降级路径 | 主方案→降级方案链 | v5.0 |
| 引文精度 | 段落级 source 标注 + 引文纪律七条 | v5.0 → v6.8 |
| docx 格式调整 | docx-formatter Agent + Python 脚本 | v6.0 |
| Agent 系统 | 可复用 Agent 定义（`claude/agents/`） | v6.0 |
| AI 复检循环 | 生成→复检→修复循环 | v6.0 |
| 框架同步 | framework-sync Agent（含 Step 3-B 脱敏层 + Step 5 姓名闸门） | v6.0 → v6.6 |
| 写作体系 | 内容与事实 ＋ 体裁边界 × 画像判断资源（`schema/4`-`4g` + `schema/5`） | v6.3 → v7.1 |
| 去AI味规范 | `schema/4` §三-A 九项清单（v7.1 起不再作为写作要求，仅作资料层参考） | v6.3 → 废止于 v7.1 |
| 技能层 | 9 个自研 skill（7 方法论：起草/文献抽象/审校/真实严谨/画像演进/知识压缩/长文档转纯文本 + 2 工作流：docx 公文格式/框架同步） | v6.6 → v6.11 |
| 元数据扩展字段 | frontmatter 文体/时间检索字段（与标签体系解耦） | v6.7 |
| 检索三通道 | Knowledge-OUT 按知识类型选通道（4a 语义发散／4b 精确取证／4c 查漏关联）+ 六要素规范 | v6.8 |
| 体裁边界卡 | `schema/4a`-`4g` 七体裁边界卡（第一议题/评论/立项/报告/书稿/形势研判/媒体推文），只记外部要求与体裁特有底线 | v6.8 → v7.1 |
| 原文保护作用域 | CLAUDE.md §四-C 界定硬限制边界（允许同源去重／内容迁移／无源归档） | v6.8 |
| 回归验收 | `schema/7` 18 题固定问句集 + `run-acceptance-cases.sh` 批量跑分 | v6.8 |
| 规范一致性校验 | `check-spec-sync.py`（版本号/引文条数对齐） | v6.8 |
| 画像演进 | `persona-evolution` skill（增量快照 + 复现账本 + 证据分档） | v6.9 |
| 知识压缩 | `vault-compact` skill（四条压缩动作 + 三条红线 + 首屏摘要） | v6.9 |
| 媒体推文 | `schema/4g` 媒体推文范式（两板块 + 五套骨架 + 公开稿边界） | v6.9 |
| 语义检索挂载 | miyo 语义检索挂入 Knowledge-IN（Step 1 查重／Step 4 找基准／Step 5 验归类／Step 6 留线索），脚本只取证不作裁决 | v6.10 |
| 结构自我旁白禁令 | `schema/4g` 高频套语黑名单增列结构旁白句、「我位」与用法检索两项自检 | v6.10 |
| 第一议题前置闸门 | `schema/4a` v1.8 动笔前两步（语言样本调取＋引语底稿）+ 四条铁律＋段首去 AI 味四条 | v6.11 |
| 第一议题 AI 味取证 | `check_firstagenda.py` 五组信号量化取证（称谓/标点/AI腔/引语纪律/部署信号），只取证不裁决 | v6.11 |
| 句长呼吸感 | `schema/4` §三-A-2 句长节奏六指标（最长句/长短交替率/波动度），配 `breath-writing` 检测 | v6.11 |
| docx/pdf 读取安全 | `doc2text` skill（任何 .pdf/.docx 原件禁止直接 Read，先转纯文本再读） | v6.11 |
| 写作硬软分级 | `schema/8` 写作硬闸门（数据/政治/来源/交付）与创作自由（结构/标题/句式/修辞/篇幅）+ 四级信号；规则分级唯一权威 | v7.0 |
| 规则单一真相源 | `schema/8` 分级 + `rule_audit.py` 误标审计；一条规则只写一处，其余写指针 | v7.0 |
| md 质量闸门 | `md-quality.py` 五级信号审计（PUA/控制符/HTML/base64/版式）+ 机械清洗 + PDF 重排 + A/B/C/D 入库分级（Step 2-D） | v7.0 |
| 政策解读先行 | `schema/3` v4.2 政策学习前置第 0 步（有官方解读件先读解读提取六项基本点，再回正本核"意思/程度/数量"） | v7.0 |
| 第一议题结构自由 | `schema/4a` v2.1 结构不设固定骨架、由内容决定；画像只管主要关切/管理思维，不规定格式 | v7.0 |
| 写作底线唯一权威 | `schema/8` v2.0 只留通用硬底线（数据/引文/政治/交付/画像边界）+ 体裁特有底线索引；结构、标题、段落、语言、篇幅一律不作要求，不设审校项 | v7.1 |
| 体裁边界卡 | `schema/4a`-`4g` 改写为体裁边界卡（外部要求 + 体裁特有底线 + 指针），不再含结构模板、语言样本、自检清单 | v7.1 |
| 统一机械门禁 | `claude/vault_check.py` 一条命令覆盖 frontmatter/注册标签/子页字段/常青摘要/锁文件/log 归档 + 调用 rebuild_index / check-spec-sync / rule_audit | v7.1 |
| 索引自动维护 | `claude/rebuild_index.py --check / --apply` 实盘重算统计、补录漏登页、检断链 | v7.1 |
| 生命周期字段 | `schema/1` v4.9 `lifecycle`（evergreen/snapshot/superseded）区分 60 天时效巡检与 summary 强制考核对象 | v7.1 |
| 标签体系 v4.8 | 新增 `#健康中国`、`#科学教育`、`#养老服务`（一级 14，二级 125） | v7.1 |

---

## 目录结构

```
your-knowledge-base/
├── .claude/                ← Claude Code 配置（可选，如果你用 Claude Code）
├── claude/                 ← 本框架：工作流配置
│   ├── CLAUDE.md           ← LLM 总控工作指引
│   ├── sync-log.py         ← 增量检测 + 空壳扫描
│   ├── policy-organize.py  ← 制度文件分类与重命名
│   ├── docx-formatter.py   ← 公文格式管道脚本
│   ├── docx-validate.sh    ← docx 导出后验证脚本
│   ├── check-spec-sync.py  ← 规范版本/引文条数一致性校验
│   ├── run-acceptance-cases.sh ← 回归验收样例批量跑分
│   ├── md-quality.py       ← md 质量审计/机械清洗/PDF 重排/入库闸门
│   ├── rule_audit.py       ← 规则硬软分层与重复句审计
│   ├── check_firstagenda.py ← 第一议题 AI 味与合规取证
│   ├── vault_check.py      ← 统一机械门禁（可接 pre-commit / Agent Hooks）
│   ├── rebuild_index.py    ← wiki/index.md 统计重算与漏登补录
│   ├── agents/             ← Agent 定义
│   │   ├── docx-formatter.md  ← 公文格式调整 Agent
│   │   └── framework-sync.md  ← 框架同步 Agent
│   └── skills/             ← 自研技能
│       ├── chinese-official-drafting/  ← 公文/讲话稿起草
│       ├── literature-abstraction/     ← 文献抽象提炼
│       ├── proofread-chinese/          ← 中文审校
│       ├── seek-truth/                 ← 真实严谨守则
│       ├── persona-evolution/          ← 画像演进
│       ├── vault-compact/              ← 知识压缩
│       ├── docx-gongwen-formatter/     ← docx 公文格式（单文件 skill）
│       └── framework-sync/             ← 框架同步（单文件 skill）
├── schema/                 ← 本框架：规则标准
│   ├── 0.index.md          ← 规则索引
│   ├── 1.frontmatter-spec.md ← Frontmatter 规范
│   ├── 2.tag-index-template.md ← 标签体系模板
│   ├── 3.learning-methods.md   ← 结构化学习法（含对比模式）
│   ├── 4.writing-guide.md      ← 写作总指引（四步流程 + 检索核验 + 画像 + 质量参考）
│   ├── 4a.pattern-first-agenda.md ← 体裁边界卡·第一议题表态
│   ├── 4b.pattern-people-forum.md ← 体裁边界卡·人民论坛评论
│   ├── 4c.pattern-立项申请书.md ← 体裁边界卡·科研立项申请书（待补强）
│   ├── 4d.pattern-报告撰写.md  ← 体裁边界卡·报告撰写
│   ├── 4e.pattern-书稿撰写.md  ← 体裁边界卡·书稿撰写
│   ├── 4f.pattern-形势研判.md  ← 体裁边界卡·形势研判
│   ├── 4g.pattern-媒体推文.md  ← 体裁边界卡·媒体推文
│   ├── 5.persona-guide.md      ← 人物画像建模标准
│   ├── 6.lint-guide.md         ← 健康检查规范（五层 L0-L4）
│   ├── 7.acceptance-cases.md   ← 回归验收样例集（18 题固定问句）
│   ├── 8.writing-freedom.md    ← 写作底线与写法自由（唯一权威）
│   └── 4.domain-extension-example.md ← 领域扩展模板
├── templates/              ← 本框架：初始化模板
│   └── wiki-directory-structure.md
├── raw/                    ← 原始语料（只写不入）
│   ├── policy/             ← 政策文件
│   ├── sources/            ← 外部来源
│   ├── practice/           ← 实践材料
│   ├── documents/          ← 内部文档
│   ├── case-studies/       ← 案例
│   ├── research/           ← 研究资料
│   └── interviews/         ← 访谈
└── wiki/                   ← 知识萃取（可写可改）
    ├── index.md            ← 导航中心
    ├── log.md              ← 操作日志
    ├── open-questions.md   ← 待解决问题
    ├── entities/           ← 机构、人物实体页
    ├── concepts/           ← 概念、知识点页
    └── synthesis/          ← 综合分析产出
```

---

## 工作流详解

### 1. Knowledge-IN（知识摄入）

**触发词**: "学习"、"提炼"、"入库"

最核心的流程——将原始文件转化为结构化知识并写入 wiki。

```
Step 1: 文件诊断
   ├─ 运行 sync-log.py 发现新文件
   ├─ 判定文件状态：非md/链接壳/图片型/正常md
   └─ 每个文件必须有诊断标签

Step 2: 格式预处理（仅异常状态文件）
   ├─ .docx/.pdf → 转换为 .md
   ├─ 链接壳 → defuddle 提取网页正文
   ├─ 图片型 → OCR 提取文字
   └─ md 质量闸门 (Step 2-D)：md-quality.py 审计→清洗→重排→gate（A/B 入库，C 仅背景，D 拒收）

Step 3: 讨论确认
   └─ AI 列出 3-5 条核心要点，用户确认方向

Step 4: 按类型提取
   ├─ 政策类 → 政策学习法（5步）
   ├─ 案例类 → 案例拆解法（四问+双写）
   ├─ 学术类 → 观点萃取法（3步）
   └─ 🔀 对比模式 → 六维对比 C1-C6（自动检测触发）

Step 5: 存储
   ├─ 外部来源 → wiki/concepts/ 或 wiki/entities/
   └─ 内部文件 → 三层分流（稳定层/年度层/事件层）

Step 6: 更新记录
   └─ frontmatter source置顶 + last-updated更新
```

### 2. Knowledge-OUT（知识调用）

**触发词**: "查"、"调取"、"关于XXX"

按知识类型选检索通道（`NEW in v6.8`）：**4a 语义发散**（语义检索，找选题/找关联）→ **4b 精确取证**（Grep 取制度原句/核验数据）→ **4c 查漏关联**（沿枢纽页 `related` 与子页面导航表遍历整族），禁止只用 Grep 单一通道。六要素（范围/方式/召回量/筛选/产出物/降级）见 `schema/4.writing-guide.md` §二-A。

```
解析需求 → 选检索通道(4a/4b/4c) → 输出结果(标来源+置信度) → 有价值则回写synthesis/
```

### 3. Knowledge-LINT（健康检查）`五层体系 in v6.3`

**触发词**: "健康检查"、"查矛盾"、"查遗漏"

健康检查从"内容体检"升级为**五层体系（L0-L4）**，完整规范见 `schema/6.lint-guide.md`（v1.9）。触发"健康检查"先跑统一机械门禁 `python3 .claude/scripts/vault_check.py`（frontmatter/注册标签/子页字段/常青摘要/锁文件/log 归档 + 调用 rebuild_index / check-spec-sync / rule_audit）：
- **快检**（默认）：L0 内容层 + L1 工作流资产层（体裁边界卡/画像状态/触发映射/tag提案）
- **深检**（"深度健康检查"触发）：L0-L4 全层，含人工抽样

```
L0 内容层:   矛盾检测 → 时效检测(仅 evergreen 页面 >60天，snapshot 豁免) → 孤立检测 → 缺口检测
L1 资产层:   画像状态三方对齐 / 体裁边界卡完整性 / 触发映射同步 / tag提案积压
L2 画像层:   画像三层完整性 / 素材档案链接 / 时效性(不自动提示) / 画像-源材料一致性
L3 产出层:   体裁边界与内容逻辑一致 / 画像-产出一致 / 素材留档审计 / 引文纪律审计 / 体裁边界卡洁净度 / 独立观点(不阻断) / 规则分层归属审计
L4 元数据层: 统计信息对齐 / 索引断链与漏登(rebuild_index --check) / 文件可发现性 / 页面规模监控
```

### 4. 对比模式（修改痕迹反向建模）`NEW in v6.1`

**触发词**: "对比分析"（手动）或 Knowledge-IN Step 4 自动检测

通过我方初稿与决策者终稿的增/删/改差异，反向推演决策者的关注热点和思维模式。

```
C1: 识别对应稿件 → C2: A-F六维对比 → C3: 知识分流 → C4: 画像更新 → C5: 总体判断 → C6: 回链更新
```

**六维对比**: 新增(A) / 删除(B) / 重写(C) / 语言(D) / 知识引用(E) / 场合适配(F)

**核心洞察**: 修改痕迹的信号强度高于公开讲话——每次增/删/改都是决策者的主动选择，揭示了"他认为什么重要、什么不重要、应该从什么角度说"。

### 5. docx-formatter（公文格式调整）`NEW in v6.1`

**触发词**: "调整格式"、"docx格式"、"标准格式"

将任意 .doc/.docx 文件按中国党政公文标准格式调整，同时用修订模式标记所有内容修正。

```
读取源文件 → 分类段落(6种类型) → 识别内容问题(错别字/非标准表述)
→ 生成JSON指令清单 → 调用Python脚本生成docx → AI复检(16项清单)
→ 发现问题→修复→重新生成 → 完成
```

**核心设计**:
- **AI 做判断，脚本做执行**: AI 只输出 JSON 指令清单（段落类型 + 内容修正），Python 脚本处理全部 OOXML 细节
- **AI 复检循环**: 生成后自动解包验证 10 项格式指标 + 6 项内容指标，发现问题自动循环修复
- **修订模式**: 所有内容修正以 `<w:del>` / `<w:ins>` 标记，用户可逐条接受/拒绝
- **导出后自动验证**: `docx-validate.sh` 一键校验行间距（28pt exact）与全角引号（零半角），替代手动 grep（`NEW in v6.4`）

**支持的格式规范**: A4页面、方正小标宋标题、黑体/楷体标题、仿宋正文、28磅行距、奇偶页页码、东亚字体设置

### 6. framework-sync（框架同步）`NEW in v6.1`

**触发词**: "框架同步"、"汇总上传"、"同步框架"

将知识库工作流的演进自动汇总到 `llm-wiki-framework/` 仓库并推送 GitHub。

```
扫描源文件 → 对比已有导出 → 同步文件(含脱敏) → 更新README(架构图/能力矩阵/changelog) → Git提交推送
```

### 7. docx 导出强制流程 `NEW in v6.2`

**适用**: 任何需要导出 .docx 的场景（含 docx-formatter 输出）

针对行间距（固定值 vs 多倍行距）和引号（全角 vs 半角）两个历史高频错误，规定三段式强制流程，不可跳过：

```
Step 1 导出前 — 源 .md 文件引号检查（确认全部为中文全角 “”，无 ASCII 半角 "）
Step 2 生成中 — docx-js 代码规范（spacing 必须 line:560 + lineRule:EXACT，统一 SPACING 常量）
Step 3 导出后 — 解包 XML 检查（grep 行间距 exact / 全角引号实体 / 半角 &quot; 必须为 0）
```

> 自动化替代：`bash claude/docx-validate.sh <output.docx>` 可一键执行 Step 3（行间距 + 引号校验），`NEW in v6.4`。
> 该流程已收敛至 `claude/skills/docx-gongwen-formatter/SKILL.md`「附录：Markdown 导出 docx 强制检验流程」（v7.1），CLAUDE.md §九-A 只留指针。

### 8. 写作体系（内容事实 ＋ 体裁边界 × 画像）`NEW in v6.3 · 去结构化 in v7.1`

**触发词**: "撰写评论"、"撰写第一议题"、"写表态发言"、"撰写报告/工作总结"、"撰写书稿/章节"、"形势研判/对比分析"、"撰写推文/公众号"、"撰写X，以Y的视角切入"、人物修改稿摄入、新体裁材料入库

写作任务统一走 `schema/4.writing-guide.md`（v3.0），核心模型 = **内容与事实 ＋ 体裁边界 × 画像判断资源**。写作只受底线约束（数据与事实可溯源、引文纪律、政治规范、交付/受众边界），**结构、标题、段落、语言、句式、修辞、篇幅一律不作要求**，由每次内容自行决定。

```
[Step 1] 解析需求（体裁 + 画像 + 主题/场合/外部要求）
[Step 2] 检索取证（Read schema/8 与 4x 体裁边界卡；三通道检索；库外走权威网络核实）
[Step 3] 自主成文（结构语言由内容决定，不设模板）
[Step 4] 底线审校与交付（只审数据/引文/政治/体裁特有底线/交付格式）
```

**关键规范**:
- **写作底线唯一权威**: `schema/8.writing-freedom.md` v2.0 —— 通用硬底线（数据与事实可溯源、引文纪律、政治规范、交付格式、画像边界）+ 体裁特有底线索引；写法自由，不设审校项
- **体裁边界卡**: `schema/4a`（第一议题表态）、`4b`（人民论坛评论）、`4c`（科研立项申请书）、`4d`（报告撰写）、`4e`（书稿撰写）、`4f`（形势研判）、`4g`（媒体推文）七体裁，只记适用场景、画像、外部要求与体裁特有底线；新体裁随摄入持续新增（闭环B，只提炼外部要求与底线）
- **推文派生**: 4g 以 4f 研判为母本，只留政策解读与可着手处；校情自评、量化研判、内部排序一律回母本页
- **画像库**: `schema/5.persona-guide.md` v2.1 定义三层建模模板（基本信息/主要关切/管理思维），画像存于 `wiki/entities/人物-XX.md`（闭环A）；周新闻只进周大事记，不写人物页/素材档案；画像只在用户明确指令时经 persona-evolution 刷新
- **画像使用边界**: 复用画像的主要关切/管理思维，非以其名义/第一人称代笔（讲话稿类除外）
- **引文纪律七条** `CRITICAL`: CLAUDE.md §九 —— 加引号=原文照录、数据保留限定条件、跨场合语境标注、转引标注出处、政策归属准确、无源数据即废、领导人称谓用全称（不简称"总书记"）
- **内容质量参考** `IMPORTANT`（不阻断）: 独立观点、素材多元、关键点深挖，见 `schema/4` §四

---

## 核心设计决策与实战经验

以下是在真实践用约半年后沉淀的关键经验。

### 1. 为什么用 Markdown + Frontmatter 而非数据库

**决策**: 全部知识存储在 Markdown 文件中，用 YAML frontmatter 承载元数据。

**原因**:
- **LLM 原生可读**: LLM 直接读取 .md 文件，无需 SQL 查询或 API 调用
- **版本可控**: Git diff 对纯文本友好，可追踪知识的每次变更
- **互操作性**: Obsidian、VS Code、Notion 等工具都能打开
- **零运维**: 不需要数据库服务，不需要 schema migration

**代价**: 无法做复杂的关系查询。解决方案：用 Grep 全文搜索 + [[wiki链接]] 建立页面间关联。

### 2. 为什么将完成标准内嵌在步骤中

**决策**: 每一步的完成标准写在步骤描述内部（如 `✅ 完成标准：同名 .md 存在且 ≥5 行正文`），不设独立的事后检查环节。

**原因**:
- LLM 倾向于线性执行。如果检查环节独立，LLM 可能在执行完毕后"忘记"回头验证
- 将标准前置让 LLM 在每一步就有明确的"完成"定义
- 减少了需要人工确认的步骤数

**实践中发现的坑**: 最初的设计在 Step 5 之后单独设 Step 6 做"内容核查"，结果 LLM 经常在 Step 5 写入了 source 列表但不写入实际内容。将标准内嵌到 Step 5（`禁止用"更新 source 列表"替代"内容入库"`）后显著改善。

### 3. 标签体系的分层设计与增长机制

**决策**: 三级标签结构（模块→一级→二级），且 LLM 禁止捏造标签。

**原因**:
- **一致性保障**: 如果 LLM 可以自由创建标签，同一个概念会被打上不同标签名（如"产教融合"vs"校企合作"）,检索时必然遗漏
- **增长控制**: 标签可以增长，但必须通过 `open-questions` 提案 → 人工审核 → 写入字典的流程

**关键数字**: 14 个一级/实体标签 + 115 个二级标签（共 129 个注册标签）覆盖了高校管理的所有领域。这个规模在"够细"和"不过拟合"之间取得了平衡。对于其他领域，建议 8-15 个一级标签。

### 4. source 列表的置顶规则

**决策**: frontmatter 的 source 列表采用倒序排列——最新来源置顶。

**原因**: 这个看似微小的设计有实际意义。当 LLM 读取一个概念页时，source 列表的第一个就是最近更新的来源，LLM 可以直接判断"这个知识点的最新依据是什么"。如果按自然顺序（旧→新），LLM 需要翻到列表底部才能找到最新来源。

```
正确: source: [最新.md, 次新.md, 最早.md]
错误: source: [最早.md, 次新.md, 最新.md]  # LLM 无法快速定位
```

### 5. 空壳文件检测策略

**决策**: sync-log.py 不仅检测文件存在/缺失，还检测"空壳"——看起来是 .md 但实际无有效内容的文件。

**空壳来源**:
- 微信公众号分享到 Obsidian 时只保存了标题和 URL
- 网页裁剪工具只抓取了模板文字（"微信扫一扫""阅读原文"等）
- PDF 转换失败产生空文件

**检测方法**:
- 阈值法: 文件大小 < 500 bytes 且 ≤5 行正文
- 特征词法: 匹配已知平台残留文字（如"继续滑动看下一个""知道了"）

**实战价值**: 在一个 100+ 文件的 raw 目录中，这个检测每次能发现 2-5 个空壳。如果没有这个检测，LLM 会试图"学习"一个空壳文件，浪费 token 且产生无用输出。

### 6. 日志按月归档

**决策**: log.md 只保留当月记录，每月1日将上月内容移至 `wiki/log-YYYY-MM.md`。

**原因**:
- 避免单个 log.md 文件无限增长（半年的日志接近 300 行软上限）
- 保留历史可追溯性（归档而非删除）
- LLM 读 log.md 获取近期操作历史时，不需要翻过大段过期内容

### 7. 文件诊断优先于内容提取

**决策**: Knowledge-IN 流程的 Step 1 强制要求对每个文件打诊断标签（非md/链接壳/图片型/正常md），不同类型走不同预处理路径。

**原因**: 真实环境中新文件格式五花八门——PDF、Word 文档、微信分享链接壳、长图。如果跳过诊断直接提取，成功率很低。先诊断再路由，每个类型有针对性工具（pdfplumber、defuddle、Vision OCR）。

### 8. 案例材料的"双写"机制

**决策**: 案例拆解法要求同一份案例材料同时写入两个位置：entities/（机构页）+ concepts/（概念页对应板块）。

**原因**: 防止信息孤岛。如果只写 entities/，用户从概念角度检索时找不到其他机构的做法。如果只写 concepts/，无法建立"某机构有什么特色"的全局视角。

### 9. 对比模式：修改痕迹反向建模 `NEW in v6.1`

**决策**: 新增对比模式（C1-C6），通过我方初稿与决策者终稿的增/删/改差异，反向推演决策者的认知图谱。

**原因**:
- 公开讲话是决策者"想让别人看到的"，修改痕迹才是"他真正在想的"
- 每次增/删/改都是主动选择：新增揭示关注热点，删除揭示不重要/不合适的内容，重写揭示思维框架
- 传统画像依赖公开信息，对比模式补充了"负向信号"（删除）和"角度偏移"（重写）两个维度

**实战价值**: 首次执行即发现决策场合存在系统性的理论/部署比例调整模式、对标院校引用习惯、以及结尾段的稳定偏好——这些都无法从公开讲话中获取。详见 `schema/4.domain-extension-example.md`。

### 10. Agent 系统：从 Skill 到可复用 Agent `NEW in v6.1`

**决策**: 将复杂工作流封装为独立 Agent 定义文件，而非内嵌在 CLAUDE.md 中。

**原因**:
- CLAUDE.md 已接近 500 行。继续膨胀会导致 LLM 上下文过载，降低对核心规则的注意力
- Agent 定义文件是独立单元，可以单独更新、单独测试
- 每个 Agent 封装完整的"扫描→分析→执行→复检"循环，LLM 只需读取对应文件即可执行
- Agent 可以相互调用（如 framework-sync 扫描 docx-formatter Agent 的定义并将其导出）

**Agent 设计模式**:
```
[Step 1] 读取源文件 → [Step 2-N] 分析+执行 → [Step N] AI复检 → [Step N+1] 修复循环 → 完成
```

关键特征：
- 每一步有明确的 CRITICAL / IMPORTANT 优先级标记
- 最终步骤始终包含 AI 复检或用户确认
- 降级路径：主方案失败时有预设的备用方案

### 11. 写作体系：内容事实 ＋ 体裁边界 × 画像 `NEW in v6.3 · 去结构化 in v7.1`

**决策**: 写作任务只受底线约束——**内容与事实**可溯源、**体裁边界**（外部要求 + 体裁特有底线）、**画像判断资源**（主要关切/管理思维）三者组合；**结构、标题、段落、语言、篇幅一律不作要求**。`schema/8` 为写作底线唯一权威，`schema/4x` 为体裁边界卡，`schema/4` 为执行流程与检索取证规范。

**原因**:
- 早期版本用"范式"沉淀结构骨架与语言风格，实践中被误当判据，出现"为套骨架而写"的倾向；v7.1 改为底线制：只写不能踩的红线，怎么写由内容和体裁自行决定
- 画像只回答"他关心什么、怎么想"，不回答"分几段、用什么领起词"；体裁边界卡只记外部要求与特有底线，不复述通用底线
- 体裁边界卡与画像库都是"吸附点"：新体裁摄入 → 建边界卡（闭环B，只提炼外部要求与底线）；人物修改稿摄入 → 素材留档（闭环A，不自动改画像，画像只在用户指令时刷新）
- 历史风格研究、旧骨架沉淀、范文只作资料层，不具约束力

**实战价值**: 规则只写一处、其余挂指针；审校只查数据/引文/政治/交付硬伤，不判结构语言，减少"为格式而改"的无效返工。

### 12. 引文纪律：七条铁律沉淀 `NEW in v6.3` → v6.8 扩为七条

**决策**: CLAUDE.md §九 从"source 标注格式"升级为"引文纪律七条"，每条配正误示例。

**原因**: 实测发现"有 source 不等于引法对"——常见错误包括加引号但非原文、省略数据限定条件、跨场合金句混用语境、转引未标出处、政策模式张冠李戴、领导人称谓简称。

**七条**:
```
1. 加引号 = 原文照录（含标点/数据/人名），转述不得加引号
2. 数据引用保留限定条件（样本/时间/范围），不得强化对比
3. 跨场合金句须注明语境（"此前他曾指出"）
4. 转引须标注"援引/转引自"原始出处
5. 政策/模式归属准确（对象/地域/层级一致）
6. 数据无源即废 `HARD LIMIT`（宁用定性表述，不凭记忆补数字）
7. 领导人称谓用全称 `HARD LIMIT`（习近平总书记不简称"总书记"，全篇一致）
```

### 13. 原文保护硬限制的作用域界定 `NEW in v6.8`

**决策**: CLAUDE.md §四-C 明确"禁止删除 source 原文所载内容"约束的是**信息**而非**页面形态**，判断标准只有一条——source 承载的信息有没有丢失。

**原因**: 此前无作用域说明，导致结构治理中每一处无源内容、重复内容的处置都陷入僵局。界定后明确三类操作合法：**同源去重**（合并到一处，source 标注随之迁移）、**内容迁移**（迁至子页，母页留导航链接）、**无源内容归档**（移入待核实区，原文逐字留存并挂补来源待办）。仍禁止的：删有源内容而不留痕、以"精简"为名丢弃制度定位原句/领导人引语/本校数据、未经裁定自行改写无源内容。

---

## 快速上手

### 前提条件

- **LLM 引擎**: Claude Code、Claude Agent SDK、或任何支持长上下文 + 工具调用的 LLM 环境
- **Python 3.6+**: 用于 sync-log.py 和 policy-organize.py 脚本
- **可选工具**: 
  - `defuddle`（网页正文提取，处理链接壳文件）
  - `pdfplumber`（PDF 文字提取）
  - 图片 OCR 工具（处理图片型文件）

### 步骤 1: 复制框架文件

```bash
cp -r llm-wiki-framework/claude/ your-project/
cp -r llm-wiki-framework/schema/ your-project/
cp -r llm-wiki-framework/templates/ your-project/
```

### 步骤 2: 初始化目录

```bash
cd your-project
mkdir -p raw/{policy,sources,practice,documents,case-studies,research,interviews}
mkdir -p wiki/{entities,concepts,synthesis}

# 从模板创建 wiki 首页和日志
cp templates/wiki-directory-structure.md wiki/index.md
```

### 步骤 3: 自定义标签体系

编辑 `schema/2.tag-index-template.md`，将标签替换为你所在领域的术语。保持三级结构（模块→一级标签→二级标签）不变。

### 步骤 4: 配置 LLM 加载规则

对于 **Claude Code**，将 `claude/CLAUDE.md` 放到项目的 `.claude/CLAUDE.md`（或通过 `--claude-md` 参数指定）。Claude 会自动将其作为项目指引加载。

对于其他 LLM 环境，将 `claude/CLAUDE.md` 和 `schema/` 目录的内容作为 system prompt 或上下文文件传入。

### 步骤 5: （可选）配置领域扩展

如果你的场景涉及特定决策者或特定类型的产出，参考 `schema/4.domain-extension-example.md` 创建领域扩展文件，并在 CLAUDE.md 的触发表中注册。

### 步骤 6: 开始摄入

1. 将原始文件放入 `raw/` 对应子目录
2. 对 LLM 说 **"同步检测"** 查看新文件
3. 对 LLM 说 **"学习新增"** 启动摄入流程
4. 定期对 LLM 说 **"健康检查"** 维护知识库质量
5. 如有对比需求，对 LLM 说 **"对比分析"** 启动修改痕迹建模

---

## 许可

MIT License. 自由使用，自由修改。

---

## 项目统计

| 指标 | 数据 |
|------|------|
| 核心脚本 | 11 个 Python/bash 脚本 (sync-log.py + policy-organize.py + docx-formatter.py + docx-validate.sh + check-spec-sync.py + run-acceptance-cases.sh + md-quality.py + rule_audit.py + check_firstagenda.py + vault_check.py + rebuild_index.py) |
| Agent 定义 | 2 个 Agent (docx-formatter + framework-sync) |
| 技能包 | 9 个自研 skill（7 方法论：chinese-official-drafting / literature-abstraction / proofread-chinese / seek-truth / persona-evolution / vault-compact / doc2text；2 工作流：docx-gongwen-formatter / framework-sync） |
| 规范文件 | 17 个 Markdown 规范文件（含七体裁边界卡/画像/健康检查/回归验收/写作底线与写法自由） |
| 工作指引 | CLAUDE.md (~710行) |
| 提取方法 | 3 种基础方法 + 1 种对比模式 + 写作体系（内容事实＋体裁边界×画像）+ 检索三通道 |
| 触发词 | 18 个触发词组，覆盖摄入/检索/健康检查/写作/同步等工作流 |
| 标签体系 | 14 一级标签 + 125 二级标签（v4.8 模板，可替换） |
| 实际运营页面 | 134 页（概念 + 实体 + 综合分析） |

---

*本框架源自一个高校管理知识库的实际运营经验（约半年），已摄入 50+ 份政策文件、40 所高校案例、20+ 篇研究资料，产出 20+ 篇综合分析报告。框架部分为从项目中独立提取，不包含任何私有数据。*

---

## Changelog

### v7.1 (2026-12-27)

- 🆕 **写作工作流去结构化**: `schema/8.writing-freedom.md` 升 v2.0 —— 写作只受底线约束（数据与事实可溯源／引文纪律／政治规范／交付格式／画像边界）+ 体裁特有底线索引；**结构、标题、段落、语言、句式、修辞、篇幅一律不作要求**，不设审校项；写法自由（历史风格研究、旧骨架、范文属资料层，非规范）
- 🆕 **体裁边界卡取代写作范式**: `schema/4a`-`4g` 全面改写（4a v3.0、4b v2.0、4c v1.0、4d-4f v2.0、4g v2.0）——只记适用场景、画像、外部要求与体裁特有底线，不再含结构模板、语言样本、段首规则、自检清单；`schema/4.writing-guide.md` 升 v3.0（四步流程：检索取证→自主成文→底线审校→归档交付；权威网络核实路径；内容质量参考）
- 🆕 **统一机械门禁**: 新增 `claude/vault_check.py`（frontmatter／注册标签／子页字段／常青摘要／锁文件／log 归档 + 调用 rebuild_index、check-spec-sync、rule_audit）；新增 `claude/rebuild_index.py`（`--check`／`--apply` 重算统计、补录漏登、检断链）
- 🆕 **生命周期分层**: `schema/1.frontmatter-spec.md` 升 v4.9 新增 `lifecycle` 字段（evergreen／snapshot／superseded）；`schema/6.lint-guide.md` 升 v1.9 —— L0-2 时效巡检与 L4-5 summary 门槛收窄至 evergreen 页；L3 改为底线审计（引文纪律、体裁边界卡洁净度、独立观点不阻断、规则分层归属）
- 📝 **CLAUDE.md 升 v7.3**: 健康检查入口接 vault_check.py；索引同步接 rebuild_index.py；触发词表同步（撰写推文类措辞即启动技能、框架同步指向 skill）；L1 数据无源即废扩为"知识库原文与权威网络渠道"；画像边界明确"不规定格式"
- 📝 **人物画像建模 v2.1**: `schema/5` —— 周新闻不写人物页也不写人物素材档案（只进周大事记）；画像只在用户明确指令时经 persona-evolution 刷新；素材档案为原始证据页
- 📝 **标签体系 v4.8**: 新增 `#健康中国`、`#科学教育`、`#养老服务`（一级 14，二级 125）；`schema/0.index.md` 升 v3.9
- 📝 **技能层同步**: `chinese-official-drafting` 去掉 LG 借鉴内容后为纯自研（原参数卡／check_params.py／文种结构参数节已删，可整目录导出）；`docx-gongwen-formatter` 新增「附录：Markdown 导出 docx 强制检验流程」（原 CLAUDE.md §九-A 收敛至此）；`proofread-chinese` 审校边界收窄为错别字／事实／政治／引文硬伤，不判结构语言；`framework-sync`／`agents/framework-sync.md` 更新 LG 许可闸门口径
- 📝 **脚本同步**: `sync-log.py` 忽略 `raw/README.md`；`check_firstagenda.py` 更新为 A 政治称谓／B 引文纪律／C 第一议题不部署／D 导出前交付标点四组取证
- 🔒 **画像脱敏**: CLAUDE.md、schema/1／4／4a／5／6、docx-formatter Agent 与 skill 中的内部人物姓名改为"党委书记画像／校长画像"角色指代；`schema/5` 内部人物模板范本不导出；内部讲话稿篇目链接改为泛指表述
- 📝 README 架构图／目录树／能力矩阵／项目统计同步（核心脚本 8 → 11，规范文件说明与写作体系说明更新）；注明 `miyo-search` 属本地环境接入，不随框架分发

### v7.0 (2026-12-10)

- 🆕 **写作硬软分级**: 新增 `schema/8.writing-freedom.md` v1.1 —— 写作规则分级唯一权威：硬闸门只含**数据／政治／来源／交付**，**结构／标题／句式／修辞／篇幅**属创作自由（默认不判错）；四级信号（`HARD LIMIT`／`CRITICAL`／`IMPORTANT`／`GUIDELINE`）+ 规则日落机制
- 🆕 **规则单一真相源**: CLAUDE.md §〇 增「规则放置与单一真相源」`CRITICAL` —— 一条规则只写一处，其余只写指针；严重度在 `schema/8`、体裁骨架在 `schema/4x`、执行动作在 skills、工具判据在脚本
- 🆕 **规则审计脚本**: `claude/rule_audit.py` —— 扫描规则硬软误标与重复表述，配合 `schema/8` 使用
- 🆕 **md 质量闸门**: `claude/md-quality.py` —— 五级信号审计（PUA／控制符／零宽／HTML／base64／版式疑点）+ 机械清洗 + PDF 派生件重排 + A/B/C/D 入库分级；CLAUDE.md 新增 **Step 2-D** 闸门（A/B 入库、C 仅作背景、D 拒收），变换记入 ledger
- 🆕 **政策解读先行**: `schema/3` 升 v4.2 —— 政策学习法加前置第 0 步：有官方解读件（答记者问／政策解读／发布会实录）时先读解读提取六项基本点，再回正本核"意思、程度、数量"，引语与正本分标出处
- 📝 **CLAUDE.md 升 v7.1**（自 v6.8 跨越）：触发词表重排（撰写推文／画像刷新／改稿反哺／测 AI 味／读取 PDF 与 Word）；L1 增「数据无源即废」「习近平总书记全称」；§四-C 原文保护作用域内联；§九-A docx 导出强制流程；§六 强制前置读取表补 md 质量闸门与技能入口
- 📝 **写作范式库版本同步**: `4` v2.3（句长呼吸感、硬软分级指针）、`4a` v2.1（结构不设固定骨架、三道前置闸门、党委书记视角四条铁律、段首去 AI 味）、`4b` v1.4、`4c` v0.3、`4d` v1.2、`4e`/`4f` v1.1、`4g` v1.3、`5` v2.0（画像三层：基本信息／主要关切／管理思维，画像不规定格式）、`6` v1.7、`7` v1.3；`0.index` v3.7
- 📝 **技能层同步**: `docx-gongwen-formatter`／`proofread-chinese`／`vault-compact`／`persona-evolution`／`doc2text` 更新；`chinese-official-drafting` 按 LG 许可继续截断导出（文种结构参数／参数卡／check_params 不导出）
- 🔒 **画像脱敏**: `schema/4`、`4a`、`4b`、`4d`、`5`、`6` 与 CLAUDE.md 中内部人物姓名改为"党委书记画像／校长画像"角色指代；`schema/5` 模板范本改为"内部示例不公开"；内部讲话稿篇目链接改为泛指表述
- 📝 README 架构图／目录树／能力矩阵／项目统计同步（规范文件 16 → 17，技能 8 → 9，核心脚本 6 → 8）

### v6.11 (2026-11-29)

- 🆕 **第一议题范式 v1.8**: `schema/4a` 升 v1.8——动笔前两步前置闸门（语言样本调取＋引语底稿）、「其他领导人讲话不署名·定位评价原文照录化入」、党委书记视角四条铁律、段首语言组织四条去 AI 味、前置闸门＋成稿复检双段自检清单
- 🆕 **第一议题合规取证脚本**: `claude/check_firstagenda.py`（4a 配套——五组信号：称谓与政治规范／标点／AI 腔句式／结构与引语纪律／部署性弱信号，只取证不裁决，引语原文与主持词程序语言属合法例外）
- 🆕 **句长呼吸感**: `schema/4` 增 §三-A-2（句长节奏六指标：平均句长／最长句／≥150 字长句占比／≥80 字句占比／长短交替率／波动度，配 `breath-writing` 检测；媒体推文另挂 05 手册四层特征）
- 🆕 **doc2text skill**: 新增 `doc2text`（硬规则：.pdf/.docx 原件禁止直接 Read，先转纯文本再以 text 块读取；含 `scripts/doc2text.py`）；触发词表增「读取PDF／读取Word／读长文档」行
- 📝 **公文起草 skill 补齐**: `chinese-official-drafting` 同步 2026-11 新增——起草流程前置闸门＋机械取证（check_firstagenda）两步、「其他领导人讲话不署名」节、第一议题四条铁律、段首去 AI 味四条；LG 部分（文种结构硬约束／参数卡／check_params）按许可继续不导出
- 📝 **框架版本对齐**: `claude/CLAUDE.md`、`schema/0.index.md` 版本号/日期对齐（CLAUDE v6.7→v6.8、4a v1.3→v1.8、4g v1.1→v1.2）；语言 DNA「十九条」→「二十一条」口径统一
- 🔒 **画像脱敏**: 新增内容中的内部人物与内部页链接均以角色／泛称指代（党委书记画像、内部人物页、内部 synthesis 页）

### v6.10 (2026-11-04)

- 🆕 **语义检索挂载**: `schema/3` 升 v4.1，新增「语义检索挂载（miyo）」一节——Step 1 诊断前查重与并入判断、Step 4 提取时取 3 至 5 条前文本基准、Step 5 写入后验归类与冲突、Step 6 把检索所得记入日志；附调用规范（自然语言命题、只解析路径与短预览、片段仅作线索须回原文复核）与降级链
- 📝 **Knowledge-IN 流程同步**: `claude/CLAUDE.md` v6.8 的 Step 1／4／5／6 各加一行 miyo 动作，二-A 降级表对应行扩为 Step 1/4/5 并指向 schema/3 新节；修正降级表首行多余的表格管道符
- 🆕 **4g 升 v1.2**: 高频套语黑名单增列结构自我旁白句（「还有一个容易X的地方」「常见的有两种」「再回到……」式宣告回环），自检清单增「结构旁白清零＋用法检索」「随笔体『我』落位」「AIGC 取证可选」三项
- 📝 **触发词表补齐**: 新增「改稿反哺」「测 AI 味」两行（对应改稿痕迹台账与 AIGC 判定脚本）
- 📝 **LINT 清单补齐**: `schema/6` 增 L3-6 独立观点与冒号提示审计、L3-7 金句认领与改稿反哺审计两项
- 🔒 **画像脱敏**: 同步时 `claude/CLAUDE.md`、`schema/0.index.md`、`persona-evolution` 中的内部人物姓名继续以角色指代导出

### v6.9 (2026-10-20)

- 🆕 **媒体推文范式 4g**: 新增 `schema/4g.pattern-媒体推文.md` v1.1 —— 两个板块（"政策寻迹"类议论文／"随笔两三言"散文）+ 五套骨架变体 + 篇幅不设区间 + 公开稿边界（校情自评/量化研判/内部排序不进公开稿）；以 4f 研判为母本，只留政策解读与可着手处；导出时已删除校名、内部研判页与具体篇目链接
- 🆕 **写作总指引 v2.0**: `schema/4.writing-guide.md` 路由表扩为 4a-4g，新增审校动因（AI 初稿四类病灶：事实纰漏/逻辑松散/情感空洞/风格同质化）与病灶-清单映射
- 🆕 **画像演进 skill**: `persona-evolution` —— 增量演进（锚点驱动）+ 认知四层（L1-L4）+ 内容-形式双读 + 复现账本/证据分档 + 三道反过度归纳防线；是 `schema/5` 更新机制的执行层
- 🆕 **知识压缩 skill**: `vault-compact` —— 同源去重／表格降维／案例收敛／时态折叠四条动作 + 三条红线（制度定位原句／领导人讲话原文引语／本校数据）+ 首屏摘要区；裁判员（健康检查）与运动员（压缩执行）分离
- 🆕 **工作流 skill 补齐**: `docx-gongwen-formatter`、`framework-sync` 两个单文件 skill 正式纳入导出（此前仅有 Agent 定义）
- 📝 **写作范式补齐导出**: `schema/4d`（报告撰写）、`4e`（书稿撰写）、`4f`（形势研判）、`7`（回归验收样例集）首次进入公开仓库
- 📝 **标签体系 v4.7**: 新增 `#公众号运营`、`#基层治理`、`#学位授予权`（一级 13，二级 122）
- 📝 **范式页版本同步**: 4a v1.3（引文主源纪律）、5 v1.2（画像演进 skill）、6 v1.4（L4-5 四维看板）、7 v1.1
- 🔒 **画像脱敏**: 4g、4a、4、5、persona-evolution 等导出时去除内部人物姓名，改以"党委书记画像/校长画像"指代；`schema/5` 模板范本维持"内部示例不公开"
- 📝 README 架构图/目录树/能力矩阵/统计同步（规范文件 15 → 16，技能 4 → 8）

### v6.8 (2026-09-17)

- 🆕 **写作范式库扩为六体裁**: 新增 `schema/4d.pattern-报告撰写.md`（呈报体+三段收口+数据底稿）、`4e.pattern-书稿撰写.md`（框架构思七问→文风修订去AI味两阶段）、`4f.pattern-形势研判.md`（事实底座表+事实与判断分离+结论三档）；写作总指引 `schema/4.writing-guide.md` v1.7 路由表扩为 4a-4f，CLAUDE.md 触发词表新增三行（撰写报告/撰写书稿/形势研判）
- 🆕 **检索三通道**: `schema/4.writing-guide.md` §二-A 定义按知识类型选通道（4a 语义发散／4b 精确取证／4c 查漏关联）+ 六要素规范 + 按产出类型分级调用；CLAUDE.md Knowledge-OUT 由"Grep 单通道"改为三通道
- 🆕 **原文保护作用域界定**: CLAUDE.md §四-C 明确硬限制约束"信息"而非"页面形态"，允许同源去重／内容迁移／无源内容归档，仍禁止删有源内容不留痕
- 🆕 **回归验收样例集**: `schema/7.acceptance-cases.md` v1.1（六类产出 18 题固定问句集）+ `run-acceptance-cases.sh` 批量跑分；`schema/6.lint-guide.md` v1.4 新增 L4-5 四维复合指标看板
- 🆕 **规范一致性校验**: `check-spec-sync.py` 校验版本号与引文条数对齐
- 📝 **引文纪律扩为七条**: CLAUDE.md §九 新增第七条「领导人称谓用全称」（不简称"总书记"）；`schema/6.lint-guide.md` L3-4 与写作总指引审校清单同步
- 📝 **frontmatter 规范 v4.8**: 新增 `summary` 检索摘要字段（不超过 100 字符）；标签字典 v4.6（新增 `#师范教育`/`#人工智能`/`#WAIC`/`#乡村振兴`，二级 115→119）
- 🔒 **画像脱敏**: 新增范式页导出时去除内部人物姓名，改以"党委书记画像/校长画像"指代；`schema/5` 模板范本改为"内部示例不公开"
- 📝 README 架构图/目录树/能力矩阵/统计同步（规范文件 11 → 15）

### v6.7 (2026-09-15)

- 🆕 **frontmatter 扩展字段**: `schema/1.frontmatter-spec.md` v4.6 新增文体/时间检索字段（`doc_type` / `date` / `year` / `month` / `category` / `source_media`），与标签体系解耦，可按时间/文体维度调取，不污染 tag-index
- 🆕 **画像架构与演进方法**: `schema/5.persona-guide.md` v1.2 增补画像统一架构（画像摘要 + 时间轴 + 标注方法论三件套 / 五类标注）与画像演进说明——关注侧重"快照制"、稳定特征"追加制 + 证据分档"（配套演进 skill 属本地工具，不随框架分发）
- 📝 **schema/4.writing-guide.md v1.4**: 新增"回顾/总结类材料的数据源导向"约定（动笔前先查大事记/人物页时间轴）；反哺闭环由独立对比日志改为直接追加人物页时间轴 + 特征项（原 `speech-comparison-log` 废止）
- 📝 **schema/6.lint-guide.md v1.2**: 反哺闭环执行审计由"对比日志是否追加"改为核查人物页时间轴/特征项是否实际追加
- 🔒 **脱敏补强**: docx-formatter Agent 段落类型示例中的具名副书记改为角色占位，封堵既有导出的人物姓名残留
- 📝 CLAUDE.md 同步至 v6.5、`schema/0.index.md` v3.5（写作体系/画像/健康检查文件登记）

### v6.6 (2026-09-06)

- 🆕 **技能层 `claude/skills/`**: 导出 4 个自研方法论 skill —— `chinese-official-drafting`（公文/讲话稿起草）、`literature-abstraction`（文献抽象提炼）、`proofread-chinese`（中文审校）、`seek-truth`（真实严谨守则）。Anthropic 官方/第三方 skill（docx/pdf/defuddle/excalidraw-diagram/mermaid-visualizer/obsidian-canvas-creator）因授权限制不随框架分发
- 🔒 **人物画像脱敏**: 书记/校长等内部人物画像**姓名与内容一律不随框架公开**——画像库移除具名行、模板范本去具名化，公共文档改以"党委书记画像"等角色指代；framework-sync 新增 Step 3-B 脱敏层 + Step 5 push 前姓名闸门
- 🗑️ **历史清理**: 重写公开仓库 Git 历史，清除历史提交中已同步的内部人物姓名（commit hash 已变更）
- 📝 README 目录树/架构图/分层表/项目统计同步（新增技能层）

### v6.5 (2026-09-06)

- 🆕 **4c 科研立项申请书范式**: `schema/4c.pattern-立项申请书.md` v0.1 —— A/B 两表制（实名/匿名）+ 匿名改写规则 + 课题论证五部分 + 语言要点 + 自检清单；由 2026-08 山东省高校哲社项目申报书提炼，`[待补强：仅1篇材料]`，是"新体裁→建范式"闭环 B 的落点实例
- 🆕 **文献抽象提炼入口**: CLAUDE.md 触发词表新增 literature-abstraction skill 入口（"举一反三"/"文献抽象提炼"/"通读文献丰富"）—— 契合点识别 → 核心问题抽象 → 思路启发 → 内容维度拓展 → 原创表达；把文献问题域转化为研究建构
- 📝 schema/0.index.md 核心文档表 + 目录树登记 4c；framework-sync Agent 导出映射表新增 4c 行
- 📝 README 架构图/目录树/范式库说明/统计同步（规范文件 10 → 11）

### v6.4 (2026-08-25)

- 🆕 **工作流审计优化**: A规范层 + B资产层 14 项修复（schema 文件版本/描述/目录树对齐、tag-index↔concept 双向一致核查）
- 🆕 **标签体系 v4.5**: 新增 `#人物` 实体标签（一级标签 13 + 1），新增 `#阅读素养` `#教育标准` 等二级标签，注册标签达 129 个（二级 115 个）
- 🆕 **docx-validate.sh 新脚本**: 导出后一键校验行间距（28pt exact）与全角引号（半角零容忍），替代手动 grep 复检
- 🆕 **五层健康检查 L0-L4**: `schema/6.lint-guide.md` 将健康检查从内容层升级为"内容+工作流资产+画像质量+写作产出+元数据导航"五层体系（含快检/深检两档）
- 📝 CLAUDE.md 同步至 v6.4（写作触发词、引文纪律六条、五层健康检查入口、docx 强制流程）
- 📝 schema/0.index.md 更新至 v3.4（新登记 4/4a/4b/5/6 规范文件）
- 📝 framework-sync Agent 导出映射表更新（新增 docx-validate.sh + schema/4-6 共 6 个文件）
- 📝 README 架构图/目录树/统计同步（规范文件 5 → 10，触发词 9 → 11）

### v6.3 (2026-08-17)

- 🆕 **写作体系（范式×画像）**: `schema/4.writing-guide.md` 统一写作入口（8 步流程 + 审校清单 + 去AI味规范），`schema/5.persona-guide.md` 画像 7 维建模模板，`schema/4a`/`4b` 两个初始范式页
- 🆕 **引文纪律六条**: CLAUDE.md §九 沉淀写作/摄入通用引文纪律（原文照录/限定条件/语境/转引/归属/无源即废），每条配正误示例
- 🆕 **去AI味语言规范**: `schema/4` §三-A 九项清单（破折号清零/句式去模板/动词去同质化/意象词收敛/升华腔克制/引号节制等）
- 🆕 **健康检查升级五层体系雏形**: Knowledge-LINT 从 L0 内容层扩展为 L0-L4 五层
- 📝 CLAUDE.md 新增写作触发词 5 组（撰写评论/第一议题/以Y视角/人物修改稿/新体裁），触发词 9 → 11

### v6.2 (2026-08-02)

- 🆕 **docx 导出强制流程**: CLAUDE.md 新增九-A 节，三段式强制流程（导出前引号检查 → 生成中文档编码规范 → 导出后 XML 复检），封堵行间距与引号两大高频错误
- 🆕 **标签体系 v4.3**: 新增 7 个二级标签（#全民阅读 #文化思想 #高等教育 #国家战略 #基础教育 #教育家精神 #科技创新），二级标签 106 → 113
- 📝 framework-sync / docx-formatter Agent 路径统一为 `.claude/` 相对路径（仓库可移植性）
- 📝 CLAUDE.md 同步至最新（~550 行），README 架构图与统计同步

### v6.1 (2026-07-13)

- 🆕 **docx-formatter Agent + 脚本**: 公文格式调整管道，AI 生成 JSON 指令 → Python 脚本生成 .docx → AI 复检循环
- 🆕 **framework-sync Agent**: 工作流演进自动汇总 → llm-wiki-framework → GitHub 开源同步
- 🆕 **Agent 系统**: 将复杂工作流封装为独立 Agent 定义文件（`claude/agents/`）
- 🆕 **AI 复检模式**: 生成→验证→修复循环，16 项复检清单
- 📝 CLAUDE.md 扩展至 ~500 行，新增 Agent 引用和强制前置读取规则
- 📝 触发词从 6 个增至 9 个
- 📝 schema 文件更新至最新版本

### v6.0 (2026-06-12)

- 新增指令优先级体系 (L1-L4)
- 新增模型能力边界声明
- 新增降级路径总表
- 新增 Wiki 输出格式规范

### v5.0 及更早

- Knowledge-IN/OUT/LINT 三大工作流
- 对比模式 C1-C6
- 标签体系 v4.2
- 三层分流存储策略
