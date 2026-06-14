"""期刊推薦——根據主題（關鍵詞）、字數預估、文章類型推薦合適期刊。

策略：
- 過去 5 年該主題在哪些期刊有發表 → 期刊適配度
- 期刊近年產出量 → 接受率高低
- 期刊字數限制 vs 學弟妹預估字數 → 是否容得下
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"


@dataclass
class JournalReco:
    name: str
    topic_hits: int       # 過去 5 年該主題在這期刊出現幾次
    yearly_avg: float     # 近 3 年每年平均出版量
    word_limit: int | None
    reason: str

    def __str__(self) -> str:
        return f"{self.name}: 主題命中 {self.topic_hits}、年均 {self.yearly_avg:.1f} 篇　→ {self.reason}"


def recommend(
    keywords: list[str], target_word_count: int | None = None,
    article_type: str = "case_report", top_n: int = 5,
) -> list[JournalReco]:
    """推薦適合投稿的期刊。"""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    # 過去 5 年該主題的命中（標題包含任一關鍵詞）
    likes = " OR ".join("cr.title_zh LIKE ?" for _ in keywords)
    params = [f"%{kw}%" for kw in keywords]
    topic_rows = con.execute(
        f"""SELECT j.name_zh, COUNT(*) AS n
            FROM case_reports cr
            JOIN journals j ON j.journal_id = cr.journal_id
            WHERE cr.pub_year >= 2021
              AND ({likes})
            GROUP BY j.journal_id
            ORDER BY n DESC""",
        params,
    ).fetchall()
    topic_hits = {r["name_zh"]: r["n"] for r in topic_rows}

    # 各期刊近 3 年平均產出
    recent_rows = con.execute(
        """SELECT j.name_zh, COUNT(*) AS n
           FROM case_reports cr
           JOIN journals j ON j.journal_id = cr.journal_id
           WHERE cr.pub_year >= 2024
           GROUP BY j.journal_id"""
    ).fetchall()
    yearly = {r["name_zh"]: r["n"] / 3.0 for r in recent_rows}

    # 各期刊字數限制
    word_rows = con.execute(
        """SELECT j.name_zh, sg.word_limit
           FROM journals j
           LEFT JOIN submission_guidelines sg ON sg.journal_id = j.journal_id"""
    ).fetchall()
    word_limit = {r["name_zh"]: r["word_limit"] for r in word_rows}

    # 排名邏輯：主題命中 * 2 + 年均產出（鼓勵活躍期刊）
    candidates = []
    for name in set(list(topic_hits) + list(yearly)):
        th = topic_hits.get(name, 0)
        ya = yearly.get(name, 0.0)
        wl = word_limit.get(name)
        score = th * 2 + ya
        if score == 0:
            continue
        reasons = []
        if th >= 3:
            reasons.append(f"近 5 年該主題有 {th} 篇")
        if ya >= 8:
            reasons.append("近年仍持續刊登")
        elif ya < 2:
            reasons.append("近年產量少，注意")
        if wl and target_word_count:
            if target_word_count > wl:
                reasons.append(f"⚠️ 字數可能超標（限 {wl}）")
        candidates.append(JournalReco(
            name=name, topic_hits=th, yearly_avg=ya,
            word_limit=wl, reason="，".join(reasons) or "—",
        ))

    candidates.sort(key=lambda r: r.topic_hits * 2 + r.yearly_avg, reverse=True)
    return candidates[:top_n]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("keywords", nargs="+")
    parser.add_argument("--words", type=int, default=None, help="預估字數")
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()

    recos = recommend(args.keywords, target_word_count=args.words, top_n=args.top)
    print(f"推薦 {len(recos)} 本期刊：\n")
    for i, r in enumerate(recos, 1):
        print(f"{i}. {r}")
