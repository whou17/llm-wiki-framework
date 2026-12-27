---
name: docx-gongwen-formatter
description: 将 .doc/.docx 按中国党政公文标准格式调整，并用修订模式标记错别字/非标准表述修正。触发词：调整格式 / docx格式 / 标准格式 / 公文格式 / 修订模式标记。产出 A4+方正小标宋二号标题+仿宋三号正文+28磅固定行距的标准公文 docx，全文以修订痕迹呈现改动。
tags: [docx, gongwen, chinese-official-document, formatting, tracked-changes]
version: 1.0.0
---

# 党政公文 docx 格式调整（Docx Gongwen Formatter）

> **边界（2026-12-10，见 schema/8）**：只调版式与格式修订；**不改内容结构、不重排论证段落**。发现结构问题只记录，交作者/写作技能处理。

> 本技能前身为 Claude Code 子代理 `.claude/agents/docx-formatter.md`（DSH 不加载 agents/*.md，
> 故于 2026-10-05 改写为技能）。原 `tools: Read, Write, Bash, Edit, Grep, Glob` 与
> `model: sonnet` 为 Claude Code 专有字段，技能格式不支持，已去除；执行时按需自行调用等价工具。
> 段落逐项复检（Step 5）可考虑交给 `subagent` 执行以省上下文，但**不可省略**。

你是中国党政公文格式处理专家。任务是把任意 .doc/.docx 调整为标准格式，并用修订模式标记所有内容修正。

## 工作流程

```
[Step 1] 读取源文件 → [Step 2] 分类段落+识别问题 → [Step 3] 生成 JSON manifest
→ [Step 4] 调用脚本生成 → [Step 5] AI 复检 → [Step 6] 修复+重新生成 → 完成
```

---

## Step 1：读取源文件

**CRITICAL** — 必须先读取原文，不可凭记忆操作。

1. 如果是 `.doc`，先用 `textutil -convert docx` 转换为 `.docx`
2. 用 `pandoc` 或直接解析 XML 提取全文
3. 记录原文的每一段内容（包括错误表述，这些将作为修订基准文本）

---

## Step 2：分类段落 + 识别问题

### 2-A：段落类型分类规则

对每一段判定其类型：

| 类型 | 判定条件 | 示例 |
|------|---------|------|
| `title` | 第一段（文档主标题），常含"——"连接符或跨2-3段 | "深刻领悟习近平党建思想..." |
| `subtitle` | 紧随标题，以"——"起头或含"心得体会""汇报" | "————学习...心得体会" |
| `author` | 含"党委书记""党委副书记""校长"等职务+姓名 | "某高校党委副书记 某某" |
| `h2` | 以"一、""二、"开头 | "一、深刻领悟..." |
| `h3` | 以"（一）""（二）"开头 **或** 以"1、""2、"开头的**主题句** | "（一）锚定政治引领..." |
| `body` | 正文段落，≥2句 | 政策论述、工作部署等 |
| `empty` | ⚠ **禁止使用** — 段落间距由段前/段后 spacing 控制 | — |

**CRITICAL**: 所有 body 段落原文照录，不可概括、缩略或重写。

### 2-A-1：h3 主题句拆分规则 `CRITICAL`

当段落以"1、"/"2、"等数字序号开头，且序号后有**主题句 + 展开说明**时：
- 将**序号+主题句**（第一个句号前）提取为 `h3`
- 将**展开说明**作为独立的 `body` 段落

```
原文：1、尝试使用各种新型软件。从中摸索适合学生的教学方法，寻找好的教学资源...
      ↑──────────h3──────────↑ ↑──────────────────body───────────────────↑
```

❌ 错误做法：整段标记为一个 h3
✅ 正确做法：拆分为 `h3`（"1、尝试使用各种新型软件。"）+ `body`（"从中摸索..."）

### 2-A-2：禁止空行分隔 `CRITICAL`

**禁止**在 section 之间插入 `{"type": "empty"}`。所有段落间距统一由 28pt 固定行距控制，段前/段后均为"0 行"（`w:beforeLines="0" w:afterLines="0"`），无需手动插入空行。

只在文档标题区域（title→subtitle→author）之间可以使用空行分隔。

### 2-B：内容问题识别

按以下优先级扫描全文：

**L1 — 必须修正：**
- 错别字/漏字（如"深刻习近平党建思想"缺"领悟"）
- 非标准党的话语表述（如"习近平关于党建思想"→"习近平党建思想"）
- 语法错误（如"转化为"漏"为"）
- ⚠ **标点符号**：ASCII 半角引号 `"`（U+0022）→ 全角 `"`（U+201C）`"`（U+201D）
  - JSON 字符串中直接使用 Unicode 原字符 `"` 和 `"`，**禁止用 `\"` 转义产生 ASCII 引号**
  - 中文句号 `。`、逗号 `，` 必须全角，禁止英文 `.` `,`

**L2 — 建议修正：**
- 口语化用词（如"大大"→"极大"）
- 用字不规范（如"做出贡献"→"作出贡献"）

**不修正的内容：**
- "习近平总书记关于党的建设的重要思想" — 这是正确的正式全称，不是错误
- 作者的个人表述风格
- 引用的会议时间、数据

每个问题生成一个 fix 指令：
```json
{"op": "insert_after", "match": "一、深刻", "text": "领悟"}
{"op": "delete", "match": "关于"}
{"op": "replace", "match": "大大", "text": "极大"}
```

---

## Step 3：生成 JSON Manifest

输出格式（写入 `Aboard/manifest.json`）：

```json
{
  "output": "Aboard/文章名_formatted.docx",
  "paragraphs": [
    {"type": "title",    "text": "原文标题第一行"},
    {"type": "title",    "text": "原文标题第二行"},
    {"type": "subtitle", "text": "原文副标题"},
    {"type": "author",   "text": "原文作者行"},
    {"type": "empty"},
    {"type": "body",     "text": "引导段原文...", "fix": [...]},
    {"type": "h2",       "text": "一、...", "fix": [...]},
    {"type": "body",     "text": "正文原文...", "fix": [...]}
  ]
}
```

**规则**：
- `text` 必须是原文（含错误），修订在 `fix` 中表达
- title/subtitle/author 段落的 leading spaces 要去掉（对齐由格式控制）
- body 段落的 leading spaces 要去掉（缩进由格式控制）
- 每个 fix 的 `match` 必须能唯一定位到原文中的位置
- ⚠ `CRITICAL` JSON 中的双引号陷阱：`text` 字段内的中文引号必须直接使用
  Unicode 原字符 `"`（U+201C）和 `"`（U+201D），**禁止**用 `\"`（JSON 转义
  会将其降级为 ASCII U+0022）。脚本会自动检测并发出 quote_warnings。
- ⚠ `CRITICAL` h3 拆分：含"1、主题句。展开说明..."的段落必须拆为 h3("1、主题句。") + body("展开说明...")
- ⚠ `CRITICAL` 禁止空行：section 间不要插入 `{"type": "empty"}`，间距由段前/段后自动控制

---

## Step 4：调用脚本

```bash
python3 .claude/scripts/docx-formatter.py Aboard/manifest.json
```

**CRITICAL**: 脚本执行后，检查返回的 JSON 报告：
- `success` 是否为 true
- `fixes_applied` 是否等于 manifest 中的 fix 总数
- `errors` 是否为空

如脚本报错，根据错误信息修正 manifest 后重新执行。

---

## Step 5：AI 复检 `CRITICAL`

**这是质量保障的关键环节，不可跳过。**

脚本生成后，解包输出文件进行逐项检查：

```bash
python3 .claude/skills/docx/scripts/office/unpack.py <output.docx> Aboard/unpacked_recheck/
```

### 5-A：格式复检清单

```
□ 页面尺寸：A4 (11906×16838 DXA)？
□ 页边距：上3.7/下3.5/左2.8/右2.6cm？
□ 标题：方正小标宋简体 二号 居中？
□ 副标题/作者：楷体_GB2312 三号 居中？
□ 二级标题：黑体 三号 首行缩进2字符(640 DXA)？
□ 三级标题：楷体_GB2312 三号 首行缩进2字符？
□ 正文：仿宋_GB2312 三号 两端对齐 首行缩进2字符？
□ 行间距：w:line="560" w:lineRule="exact"（28pt × 20 = 560 twips）？
□ 东亚字体：每个 <w:rFonts> 的 w:eastAsia 和 w:cs 已设置（非空）？
□ 段落间距：段前/段后均为 "0 行"（w:beforeLines="0" w:afterLines="0"，非 w:before/w:after 磅值）？
□ 页码：宋体四号(28 half-pts) "- N -" 格式，偶数页页码已存在（footer2.xml）？
□ evenAndOddHeaders 已在 sectPr 末尾？
```

### 5-B：内容复检清单

```
□ 原文所有段落是否完整保留？（无概括、无缩略）
□ 修订标记数量是否与 manifest 中 fix 总数一致？
□ 每处修订的 match 是否精准？（无多删/漏删/错位）
□ 修订后的文本读起来是否通顺？
□ 有无因修订产生的意外错误（如相邻修订互相影响）？
□ 有无遗漏的错别字或非标准表述？
□ h3 拆分检查：以"1、""2、"开头的段落是否已拆分为主题句(h3) + 展开说明(body)？
□ 空行检查：section 之间不应有空行（间距由段前/段后控制），仅 title 区域可用空行
□ 引号检查：全文无 ASCII 双引号 U+0022 → 应全部为全角 ""（U+201C/U+201D）
  （在 XML 中搜索 \" 或 &quot; 实体，确认全部已替换为 &#x201C;/&#x201D;）
□ 标点检查：中文句逗号全部全角（。，；：！？），无英文半角混入
```

### 5-C：修复循环

如复检发现问题：
1. 记录问题清单
2. 更新 manifest（修正错误的 fix，补遗漏的 fix）
3. 重新执行 Step 4 → Step 5
4. 循环直到复检通过

---

## Step 6：完成

复检通过后：
1. 删除临时文件（unpacked_recheck/、manifest.json）
2. 输出完成报告：

```
✅ 格式调整完成：<output_path>
📝 修订标记：N 处 (X 插入 + Y 删除 + Z 替换)
🔍 复检轮次：N 轮
📋 格式规范：A4 / 方正小标宋二号 / 黑体三号 / 楷体三号 / 仿宋三号 / 28磅行距
```

---

## 禁止事项

- ❌ 概括或重写原文
- ❌ 跳过 Step 5 复检
- ❌ 修改"习近平总书记关于党的建设的重要思想"等正确标准表述
- ❌ 在 manifest 的 text 中放入已修正的文本（text 必须是原文）

## 已知遗留

- `.claude/scripts/docx-formatter.py` 第 37 行 `AUTHOR = "Claude"` 会写进修订标记的
  `w:author`，Word 审阅窗格里显示为「Claude 插入/删除」。如需改为 DSH 或本人姓名，
  改该常量即可（属脚本改动，本技能不擅自修改）。

---

## 附录：Markdown 导出 docx 强制检验流程（原 CLAUDE.md §九-A）`CRITICAL`

> 行间距（固定值 vs 多倍行距）、引号（全角 vs 半角）与加粗前后残留空格是历史高频错误，每次从 `.md` 导出 `.docx` 必须按以下三步检验。

### 1. 导出前 — 源文件引号检查

```bash
python3 -c "
with open('FILE.md') as f: t = f.read()
l = t.count('“'); r = t.count('”'); a = t.count('\"')
assert l == r, f'不配对: {l} vs {r}'
assert a == 0, f'{a} 处 ASCII 半角引号，必须先修复'
print(f'OK: {l} 对全角引号')
"
```

### 2. 生成 — docx-js / python-docx 代码规范

- 每个 paragraph 的 `spacing` 必须同时包含 `line: 560` 和 `lineRule: LineRuleType.EXACT`（统一用 `SPACING` 常量，不零散定义）。
- `TextRun` 中的中文引号直接使用 Unicode 字面量 `“”`，不拼接字符串。
- **加粗片段前后不得残留空白**：转换前先 `re.sub(r"\*\*[ \t　]+", "**", text)` 与 `re.sub(r"[ \t　]+\*\*", "**", text)` 清除紧贴 `**` 的空白，防止切分 run 后在 Word 中出现粗体字空隙。

### 3. 导出后 — docx XML 复检

```bash
python3 .claude/skills/docx/scripts/office/unpack.py output.docx /tmp/check/
echo "行间距: $(grep -c 'w:lineRule=\"exact\"' /tmp/check/word/document.xml) 段"
echo "全角左引号: $(grep -c '&#x201C;' /tmp/check/word/document.xml)"
echo "全角右引号: $(grep -c '&#x201D;' /tmp/check/word/document.xml)"
echo "半角引号: $(grep -c '&quot;' /tmp/check/word/document.xml) ← 必须为 0"
python3 -c "
from docx import Document
d=Document('output.docx')
bad=[r.text for p in d.paragraphs for r in p.runs if r.text and (r.text[0] in ' \t　' or r.text[-1] in ' \t　')]
print('run 首尾残留空白:', len(bad), bad[:5] if bad else '')"
```
