#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写作规则硬软分层审计器（2026-12-10）

用途：扫描 .claude/CLAUDE.md、schema/*.md、skills/agents 中的严重度标记，
找出"疑似把风格规则标成 HARD LIMIT / CRITICAL"的候选，供人工裁定。

设计原则（见 schema/8.writing-freedom.md）：
- HARD 只应包含数据/政治/来源/交付；
- 结构/标题/句式/修辞/篇幅/个人语言偏好应为 IMPORTANT/GUIDELINE；
- 本脚本只列候选，不修改文件、不裁决。

用法：
    python3 .claude/rule_audit.py
    python3 .claude/rule_audit.py --json /tmp/rule-audit.json
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 扫描范围
TARGETS = [
    ROOT / '.claude' / 'CLAUDE.md',
    *sorted((ROOT / 'schema').glob('*.md')),
    *sorted((ROOT / '.claude' / 'skills').glob('*/SKILL.md')),
    *sorted((ROOT / '.claude' / 'agents').glob('*.md')),
]

# 权威分级文件本身不参与"误标"扫描
EXCLUDE = {ROOT / 'schema' / '8.writing-freedom.md'}

# 风格关键词
STYLE_WORDS = [
    '结构', '标题', '段式', '段首', '句式', '修辞', '篇幅', '字数',
    '表格', '破折号', '箭头', '冒号', '一是二是', '三级标题',
    '文风', '节奏', '意象', '排比', '开头', '结尾', '语言风格',
    '典型表述', '领起词', '段序', '体例',
]

# 保护创作自由的否定式规则：命中这些词时，视为"保护自由"，不算误标
FREEDOM_PATTERNS = [
    r'禁止照搬', r'不得照搬', r'不规定', r'不以.*判据', r'不复刻',
    r'不得因画像', r'不参与结构', r'可偏离', r'默认', r'可选',
    r'不新增语言风格', r'用画像规定材料格式',
]

# 真硬内容：命中这些词时，即使带风格词也按"数据/政治/来源/交付"放行
HARD_CONTENT_RE = re.compile(
    r'制度定位|政策表述|原文照录|习近平总书记|引文|数据|来源|无源|标签|source|'
    r'政治|学习对象|不部署|部署|交付|docx|输出格式'
)

# 元规则/历史记录：不参与误标扫描
SKIP_RE = re.compile(r'写作规则分|只有数据/政治|见 schema/8|更新日志|变更记录|^\| 2026-')

SEVERITY_RE = re.compile(r'`?(HARD LIMIT|HARD|CRITICAL|IMPORTANT|GUIDELINE)`?')
STYLE_RE = re.compile('|'.join(STYLE_WORDS))
FREEDOM_RE = re.compile('|'.join(FREEDOM_PATTERNS))


def scan_file(path: Path):
    hits = []
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except UnicodeDecodeError:
        return hits
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            continue
        if SKIP_RE.search(s):
            continue
        m = SEVERITY_RE.search(s)
        if not m:
            continue
        sev = m.group(1)
        if sev not in ('HARD LIMIT', 'HARD', 'CRITICAL'):
            continue
        if not STYLE_RE.search(s):
            continue
        # 真硬内容（制度/政治/来源/交付）优先放行
        if HARD_CONTENT_RE.search(s) and not FREEDOM_RE.search(s):
            continue
        freedom = bool(FREEDOM_RE.search(s))
        hits.append({
            'file': str(path.relative_to(ROOT)),
            'line': i,
            'severity': sev,
            'freedom_guard': freedom,
            'text': s[:220],
        })
    return hits


def normalize_line(s: str) -> str:
    """去掉严重度标记、markdown 符号与空白，用于比对同一句规则。"""
    s = re.sub(r'`(HARD LIMIT|HARD|CRITICAL|IMPORTANT|GUIDELINE)`', '', s)
    s = re.sub(r'[`*_>#\-|]', '', s)
    s = re.sub(r'\s+', '', s)
    return s


