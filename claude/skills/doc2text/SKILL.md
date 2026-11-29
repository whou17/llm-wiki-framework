---
name: doc2text
description: 读取 PDF/Word/Excel 长文档前先转纯文本，禁止模型直接 Read 二进制原件——当前接入点不支持 messages.content.type=document，直接 Read 会被服务端拒收。Use when 用户要求"读取/查看/提取某.pdf或Word/Excel里的内容"、遇到 document 内容块被拒的报错、或 Knowledge-IN 前需把 docx/pdf 转成同名 .md。
---

# doc2text — 读长文档先转文本

## 硬规则（HARD LIMIT）

**任何 `.pdf` / `.docx` / `.doc` / `.xlsx` 原件一律不得直接 Read 给模型，必须先经本技能脚本转成纯文本，再以 text 内容块读取。**

**原因**（2026-11-26 实证）：当前模型接入点不支持 `messages.content.type = document`。直接 Read 二进制文件时，请求会携带 `type:"document"` 的内容块，服务端直接拒收（报错提示须用 MCP 或 Python 脚本解析）。转换后只剩 `type:"text"` 块，不再触发该限制。

## 触发时机

- 用户说"读取 / 查看 / 提取 / 打开 XX.pdf（或 Word、Excel 文档）里的内容"
- 读取长文档时请求报错提到 `messages.content.type = document` 不受支持
- Knowledge-IN Step 2-A 的 docx/pdf → md 转换
- 需要把附件（如 Aboard/ 下的通知 + Word 附件）转成文本再读

## 工作流

1. **定位文件**：`obsidian_cli files ext=pdf` 或 Bash 确认路径
2. **运行转换脚本**（命令见下），产物为纯文本
3. **读取转换产物**（stdout 文本或 .md），正常使用
4. **去向分流**：
   - 临时读取 → stdout 或 `/tmp/xx.md`，**不落 vault**（避免污染 raw/）
   - 入库学习 → `--to-md` 生成同名 .md 进 `raw/sources/`，再走 Knowledge-IN
   - 判断为扫描件 → 见降级路径，绝不直接 Read

## 命令速查

脚本：`.claude/skills/doc2text/scripts/doc2text.py`

```bash
# 临时读取：输出到 stdout
python3 .claude/skills/doc2text/scripts/doc2text.py 文件.pdf
python3 .claude/skills/doc2text/scripts/doc2text.py 文件.docx

# 入库形态：同目录同名 .md（随后移入 raw/sources/）
python3 .claude/skills/doc2text/scripts/doc2text.py --to-md 文件.pdf
```

**支持格式**（本机依赖已验证，无需再装）：

| 格式 | 引擎 |
|------|------|
| .pdf | pymupdf(fitz) 1.27 → 自动退 pdfplumber 0.11.9 |
| .docx | python-docx 1.2（段落 + 表格以 `\|` 连接） |
| .doc | macOS 自带 textutil |
| .xlsx / .xls | openpyxl 3.1.5 |

## 降级路径

| 情况 | 处理 |
|------|------|
| PDF 文本层为空（扫描件） | 走 CLAUDE.md §Step 2-C：macOS Vision 框架 swift OCR；**禁止直接 Read** |
| pymupdf 抛错 | 脚本已自动退 pdfplumber，无需干预 |
| docx 转出为空 | 多为图片型/加密文件，向用户如实报告，不让转换"假装成功" |
| 脚本文件缺失 | 报告本技能被误删，提示从 git 恢复，不凭记忆编造转换逻辑 |

## 分层定位

- **本技能**管"读取动作"（二进制 → 文本块），是访问 PDF/Word/Excel 的**唯一入口**
- `pdf` 技能管 PDF 加工（合并/拆分/表单/OCR 生成可检索），不负责读取准入
- `.claude/build_policy_pdf2md.py` 是山东省政府公文（方正版式）的专项转换，处理标点低排/行距自适应，遇到此类文件优先用它
- Knowledge-IN Step 2-A 的格式转换主用本脚本，与 `doc2text` 互相衔接

## 自检清单

- [ ] 未对任何 `.pdf/.docx/.doc/.xlsx` 执行过 Read？
- [ ] 转换产物有实质内容后再读取/入库？
- [ ] 扫描件走了 OCR 而非硬读？
- [ ] 非入库用途的产物没有遗留在 vault？