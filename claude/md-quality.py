#!/usr/bin/env python3
"""md-quality.py — 制度/抓取/PDF md 质量治理工具

子命令:
  audit   审计：扫描文件，输出质量信号、等级、来源类型
  fix     安全清洗：只做确定性变换，不重排正文（默认 dry-run）
  reflow  PDF 派生件重排：处理分页、孤立标点、文号/日期错位（默认 dry-run）
  gate    入库闸门：A/B 放行，C 需重排/回源，D 拒收
  ledger  查看质量账本

用法示例:
  python3 .claude/md-quality.py audit --scope raw/policy --json .claude/reports/policy-audit.json
  python3 .claude/md-quality.py fix --scope raw/policy            # dry-run
  python3 .claude/md-quality.py fix --scope raw/policy --apply    # 写入
  python3 .claude/md-quality.py reflow --scope raw/policy --apply
  python3 .claude/md-quality.py gate raw/policy/xxx.md

约定:
  - 默认 dry-run，只有 --apply 才写文件
  - 写前自动备份到 /tmp/md-quality-backup/<时间戳>/，git 仍是总回滚
  - 每次删除/替换都记入 .claude/md-quality-ledger.json
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
LEDGER_PATH = VAULT / ".claude" / "md-quality-ledger.json"
REPORT_DIR = VAULT / ".claude" / "reports"
BACKUP_ROOT = Path("/tmp/md-quality-backup")

CJK = "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
CJK_RE = re.compile(f"[{CJK}]")
PUA_RE = re.compile(r"[\ue000-\uf8ff]")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
HTML_TAG_RE = re.compile(r"</?([a-zA-Z][a-zA-Z0-9]*)(?:\s[^<>]*)?>")
ENTITY_RE = re.compile(r"&(?:[a-zA-Z][a-zA-Z0-9]+|#\d+|#x[0-9a-fA-F]+);")
BASE64_IMG_RE = re.compile(r"!\[[^\]]*\]\(\s*data:image/[^)]*\)", re.I)
DATA_IMAGE_RE = re.compile(r"data:image/", re.I)
MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
PAGE_MARK_RE = re.compile(r"^\s*(?:##|#)?\s*页面\s*\d+\s*$", re.M)
PAGE_COMMENT_RE = re.compile(r"<!--\s*(?:page|第)\s*\d+\s*(?:页)?\s*-->", re.I)
PAGE_MARK_LINE_RE = re.compile(r"^\s*(?:##|#)?\s*页面\s*\d+\s*$")
PAGE_COMMENT_LINE_RE = re.compile(r"^\s*<!--\s*(?:page|第)\s*\d+\s*(?:页)?\s*-->\s*$", re.I)
PAGE_NUM_LINE_RE = re.compile(r"^\s*(?:—|--|-)\s*[\d０-９]{1,4}\s*(?:—|--|-)\s*$")
PAGE_NUM_ALT_RE = re.compile(r"^\s*—\s*—\s*[\d０-９]{1,4}\s*$")
INLINE_PAGE_NUM_RE = re.compile(r"[—–]\s*[\d０-９]{1,4}\s*[—–]")
INLINE_PAGE_NUM_ALT_RE = re.compile(r"[—–]\s*[—–]\s*[\d０-９]{1,4}\s*")
CJK_SPACE_RE = re.compile(rf"[{CJK}][ \t]+[{CJK}]")

KNOWN_TAGS = {
    "div", "span", "p", "br", "a", "table", "tr", "td", "th", "tbody",
    "thead", "tfoot", "img", "strong", "b", "i", "u", "ul", "ol", "li",
    "font", "center", "h1", "h2", "h3", "h4", "h5", "h6", "section",
    "article", "nav", "header", "footer", "style", "script", "iframe",
    "pre", "code", "blockquote", "hr", "sup", "sub", "em",
    "audio", "video", "source", "embed", "object", "param", "svg", "path",
    "rect", "circle", "g", "defs", "use", "figure", "figcaption", "label",
    "input", "button", "form", "textarea", "select", "option", "noscript",
    "link", "meta", "title", "html", "body", "head", "wbr", "time",
}

META_KEYS = {
    "信息名称", "信息索引", "生成日期", "发文机构", "发文字号", "信息类别",
    "内容概述", "发文机关", "成文日期", "发布日期", "标题", "主题分类",
    "公开日期", "公开时限", "公开范围", "文字号", "文号", "来源",
}

STRONG_BOILERPLATE = [
    r"^点击右上角.*$", r"^选择在浏览器中打开$", r"^扫一扫分享.*$",
    r"^扫一扫.*$", r"^扫描分享$", r"^扫码分享$", r"^【责任编辑.*】$",
    r"^责任编辑[:：].*$", r"^版权所有[:：].*$", r"^Copyright.*",
    r"^制作单位[:：].*$", r"^分享到.*$", r"^分享[:：].*$",
    r"^官方微博.*$", r"^官方微信.*$", r"^客户端下载.*$", r"^下载客户端.*$",
    r"^扫码.*$", r"^微信扫一扫.*$",
    r"^继续滑动看下一个$", r"^向上滑动看下一个$", r"^阅读原文$",
    r"^知道了$", r"^使用小程序$", r"^在小说阅读器读本章$",
    r"^在看$", r"^点赞$",
    # 政府网站打印页顶部导航 chrome
    r"^欢迎您来到.*$", r"^.*(?:加[⼊入]收藏|设为[⾸首][⻚页]|无障碍浏览|进[⼊入][⻓长]者模式).*$",
    r"^请.*关键词搜索$", r"^[⾸首][⻚页]\s*概况.*$", r"^概况动态公开服务互动专题$",
    r"^当前位置[:：].*$", r"^Languages.*$", r"^首页$", r"^科技资讯$", r"^>$",
    r"^发布日期[:：].*$", r"^浏览次数[:：].*$", r"^索引号[:：].*$",
    r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s*$",
    r"^【打印本页】.*$", r"^【关闭窗口】.*$", r"^版权所有.*$",
    r"^共产党员网版权所有.*$", r"^.*京ICP备.*$", r"^【我要纠错】$",
    r"^服务邮箱.*$", r"^互联网新闻信息服务许可证.*$", r"^信息网络传播视听节目许可证.*$",
    r"^人民网版权所有.*$", r"^违法和不良信息举报电话.*$",
    r"^中央和国家机关创建模范机关$", r"^重温马克思主义经典$",
    r"^微信“扫一扫”添加.*$", r"^人民日报社概况.*$",
    r"^.*报社招聘.*$", r"^.*广告服务.*$", r"^.*供稿服务.*$",
    r"^主办单位.*$", r"^联系电话.*$", r"^政府网站标识码.*$",
    r"^【打印本页】$", r"^【关闭窗口】$",
]

WECHAT_TAIL = {
    "继续滑动看下一个", "向上滑动看下一个", "阅读原文", "知道了",
    "微信扫一扫", "使用小程序", "在看", "点赞", "分享",
}

DATA_URI_LINE_RE = re.compile(r"^!\[[^\]]*\]\(\s*data:image/.*$", re.M)
WECHAT_IMG_RE = re.compile(r"^!\[[^\]]*\]\(\s*https?://mmbiz\.qpic\.cn/.*$", re.I | re.M)
PRINT_HEADER_RE = re.compile(r"^\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}\s+.*$")
DECOR_IMG_RE = re.compile(
    r"!\[[^\]]*\]\((?:[^)]*(?:banner|logo|icon|share|wx_fmt=gif|mmbiz\.qpic\.cn)[^)]*)\)",
    re.I,
)
PRINT_HEADER_SUFFIX_RE = re.compile(r"^.*政府门户网站.*\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}.*$")
PRINT_FOOTER_SUFFIX_RE = re.compile(r"\s*https?://[^\s]+\s+(?:第)?\d+/\d+\s*页?\s*$")
TAIL_CHROME_RE = re.compile(
    r"(?:扫一扫分享本页|扫一扫分享|责任编辑[:：]|网站声明|网站地图|联系我们|"
    r"【打印本页】|【关闭窗口】|主办单位|鲁ICP备|鲁公网安备|政府网站标识码)"
)
RADICAL_RE = re.compile(r"[\u2e80-\u2eff\u2f00-\u2fdf\uf900-\ufaff]")

# CJK 部首补充区里 NFKC 不映射、但在 OCR/网页打印中常被当作整字使用的几个字符
CJK_RADICAL_FIX = {
    "⺠": "民",
    "⻅": "见",
    "⻓": "长",
    "⻔": "门",
    "⻚": "页",
    "⻛": "风",
    "⻜": "飞",
    "⻠": "吃",
    "⻢": "马",
    "⻥": "鱼",
    "⻦": "鸟",
    "⻨": "麦",
    "⻩": "黄",
    "⻮": "齿",
    "⻰": "龙",
    "⻘": "青",
    "⻬": "齐",
    "⻣": "骨",
    "⻆": "角",
    "⻝": "食",
    "⻄": "西",
}


def normalize_radical_char(ch: str) -> str:
    nk = unicodedata.normalize("NFKC", ch)
    if nk != ch:
        return nk
    return CJK_RADICAL_FIX.get(ch, ch)

WEAK_BOILERPLATE = [
    r"^阅读下一篇.*$", r"^上一篇[:：].*$", r"^下一篇[:：].*$",
    r"^相关阅读$", r"^相关文章$", r"^延伸阅读$", r"^推荐阅读$",
    r"^来源[:：].*责任编辑.*$", r"^部门解读.*$", r"^相关稿件$", r"^.*答记者问.*$",
    r"^人民日报评论员.*$", r"^学习路上$", r"^习近平系列重要讲话数据库$",
    r"^中央文件$", r"^学习贯彻十九届六中全会精神$", r"^习近平总书记领导“十四五”规划编制$",
]

LINK_ONLY_RE = re.compile(r"^\s*(?:[-*]\s*)?\[[^\]]+\]\([^)]+\)\s*$")
BREADCRUMB_RE = re.compile(r"\\[<>]|col/col|breadcrumb|当前位置", re.I)

HEADING_PATTERNS = [
    r"^[一二三四五六七八九十百]+、",
    r"^（[一二三四五六七八九十百]+）",
    r"^第[一二三四五六七八九十百]+[章条节]",
]


def read_text(path: Path):
    """返回 (text, invalid_utf8, had_bom)。"""
    data = path.read_bytes()
    had_bom = data.startswith(b"\xef\xbb\xbf")
    try:
        text = data.decode("utf-8-sig")
        invalid = False
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
        invalid = True
    return text, invalid, had_bom


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel_to_vault(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(VAULT.resolve()))
    except ValueError:
        # vault 外路径不能返回绝对路径：BACKUP_ROOT / 绝对路径 会指回原文件，
        # 触发 SameFileError。收进 _external/ 下，保留文件名。
        return str(Path("_external") / path.name)


def fw_digits_letters(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if 0xFF10 <= o <= 0xFF19:
            out.append(chr(o - 0xFF10 + ord("0")))
        elif 0xFF21 <= o <= 0xFF3A:
            out.append(chr(o - 0xFF21 + ord("A")))
        elif 0xFF41 <= o <= 0xFF5A:
            out.append(chr(o - 0xFF41 + ord("a")))
        else:
            out.append(ch)
    return "".join(out)


def strip_tags(s: str) -> str:
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</(?:p|div|li|tr|h[1-6])>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).replace("\xa0", " ").strip()


def split_meta_cell(s: str):
    """把「发文字号： 教基厅〔2026〕2号」这类单格拆成 key/value。"""
    m = re.match(r"^([^：:]{2,12})[：:]\s*(.*)$", s)
    if m and m.group(1).strip() in META_KEYS:
        return [m.group(1).strip(), m.group(2).strip()]
    return [s]


def parse_html_rows(block: str):
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", block, re.S | re.I)
    out = []
    for row in rows:
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S | re.I)
        expanded = []
        for c in cells:
            expanded.extend(split_meta_cell(strip_tags(c)))
        out.append(expanded)
    return out


def is_meta_key(s: str) -> bool:
    return s.strip().rstrip("：:").strip() in META_KEYS


def meta_key(s: str) -> str:
    return s.strip().rstrip("：:").strip()


def html_tables_to_text(text: str, transforms: Counter) -> str:
    def repl(m):
        block = m.group(0)
        rows = parse_html_rows(block)
        if not rows:
            transforms["html_table_empty"] += 1
            return ""
        meta_keys_found = any(is_meta_key(c) for row in rows for c in row)
        if meta_keys_found:
            lines = []
            for row in rows:
                if len(row) == 2 and is_meta_key(row[0]):
                    lines.append(f"> {meta_key(row[0])}：{row[1].strip()}")
                else:
                    for j in range(0, len(row) - 1, 2):
                        k, v = meta_key(row[j]), row[j + 1].strip()
                        if is_meta_key(row[j]) and v:
                            lines.append(f"> {k}：{v}")
            transforms["html_metadata_table"] += 1
            return "\n".join(lines)

        # 通用表格转 GFM
        ncols = max((len(r) for r in rows), default=0)
        if ncols == 0:
            return ""
        rows = [r + [""] * (ncols - len(r)) for r in rows]
        escaped = [[c.replace("|", "\\|").replace("\n", " ") for c in r] for r in rows]
        lines = ["| " + " | ".join(escaped[0]) + " |",
                 "| " + " | ".join(["---"] * ncols) + " |"]
        for r in escaped[1:]:
            lines.append("| " + " | ".join(r) + " |")
        transforms["html_data_table"] += 1
        return "\n".join(lines)

    return re.sub(r"<table[^>]*>.*?</table>", repl, text, flags=re.S | re.I)


def strip_known_html(text: str, transforms: Counter, removed: Counter) -> str:
    # <a href> 保留为 markdown 链接
    def link_repl(m):
        href = html.unescape(m.group(1))
        inner = strip_tags(m.group(2))
        if inner:
            transforms["html_link"] += 1
            return f"[{inner}]({href})"
        return ""

    text = re.sub(
        r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        link_repl, text, flags=re.S | re.I,
    )
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</(?:p|div|li|tr|h[1-6])>", "\n", text, flags=re.I)

    def tag_repl(m):
        name = m.group(1).lower()
        if name in KNOWN_TAGS:
            transforms["html_tag"] += 1
            removed["html_tag"] += len(m.group(0))
            return ""
        return m.group(0)

    return HTML_TAG_RE.sub(tag_repl, text)


def decode_entities(text: str, transforms: Counter) -> str:
    def repl(m):
        transforms["html_entity"] += 1
        return html.unescape(m.group(0))

    text = ENTITY_RE.sub(repl, text)
    return text.replace("\xa0", " ")


def is_near_end(i: int, n: int) -> bool:
    if n <= 10:
        return True
    return i >= max(0, n - 40) or i >= int(n * 0.85)


def remove_boilerplate(text: str, transforms: Counter, removed: Counter) -> str:
    lines = text.split("\n")
    n = len(lines)
    out = []
    i = 0
    while i < n:
        line = lines[i]
        s = line.strip()

        # 浏览器打印页脚：只去掉行尾 URL + 页码，保留同行的正文
        mfoot = PRINT_FOOTER_SUFFIX_RE.search(s)
        if mfoot:
            line = line[:mfoot.start()].rstrip()
            s = line.strip()
            transforms["print_footer"] += 1
            removed["print_footer"] += len(mfoot.group(0))

        # 页脚 chrome 合并行：从“扫一扫分享/责任编辑/网站声明”起截断
        mchrome = TAIL_CHROME_RE.search(s)
        if mchrome:
            line = line[:mchrome.start()].rstrip()
            s = line.strip()
            transforms["tail_chrome"] += 1
            removed["tail_chrome"] += len(mchrome.group(0))

        if not s:
            out.append("")
            i += 1
            continue

        if PRINT_HEADER_RE.match(s) or PRINT_HEADER_SUFFIX_RE.match(s):
            transforms["print_header"] += 1
            removed["print_header"] += len(s)
            i += 1
            continue

        if any(re.match(p, s) for p in STRONG_BOILERPLATE):
            transforms["boilerplate"] += 1
            removed["boilerplate"] += len(s)
            i += 1
            continue

        if is_near_end(i, n) and any(re.match(p, s) for p in WEAK_BOILERPLATE):
            transforms["boilerplate"] += 1
            removed["boilerplate"] += len(s)
            i += 1
            # 连带删掉紧跟的纯链接行
            while i < n and (not lines[i].strip() or LINK_ONLY_RE.match(lines[i])):
                if lines[i].strip():
                    removed["nav_link"] += len(lines[i].strip())
                i += 1
            continue

        if is_near_end(i, n) and (s in {"相关阅读", "相关文章", "延伸阅读", "推荐阅读", "阅读下一篇"}) :
            transforms["boilerplate"] += 1
            removed["boilerplate"] += len(s)
            i += 1
            while i < n and (not lines[i].strip() or LINK_ONLY_RE.match(lines[i])):
                if lines[i].strip():
                    removed["nav_link"] += len(lines[i].strip())
                i += 1
            continue

        if BREADCRUMB_RE.search(s) and "|" in s:
            transforms["breadcrumb"] += 1
            removed["breadcrumb"] += len(s)
            i += 1
            # 紧跟的表分隔行
            if i < n and re.fullmatch(r"\s*\|(?:\s*[-:]+\s*\|)+\s*", lines[i]):
                i += 1
            continue

        # 微信尾部账号名：夹在“继续滑动看下一个”等平台文案之间的短名
        if is_near_end(i, n) and re.fullmatch(rf"[{CJK}]{{2,12}}", s):
            prev = next((lines[k].strip() for k in range(i - 1, -1, -1) if lines[k].strip()), "")
            nxt = next((lines[k].strip() for k in range(i + 1, n) if lines[k].strip()), "")
            if prev in WECHAT_TAIL or nxt in WECHAT_TAIL:
                transforms["boilerplate"] += 1
                removed["boilerplate"] += len(s)
                i += 1
                continue

        if PAGE_NUM_LINE_RE.match(s) or PAGE_NUM_ALT_RE.match(s):
            transforms["page_number"] += 1
            removed["page_number"] += len(s)
            i += 1
            continue

        out.append(line)
        i += 1
    return "\n".join(out)


PUNCT_MAP = {
    ",": "，", ":": "：", ";": "；", "!": "！", "?": "？",
    "(": "（", ")": "）", ".": "。",
}


def normalize_cjk_punctuation(text: str, transforms: Counter) -> str:
    """把中文语境里的半角标点转为全角；URL、数字小数点不动。"""
    rules = [
        (re.compile(rf"(?<=[{CJK}])[,;:!?](?=[{CJK}])"), PUNCT_MAP),
        (re.compile(rf"(?<=[{CJK}])\.(?=[{CJK}\s]|$)"), PUNCT_MAP),
        (re.compile(rf"(?<=[{CJK}])\((?=[{CJK}])"), PUNCT_MAP),
        (re.compile(rf"(?<=[{CJK}])\)(?=[{CJK}，。、；：！？])"), PUNCT_MAP),
        # 只含一个半角标点的整行（PDF 拆行产物）
        (re.compile(r"^([,.:;!?()])\s*$", re.M), PUNCT_MAP),
    ]
    for pat, m in rules:
        text, n = pat.subn(lambda match: m.get(match.group(0), match.group(0)), text)
        if n:
            transforms["cjk_punct"] += n
    return text


NAV_HOST_RE = re.compile(r"https?://[^)]*(?:news\.cn|xinhuanet\.com|gov\.cn)")


def strip_top_nav(text: str, transforms: Counter, removed: Counter) -> str:
    """删掉文首的新华网/政府网站导航块：纯链接行 >=3，或短标签 + >=3 链接。"""
    lines = text.split("\n")
    changed = False
    while True:
        start = next((i for i, l in enumerate(lines) if l.strip()), len(lines))
        if start >= len(lines):
            break
        # 跳过文首 H1，从标题后的正文开始找导航块
        if lines[start].lstrip().startswith("# "):
            start = next((i for i in range(start + 1, len(lines)) if lines[i].strip()), len(lines))
            if start >= len(lines):
                break
        # 情形一：文首连续纯链接
        i = start
        link_run = []
        while i < len(lines):
            s = lines[i].strip()
            if not s:
                i += 1
                continue
            if LINK_ONLY_RE.match(s):
                link_run.append(s)
                i += 1
                continue
            break
        if len(link_run) >= 3 and all(NAV_HOST_RE.search(x) for x in link_run):
            for k in range(start, i):
                if lines[k].strip():
                    removed["top_nav"] += len(lines[k].strip())
            transforms["top_nav"] += 1
            del lines[start:i]
            changed = True
            continue
        # 情形二：短标签 + 连续纯链接（如“地方频道”）
        label = lines[start].strip()
        j = start + 1
        link_run = []
        while j < len(lines):
            s = lines[j].strip()
            if not s:
                j += 1
                continue
            if LINK_ONLY_RE.match(s):
                link_run.append(s)
                j += 1
                continue
            break
        if (
            len(link_run) >= 3
            and all(NAV_HOST_RE.search(x) for x in link_run)
            and len(label) <= 20
            and not re.search(r"[。！？；：]", label)
            and not label.startswith("#")
        ):
            for k in range(start, j):
                if lines[k].strip():
                    removed["top_nav"] += len(lines[k].strip())
            transforms["top_nav"] += 1
            del lines[start:j]
            changed = True
            continue
        break
    return "\n".join(lines)


def normalize_quotes(text: str, transforms: Counter) -> str:
    def dq(m):
        transforms["quote"] += 1
        return "“" + m.group(1) + "”"

    def sq(m):
        transforms["quote"] += 1
        return "‘" + m.group(1) + "’"

    text = re.sub(rf'"([^"\n]*[{CJK}][^"\n]*)"', dq, text)
    text = re.sub(rf"'([^'\n]*[{CJK}][^'\n]*)'", sq, text)
    return text


def remove_cjk_spaces(text: str, transforms: Counter) -> str:
    pats = [
        (re.compile(rf"([{CJK}])[ \t]+([{CJK}])"), r"\1\2"),
        (re.compile(rf"([{CJK}])[ \t]+([，。：；！？、）》」』”’])"), r"\1\2"),
        (re.compile(rf"([{CJK}])[ \t]+([（《「『“‘])"), r"\1\2"),
        (re.compile(rf"([）》」』”’])[ \t]+([{CJK}])"), r"\1\2"),
        (re.compile(rf"([（《「『“‘])[ \t]+([{CJK}])"), r"\1\2"),
    ]
    for _ in range(4):
        before = text
        for pat, repl in pats:
            text, n = pat.subn(repl, text)
            if n:
                transforms["cjk_space"] += n
        if text == before:
            break
    return text


def cleanup_tables(text: str, transforms: Counter) -> str:
    lines = text.split("\n")
    out = []
    for line in lines:
        s = line.strip()
        if re.fullmatch(r"\|\s*(?:\|\s*)+", s):
            transforms["empty_table_row"] += 1
            continue
        if re.fullmatch(r"\|(?:\s*[-:]+\s*\|)+", s):
            prev = next((l.strip() for l in reversed(out) if l.strip()), "")
            if not prev.startswith("|"):
                transforms["stray_table_sep"] += 1
                continue
        out.append(line)

    # 表格前后补空行
    res = []
    for idx, line in enumerate(out):
        cur_table = line.lstrip().startswith("|")
        prev_table = bool(res) and res[-1].lstrip().startswith("|")
        if cur_table and res and not prev_table and res[-1].strip():
            res.append("")
        res.append(line)
        nxt = out[idx + 1] if idx + 1 < len(out) else ""
        if cur_table and nxt.strip() and not nxt.lstrip().startswith("|"):
            res.append("")
    return "\n".join(res)


def derive_title(path: Path) -> str:
    name = path.stem
    name = re.sub(r"^(党建|科研|育人|综合|财务)-\d+-无文号-", "", name)
    name = re.sub(r"^(党建|科研|育人|综合|财务)-\d+-[^ -]*-", "", name)
    name = re.sub(r"^[0-9]{4,}(?:年\d{1,2}月\d{1,2}日)?\s*", "", name)
    name = re.sub(r"^[0-9]+[—\-－.]\s*", "", name)
    name = re.sub(r"^上级制定的[—\-－]\s*", "", name)
    # 去掉文件名开头的文号（可能叠两三个）
    for _ in range(3):
        name = re.sub(r"^[一-鿿A-Za-z]*〔\d{4}〕\s*\d+\s*号\s*", "", name)
        name = re.sub(r"^[一-鿿A-Za-z]*（\d{4}）\s*\d+\s*号\s*", "", name)
        name = re.sub(r"^[—\-－]\s*", "", name)
    name = re.sub(r"[（(]主动公开[）)]\s*$", "", name)
    name = re.sub(
        r"^(?:山东省人民政府|山东省教育厅|教育部|国务院)\s+"
        r"(?:其他文件|政策文件|通知公告|高等教育综合改革|鲁教发)\s+",
        "", name,
    )
    name = re.sub(r"^受权发布丨", "", name)
    for suf in [
        " - 中华人民共和国教育部门户网站", " - 中华人民共和国教育部政府门户网站", " - 中华人民共和国科学技术部",
        " - 新华网", "-新华网", " - 人民网", " _中国政府网", " _共产党员网", "_中央有关文件",
        "_最新政策", "_国务院部门文件", "_滚动新闻", "_教育", "_教育部",
        " - 要闻信息-国家新闻出版署", " - 政策法规-集标数字资源网",
        " - 中央网络安全和信息化委员会办公室",
    ]:
        name = name.replace(suf, "")
    name = re.sub(r"^附件[0-9]+[：:]\s*", "", name)
    name = re.sub(r"^[0-9]+\.", "", name)
    # 文件名里带《》时，取书名内的正式标题
    m = re.search(r"《([^》]{4,})》", name)
    if m:
        name = m.group(1)
    name = name.strip()
    return name


def norm_for_match(s: str) -> str:
    return re.sub(r"[\W_]+", "", s)


def dedupe_h1(text: str, transforms: Counter) -> str:
    """只保留第一个 H1；重复的同名 H1 删除，不同名的降为 H2。"""
    lines = text.split("\n")
    h1_idx = [i for i, l in enumerate(lines) if l.startswith("# ") and not l.startswith("## ")]
    if len(h1_idx) <= 1:
        return text
    first_title = lines[h1_idx[0]][2:].strip()
    out = []
    seen = False
    for line in lines:
        if line.startswith("# ") and not line.startswith("## "):
            if not seen:
                seen = True
                out.append(line)
            else:
                title = line[2:].strip()
                if title == first_title:
                    transforms["h1_duplicate_dropped"] += 1
                else:
                    out.append("## " + title)
                    transforms["h1_demoted"] += 1
        else:
            out.append(line)
    return "\n".join(out)


def clean_h1_title(text: str, transforms: Counter) -> str:
    """H1 去掉文号前缀/下划线/（主动公开）后缀，文号留在正文或文件名。"""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("# ") and not line.startswith("## "):
            title = line[2:].strip()
            new = re.sub(r"^[一-鿿A-Za-z]*〔\d{4}〕\s*\d+\s*号\s*", "", title)
            new = re.sub(r"^[一-鿿A-Za-z]*（\d{4}）\s*\d+\s*号\s*", "", new)
            new = re.sub(r"^[—\-－_]\s*", "", new)
            new = re.sub(r"^受权发布丨\s*", "", new)
            new = re.sub(r"(?:-|—|_)?新华网$", "", new)
            new = re.sub(r"_中央网络安全和信息化委员会办公室$", "", new)
            new = re.sub(r"[（(][^（）()]*〔\d{4}〕[^（）()]*号[）)]\s*$", "", new)
            new = re.sub(r"[（(]主动公开[）)]\s*$", "", new)
            if new and new != title:
                lines[i] = "# " + new.strip()
                transforms["h1_title_clean"] += 1
            break
    return "\n".join(lines)


def dedupe_title_line(text: str, transforms: Counter) -> str:
    """删掉紧跟 H1 的重复标题行（受权发布丨...-新华网 之类）。"""
    lines = text.split("\n")
    h1 = next((l[2:].strip() for l in lines if l.startswith("# ")), "")
    if not h1:
        return text
    h1n = norm_for_match(h1)
    for i in range(1, min(len(lines), 8)):
        s = lines[i].strip()
        if not s or (s.startswith("#") and not s.startswith("## ")):
            continue
        if s.startswith("## "):
            s = s[3:].strip()
        t = re.sub(r"^受权发布丨", "", s)
        t = re.sub(r"(?:-|—|_)?新华网$", "", t).strip()
        if t and norm_for_match(t) == h1n and not re.search(r"[。！？；]", t):
            del lines[i]
            transforms["title_line_dedup"] += 1
            return "\n".join(lines)
    return text


def join_split_h1(text: str, path: Path, transforms: Counter) -> str:
    """把被 PDF 拆成多行的 H1 标题拼回一行（只拼与文件名标题前缀吻合的行）。"""
    lines = text.split("\n")
    h1i = next((i for i, l in enumerate(lines) if l.startswith("# ")), None)
    if h1i is None:
        return text
    title_norm = norm_for_match(derive_title(path))
    if not title_norm:
        return text
    cur = norm_for_match(lines[h1i][2:])
    j = h1i + 1
    while len(cur) < len(title_norm) and title_norm.startswith(cur) and j < len(lines):
        nxt = lines[j].strip()
        if nxt.startswith(">"):
            j += 1
            continue
        if not nxt or nxt.startswith("#") or nxt.startswith("|"):
            break
        nn = norm_for_match(nxt)
        if nn and title_norm.startswith(cur + nn):
            lines[h1i] = lines[h1i].rstrip() + nxt
            del lines[j]
            cur += nn
            transforms["h1_join"] += 1
            continue
        break
    return "\n".join(lines)


def ensure_h1(text: str, path: Path, transforms: Counter) -> str:
    lines = text.split("\n")
    first = next((l.strip() for l in lines if l.strip()), "")
    if first.startswith("# ") and not first.startswith("## "):
        return text

    if first.startswith("## ") and not PAGE_MARK_LINE_RE.match(first):
        idx = next(i for i, l in enumerate(lines) if l.strip())
        lines[idx] = "# " + first[3:].strip()
        transforms["h1_convert"] += 1
        return "\n".join(lines)

    title = derive_title(path)
    title_norm = norm_for_match(title)
    body_head = norm_for_match("\n".join(lines[:60]))
    title_usable = len(title) >= 4 and not title.startswith("W0") and title_norm in body_head

    if title_usable:
        first_idx = next((i for i, l in enumerate(lines) if l.strip()), 0)
        # 若正文里已有一行就是标题：首行就升格，非首行则把 H1 移到文首
        for idx, line in enumerate(lines[:60]):
            s = line.strip().strip("*# ")
            if not s or len(s) > 80:
                continue
            if norm_for_match(s) == title_norm and not re.search(r"[。！？；]", s):
                if idx == first_idx:
                    lines[idx] = "# " + s
                    transforms["h1_convert"] += 1
                else:
                    lines.insert(first_idx, "# " + title)
                    transforms["h1_add"] += 1
                return "\n".join(lines)

        lines.insert(first_idx, "# " + title)
        transforms["h1_add"] += 1
        return "\n".join(lines)

    # 文件名标题不可用时，首行本身就是标题则直接升格
    idx = next((i for i, l in enumerate(lines) if l.strip()), 0)
    first_line = lines[idx].strip()
    if (
        4 <= len(first_line) <= 80
        and CJK_RE.search(first_line)
        and not re.search(r"[。！？；]", first_line)
        and not first_line.startswith("|")
        and not first_line.startswith("[")
        and not first_line.startswith("- [")
        and not PAGE_MARK_LINE_RE.match(first_line)
        and not re.match(r"^(?:一、|（[一二三四五六七八九十百]+）|第[一二三四五六七八九十百]+[章条节])", first_line)
    ):
        lines[idx] = "# " + first_line.strip("*")
        transforms["h1_firstline"] += 1
        return "\n".join(lines)

    return text


def safe_fix_text(text: str, path: Path, do_h1: bool = True, do_cjk_space: bool = True):
    transforms = Counter()
    removed = Counter()

    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        transforms["crlf"] += 1

    text, n = CONTROL_RE.subn("", text)
    if n:
        transforms["control_char"] += n
        removed["control_char"] += n
    text, n = ZERO_WIDTH_RE.subn("", text)
    if n:
        transforms["zero_width"] += n
        removed["zero_width"] += n

    # PUA 图形字符无法确认原义，统一替换为中性占位并记账，供回源核对
    text, n = PUA_RE.subn("〔原符号〕", text)
    if n:
        transforms["pua_placeholder"] += n
        removed["pua_placeholder"] += n

    text, n = DATA_URI_LINE_RE.subn("", text)
    if n:
        transforms["base64_image"] += n
        removed["base64_image"] += n
    text, n = WECHAT_IMG_RE.subn("", text)
    if n:
        transforms["wechat_image"] += n
    text, n = DECOR_IMG_RE.subn("", text)
    if n:
        transforms["decor_image"] += n
        removed["wechat_image"] += n
    text, n = BASE64_IMG_RE.subn("", text)
    if n:
        transforms["base64_image"] += n
        removed["base64_image"] += n

    text = html_tables_to_text(text, transforms)
    text = strip_known_html(text, transforms, removed)
    text = decode_entities(text, transforms)

    # 康熙部首/兼容汉字 → 统一汉字（只动这两段，不 NFKC 全角标点）
    text, n = RADICAL_RE.subn(
        lambda m: normalize_radical_char(m.group(0)), text
    )
    if n:
        transforms["radical_variant"] += n
        removed["radical_variant"] += n

    text = remove_boilerplate(text, transforms, removed)
    text, n = re.subn(r"^#\s*\[[^\]]+\]\([^)]+\)\s*$", "", text, flags=re.M)
    if n:
        transforms["nav_h1"] += n
    text, n = re.subn(r"^#[ \t]*$", "", text, flags=re.M)
    if n:
        transforms["empty_h1"] += n
    text = strip_top_nav(text, transforms, removed)
    text, n = PAGE_NUM_LINE_RE.subn("", text)
    if n:
        transforms["page_number"] += n
    text, n = PAGE_NUM_ALT_RE.subn("", text)
    if n:
        transforms["page_number_alt"] += n
    text, n = INLINE_PAGE_NUM_RE.subn("", text)
    if n:
        transforms["inline_page_number"] += n
    text, n = INLINE_PAGE_NUM_ALT_RE.subn("", text)
    if n:
        transforms["inline_page_number_alt"] += n
    text, n = PAGE_COMMENT_RE.subn("", text)
    if n:
        transforms["page_comment"] += n

    before_fw = text
    text = fw_digits_letters(text)
    n_fw = sum(1 for a, b in zip(before_fw, text) if a != b)
    if n_fw:
        transforms["fullwidth_ascii"] += n_fw

    text = normalize_cjk_punctuation(text, transforms)
    text = normalize_quotes(text, transforms)
    if do_cjk_space:
        text = remove_cjk_spaces(text, transforms)
    text = cleanup_tables(text, transforms)

    # 行首缩进
    text = re.sub(r"^[ \t\u3000]+", "", text, flags=re.M)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(l.rstrip() for l in text.split("\n"))
    text = text.strip()

    if do_h1:
        text = ensure_h1(text, path, transforms)
        text = dedupe_h1(text, transforms)
        text = clean_h1_title(text, transforms)
        text = join_split_h1(text, path, transforms)
        text = dedupe_title_line(text, transforms)
    return text + "\n", transforms, removed


def detect_source_type(text: str) -> str:
    if PAGE_MARK_RE.search(text) or "<!-- page 1 -->" in text.lower() or "由 PDF 自动提取" in text:
        return "pdf"
    if re.search(r"<table|data:image|Copyright|版权所有|扫一扫", text, re.I):
        return "web"
    return "native"


def duplicate_line_ratio(lines):
    body = [l.strip() for l in lines if len(l.strip()) >= 15]
    if not body:
        return 0.0
    c = Counter(body)
    dup = sum(v - 1 for v in c.values() if v > 1)
    return dup / len(body)


def table_bad_rows(lines):
    bad = 0
    for l in lines:
        s = l.strip()
        if s.startswith("|"):
            if re.fullmatch(r"\|\s*(?:\|\s*)+", s):
                bad += 1
    return bad


def orphan_punct_ratio(lines):
    body = [l.strip() for l in lines if l.strip()]
    if not body:
        return 0.0
    orphan = sum(1 for l in body if re.fullmatch(r"[，。、；：！？,;:!?）】》”’]+", l))
    return orphan / len(body)


def scan_signals(text: str, path: Path, invalid_utf8=False, had_bom=False):
    lines = text.split("\n")
    sig = {
        "invalid_utf8": invalid_utf8,
        "bom": had_bom,
        "replacement": text.count("\ufffd"),
        "control": len(CONTROL_RE.findall(text)),
        "pua": len(PUA_RE.findall(text)),
        "radical_variants": len(RADICAL_RE.findall(text)),
        "zero_width": len(ZERO_WIDTH_RE.findall(text)),
        "html_tags": sum(1 for m in HTML_TAG_RE.finditer(text) if m.group(1).lower() in KNOWN_TAGS),
        "html_entities": len(ENTITY_RE.findall(text)),
        "base64": len(DATA_IMAGE_RE.findall(text)),
        "page_markers": len(PAGE_MARK_RE.findall(text)) + len(PAGE_COMMENT_RE.findall(text)),
        "page_numbers": len(PAGE_NUM_LINE_RE.findall(text)) + len(PAGE_NUM_ALT_RE.findall(text)),
        "boilerplate": sum(1 for l in lines if any(re.match(p, l.strip()) for p in STRONG_BOILERPLATE)),
        "cjk_space": len(CJK_SPACE_RE.findall(text)),
        "orphan_punct_ratio": round(orphan_punct_ratio(lines), 3),
        "duplicate_ratio": round(duplicate_line_ratio(lines), 3),
        "table_bad": table_bad_rows(lines),
        "has_h1": bool(re.search(r"^#\s+", text, re.M)),
        "half_quotes": len(re.findall(r'"[^"\n]{2,}"[，。]', text)),
        "fullwidth_digits": len(re.findall(r"[０-９]", text)),
        "fullwidth_spaces": len(re.findall(r"^[\u3000]+", text, re.M)),
        "trailing_spaces": sum(1 for l in lines if l.endswith((" ", "\t"))),
        "blank_runs": len(re.findall(r"\n{3,}", text)),
        "no_final_newline": bool(text and not text.endswith("\n")),
        "body_chars": len(re.sub(r"\s", "", text)),
        "lines": len(lines),
    }
    sig["source_type"] = detect_source_type(text)
    return sig


def grade_of(sig):
    fatal = (
        sig["invalid_utf8"] or sig["bom"] or sig["replacement"] > 0
        or sig["control"] > 0 or sig["pua"] > 0
        or sig["zero_width"] > 0 or sig["html_tags"] > 0 or sig["base64"] > 0
    )
    majors = [
        sig["page_markers"] > 0,
        sig["page_numbers"] > 2,
        sig["boilerplate"] > 1,
        sig["cjk_space"] > 10,
        sig["orphan_punct_ratio"] > 0.05,
        sig["duplicate_ratio"] > 0.08,
        sig["table_bad"] > 0,
        sig["radical_variants"] > 0,
    ]
    major = sum(majors)
    minor = sum([
        not sig["has_h1"],
        sig["half_quotes"] > 0,
        sig["fullwidth_digits"] > 0,
        sig["fullwidth_spaces"] > 0,
        sig["trailing_spaces"] > 0,
        sig["blank_runs"] > 0,
        sig["no_final_newline"],
    ])
    if fatal:
        return "D", major, minor
    # PDF 派生件只要还有分页/断行/空格爆炸，就必须走重排，不能算 B
    if (
        sig["source_type"] == "pdf"
        and (sig["page_markers"] > 0 or sig["orphan_punct_ratio"] > 0.05 or sig["cjk_space"] > 10)
    ):
        return "C", major, minor
    if major >= 3:
        return "C", major, minor
    if major >= 1 or minor >= 1:
        return "B", major, minor
    return "A", major, minor


def audit_file(path: Path):
    text, invalid, bom = read_text(path)
    sig = scan_signals(text, path, invalid, bom)
    grade, major, minor = grade_of(sig)
    return {
        "path": rel_to_vault(path),
        "grade": grade,
        "major": major,
        "minor": minor,
        "source_type": sig["source_type"],
        "signals": sig,
    }


def resolve_paths(paths):
    out = []
    for p in paths:
        path = Path(p)
        if not path.is_absolute():
            path = VAULT / path
        if path.is_dir():
            out.extend(sorted(path.rglob("*.md")))
        elif path.exists():
            out.append(path)
        else:
            print(f"[warn] 不存在: {p}")
    return out


def load_ledger():
    if LEDGER_PATH.exists():
        return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    return {}


def save_ledger(ledger):
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(LEDGER_PATH)


def backup_file(path: Path, stamp: str):
    rel = rel_to_vault(path)
    dst = BACKUP_ROOT / stamp / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dst)
    return dst


def cmd_audit(args):
    files = resolve_paths(args.scope)
    results = [audit_file(p) for p in files]
    grades = Counter(r["grade"] for r in results)
    sources = Counter(r["source_type"] for r in results)
    print(f"\n=== audit: {len(results)} 个 md ===")
    print("等级:", dict(grades))
    print("来源:", dict(sources))
    for grade in ["D", "C", "B", "A"]:
        items = [r for r in results if r["grade"] == grade]
        if items:
            print(f"\n{grade} 级 {len(items)} 个（前 8）:")
            for r in items[:8]:
                print(f"  {r['path']}  major={r['major']} minor={r['minor']} source={r['source_type']}")

    if args.json:
        out = Path(args.json)
        if not out.is_absolute():
            out = VAULT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON 已写: {rel_to_vault(out)}")

    if args.top:
        print("\n=== 问题最多的文件 ===")
        for r in sorted(results, key=lambda x: x["major"] * 10 + x["minor"], reverse=True)[:args.top]:
            print(f"{r['path']}: grade={r['grade']} major={r['major']} minor={r['minor']} source={r['source_type']}")
    return 0


def cmd_fix(args):
    files = resolve_paths(args.scope)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    ledger = load_ledger()
    changed = 0
    total_tr = Counter()
    total_removed = Counter()
    report = []

    for path in files:
        text, invalid, bom = read_text(path)
        if invalid:
            print(f"[skip] 非 UTF-8，需人工/转换处理: {rel_to_vault(path)}")
            continue
        is_pdf = detect_source_type(text) == "pdf"
        fixed, tr, removed = safe_fix_text(text, path, do_cjk_space=not is_pdf)
        if fixed == text:
            continue
        changed += 1
        total_tr.update(tr)
        total_removed.update(removed)
        after_signals = scan_signals(fixed, path)
        after_grade, after_major, after_minor = grade_of(after_signals)
        old_entry = ledger.get(rel_to_vault(path), {})
        flags = set(old_entry.get("flags", []))
        flags.discard("needs-reflow")
        if tr.get("pua_placeholder"):
            flags.add("symbol-review")
        if after_grade == "C" and "layout-review" not in flags:
            flags.add("needs-reflow")
        gate_c = after_grade == "C" or bool(flags & {"layout-review", "symbol-review"})
        old_tr = Counter(old_entry.get("transforms", {}))
        old_tr.update(tr)
        old_rm = Counter(old_entry.get("removed_chars", {}))
        old_rm.update(removed)
        entry = {
            "sha256_before": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "sha256_after": hashlib.sha256(fixed.encode("utf-8")).hexdigest(),
            "source_type": detect_source_type(text),
            "grade_before": grade_of(scan_signals(text, path, invalid, bom))[0],
            "grade_after": "C" if gate_c else after_grade,
            "flags": sorted(flags),
            "transforms": dict(old_tr),
            "removed_chars": dict(old_rm),
            "updated": datetime.now().isoformat(timespec="seconds"),
        }
        old_entry.update(entry)
        ledger[rel_to_vault(path)] = old_entry
        report.append((rel_to_vault(path), dict(tr)))

        if args.apply:
            backup_file(path, stamp)
            path.write_text(fixed, encoding="utf-8")

    print(f"\n=== fix {'(已写入)' if args.apply else '(dry-run，未写入)'} ===")
    print(f"有变化的文件: {changed}/{len(files)}")
    print("变换合计:", dict(total_tr))
    print("删除字符会计:", dict(total_removed))
    if args.verbose:
        for p, tr in report[:args.limit]:
            print(f"  {p}: {tr}")
    elif report:
        print(f"（前 {min(args.limit, len(report))} 个变化文件）")
        for p, tr in report[:args.limit]:
            print(f"  {p}: {tr}")

    if args.apply:
        save_ledger(ledger)
        print(f"账本已更新: {rel_to_vault(LEDGER_PATH)}")
        print(f"原文件备份: {BACKUP_ROOT / stamp}")
    return 0


def cmd_gate(args):
    path = Path(args.file)
    if not path.is_absolute():
        path = VAULT / path
    r = audit_file(path)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    ledger_entry = load_ledger().get(rel_to_vault(path), {})
    flags = ledger_entry.get("flags", [])
    if r["grade"] == "D":
        print("REJECT: 存在 Fatal 项，禁止入库", file=sys.stderr)
        return 3
    if not r["signals"]["has_h1"]:
        if args.allow_c:
            print("ALLOW-C: 缺 H1 标题，仅可作背景", file=sys.stderr)
            return 0
        print("NEEDS-FIX: 缺 H1 标题，先跑 fix 或 reflow", file=sys.stderr)
        return 2
    if "symbol-review" in flags or "layout-review" in flags:
        if args.allow_c:
            print("ALLOW-C: 含待核符号/版式疑点，仅可作背景，禁止引用具体数据", file=sys.stderr)
            return 0
        print("NEEDS-REVIEW: 含待核符号/版式疑点，需回源核对后再入库", file=sys.stderr)
        return 2
    if r["grade"] == "C":
        if args.allow_c:
            print("ALLOW-C: 仅可作背景，禁止引用具体数据", file=sys.stderr)
            return 0
        print("NEEDS-FIX: 需重排或回源后再入库", file=sys.stderr)
        return 2
    print("PASS", file=sys.stderr)
    return 0


def look_text_inventory(text: str) -> Counter:
    text = unicodedata.normalize("NFC", text)
    text = fw_digits_letters(text)
    # 标点形态归一后再盘点，避免半角/全角转换被误判为增删字
    for a, b in [(",", "，"), (";", "；"), (":", "："), ("!", "！"), ("?", "？"),
                 ("(", "（"), (")", "）"), (".", "。")]:
        text = text.replace(a, b)
    text = re.sub(r"\s+", "", text)
    return Counter(text)


def cmd_reflow(args):
    files = resolve_paths(args.scope)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    ledger = load_ledger()
    changed = 0
    failed = 0

    for path in files:
        text, invalid, bom = read_text(path)
        if invalid:
            print(f"[skip] 非 UTF-8: {rel_to_vault(path)}")
            continue
        sig = scan_signals(text, path, invalid, bom)
        if sig["source_type"] != "pdf" and not args.force:
            continue
        fixed, tr, removed, reflow_info = reflow_text(text, path)
        if not reflow_info.get("char_ok"):
            failed += 1
            print(f"[fail] 字符守恒失败，未写入: {rel_to_vault(path)}")
            print("  ", reflow_info.get("diff_sample", "")[:200])
            continue
        if fixed == text:
            continue
        changed += 1
        if args.apply:
            backup_file(path, stamp)
            path.write_text(fixed, encoding="utf-8")
        entry = ledger.get(rel_to_vault(path), {})
        flags = set(entry.get("flags", []))
        flags.discard("needs-reflow")
        if reflow_info.get("layout_flags"):
            flags.add("layout-review")
        old_tr = Counter(entry.get("transforms", {}))
        old_tr.update(tr)
        old_rm = Counter(entry.get("removed_chars", {}))
        old_rm.update(removed)
        entry.update({
            "sha256_before": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "sha256_after": hashlib.sha256(fixed.encode("utf-8")).hexdigest(),
            "source_type": "pdf",
            "grade_after": "C" if reflow_info.get("layout_flags") else "B",
            "flags": sorted(flags),
            "reflow": reflow_info,
            "transforms": dict(old_tr),
            "removed_chars": dict(old_rm),
            "updated": datetime.now().isoformat(timespec="seconds"),
        })
        ledger[rel_to_vault(path)] = entry
        print(f"[{'write' if args.apply else 'dry'}] {rel_to_vault(path)} {dict(tr)} flags={sorted(flags)}")

    print(f"\n=== reflow {'(已写入)' if args.apply else '(dry-run)'} ===")
    print(f"变化 {changed}，守恒失败 {failed}")
    if args.apply:
        save_ledger(ledger)
        print(f"账本: {rel_to_vault(LEDGER_PATH)}")
        print(f"备份: {BACKUP_ROOT / stamp}")
    return 0


def reflow_text(text: str, path: Path):
    """PDF 派生件文本级重排。只重排字符，不改写语义。"""
    transforms = Counter()
    removed = Counter()
    removed_texts = []

    # 先做安全清洗（不写回），但保留 CJK 空格与原式排版线索供重排使用
    text, safe_tr, safe_removed = safe_fix_text(text, path, do_h1=False, do_cjk_space=False)
    transforms.update(safe_tr)
    removed.update(safe_removed)

    # 1. 按页切分
    pages = []
    cur = []
    for line in text.split("\n"):
        s = line.strip()
        if PAGE_MARK_LINE_RE.match(s) or PAGE_COMMENT_LINE_RE.match(s):
            if cur:
                pages.append(cur)
                cur = []
            removed_texts.append(s)
            removed["page_marker"] += len(s)
            continue
        cur.append(line)
    if cur:
        pages.append(cur)

    # 2. 删页码、页眉页脚
    page_sets = []
    for page in pages:
        body = []
        for line in page:
            s = line.strip()
            if not s:
                body.append("")
                continue
            if PAGE_NUM_LINE_RE.match(s) or PAGE_NUM_ALT_RE.match(s):
                removed_texts.append(s)
                removed["page_number"] += len(s)
                continue
            m = INLINE_PAGE_NUM_RE.search(s)
            if m:
                removed_texts.append(m.group(0))
                removed["inline_page_number"] += len(m.group(0))
                s = (s[:m.start()] + s[m.end():]).strip()
                if not s:
                    continue
            body.append(s)
        page_sets.append(body)

    # 页眉页脚重复行：在 >=2 页重复且较短、无标点
    if len(page_sets) >= 2:
        cnt = Counter()
        for body in page_sets:
            seen = set()
            # 只看每页前 3 个非空行，避免误删正文中重复的落款/机构名
            top3 = [s for s in body if s][:3]
            for s in top3:
                if s and len(s) <= 40 and not s.startswith("|") and not any(re.match(p, s) for p in HEADING_PATTERNS):
                    if s not in seen:
                        cnt[s] += 1
                        seen.add(s)
        threshold = max(2, int(len(page_sets) * 0.3))
        repeated = {s for s, c in cnt.items() if c >= threshold}
        first_keep = Counter()
        new_pages = []
        for body in page_sets:
            nb = []
            for s in body:
                if s in repeated:
                    if first_keep[s] == 0:
                        first_keep[s] += 1
                    else:
                        removed_texts.append(s)
                        removed["repeated_header"] += len(s)
                        continue
                nb.append(s)
            new_pages.append(nb)
        page_sets = new_pages

    # 3. 拉平，保留页边界空行
    flat = []
    for body in page_sets:
        flat.extend(body)
        flat.append("")
    # 去掉连续空行
    cleaned = []
    for l in flat:
        if not l.strip() and cleaned and not cleaned[-1].strip():
            continue
        cleaned.append(l)

    # 4. 修 文号：鲁组发 号 + 〔2017〕2 -> 鲁组发〔2017〕2号
    i = 0
    while i < len(cleaned) - 1:
        a, b = cleaned[i].strip(), cleaned[i + 1].strip()
        m1 = re.match(r"^([^\s，。:：]{2,20})\s+号$", a)
        m2 = re.match(r"^([〔\[(（])(\d{4})([〕\])）])(\d+)$", b)
        if m1 and m2:
            cleaned[i] = f"{m1.group(1)}{m2.group(1)}{m2.group(2)}{m2.group(3)}{m2.group(4)}号"
            del cleaned[i + 1]
            continue
        i += 1

    # 5. 修日期：...年 月 日 + 2017 1 12
    i = 0
    while i < len(cleaned) - 1:
        a, b = cleaned[i].strip(), cleaned[i + 1].strip()
        if a.endswith("年 月 日"):
            m = re.match(r"^(\d{4})\s+(\d{1,2})\s+(\d{1,2})$", b)
            if m:
                cleaned[i] = a[:-5] + f"{m.group(1)}年{m.group(2)}月{m.group(3)}日"
                del cleaned[i + 1]
                continue
        i += 1

    # 5.5 书名号拆行：印发 关于X的意见 / 《 》 / 的 通 知
    def bracket_title(prev: str) -> str:
        if "《" in prev or "》" in prev:
            return prev
        m = re.search(
            r"关于[㐀-䶿一-鿿A-Za-z0-9（）()、，—\-]+?"
            r"(?:意见|办法|规定|条例|通知|方案|纲要|决定|规划|标准|细则|"
            r"计划|规则|准则|指引|指南|批复|报告|请示|函)",
            prev,
        )
        if m:
            return prev[:m.start()] + "《" + m.group(0) + "》" + prev[m.end():]
        m2 = re.search(r"(印发|转发|批转|颁布|发布)\s*", prev)
        if m2:
            tail = prev[m2.end():].strip()
            if tail:
                return prev[:m2.end()] + "《" + tail + "》"
        return "《" + prev.strip() + "》"

    i = 0
    while i < len(cleaned):
        s = cleaned[i].strip()
        if re.fullmatch(r"《\s*》", s) and i > 0:
            new_prev = bracket_title(cleaned[i - 1])
            if new_prev == cleaned[i - 1]:
                # 上一行已含书名号，无法安全吸收，保留本行避免丢字符
                i += 1
                continue
            cleaned[i - 1] = new_prev
            del cleaned[i]
            continue
        i += 1

    # 6. 纯标点行：若标点数与上一行空格分段数相等，按序分配
    TERMINAL_MAP = {
        ",": "，", ";": "；", ":": "：", "!": "！", "?": "？", ".": "。",
        "，": "，", "。": "。", "、": "、", "；": "；", "：": "：", "！": "！", "？": "？",
    }

    def distribute_punct(prev: str, punct: str):
        # 只有整行标点都能被映射时才分配，避免丢掉括号等字符
        if not all(ch.isspace() or ch in TERMINAL_MAP for ch in punct):
            return None
        marks = [TERMINAL_MAP[ch] for ch in punct if ch in TERMINAL_MAP]
        if not marks:
            return None
        segs = [s for s in re.split(r"[ \t]+", prev.strip()) if s]
        if len(segs) == len(marks) and len(segs) >= 2:
            return "".join(a + b for a, b in zip(segs, marks))
        return None

    i = 0
    while i < len(cleaned):
        s = cleaned[i].strip()
        if (
            s
            and not CJK_RE.search(s)
            and re.fullmatch(r"[\s，。、；：！？,.;:!?()（）]+", s)
            and i > 0
        ):
            new_prev = distribute_punct(cleaned[i - 1], s)
            if new_prev is not None:
                cleaned[i - 1] = new_prev
                del cleaned[i]
                continue
        i += 1

    # 6.5 孤立标点行并入
    OPEN_PUNCT = set("（《「『“‘([{")
    CLOSE_PUNCT = set("，。、；：！？）》」』”’)]}")
    i = 0
    while i < len(cleaned):
        s = cleaned[i].strip()
        if s and all(ch in CLOSE_PUNCT for ch in s) and i > 0:
            cleaned[i - 1] = cleaned[i - 1].rstrip() + s
            del cleaned[i]
            continue
        if s and all(ch in OPEN_PUNCT for ch in s) and i + 1 < len(cleaned):
            cleaned[i + 1] = s + cleaned[i + 1].lstrip()
            del cleaned[i]
            continue
        i += 1

    # 7. 合行成段
    header_end = 0
    body_start = re.compile(r"^(?:现将|为|根据|按照|一、|各[市省区县]|各省|各省市|1[.．、])")
    for idx, l in enumerate(cleaned[:40]):
        if body_start.match(l.strip()):
            header_end = idx
            break
    if header_end == 0:
        for idx, l in enumerate(cleaned[:30]):
            if l.strip().endswith(("：", ":")):
                header_end = idx + 1
                break
    if header_end == 0:
        header_end = min(8, len(cleaned))

    # 文头里的「的 通 知」并回上一行
    for i in range(header_end - 1, 0, -1):
        if cleaned[i].strip().startswith("的"):
            cleaned[i - 1] = cleaned[i - 1].rstrip() + cleaned[i].strip()
            del cleaned[i]
            header_end -= 1

    merged = []
    i = 0
    while i < len(cleaned):
        line = cleaned[i]
        s = line.strip()
        if not s:
            if merged and merged[-1] != "":
                merged.append("")
            i += 1
            continue
        if i < header_end or s.startswith("|") or s.startswith("#") or any(re.match(p, s) for p in HEADING_PATTERNS):
            merged.append(s)
            i += 1
            continue
        # 合并后续行
        j = i + 1
        buf = s
        while j < len(cleaned):
            nxt = cleaned[j].strip()
            if not nxt:
                j += 1
                continue
            if nxt.startswith("|") or nxt.startswith("#") or any(re.match(p, nxt) for p in HEADING_PATTERNS):
                break
            prev_ends = buf[-1] if buf else ""
            if prev_ends in "。！？；：":
                break
            # 落款与日期不并行
            if re.fullmatch(r"\d{4}年\d{1,2}月\d{1,2}日", nxt) and len(buf) <= 40:
                break
            buf += nxt
            j += 1
        merged.append(buf)
        i = j if j > i + 1 else i + 1

    # 8. 重建文本：段落之间空行，表格行保持连续
    out_lines = []
    last_is_table = False
    for line in merged:
        is_table = line.lstrip().startswith("|")
        if out_lines:
            out_lines.append("\n" if (is_table and last_is_table) else "\n\n")
        out_lines.append(line)
        last_is_table = is_table
    text2 = "".join(out_lines)
    text2 = re.sub(r"\n{3,}", "\n\n", text2).strip()

    # 字符守恒：before 减去显式删除的字符 == after
    before_inv = look_text_inventory(text)
    removed_inv = look_text_inventory("\n".join(removed_texts))
    after_inv = look_text_inventory(text2)
    diff = (before_inv - removed_inv) - after_inv
    missing = after_inv - (before_inv - removed_inv)
    char_ok = not diff and not missing
    ambiguous = len(re.findall(
        r"[，。、；：！？,.;:!?（）()]\s+[，。、；：！？,.;:!?（）()]", text2
    ))
    pure_punct = sum(
        1 for l in text2.splitlines()
        if l.strip() and re.fullmatch(r"[\s，。、；：！？,.;:!?()（）]+", l.strip())
    )
    table_rows = sum(1 for l in text2.splitlines() if l.lstrip().startswith("|"))
    dup_ratio = round(duplicate_line_ratio(text2.splitlines()), 3)
    layout_flags = []
    if ambiguous or pure_punct:
        layout_flags.append("punct_layout")
    if table_rows >= 5 and dup_ratio > 0.05:
        layout_flags.append("table-layout")
    if re.search(r"(([㐀-䶿一-鿿])\2){3,}", text2):
        layout_flags.append("doubled-text")
    if re.search(r"^\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}", text2, re.M):
        layout_flags.append("print-header")
    info = {
        "char_ok": char_ok,
        "removed_text_count": len(removed_texts),
        "diff_sample": "".join(list(diff.elements())[:50]) + (" | extra:" + "".join(list(missing.elements())[:50]) if missing else ""),
        "pages": len(pages),
        "layout_flags": layout_flags,
        "ambiguous_punct": ambiguous,
        "pure_punct_lines": pure_punct,
        "table_rows": table_rows,
        "duplicate_ratio": dup_ratio,
    }
    if os.environ.get("MDQ_DEBUG_REFLOW"):
        info["_before"] = text
        info["_after"] = text2
        info["_removed"] = "\n".join(removed_texts)
        info["_cleaned"] = "\n".join(cleaned)
        info["_merged"] = "\n".join(merged)
    if not char_ok:
        return text, transforms, removed, info

    # 9. 重排后统一标点形态、CJK 空格、表格与首尾整理
    def cjk_line_punct(line: str) -> str:
        if CJK_RE.search(line) and not re.search(r"[A-Za-z0-9]", line):
            for a, b in [(",", "，"), (";", "；"), (":", "："), ("!", "！"),
                         ("?", "？"), ("(", "（"), (")", "）"), (".", "。")]:
                line = line.replace(a, b)
        return line

    text2 = "\n".join(cjk_line_punct(l) for l in text2.split("\n"))
    text2 = remove_cjk_spaces(text2, transforms)
    text2 = cleanup_tables(text2, transforms)
    text2 = re.sub(r"\n{3,}", "\n\n", text2).strip()
    text2 = ensure_h1(text2, path, transforms)
    text2 = dedupe_h1(text2, transforms)
    text2 = clean_h1_title(text2, transforms)
    text2 = join_split_h1(text2, path, transforms)
    text2 = dedupe_title_line(text2, transforms)
    return text2 + "\n", transforms, removed, info


def cmd_ledger(args):
    ledger = load_ledger()
    if args.show:
        print(json.dumps(ledger, ensure_ascii=False, indent=2))
        return 0
    print(f"账本条目: {len(ledger)}")
    grades = Counter(v.get("grade_after", "?") for v in ledger.values())
    print("状态统计:", dict(grades))
    for k, v in list(ledger.items())[:args.limit]:
        print(f"  {k}: {v.get('grade_before', '?')} -> {v.get('grade_after', '?')} flags={v.get('flags', [])}")
    return 0


def cmd_sync_ledger(args):
    """按当前文件实况刷新账本 grade_after / flags。"""
    ledger = load_ledger()
    for path in resolve_paths(args.scope):
        r = audit_file(path)
        entry = ledger.get(rel_to_vault(path), {})
        text = path.read_text(encoding="utf-8", errors="replace")
        flags = set(entry.get("flags", []))
        flags.discard("needs-reflow")
        if "〔原符号〕" in text:
            flags.add("symbol-review")
        if r["grade"] == "C" and "layout-review" not in flags:
            flags.add("needs-reflow")
        gate_c = r["grade"] == "C" or bool(flags & {"layout-review", "symbol-review"})
        entry.update({
            "grade_after": "C" if gate_c else r["grade"],
            "flags": sorted(flags),
            "updated": datetime.now().isoformat(timespec="seconds"),
        })
        ledger[rel_to_vault(path)] = entry
    save_ledger(ledger)
    print(f"账本已刷新: {len(ledger)} 条")
    grades = Counter(v.get("grade_after") for v in ledger.values())
    print("等级:", dict(grades))
    flags = Counter(f for v in ledger.values() for f in v.get("flags", []))
    print("标记:", dict(flags))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("audit", help="审计")
    a.add_argument("--scope", nargs="+", default=["raw/policy"])
    a.add_argument("--json", help="输出 JSON 路径")
    a.add_argument("--top", type=int, default=0)
    a.set_defaults(func=cmd_audit)

    f = sub.add_parser("fix", help="安全清洗")
    f.add_argument("--scope", nargs="+", default=["raw/policy"])
    f.add_argument("--apply", action="store_true")
    f.add_argument("--verbose", action="store_true")
    f.add_argument("--limit", type=int, default=20)
    f.set_defaults(func=cmd_fix)

    r = sub.add_parser("reflow", help="PDF 派生件重排")
    r.add_argument("--scope", nargs="+", default=["raw/policy"])
    r.add_argument("--apply", action="store_true")
    r.add_argument("--force", action="store_true")
    r.set_defaults(func=cmd_reflow)

    g = sub.add_parser("gate", help="入库闸门")
    g.add_argument("file")
    g.add_argument("--allow-c", action="store_true")
    g.set_defaults(func=cmd_gate)

    l = sub.add_parser("ledger", help="查看账本")
    l.add_argument("--show", action="store_true")
    l.add_argument("--limit", type=int, default=20)
    l.set_defaults(func=cmd_ledger)

    sl = sub.add_parser("sync-ledger", help="按当前文件刷新账本等级与标记")
    sl.add_argument("--scope", nargs="+", default=["raw/policy"])
    sl.set_defaults(func=cmd_sync_ledger)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
