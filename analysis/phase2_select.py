"""階段二第 1 步：從 1,422 篇有摘要的個案中，挑出「寫作模板樣本」。

策略：用「Gordon 十一項」+ 各大類病種交集，每組挑 5-8 篇近年代表作。
產出清單後人工確認再下 PDF。

挑選原則：
- 必須提到 Gordon（佔 47.8% 是主流框架）
- 病種覆蓋階段一前 10 大
- 2020 年後優先（近年寫作風格更接近現在投稿規範）
- 每組病種 5-8 篇，總共 50-70 篇
- 已有 PDF 的優先列出來（已可直接分析，不用再下）
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"
OUT_PATH = Path(__file__).resolve().parent / "phase2_samples.md"

# 階段一 Top 病種，附對應關鍵字（與 phase1.py 一致）
TARGET_DISEASES = [
    ("腦中風", ["腦中風", "中風"]),
    ("糖尿病", ["糖尿病"]),
    ("心血管_心衰竭", ["心衰竭", "心肌梗塞", "冠心", "心臟衰竭"]),
    ("頭頸癌_口腔癌", ["鼻咽癌", "口腔癌", "頭頸"]),
    ("乳癌", ["乳癌"]),
    ("大腸直腸癌", ["大腸癌", "直腸癌"]),
    ("肺癌", ["肺癌", "肺腺癌"]),
    ("外傷_骨折", ["骨折", "脊髓損傷"]),
    ("白血病_淋巴瘤", ["白血病", "淋巴瘤"]),
    ("COPD_氣喘", ["慢性阻塞性肺病", "COPD", "氣喘"]),
    ("失智症", ["失智"]),
    ("COVID-19", ["COVID", "新冠"]),
]

PER_GROUP = 6
RECENT_FROM = 2020


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    out_lines = ["# 階段二樣本清單（Phase 2 sample picks）\n\n"]
    out_lines.append(f"原則：Gordon 十一項 + 病種交集，每組挑 {PER_GROUP} 篇 ≥{RECENT_FROM} 年的近年作品。\n\n")

    total_picks = 0
    have_pdf_total = 0

    for label, kws in TARGET_DISEASES:
        # 條件：有 Gordon、有病種關鍵字、有摘要、≥RECENT_FROM
        gordon_clause = "(title_zh LIKE '%Gordon%' OR abstract_zh LIKE '%Gordon%' OR title_zh LIKE '%十一項%' OR abstract_zh LIKE '%十一項%' OR title_zh LIKE '%功能性健康型態%' OR abstract_zh LIKE '%功能性健康型態%')"
        disease_clauses = " OR ".join([
            f"title_zh LIKE '%{k}%' OR abstract_zh LIKE '%{k}%' OR keywords_zh LIKE '%{k}%'"
            for k in kws
        ])

        sql = f"""
            SELECT cr.report_id, cr.title_zh, cr.pub_year, cr.volume, cr.issue,
                   cr.airiti_id, j.name_zh AS journal,
                   ft.pdf_path
            FROM case_reports cr
            JOIN journals j ON j.journal_id = cr.journal_id
            LEFT JOIN full_texts ft ON ft.report_id = cr.report_id
            WHERE {gordon_clause}
              AND ({disease_clauses})
              AND cr.pub_year >= {RECENT_FROM}
              AND cr.abstract_zh IS NOT NULL
            ORDER BY (ft.pdf_path IS NOT NULL) DESC, cr.pub_year DESC
            LIMIT {PER_GROUP}
        """
        rows = con.execute(sql).fetchall()

        out_lines.append(f"## {label}（{len(rows)} 篇）\n\n")
        if not rows:
            out_lines.append("_該組合無符合樣本_\n\n")
            continue
        out_lines.append("| # | 期刊 | 年 | 卷期 | 標題 | PDF |\n|---|---|---|---|---|---|\n")
        for i, r in enumerate(rows, 1):
            has_pdf = "已有" if r["pdf_path"] else "需下載"
            if r["pdf_path"]:
                have_pdf_total += 1
            out_lines.append(
                f"| {i} | {r['journal']} | {r['pub_year']} | {r['volume']}-{r['issue']} | {r['title_zh'][:40]} | {has_pdf} |\n"
            )
        out_lines.append("\n")
        total_picks += len(rows)

    out_lines.append("---\n\n")
    out_lines.append(f"**合計樣本**：{total_picks} 篇｜**已有 PDF**：{have_pdf_total} 篇｜**待下載**：{total_picks - have_pdf_total} 篇\n")

    text = "".join(out_lines)
    OUT_PATH.write_text(text, encoding="utf-8")
    print(text)
    print(f"\n[done] 寫到 {OUT_PATH}")


if __name__ == "__main__":
    main()