DUP_TARGETS = [
    ROOT / '.claude' / 'CLAUDE.md',
    *sorted((ROOT / 'schema').glob('4*.md')),
    ROOT / 'schema' / '5.persona-guide.md',
    ROOT / 'schema' / '6.lint-guide.md',
    ROOT / 'schema' / '7.acceptance-cases.md',
    ROOT / 'schema' / '8.writing-freedom.md',
    *[ROOT / '.claude' / 'skills' / n / 'SKILL.md'
      for n in ('chinese-official-drafting', 'gongzhonghao-tuiwen',
                'proofread-chinese', 'docx-gongwen-formatter',
                'persona-evolution', 'qlnu-news-archive', 'vault-compact')],
]


def dup_scan(threshold: int = 44):
    """找出跨文件重复的规则句（同一句在两个及以上文件各写一遍）。"""
    seen = {}
    for p in DUP_TARGETS:
        if not p.exists():
            continue
        try:
            lines = p.read_text(encoding='utf-8').splitlines()
        except UnicodeDecodeError:
            continue
        per_file = set()
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if len(s) < threshold:
                continue
            if s.startswith(('|', '```', '- `', 'tags:', 'python', 'from ', 'import ')):
                continue
            if SKIP_RE.search(s):
                continue
            if len(re.findall(r'[一-鿿]', s)) < 12:
                continue
            key = normalize_line(s)
            if len(key) < 32 or key in per_file:
                continue
            per_file.add(key)
            seen.setdefault(key, []).append((str(p.relative_to(ROOT)), i, s[:100]))
    return {k: v for k, v in seen.items() if len(v) >= 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', metavar='PATH', help='输出 JSON 路径')
    ap.add_argument('--dup', action='store_true', help='查跨文件重复的规则句')
    args = ap.parse_args()

    if args.dup:
        dups = dup_scan()
        print('=' * 78)
        print('重复规则句审计（一条规则只写一处）')
        print('=' * 78)
        print(f'跨文件重复句：{len(dups)} 组')
        print()
        for k, locs in sorted(dups.items(), key=lambda x: -len(x[1])):
            print(f'【{len(locs)} 处】{locs[0][2]}')
            for (f, ln, _) in locs[1:]:
                print(f'    {f}:{ln}')
            print()
        if args.json:
            Path(args.json).write_text(
                json.dumps({'duplicates': [
                    {'text': v[0][2], 'locations': [f'{f}:{ln}' for f, ln, _ in v]}
                    for v in dups.values()
                ]}, ensure_ascii=False, indent=2),
                encoding='utf-8')
            print(f'JSON 已写入 {args.json}')
        return

    all_hits = []
    scanned = 0
    for p in TARGETS:
        if not p.exists() or p in EXCLUDE:
            continue
        scanned += 1
        all_hits.extend(scan_file(p))

    suspects = [h for h in all_hits if not h['freedom_guard']]
    guards = [h for h in all_hits if h['freedom_guard']]

    print('=' * 78)
    print('写作规则硬软分层审计（schema/8）')
    print('=' * 78)
    print(f'扫描文件 {scanned} 个；命中严重度+风格词 {len(all_hits)} 条')
    print(f'  保护自由类（否定式/默认/可选）：{len(guards)} 条，不计为误标')
    print(f'  疑似误标（需人工裁定）：{len(suspects)} 条')
    print()

    if suspects:
        print('【疑似误标】风格规则被标为 HARD/CRITICAL')
        print('-' * 78)
        for h in suspects:
            print(f"{h['file']}:{h['line']}  [{h['severity']}]")
            print(f"  {h['text']}")
        print()
    else:
        print('✓ 未发现疑似误标。')
        print()

    if guards:
        print('【保护自由类】以下命中风格词，但属"禁止照搬/不规定/默认/可选"，不计误标')
        print('-' * 78)
        for h in guards:
            print(f"{h['file']}:{h['line']}  [{h['severity']}]  {h['text'][:160]}")
        print()

    if args.json:
        Path(args.json).write_text(
            json.dumps({'suspects': suspects, 'freedom_guards': guards},
                       ensure_ascii=False, indent=2),
            encoding='utf-8')
        print(f'JSON 已写入 {args.json}')


if __name__ == '__main__':
    main()
