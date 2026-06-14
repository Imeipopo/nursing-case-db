"""產生「給學弟妹的投稿參考報告」——統計各期刊個案報告／PICO 數量、近年趨勢、主題分布。

用法：
    python -m crawler.report               # 印到 stdout
    python -m crawler.report > report.md   # 存檔
"""

from __future__ import annotations

from collections import defaultdict

from . import storage


def main() -> None:
    con = storage.connect()

    # 各期刊個案與 PICO 數量
    journals = con.execute(
        """SELECT j.journal_id, j.name_zh, COUNT(cr.report_id)
           FROM journals j
           LEFT JOIN case_reports cr ON cr.journal_id = j.journal_id
           GROUP BY j.journal_id
           HAVING COUNT(cr.report_id) > 0
           ORDER BY 3 DESC"""
    ).fetchall()

    print("# 護理個案報告／PICO 投稿參考報告\n")
    print(f"資料來源：1,400+ 筆台灣護理期刊文章標題（華藝摘要層 + 慈濟官網）")
    print(f"統計時間：2026-06-14\n")

    print("## 一、各期刊收錄量\n")
    print("| 期刊 | 個案報告 | PICO/實證 | 合計 | 近三年平均/年 |")
    print("|---|---:|---:|---:|---:|")

    rows = []
    for jid, name, total in journals:
        case_n = con.execute(
            """SELECT COUNT(*) FROM report_nursing_diagnoses r
               JOIN nursing_diagnoses nd ON nd.dx_id = r.dx_id
               JOIN case_reports cr ON cr.report_id = r.report_id
               WHERE cr.journal_id = ? AND nd.name_zh = '類型：case_report'""",
            (jid,),
        ).fetchone()[0]
        pico_n = con.execute(
            """SELECT COUNT(*) FROM report_nursing_diagnoses r
               JOIN nursing_diagnoses nd ON nd.dx_id = r.dx_id
               JOIN case_reports cr ON cr.report_id = r.report_id
               WHERE cr.journal_id = ? AND nd.name_zh = '類型：ebn_pico'""",
            (jid,),
        ).fetchone()[0]
        # 近三年（2024-2026）平均
        recent = con.execute(
            "SELECT COUNT(*) FROM case_reports WHERE journal_id = ? AND pub_year >= 2024",
            (jid,),
        ).fetchone()[0]
        rows.append((name, case_n, pico_n, total, recent / 3))

    rows.sort(key=lambda r: r[3], reverse=True)
    for name, c, p, t, r in rows:
        print(f"| {name} | {c} | {p} | {t} | {r:.1f} |")

    print("\n## 二、近 10 年個案報告產量趨勢（前 8 大本）\n")
    top_names = [r[0] for r in rows[:8]]
    print("| 年份 |", " | ".join(top_names), "|")
    print("|---|" + "---|" * len(top_names))
    yearly = defaultdict(lambda: defaultdict(int))
    for name in top_names:
        for yr, n in con.execute(
            """SELECT pub_year, COUNT(*) FROM case_reports
               WHERE journal_id = (SELECT journal_id FROM journals WHERE name_zh = ?)
                 AND pub_year BETWEEN 2017 AND 2026
               GROUP BY pub_year""",
            (name,),
        ):
            yearly[yr][name] = n
    for yr in sorted(yearly):
        cells = [str(yearly[yr].get(n, 0)) for n in top_names]
        print(f"| {yr} |", " | ".join(cells), "|")

    print("\n## 三、慈濟護理雜誌主題分布（已有 full text 分析）\n")
    print("這是目前唯一有完整 PDF 全文分析的期刊。\n")
    print("| 主題 | 篇數 | 占比 |")
    print("|---|---:|---:|")
    rows3 = con.execute(
        """SELECT nd.name_zh, COUNT(*)
           FROM report_nursing_diagnoses r
           JOIN nursing_diagnoses nd ON nd.dx_id = r.dx_id
           JOIN case_reports cr ON cr.report_id = r.report_id
           WHERE cr.journal_id = (SELECT journal_id FROM journals WHERE name_zh = '慈濟護理雜誌')
             AND nd.name_zh LIKE '主題：%'
           GROUP BY nd.dx_id ORDER BY 2 DESC"""
    ).fetchall()
    total_themes = sum(n for _, n in rows3)
    for theme, n in rows3:
        pct = n / total_themes * 100
        print(f"| {theme[3:]} | {n} | {pct:.1f}% |")

    print("\n## 四、慈濟全文字數統計\n")
    stats = con.execute(
        """SELECT COUNT(*), AVG(word_count_actual), MIN(word_count_actual),
                  MAX(word_count_actual)
           FROM full_texts WHERE word_count_actual IS NOT NULL"""
    ).fetchone()
    print(f"- 樣本數：{stats[0]} 篇")
    print(f"- 平均字數（CJK 字元）：{int(stats[1])}")
    print(f"- 最少：{stats[2]}　最多：{stats[3]}")
    print(f"- 對比「護理雜誌」5,000 字上限：慈濟篇幅普遍寬鬆")

    print("\n## 五、投稿建議（給學弟妹）\n")
    print("""
**主投個案報告**：選量大、近年仍持續刊登的期刊。從上表「近三年平均/年」≥ 5 的：
慈濟護理雜誌、領導護理、高雄護理雜誌、長庚護理雜誌、腫瘤護理雜誌、馬偕護理雜誌、台大護理雜誌、榮總護理。

**主投 PICO／實證**：護理暨健康照護研究、護理雜誌、台灣專科護理師學刊、榮總護理、高雄護理雜誌。

**字數準備**：慈濟可寫到 9,000 字左右；護理雜誌限 5,000 字（最嚴）。其他期刊字數限制需個別查投稿須知。

**注意期刊狀態**：實證護理（停刊於 2008）、護理研究（停刊於 2001）、馬偕專科（停刊於 2003）——不要再投這幾本。
""")


if __name__ == "__main__":
    main()
