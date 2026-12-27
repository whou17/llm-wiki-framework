#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第一议题/领导讲话稿底线取证脚本。

用法：
    python3 .claude/check_firstagenda.py <文件.md>

按 schema/8.writing-freedom.md（2026-12-16 起）：
只对写作底线取证，不判结构、不判语言风格。
  A 称谓与政治规范 [HARD]
  B 引文纪律（学者直接引语）[HARD]
  C 体裁特有底线：第一议题不部署 [HARD]
  D 交付标点（导出 docx 前检查）[交付]

结构、标题层级、句式、AI 腔、破折号、冒号等一律不作判据，本脚本不再统计。
"""
import re
import sys
from pathlib import Path

# 现任党和国家领导人姓名（第一议题稿通篇不应出现；若命中须确认是否为合法例外）
LEADER_NAMES = ["李强", "赵乐际", "王沪宁", "蔡奇", "丁薛祥", "李希", "韩正"]

# 学者直接引语模式（第一议题稿学者观点只能化用，不得指名加引号引述）
SCHOLAR_QUOTE = re.compile(r"(?:教授|院士|研究员|学者|专家)[^。]{0,8}(?:指出|认为|表示|强调|谈到|说道)")

# 部署性弱信号（第一议题特有底线：正文不出现责任单位/时间节点/量化指标/项目清单）
DEPT_PATTERN = re.compile(r"党委办公室|纪委(?:、|，|和)?|监察专员办公室|党委组织部|党委宣传部|教务处|科研处|马克思主义学院|学生工作处|人事处|各学院|各二级单位")
TIME_NODE = re.compile(r"\d{4}年\d{1,2}月底|\d{1,2}月底前|年内(?:实现|完成|做到)")
PERCENT = re.compile(r"\d+(?:\.\d+)?%|\d+(?:\.\d+)?个百分点")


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

    print(f"# 第一议题底线取证报告：{path.name}\n")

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
            print(f"出现其他现任领导人姓名“{name}” {body.count(name)} 处（须确认是否引语原文等合法例外）:")
            for h in hits:
                print(f"  - {h}")
    print()

    # B. 引文纪律
    print("## B. 引文纪律 [HARD]")
    scholar = evidence(lines, SCHOLAR_QUOTE.pattern)
    print(f"学者指名直接引语模式: {len(re.findall(SCHOLAR_QUOTE, body))} 处（第一议题引语主源应为领导人讲话，学者观点只能化用）")
    for h in scholar:
        print(f"  - {h}")
    print()

    # C. 第一议题特有底线：不部署
    print("## C. 第一议题特有底线：不部署具体工作 [HARD]")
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
    print()

    # D. 交付标点（导出 docx 前）
    print("## D. 交付标点（导出 docx 前检查）")
    ascii_d, ascii_s = body.count('"'), body.count("'")
    print(f"ASCII 半角引号: 双 {ascii_d} 单 {ascii_s}（导出 docx 前应清零）")
    ld, rd = body.count("“"), body.count("”")
    ls, rs = body.count("‘"), body.count("’")
    print(f"全角引号配对: 双 {ld}/{rd}{' 配对' if ld == rd else ' 不配对！'}，"
          f"单 {ls}/{rs}{' 配对' if ls == rs else ' 不配对！'}")
    print()

    print("## 结论")
    print("HARD：A 称谓/政治、B 引文纪律、C 第一议题不部署；D 为导出 docx 前交付检查。")
    print("引语原文照录、官方文件名内符号、主持词程序语言等属合法例外，须结合语境确认。")
    print("结构、标题、语言风格不作取证、不作判错（见 schema/8）。")


if __name__ == "__main__":
    main()
