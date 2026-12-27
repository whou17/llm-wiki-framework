#!/usr/bin/env python3
"""rebuild_index.py — wiki/index.md 自动化维护与一致性校验脚本

功能：
  1. 按磁盘实数精确统计 wiki/{concepts,entities,synthesis} 下的内容页数量
     （自动排除 index.md 及 Excalidraw 解析件 *.relationship.md 等非正文页）。
  2. 刷新 wiki/index.md 顶部精简状态栏与文末「## 统计信息」区块（杜绝头部堆叠历史流水账与手工计数漂移）。
  3. 自动检测未在手工分类表中登记的内容页，并在「## 自动同步补录索引」区块（AUTO-SYNC 标记间）补全链接与摘要。
  4. 检测 wiki/index.md 中的断链（自动识别 aliases、raw 文件、schema 文件与现存附件）。

用法：
  python3 .claude/scripts/rebuild_index.py --check   # 只读检查，有漂移/漏登/断链返回退出码 1
  python3 .claude/scripts/rebuild_index.py --apply   # 写回更新 wiki/index.md
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date
from pathlib import Path

FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
AUTO_START = "<!-- AUTO-SYNC:START -->"
AUTO_END = "<!-- AUTO-SYNC:END -->"
WIKILINK_RE = re.compile(r"\[\[([^\]|#\\]+)")


def resolve_vault() -> Path:
    env = os.environ.get("OBSIDIAN_VAULT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def parse_frontmatter(text: str) -> dict[str, object]:
    m = FM_RE.match(text)
    if not m:
        return {}
    fm = m.group(1)
    data: dict[str, object] = {}
    if "excalidraw-plugin: parsed" in fm:
        data["is_excalidraw"] = True
    for key in ("title", "summary", "last-updated", "status", "lifecycle"):
        km = re.search(rf"^{key}:\s*(.+)$", fm, re.M)
        if km:
            data[key] = km.group(1).strip().strip("\"'")
    # tags
    tm = re.search(r"^tags:\s*(.*?)(?=^\w[\w-]*:|\Z)", fm, re.M | re.S)
    tags: list[str] = []
    if tm:
        tags = re.findall(r"#[^\s,\"'\]\[”]+", tm.group(1))
    data["tags"] = tags
    # aliases
    am = re.search(r"^aliases:\s*(.*?)(?=^\w[\w-]*:|\Z)", fm, re.M | re.S)
    aliases: list[str] = []
    if am:
        block = am.group(1)
        im = re.search(r"\[([^\]]+)\]", block)
        if im:
            aliases.extend(a.strip().strip("\"'") for a in im.group(1).split(",") if a.strip())
        else:
            aliases.extend(a.strip() for a in re.findall(r"-\s*[\"']?([^\"'\n]+)[\"']?", block) if a.strip())
    data["aliases"] = aliases
    return data


def get_tag_index_stats(vault: Path) -> tuple[str, int, int]:
    p = vault / "schema" / "2.tag-index.md"
    txt = p.read_text(encoding="utf-8")
    vm = re.search(r"^version:\s*(v[\d.]+)", txt, re.M)
    ver = vm.group(1) if vm else "unknown"
    # 一级标签表：| 序号 | 模块 | #一级标签 | 说明 |
    l1_tags = re.findall(r"^\|\s*\d+\s*\|[^|]+\|\s*(#[^\s|]+)\s*\|", txt, re.M)
    # 二级标签列表：- `#二级标签`：说明
    l2_tags = re.findall(r"^-\s+`(#[^`\s]+)`", txt, re.M)
    all_tags = set(l1_tags) | set(l2_tags)
    if len(all_tags) < 20:
        all_tags = set(re.findall(r"#[\u4e00-\u9fffA-Za-z0-9_\-/]+", txt))
    return ver, len(set(l1_tags)), len(all_tags)


def scan_wiki(vault: Path) -> tuple[dict[str, list[dict]], set[str], set[str]]:
    wiki = vault / "wiki"
    by_dir: dict[str, list[dict]] = {"concepts": [], "entities": [], "synthesis": []}
    all_stems: set[str] = set()
    all_aliases: set[str] = set()

    for sub in ("concepts", "entities", "synthesis"):
        for p in sorted((wiki / sub).rglob("*.md")):
            if p.name == "index.md":
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            meta = parse_frontmatter(txt)
            all_stems.add(p.stem)
            if meta.get("is_excalidraw"):
                continue
            for a in meta.get("aliases", []):
                all_aliases.add(a)
            by_dir[sub].append({
                "dir": sub,
                "stem": p.stem,
                "rel": str(p.relative_to(wiki)),
                "summary": str(meta.get("summary", ""))[:70].replace("|", "／"),
                "tags": " ".join(meta.get("tags", [])[:3]),
                "updated": str(meta.get("last-updated", "")),
                "status": str(meta.get("status", "active")),
            })
    # Also include wiki top-level meta md stems for link resolution
    for p in wiki.glob("*.md"):
        all_stems.add(p.stem)
    return by_dir, all_stems, all_aliases


def extract_manual_body(index_text: str) -> str:
    """提取 index.md 中从 '## 使用说明' 到 '## 自动同步补录索引' 或 '## 统计信息' 之间的手工导航主体。"""
    lines = index_text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith("## 使用说明")), 0)
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## 自动同步补录索引") or lines[i].startswith("## 统计信息"):
            end = i
            break
    body = "\n".join(lines[start:end]).rstrip()
    # 去掉末尾多余的分隔线
    body = re.sub(r"(\n---\s*)+$", "", body)
    return body


def find_linked_stems(text: str) -> set[str]:
    linked = set()
    for m in WIKILINK_RE.finditer(text):
        t = m.group(1).strip().split("/")[-1].replace(".md", "")
        linked.add(t)
    return linked


def find_broken_links(vault: Path, text: str, all_stems: set[str], all_aliases: set[str]) -> list[str]:
    all_raw = {p.stem for p in (vault / "raw").rglob("*")}
    all_files_names = {p.name for p in vault.rglob("*") if p.is_file() and ".git" not in p.parts}
    schema_stems = {p.stem for p in (vault / "schema").glob("*.md")}
    broken = []
    for m in WIKILINK_RE.finditer(text):
        raw_t = m.group(1).strip()
        base = raw_t.split("/")[-1].replace(".md", "")
        if (
            base in all_stems
            or base in all_aliases
            or raw_t in all_files_names
            or base in all_raw
            or base in schema_stems
        ):
            continue
        broken.append(raw_t)
    return sorted(set(broken))


def build_index_content(vault: Path, index_text: str) -> tuple[str, dict]:
    by_dir, all_stems, all_aliases = scan_wiki(vault)
    manual_body = extract_manual_body(index_text)
    manual_linked = find_linked_stems(manual_body)

    missing_by_dir: dict[str, list[dict]] = {}
    for sub in ("concepts", "entities", "synthesis"):
        missing_by_dir[sub] = [item for item in by_dir[sub] if item["stem"] not in manual_linked]

    n_concepts = len(by_dir["concepts"])
    n_entities = len(by_dir["entities"])
    n_synthesis = len(by_dir["synthesis"])
    n_total = n_concepts + n_entities + n_synthesis

    # Entity sub-breakdown
    e_org = sum(1 for x in by_dir["entities"] if x["stem"].startswith("机构-"))
    e_person = sum(1 for x in by_dir["entities"] if x["stem"].startswith("人物-"))
    e_school = sum(1 for x in by_dir["entities"] if x["stem"].startswith("本校-"))
    e_personal = sum(1 for x in by_dir["entities"] if x["stem"].startswith("个人-"))
    e_other = n_entities - (e_org + e_person + e_school + e_personal)

    tag_ver, tag_l1, tag_total = get_tag_index_stats(vault)
    today = date.today().isoformat()

    header = (
        "# Wiki 索引\n\n"
        f"> **更新时间**: {today}（由 `.claude/scripts/rebuild_index.py` 自动校验）  \n"
        f"> **页面总数**: **{n_total}**（`{n_concepts}` concepts + `{n_entities}` entities + `{n_synthesis}` synthesis；不含 `index.md`、`log*.md`、`open-questions.md` 及 Excalidraw 图文件）  \n"
        f"> **标签体系**: `schema/2.tag-index.md` {tag_ver}（{tag_l1} 一级分类，共 {tag_total} 个注册标签）｜**操作流水**: 详见 [[log|wiki/log.md]] 及各月归档 `wiki/log-YYYY-MM.md`\n\n"
        "---\n\n"
    )

    # Auto-sync missing pages block
    auto_lines = [
        "\n\n---\n\n## 自动同步补录索引",
        "",
        "> 以下页面尚未编入上方手工专题表，由 `rebuild_index.py` 自动扫描补录以确保全库 100% 可导航；可按需迁入上方手工分类表后重跑脚本自动去重。",
        "",
        AUTO_START,
    ]
    total_missing = sum(len(v) for v in missing_by_dir.values())
    if total_missing == 0:
        auto_lines.append("_全部内容页均已纳入上方手工分类表。_")
    else:
        titles = {
            "concepts": "### 补录 · Concepts（概念页）",
            "entities": "### 补录 · Entities（实体页）",
            "synthesis": "### 补录 · Synthesis（综合产出）",
        }
        for sub in ("concepts", "entities", "synthesis"):
            items = missing_by_dir[sub]
            if not items:
                continue
            auto_lines.append("")
            auto_lines.append(f"{titles[sub]}（{len(items)} 篇）")
            auto_lines.append("")
            auto_lines.append("| 页面 | 标签 | 更新日期 | 摘要 |")
            auto_lines.append("|------|------|----------|------|")
            for it in items:
                summ = it["summary"] or "—"
                tags = it["tags"] or "—"
                upd = it["updated"] or "—"
                auto_lines.append(f"| [[{it['stem']}]] | {tags} | {upd} | {summ} |")
    auto_lines.append(AUTO_END)

    other_str = f" + {e_other} 其余" if e_other else ""
    stats_block = (
        "\n\n---\n\n## 统计信息\n\n"
        "> **口径**：`页面总数` = `wiki/concepts/` + `wiki/entities/` + `wiki/synthesis/` 下正文 `.md` 文件数之和（不含 `index.md`、`log*.md`、`open-questions.md` 及 Excalidraw/二进制附件）。本区由 `python3 .claude/scripts/rebuild_index.py --apply` 自动维护，历史变更流水统一记入 `wiki/log.md`。\n\n"
        "```\n"
        f"📊 当前状态 ({today}，脚本实盘统计)\n"
        f"├─ 页面总数: {n_total} ({n_concepts} concepts + {n_entities} entities + {n_synthesis} synthesis)\n"
        f"├─ Entities: {n_entities} ({e_org} 机构 + {e_person} 人物 + {e_school} 本校 + {e_personal} 个人{other_str})\n"
        f"├─ Concepts: {n_concepts}（含概念分组索引 wiki/concepts/index.md，不计入正文总数）\n"
        f"├─ Synthesis: {n_synthesis}\n"
        f"└─ 标签体系: {tag_ver}（共 {tag_total} 个注册标签）\n"
        "```\n"
    )

    new_content = header + manual_body + "\n".join(auto_lines) + stats_block
    broken = find_broken_links(vault, new_content, all_stems, all_aliases)
    info = {
        "total": n_total,
        "concepts": n_concepts,
        "entities": n_entities,
        "synthesis": n_synthesis,
        "auto_supplemented": total_missing,
        "broken_links": broken,
    }
    return new_content, info


def main() -> int:
    ap = argparse.ArgumentParser(description="wiki/index.md 自动化维护与一致性校验")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="只读校验（不修改文件）")
    mode.add_argument("--apply", action="store_true", help="应用更新到 wiki/index.md")
    args = ap.parse_args()

    vault = resolve_vault()
    idx_path = vault / "wiki" / "index.md"
    old_text = idx_path.read_text(encoding="utf-8")
    new_text, info = build_index_content(vault, old_text)

    if args.apply:
        idx_path.write_text(new_text, encoding="utf-8")
        print(
            f"✅ 已刷新 wiki/index.md：{len(old_text.encode()):,}B → {len(new_text.encode()):,}B | "
            f"总数 {info['total']} ({info['concepts']}C + {info['entities']}E + {info['synthesis']}S) | "
            f"自动补录 {info['auto_supplemented']} 篇 | 断链 {len(info['broken_links'])} 条"
        )
        if info["broken_links"]:
            for b in info["broken_links"]:
                print(f"  ⚠ 断链: [[{b}]]")
        return 0

    # --check mode
    problems: list[str] = []
    # Check current links cover all disk pages
    by_dir, all_stems, all_aliases = scan_wiki(vault)
    current_linked = find_linked_stems(old_text)
    unlisted = [
        item["rel"]
        for sub in ("concepts", "entities", "synthesis")
        for item in by_dir[sub]
        if item["stem"] not in current_linked
    ]
    if unlisted:
        problems.append(f"有 {len(unlisted)} 篇 wiki 页面未在 index.md 中登记（前 5：{unlisted[:5]}）")
    if info["broken_links"]:
        problems.append(f"index.md 存在 {len(info['broken_links'])} 条断链：{info['broken_links'][:10]}")
    # Check header bloat
    first_h2 = next((i for i, l in enumerate(old_text.splitlines()) if l.startswith("## ")), 0)
    if first_h2 > 20:
        problems.append(f"index.md 头部堆叠过长（首个 ## 在第 {first_h2+1} 行，应 ≤20 行）")
    # Check total count matches header
    m_tot = re.search(r"\*\*页面总数\*\*:\s*\*\*(\d+)\*\*", old_text)
    if not m_tot or int(m_tot.group(1)) != info["total"]:
        got = m_tot.group(1) if m_tot else "缺失"
        problems.append(f"index.md 声明总数 ({got}) ≠ 磁盘实数 ({info['total']})")

    if problems:
        for pr in problems:
            print(f"❌ {pr}")
        print("→ 请运行 `python3 .claude/scripts/rebuild_index.py --apply` 自动修复。")
        return 1

    print(
        f"✅ wiki/index.md 校验通过：总数 {info['total']} "
        f"({info['concepts']}C + {info['entities']}E + {info['synthesis']}S)，0 漏登，0 断链"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
