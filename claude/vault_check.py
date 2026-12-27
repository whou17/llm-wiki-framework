#!/usr/bin/env python3
"""vault_check.py — Clues 知识库统一机械门禁（可接 Git pre-commit / Agent Hooks）

将知识库中所有可机检的 HARD LIMIT 与工程卫生规则收敛为单条快检命令（< 3 秒）：
  1. [HARD] Frontmatter 完整性与注册标签校验（schema/2.tag-index.md）
  2. [HARD] 禁止单行 tags:[...] 与全角引号污染标签
  3. [L4]   概念子页面（*·*.md）必填字段（parent / aliases / ≥3 tags）
  4. [L4]   Evergreen 知识页（concepts/entities）summary 非空率
  5. [L1-4] tag-proposal 积压检测
  6. [HYG]  raw/ 非 md 二进制残留 & Office 临时锁文件（~$*）检测
  7. [HYG]  wiki/log.md 跨月未归档检测
  8. [SYNC] 调用 rebuild_index.py --check / check-spec-sync.py / rule_audit.py

用法：
  python3 .claude/scripts/vault_check.py          # 标准门禁（发现错误返回退出码 1）
  python3 .claude/scripts/vault_check.py --warn   # 仅汇总报告，始终返回 0
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

FM_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def resolve_vault() -> Path:
    env = os.environ.get("OBSIDIAN_VAULT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


def load_registered_tags(vault: Path) -> set[str]:
    txt = (vault / "schema" / "2.tag-index.md").read_text(encoding="utf-8")
    return set(re.findall(r"#[\u4e00-\u9fffA-Za-z0-9_\-/]+", txt))


def run_subcheck(vault: Path, label: str, cmd: list[str]) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(vault), capture_output=True, text=True)
    out = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, out


def main() -> int:
    ap = argparse.ArgumentParser(description="Clues 知识库统一机械门禁")
    ap.add_argument("--warn", action="store_true", help="仅警告模式（退出码恒为 0）")
    args = ap.parse_args()

    vault = resolve_vault()
    wiki = vault / "wiki"
    raw = vault / "raw"
    reg_tags = load_registered_tags(vault)

    errors: list[str] = []
    warnings: list[str] = []

    # 1-5: Scan wiki content pages
    no_fm: list[str] = []
    inline_tags: list[str] = []
    smart_quote_tags: list[str] = []
    unreg_tags: list[tuple[str, str]] = []
    subpage_bad: list[str] = []
    evergreen_no_summary: list[str] = []
    tag_proposals: list[str] = []
    total_pages = 0

    for sub in ("concepts", "entities", "synthesis"):
        for p in sorted((wiki / sub).rglob("*.md")):
            if p.name == "index.md":
                continue
            rel = str(p.relative_to(wiki))
            txt = p.read_text(encoding="utf-8", errors="ignore")
            fm_m = FM_RE.match(txt)
            if not fm_m:
                no_fm.append(rel)
                continue
            fm = fm_m.group(1)
            if "excalidraw-plugin: parsed" in fm:
                continue
            total_pages += 1

            # Check tag-proposal backlog
            if "tag-proposal:" in txt:
                tag_proposals.append(rel)

            # Inline tags violation
            if re.search(r"^tags:\s*\[", fm, re.M):
                inline_tags.append(rel)

            # Extract tags block
            tm = re.search(r"^tags:\s*(.*?)(?=^\w[\w-]*:|\Z)", fm, re.M | re.S)
            tags: list[str] = []
            if tm:
                block = tm.group(1)
                if "“#" in block or "”" in block:
                    smart_quote_tags.append(rel)
                tags = re.findall(r"#[^\s,\"'\]\[]+", block)
            for t in tags:
                if t not in reg_tags:
                    unreg_tags.append((rel, t))

            # Subpage checks (*·*.md)
            if sub == "concepts" and "·" in p.stem:
                has_parent = bool(re.search(r"^parent:\s*\S", fm, re.M))
                has_aliases = bool(re.search(r"^aliases:", fm, re.M))
                if not (has_parent and has_aliases and len(tags) >= 3):
                    subpage_bad.append(f"{rel} (parent={has_parent}, aliases={has_aliases}, tags={len(tags)})")

            # Summary check on evergreen layers (concepts / entities, unless marked snapshot/superseded)
            lc_m = re.search(r"^lifecycle:\s*(\S+)", fm, re.M)
            lifecycle = lc_m.group(1).strip() if lc_m else ("evergreen" if sub in ("concepts", "entities") else "snapshot")
            if lifecycle == "evergreen" and not re.search(r"^summary:\s*\S", fm, re.M):
                evergreen_no_summary.append(rel)

    if no_fm:
        errors.append(f"[HARD] 缺失 YAML frontmatter ({len(no_fm)} 篇): {no_fm[:5]}")
    if inline_tags:
        errors.append(f"[HARD] 禁止单行 tags:[...] ({len(inline_tags)} 篇): {inline_tags[:5]}")
    if smart_quote_tags:
        errors.append(f"[HARD] tags 含全角引号污染 ({len(smart_quote_tags)} 篇): {smart_quote_tags[:5]}")
    if unreg_tags:
        errors.append(f"[HARD] 发现未注册标签 ({len(unreg_tags)} 处): {unreg_tags[:8]}")
    if subpage_bad:
        errors.append(f"[L4] 概念子页缺必填字段 ({len(subpage_bad)} 篇): {subpage_bad[:5]}")
    if evergreen_no_summary:
        errors.append(f"[L4] 常青知识页缺 summary ({len(evergreen_no_summary)} 篇): {evergreen_no_summary[:5]}")
    if tag_proposals:
        warnings.append(f"[L1-4] 有 {len(tag_proposals)} 篇页面存在待审 tag-proposal: {tag_proposals[:5]}")

    # 6. Hygiene: raw non-md & Office lock files
    raw_non_md = [
        str(p.relative_to(raw))
        for p in sorted(raw.rglob("*"))
        if p.is_file() and not p.name.endswith(".md") and p.name != ".DS_Store"
    ]
    if raw_non_md:
        warnings.append(f"[HYG] raw/ 存在 {len(raw_non_md)} 个非 md 文件（待转换或迁入 Aboard/）: {raw_non_md[:5]}")

    lock_files = [
        str(p.relative_to(vault))
        for p in sorted(vault.rglob("~$*"))
        if p.is_file() and ".git" not in p.parts
    ]
    if lock_files:
        errors.append(f"[HYG] 发现 Office 临时锁文件 ({len(lock_files)} 个): {lock_files[:5]}")

    # 7. Log.md monthly archive check
    log_txt = (wiki / "log.md").read_text(encoding="utf-8")
    months = sorted(set(re.findall(r"^## \[(\d{4}-\d{2})", log_txt, re.M)))
    cur_ym = date.today().strftime("%Y-%m")
    old_months = [m for m in months if m < cur_ym]
    if old_months:
        warnings.append(f"[HYG] wiki/log.md 含历史月份未归档: {old_months}（当前月 {cur_ym}）")

    # 8. Sub-audits
    subchecks = [
        ("rebuild_index", [sys.executable, ".claude/scripts/rebuild_index.py", "--check"]),
        ("check-spec-sync", [sys.executable, ".claude/scripts/check-spec-sync.py"]),
        ("rule_audit", [sys.executable, ".claude/rule_audit.py"]),
        ("rule_audit --dup", [sys.executable, ".claude/rule_audit.py", "--dup"]),
    ]
    sub_results: list[tuple[str, bool, str]] = []
    for name, cmd in subchecks:
        ok, out = run_subcheck(vault, name, cmd)
        sub_results.append((name, ok, out))
        if not ok:
            first_line = out.splitlines()[-1] if out else "failed"
            errors.append(f"[SYNC] {name} 未通过: {first_line}")

    # Output summary
    print("=" * 72)
    print(f"Clues 知识库统一机械门禁（扫描正文页 {total_pages} 篇）")
    print("=" * 72)
    for name, ok, _ in sub_results:
        print(f"  {'✅' if ok else '❌'} 子检 · {name}")
    print(f"  {'✅' if not no_fm else '❌'} Frontmatter 完整性（缺失 {len(no_fm)}）")
    print(f"  {'✅' if not unreg_tags and not smart_quote_tags and not inline_tags else '❌'} 标签合规性（未注册 {len(unreg_tags)} / 全角污染 {len(smart_quote_tags)} / 单行 {len(inline_tags)}）")
    print(f"  {'✅' if not subpage_bad else '❌'} 概念子页必填字段（违规 {len(subpage_bad)}）")
    print(f"  {'✅' if not evergreen_no_summary else '❌'} 常青页 summary 覆盖（缺失 {len(evergreen_no_summary)}）")
    print(f"  {'✅' if not lock_files else '❌'} Office 临时锁文件（{len(lock_files)}）")
    print(f"  {'✅' if not raw_non_md else '⚠'} raw/ 非 md 文件残留（{len(raw_non_md)}）")
    print(f"  {'✅' if not old_months else '⚠'} wiki/log.md 月度归档状态（历史月 {old_months or '无'}）")
    print(f"  {'✅' if not tag_proposals else '⚠'} tag-proposal 积压（{len(tag_proposals)}）")

    if errors:
        print("\n🔴 阻断项（需修复）：")
        for e in errors:
            print(f"  - {e}")
    if warnings:
        print("\n🟡 提示项（非阻断）：")
        for w in warnings:
            print(f"  - {w}")
    if not errors and not warnings:
        print("\n🎉 全部门禁与卫生项 100% 通过！")
    elif not errors:
        print("\n✅ 全部硬门禁通过（存在非阻断提示）。")

    return 0 if (args.warn or not errors) else 1


if __name__ == "__main__":
    sys.exit(main())
