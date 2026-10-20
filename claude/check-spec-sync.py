#!/usr/bin/env python3
"""check-spec-sync.py — 规范文件版本与引文条数一致性校验（G4-2）

校验三件事：
  1. schema/6.lint-guide.md frontmatter 的 version 与正文 H1 的版本号一致
  2. lint-guide 中「引文纪律」声明的条数与 .claude/CLAUDE.md §九 实际条数一致
  3. CLAUDE.md 声明的版本号与自身「版本」行一致（防止头部与正文分叉）

用法：
    python3 .claude/scripts/check-spec-sync.py
退出码 0 = 全部一致；1 = 有不一致项。
"""
from __future__ import annotations
import os
import re
import sys
from pathlib import Path


def resolve_vault() -> Path:
    env = os.environ.get("OBSIDIAN_VAULT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parents[2]


VAULT = resolve_vault()
LINT = VAULT / "schema" / "6.lint-guide.md"
CLAUDE = VAULT / ".claude" / "CLAUDE.md"

CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

problems: list[str] = []


def check_lint_version() -> None:
    """1. lint-guide frontmatter version ↔ H1 版本号"""
    t = LINT.read_text(encoding="utf-8")
    fm_ver = re.search(r"^version:\s*(v[\d.]+)", t, re.M)
    h1_ver = re.search(r"^#\s*健康检查规范（Knowledge-LINT\s*(v[\d.]+)）", t, re.M)
    if not fm_ver or not h1_ver:
        problems.append("lint-guide：未能同时解析 frontmatter version 与 H1 版本号")
        return
    if fm_ver.group(1) != h1_ver.group(1):
        problems.append(
            f"lint-guide：frontmatter {fm_ver.group(1)} ≠ H1 {h1_ver.group(1)}"
        )
    else:
        print(f"✅ lint-guide 版本一致：{fm_ver.group(1)}")


def check_citation_count() -> None:
    """2. lint-guide 声明的引文纪律条数 ↔ CLAUDE.md §九 实际条数"""
    lint = LINT.read_text(encoding="utf-8")
    claude = CLAUDE.read_text(encoding="utf-8")

    # CLAUDE.md §九 引文纪律：取"以下N条"声明，并数编号项 1. 2. 3. ...
    sec = re.search(r"###\s*引文纪律.*?(?=\n---|\n## )", claude, re.S)
    if not sec:
        problems.append("CLAUDE.md：未找到「引文纪律」小节")
        return
    body = sec.group(0)
    decl = re.search(r"以下([一二三四五六七八九十])条", body)
    actual = len(re.findall(r"^\d+\.\s+\*\*", body, re.M))
    if not decl:
        problems.append("CLAUDE.md：引文纪律未找到「以下N条」声明")
        return
    declared = CN_NUM.get(decl.group(1), -1)
    if declared != actual:
        problems.append(
            f"CLAUDE.md：引文纪律声明 {declared} 条，实际编号项 {actual} 条"
        )
    else:
        print(f"✅ CLAUDE.md 引文纪律：声明与实际均为 {actual} 条")

    # lint-guide 中的引用条数
    m = re.search(r"引文纪律[」\"]?\s*(\*\*)?([一二三四五六七八九十]+)条", lint)
    if not m:
        problems.append("lint-guide：未找到对引文纪律条数的引用")
        return
    ref = CN_NUM.get(m.group(2), -1)
    if ref != actual:
        problems.append(
            f"lint-guide：引用引文纪律 {ref} 条，CLAUDE.md 实际 {actual} 条"
        )
    else:
        print(f"✅ lint-guide 引文纪律条数引用与 CLAUDE.md 一致：{ref} 条")


def check_claude_version() -> None:
    """3. CLAUDE.md 头部「版本」行与正文版本声明一致（存在性检查）"""
    t = CLAUDE.read_text(encoding="utf-8")
    m = re.search(r"\*\*版本\*\*:\s*(v[\d.]+)", t)
    if not m:
        problems.append("CLAUDE.md：未找到「**版本**: vX.Y」行")
        return
    print(f"✅ CLAUDE.md 版本：{m.group(1)}")
    # 反向：正文中若出现其它 vX.Y 版本声明行，提示人工确认
    others = set(re.findall(r"\*\*版本\*\*:\s*(v[\d.]+)", t))
    if len(others) > 1:
        problems.append(f"CLAUDE.md：出现多个版本声明 {sorted(others)}，须人工确认")


def main() -> int:
    check_lint_version()
    check_citation_count()
    check_claude_version()
    if problems:
        print("\n❌ 不一致项：")
        for p in problems:
            print("  -", p)
        return 1
    print("\n✅ 规范版本与引文条数全部一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
