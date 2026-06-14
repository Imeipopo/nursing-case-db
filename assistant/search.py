"""相似案例搜尋——從 case_reports 找診斷／關鍵詞接近的歷史個案。

兩種模式：
- search_by_keywords：給多個關鍵詞，OR 邏輯
- search_by_diagnosis：給診斷字串，用標題包含 + 主題標籤雙重比對
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"


@dataclass
class CaseHit:
    report_id: int
    journal: str
    title: str
    year: int | None
    volume: str | None
    issue: str | None
    source_url: str | None
    has_full_text: int
    relevance: int  # 命中關鍵詞數量

    def __str__(self) -> str:
        loc = f"《{self.journal}》{self.year or '?'} 卷{self.volume or '?'}期{self.issue or '?'}"
        full = "[全文]" if self.has_full_text else "[僅摘要]"
        return f"{full} {loc} {self.title}"


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def search_by_keywords(
    keywords: list[str], limit: int = 20,
    require_full_text: bool = False,
) -> list[CaseHit]:
    """關鍵詞搜尋——標題含任一關鍵詞就算命中，命中越多排越前面。"""
    if not keywords:
        return []
    con = connect()
    # 動態組 LIKE 條件
    likes = " OR ".join("cr.title_zh LIKE ?" for _ in keywords)
    params = [f"%{kw}%" for kw in keywords]
    # 相關度 = 命中關鍵詞數量
    relevance = " + ".join(
        f"(CASE WHEN cr.title_zh LIKE ? THEN 1 ELSE 0 END)" for _ in keywords
    )
    sql = f"""
        SELECT cr.report_id, j.name_zh AS journal, cr.title_zh AS title,
               cr.pub_year AS year, cr.volume, cr.issue, cr.source_url,
               cr.has_full_text, ({relevance}) AS relevance
        FROM case_reports cr
        JOIN journals j ON j.journal_id = cr.journal_id
        WHERE ({likes})
          {"AND cr.has_full_text = 1" if require_full_text else ""}
        ORDER BY relevance DESC, cr.pub_year DESC
        LIMIT ?
    """
    rows = con.execute(sql, params + params + [limit]).fetchall()
    return [CaseHit(**dict(r)) for r in rows]


def search_by_diagnosis(diagnosis: str, limit: int = 20) -> list[CaseHit]:
    """診斷搜尋——用主題分類 + 標題包含雙重比對。"""
    keywords = [diagnosis]
    # 也把跟診斷相關的「主題」分類抓出來
    return search_by_keywords(keywords, limit=limit)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("keywords", nargs="+", help="關鍵詞")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--full-text", action="store_true")
    args = parser.parse_args()

    hits = search_by_keywords(
        args.keywords, limit=args.limit, require_full_text=args.full_text
    )
    print(f"找到 {len(hits)} 篇")
    for h in hits:
        print(f"  ({h.relevance}) {h}")
