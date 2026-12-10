#!/usr/bin/env python3
"""doc2text — PDF / Word / Excel 长文档 → 纯文本（供模型读取，不直接 Read 原件）

硬规则背景：
  本环境接入点不支持 messages.content.type=document。模型直接 Read 任何 .pdf/.docx
  等二进制原件时，请求会携带 type:"document" 的 content block，被服务端拒收报错。
  因此读长文档一律先经本脚本转纯文本，再以 text 块读取。

用法:
  python3 doc2text.py <file>            # 输出到 stdout
  python3 doc2text.py <file> -o out.txt # 输出到指定文件
  python3 doc2text.py <file> --to-md    # 同目录生成同名 .md（Knowledge-IN Step 2-A 形态）

支持: .pdf .docx .doc .xlsx .xls
本机依赖（已验证）: pymupdf 1.27 / pdfplumber 0.11.9 / python-docx 1.2 / openpyxl 3.1.5 / textutil(macOS自带)
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path


def pdf_text(path):
    """优先 pymupdf(fitz) 的 block 聚合（保住段落，少断行）；失败退 pdfplumber。"""
    text = ""
    try:
        import fitz
        doc = fitz.open(path)
        blocks = []
        for page in doc:
            for b in page.get_text("blocks", sort=True):
                s = (b[4] or "").strip()
                if s:
                    blocks.append(s)
        text = "\n\n".join(blocks)
        doc.close()
    except Exception:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            text = "\n\n".join(p.extract_text() or "" for p in pdf.pages)
    return text


def docx_text(path):
    """python-docx：段落 + 表格（表格行以 | 连接，保结构）。"""
    from docx import Document
    doc = Document(path)
    parts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        rows = [" | ".join(c.text.strip() for c in row.cells) for row in t.rows]
        parts.extend(rows)
    return "\n".join(parts)


def doc_text(path):
    """老式 .doc → macOS 自带 textutil。"""
    tmp = path + ".conv.txt"
    subprocess.run(
        ["textutil", "-convert", "txt", "-output", tmp, path], check=True
    )
    with open(tmp, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    os.remove(tmp)
    return txt


def xlsx_text(path):
    """openpyxl：每个 sheet 逐行输出，管道符连接单元格。"""
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    parts = []
    for ws in wb.worksheets:
        parts.append(f"== Sheet: {ws.title} ==")
        for row in ws.iter_rows(values_only=True):
            cells = [("" if c is None else str(c)).strip() for c in row]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


EXT_DISPATCH = {
    ".pdf": pdf_text,
    ".docx": docx_text,
    ".doc": doc_text,
    ".xlsx": xlsx_text,
    ".xls": xlsx_text,
}


def _quality_gate(out_path: str, strict: bool):
    """对入库形态的 md 跑 md-quality gate；C/D 给出警告，strict 时非零退出。"""
    vault = Path(__file__).resolve().parents[4]
    gate = vault / ".claude" / "md-quality.py"
    if not gate.exists():
        print("[warn] md-quality.py 不在 .claude/，跳过质量闸门")
        return
    r = subprocess.run([sys.executable, str(gate), "gate", str(Path(out_path).resolve())])
    if r.returncode != 0:
        print(f"[warn] 质量闸门返回 {r.returncode}；PDF 派生件建议 reflow 或回源。", file=sys.stderr)
        if strict:
            sys.exit(r.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", help="要转换的文件")
    ap.add_argument("-o", "--out", help="输出到指定文件；缺省输出到 stdout")
    ap.add_argument("--to-md", action="store_true", help="同目录生成同名 .md")
    ap.add_argument("--gongwen", action="store_true", help="公文版式 PDF：用 .claude/build_policy_pdf2md.py 按坐标聚合")
    ap.add_argument("--strict", action="store_true", help="质量闸门不过（C/D）时以非零退出")
    ap.add_argument("--force", action="store_true", help="同名 .md 已存在时允许覆盖")
    a = ap.parse_args()

    ext = os.path.splitext(a.file)[1].lower()
    conv = EXT_DISPATCH.get(ext)
    if not conv:
        sys.exit(f"不支持类型 {ext}（支持: {', '.join(EXT_DISPATCH)}）")

    # 公文版式 PDF 走坐标聚合法，避免方正字体标点/数字错位
    if ext == ".pdf" and a.gongwen:
        vault = Path(__file__).resolve().parents[4]
        gongwen_script = vault / ".claude" / "build_policy_pdf2md.py"
        if not gongwen_script.exists():
            sys.exit("找不到 .claude/build_policy_pdf2md.py，不能走 --gongwen")
        out = os.path.splitext(a.file)[0] + ".md"
        if os.path.exists(out) and not a.force:
            sys.exit(f"同名 .md 已存在，未覆盖：{out}\n如确需覆盖请加 --force，或先备份。")
        subprocess.run([sys.executable, str(gongwen_script), a.file, out], check=True)
        text = Path(out).read_text(encoding="utf-8").strip()
        print(f"OK 公文坐标转换已写 {out}（{len(text)} 字符）")
        _quality_gate(out, a.strict)
        return

    text = conv(a.file).strip()
    if not text:
        sys.exit(
            "文本层为空 → 疑似扫描件。走 OCR（CLAUDE.md §Step 2-C）。"
            "禁止直接 Read 原件。"
        )

    if a.to_md:
        out = os.path.splitext(a.file)[0] + ".md"
        if os.path.exists(out) and not a.force:
            sys.exit(f"同名 .md 已存在，未覆盖：{out}\n如确需覆盖请加 --force，或先备份。")
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"OK 已写 {out}（{len(text)} 字符）")
        _quality_gate(out, a.strict)
    elif a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"OK 已写 {a.out}（{len(text)} 字符）")
    else:
        print(text)


if __name__ == "__main__":
    main()