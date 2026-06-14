"""讀 full_texts.pdf_path 指到的 PDF，抽文字並估算字數、圖表數。

統計口徑：
- word_count_actual：中日韓字元（含中文標點以外的漢字）總數，純文字無空白
- figure_count：抓「圖 1 / 圖 一 / 圖一 / Figure 1」的不同編號數
- table_count：抓「表 N / Table N」的不同編號數
- full_text_md：保留純文字（非 Markdown，先填扁平字串，留待之後改寫）

用法：
    python -m crawler.parse_pdfs --journal tzuchi
    python -m crawler.parse_pdfs --journal tzuchi --limit 5 --redo
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pdfplumber

from . import storage

REPO_ROOT = Path(__file__).resolve().parent.parent

CJK_RE = re.compile(r"[一-鿿]")
# 「圖 1」「圖一」「Figure 1」；要求數字後面是空白、標點或行尾，避免 "圖示" 之類誤判
FIG_RE = re.compile(r"圖\s*([一二三四五六七八九十]|\d+)(?=[\s、。，：．\n]|$)|Figure\s+(\d+)", re.IGNORECASE)
TAB_RE = re.compile(r"表\s*([一二三四五六七八九十]|\d+)(?=[\s、。，：．\n]|$)|Table\s+(\d+)", re.IGNORECASE)


def extract(pdf_path: Path) -> dict:
    text_chunks: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text_chunks.append(page.extract_text() or "")
    text = "\n".join(text_chunks)

    word_count = len(CJK_RE.findall(text))

    fig_ids = {m.group(1) or m.group(2) for m in FIG_RE.finditer(text)}
    tab_ids = {m.group(1) or m.group(2) for m in TAB_RE.finditer(text)}

    return {
        "text": text,
        "word_count_actual": word_count,
        "figure_count": len(fig_ids),
        "table_count": len(tab_ids),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--redo", action="store_true",
                        help="重新解析已經有 word_count_actual 的記錄")
    args = parser.parse_args()

    from .adapters import get as get_adapter
    adapter = get_adapter(args.journal)

    con = storage.connect()
    journal_id = storage.get_journal_id(con, adapter.journal_name_zh)

    where = "ft.pdf_path IS NOT NULL"
    if not args.redo:
        where += " AND ft.word_count_actual IS NULL"
    rows = con.execute(
        f"""SELECT ft.report_id, ft.pdf_path
            FROM full_texts ft
            JOIN case_reports cr ON cr.report_id = ft.report_id
            WHERE cr.journal_id = ? AND {where}""",
        (journal_id,),
    ).fetchall()

    if args.limit:
        rows = rows[: args.limit]

    print(f"[plan] {adapter.journal_name_zh} 待解析 {len(rows)} 篇")

    ok = 0
    for report_id, rel_path in rows:
        path = REPO_ROOT / rel_path
        if not path.exists():
            print(f"  ! 找不到檔案 {rel_path}")
            continue
        try:
            info = extract(path)
        except Exception as e:
            print(f"  ! 解析失敗 {rel_path}：{e}")
            continue
        con.execute(
            """UPDATE full_texts
               SET full_text_md = ?, word_count_actual = ?,
                   figure_count = ?, table_count = ?
               WHERE report_id = ?""",
            (info["text"], info["word_count_actual"],
             info["figure_count"], info["table_count"], report_id),
        )
        con.commit()
        ok += 1
        print(f"  + {rel_path}  字={info['word_count_actual']}  圖={info['figure_count']}  表={info['table_count']}")

    print(f"\n[done] 成功 {ok}/{len(rows)} 篇")


if __name__ == "__main__":
    main()
