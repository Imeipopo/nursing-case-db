"""慈濟護理雜誌：從本機 PDF 抽摘要 + 關鍵詞，UPDATE 到 case_reports。

慈濟 PDF 第 1 頁固定格式：
    中文摘要
    本文描述...（一整段，300-500 字）
    （志為護理，YYYY; 卷:期, 起頁-迄頁）

    關鍵詞：A，B，C

切法：
- abstract: 「中文摘要」到「關鍵詞」之間
- keywords: 「關鍵詞：」後到第一個換行（順手把「，」換「;」對齊其他期刊格式）

只更新原本 abstract_zh 為空的記錄。
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pdfplumber

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"
PDFS_ROOT = Path(__file__).resolve().parent.parent / "pdfs"

TZUCHI_JID = 2

ABSTRACT_RE = re.compile(r"中文摘要\s*([\s\S]*?)關鍵[詞字]")
# 處理掉「（志為護理，2023; 22:2, 106-115）」這類引用尾巴
CITATION_RE = re.compile(r"[（(]志為護理[^)）]*[)）]")
# 關鍵詞：A，B，C  或  關鍵字：A;B;C
KEYWORDS_RE = re.compile(r"關鍵[詞字]\s*[:：]\s*([^\n]+)")


def clean_abstract(raw: str) -> str:
    text = CITATION_RE.sub("", raw)
    # 砍掉每行行首空白、合併
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "".join(lines)


def clean_keywords(raw: str) -> str:
    # 統一分隔符：中文逗號、英文逗號、分號、頓號 → 半形分號
    out = re.sub(r"[，,；;、]\s*", ";", raw.strip())
    # 移掉前後空白與斷句符號
    out = re.sub(r"^[;\s]+|[;\s。]+$", "", out)
    return out


def extract_meta(pdf_path: Path) -> tuple[str | None, str | None]:
    """讀 PDF 第 1 頁，回傳 (abstract, keywords)；失敗回 (None, None)。"""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            if not pdf.pages:
                return None, None
            text = pdf.pages[0].extract_text() or ""
    except Exception:
        return None, None

    abstract = None
    m = ABSTRACT_RE.search(text)
    if m:
        abstract = clean_abstract(m.group(1))
        if len(abstract) < 50:
            abstract = None

    keywords = None
    km = KEYWORDS_RE.search(text)
    if km:
        kw = clean_keywords(km.group(1))
        if kw and len(kw) <= 200:
            keywords = kw

    return abstract, keywords


def main() -> None:
    con = sqlite3.connect(DB_PATH)

    rows = con.execute(
        """SELECT cr.report_id, cr.title_zh, ft.pdf_path
           FROM case_reports cr
           JOIN full_texts ft ON ft.report_id = cr.report_id
           WHERE cr.journal_id = ?
             AND (cr.abstract_zh IS NULL OR cr.abstract_zh = '')
             AND ft.pdf_path IS NOT NULL""",
        (TZUCHI_JID,),
    ).fetchall()
    total = len(rows)
    print(f"待處理：{total} 篇慈濟 PDF")

    ok = abs_only = kw_only = fail = 0
    for i, (rid, title, rel_path) in enumerate(rows, 1):
        # pdf_path 是相對 nursing_case_db 根目錄的路徑
        pdf_path = DB_PATH.parent / rel_path
        if not pdf_path.exists():
            fail += 1
            print(f"[{i}/{total}] FILE-MISS {rel_path}")
            continue

        abstract, keywords = extract_meta(pdf_path)
        if not abstract and not keywords:
            fail += 1
            print(f"[{i}/{total}] EMPTY {title[:30]}")
            continue

        con.execute(
            """UPDATE case_reports
               SET abstract_zh = COALESCE(?, abstract_zh),
                   keywords_zh = COALESCE(?, keywords_zh)
               WHERE report_id = ?""",
            (abstract, keywords, rid),
        )
        con.commit()
        if abstract and keywords:
            ok += 1
        elif abstract:
            abs_only += 1
        else:
            kw_only += 1
        tag = []
        if abstract: tag.append(f"abs={len(abstract)}字")
        if keywords: tag.append(f"kw={keywords[:40]}")
        print(f"[{i}/{total}] OK {title[:25]} | {' '.join(tag)}")

    print(f"\n完成：完整={ok} 只有摘要={abs_only} 只有關鍵詞={kw_only} 失敗={fail}")


if __name__ == "__main__":
    sys.exit(main())
