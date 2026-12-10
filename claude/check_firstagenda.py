#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第一议题/领导讲话稿 AI 味与合规取证脚本。

用法：
    python3 .claude/check_firstagenda.py <文件.md>

设计原则与 gongzhonghao-tuiwen/scripts/aigc_detect.py 一致：
脚本只取证、不裁决。2026-12-10 起按 schema/8.writing-freedom.md 分四级：
HARD = 数据/政治/引文/部署/交付；SOFT/INFO = 风格与结构，只提示不判错。

信号来源：schema/4a.pattern-first-agenda.md v2.0 自检清单、
schema/4.writing-guide.md §三-A 去AI味语言规范、schema/8 写作硬软分层。
"""
import re
import sys
from pathlib import Path

# 现任党和国家领导人姓名（第一议题稿通篇不应出现，定位评价须无归属化入；
# 若命中，核稿人需确认是否为引语原文等合法例外）
LEADER_NAMES = ["李强", "赵乐际", "王沪宁", "蔡奇", "丁薛祥", "李希", "韩正"]

# 禁用/慎用句式词表：(信号名, 正则)
BANNED_PATTERNS = [
    ("机械宣示·判断立起来", r"立起来|一端连着"),
    ("导览式短过渡", r"先看[^。]{0,12}[。；]|再看[^。]{0,12}[。；]"),
    ("这个+抽象名词", r"这个(?:办学方位|战略定力|根本任务|总任务|总要求|方向|判断|命题|抓手|布局|体系|目标|定位|问题)"),
    ("口语指代", r"这件事|弄清楚"),
    ("主观措辞", r"我觉得|我认为"),
    # 标准官方结语“让我们更加紧密地团结在以习近平同志为核心的党中央周围”单列，不算套话
    ("升华套话", r"让我们(?!更加紧密地团结)|必将|终将|值得注意的是|不难发现|说到底|归根到底|本质上|某种意义上"),
    ("AI高频连接", r"在[^。]{0,10}的背景下"),
]

# 学者直接引语模式（第一议题稿学者观点只能化用，不得指名加引号引述）
SCHOLAR_QUOTE = re.compile(r"(?:教授|院士|研究员|学者|专家)[^。]{0,8}(?:指出|认为|表示|强调|谈到|说道)")

# 部署性弱信号
DEPT_PATTERN = re.compile(r"党委办公室|纪委(?:、|，|和)?|监察专员办公室|党委组织部|党委宣传部|教务处|科研处|马克思主义学院|学生工作处|人事处|各学院|各二级单位")
TIME_NODE = re.compile(r"\d{4}年\d{1,2}月底|\d{1,2}月底前|年内(?:实现|完成|做到)")
PERCENT = re.compile(r"\d+(?:\.\d+)?%|\d+(?:\.\d+)?个百分点")
LIST_WORDS = re.compile(r"一是|二是|三是|四是|五是")

# 段首冒号提示句：非标题、非列表、非引用块、非加粗元数据的行，段首 20 字内出现冒号
COLON_LINE = re.compile(r"^[^#\-\s>【|｜*][^：:]{0,20}[：:]")

# 标准官方结语（信息项，不计为问题）
STANDARD_CLOSING = re.compile(r"让我们更加紧密地团结[^。]*")


def split_body(text: str) -> str:
    """去 frontmatter；若有起草说明/自检等内部章节，只取公文正文。"""
    if text.startswith("---"):
        m = re.search(r"\n---\s*\n", text[3:])
        if m:
            text = text[3 + m.end():]
    for marker in ("## 起草说明", "## 自检", "## 附"):
        idx = text.find(marker)
        if idx != -1:
            text = text[:idx]
    return text


def evidence(lines, pattern, limit=5):
    """返回命中处上下文（命中词前后各取 12 字），最多 limit 条。"""
    out = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        for m in re.finditer(pattern, s):
            a, b = max(0, m.start() - 12), min(len(s), m.end() + 12)
            out.append(("…" if a else "") + s[a:b] + ("…" if b < len(s) else ""))
            if len(out) >= limit:
                return out
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: python3 .claude/check_firstagenda.py <文件.md>")
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    body = split_body(text)
    lines = [ln for ln in body.split("\n") if ln.strip()]
    hanzi = len(re.findall(r"[一-鿿]", body))

    print(f"# 第一议题取证报告：{path.name}")
    print(f"正文汉字 {hanzi} 个，有效行 {len(lines)} 行\n")

    # A. 称谓与政治规范
    print("## A. 称谓与政治规范 [HARD]")
    bare_ctx = []
    for m in re.finditer("总书记", body):
        if body[max(0, m.start() - 3):m.start()] != "习近平":
            a, b = max(0, m.start() - 12), min(len(body), m.end() + 12)
            bare_ctx.append(body[a:b].replace("\n", " "))
    print(f"裸称“总书记”（应为 0）: {len(bare_ctx)}")
    for h in bare_ctx[:5]:
        print(f"  - …{h}…")
    for name in LEADER_NAMES:
        hits = evidence(lines, name, limit=3)
        if hits:
            print(f"出现其他现任领导人姓名“{name}” {body.count(name)} 处（须确认是否引语原文）:")
            for h in hits:
                print(f"  - {h}")
    print()

    # B. 标点
    print("## B. 标点 [导出 docx 前 HARD / md 草稿 SOFT]")
    dash_lines = [ln.strip()[:40] for ln in lines if "—" in ln]
    print(f"破折号/连接号行: {len(dash_lines)}（官方文件名年份区间属合法例外，须逐行确认）")
    for h in dash_lines[:5]:
        print(f"  - {h}")
    print(f"箭头 →: {body.count('→')}（应为 0）")
    ascii_d, ascii_s = body.count('"'), body.count("'")
    print(f"ASCII 半角引号: 双 {ascii_d} 单 {ascii_s}（均应为 0）")
    ld, rd = body.count("“"), body.count("”")
    ls, rs = body.count("‘"), body.count("’")
    print(f"全角引号配对: 双 {ld}/{rd}{' 配对' if ld == rd else ' 不配对！'}，"
          f"单 {ls}/{rs}{' 配对' if ls == rs else ' 不配对！'}")
    # 会议称呼（如“同志们：”，全行不超过 8 字）属程序语言，不计为提示句
    colon_hits = [ln.strip() for ln in lines
                  if COLON_LINE.match(ln.strip()) and len(ln.strip()) > 8]
    print(f"段首冒号提示句: {len(colon_hits)}（引语前冒号应改逗号；会议称呼已排除）")
    for h in colon_hits[:5]:
        print(f"  - {h[:40]}")
    print()

    # C. AI 腔句式
    print("## C. AI 腔句式 [SOFT]")
    for label, pat in BANNED_PATTERNS:
        hits = evidence(lines, pat)
        cnt = len(re.findall(pat, body))
        flag = "✓" if cnt == 0 else "·"
        print(f"{flag} {label}: {cnt} 处")
        for h in hits:
            print(f"    - {h}")
    closing = re.findall(STANDARD_CLOSING, body)
    if closing:
        print(f"ℹ 标准官方结语 {len(closing)} 处（“让我们更加紧密地团结……”，固定表述不计为套话）")
    print()

    # D. 讲话体结构与引语纪律
    print("## D. 结构与引语纪律 [引文 HARD / 结构 INFO]")
    # 去掉 Markdown 前缀再数中文标题，避免 ## 一、和 ### （一）漏计
    plain_lines = [re.sub(r"^\s*#{1,6}\s*", "", ln) for ln in body.split("\n")]
    h1 = sum(1 for ln in plain_lines if re.match(r"^[一二三四五六七八九十]+、", ln))
    h2 = sum(1 for ln in plain_lines if re.match(r"^（[一二三四五六七八九十]+）", ln))
    h3 = sum(1 for ln in plain_lines if re.match(r"^\d+[．.]\D", ln))
    md_h3 = len(re.findall(r"^### (?!（)", body, re.M))
    print(f"一级标题: {h1}；二级标题: {h2}（可用，层级由内容决定）")
    print(f"三级标题（数字型）: {h3}；Markdown ### 另行计数: {md_h3}（通常0；若用须为实质判断）")
    scholar = evidence(lines, SCHOLAR_QUOTE.pattern)
    print(f"学者指名直接引语模式: {len(re.findall(SCHOLAR_QUOTE, body))} 处（学者观点只能化用）")
    for h in scholar:
        print(f"  - {h}")
    print()

    # E. 部署性弱信号（铁律第 4 条：讲话不部署具体工作）
    print("## E. 部署性弱信号 [第一议题 HARD]")
    dept_hits = evidence(lines, DEPT_PATTERN.pattern)
    print(f"责任部门名出现: {len(re.findall(DEPT_PATTERN, body))} 处")
    for h in dept_hits[:5]:
        print(f"  - {h}")
    time_hits = evidence(lines, TIME_NODE.pattern)
    print(f"时间节点（X月底前/年内完成）: {len(re.findall(TIME_NODE, body))} 处")
    for h in time_hits[:5]:
        print(f"  - {h}")
    pct = re.findall(PERCENT, body)
    print(f"百分比/百分点: {len(pct)} 处 {pct[:5] if pct else ''}")
    list_cnt = len(re.findall(LIST_WORDS, body))
    print(f"一是/二是清单词: {list_cnt} 处（分析性枚举可用；若后接责任部门/时间节点/指标，才按部署信号处理）")
    print()

    print("## 结论")
    print("HARD：A（称谓/政治）、D 引文、E 部署越界；B 标点在导出 docx 前为 HARD。")
    print("SOFT/INFO：C（AI 腔）、一级/二级标题、标点/句长等风格项，只提示不判错。")
    print("引语原文照录、官方文件名内符号、主持词程序语言属合法例外，不计为问题。")


if __name__ == "__main__":
    main()
