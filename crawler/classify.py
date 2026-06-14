"""用題目關鍵詞把個案報告歸到主診斷分類，看分布。

純文字啟發式，沒做 NLP。誤判難免，目的是給趨勢觀察，不是精準分類。
一篇可能落到多個分類（共病很常見），所以總數會大於文章數。

語意提醒：這裡寫到 nursing_diagnoses 表，但本質上是「主診斷／主題分類」，
不是真正的 NANDA 護理問題。等之後從 PDF 全文抽 NANDA 才會用到真實護理問題。
為了區分，分類名前加上 `主題：` 前綴，方便日後 SQL 過濾。

用法：
    python -m crawler.classify --journal tzuchi           # 只看分布
    python -m crawler.classify --journal tzuchi --write   # 寫進 DB
"""

from __future__ import annotations

import argparse
from collections import Counter

from . import storage

# 分類規則：(分類名, 任一關鍵詞命中即算)
CATEGORIES: list[tuple[str, tuple[str, ...]]] = [
    ("癌症／腫瘤", ("癌", "腫瘤", "淋巴瘤", "白血病", "化療", "放療", "放射線治療", "免疫治療")),
    ("心血管／中風", ("心肌", "心臟", "中風", "腦中風", "腦出血", "心衰", "心因性", "心血管")),
    ("呼吸／COVID", ("肺炎", "肺癌", "呼吸窘迫", "呼吸衰竭", "COPD", "COVID", "新冠", "氣管", "肺動脈高壓", "肺結核", "肺腺癌", "肺塌陷")),
    ("腎臟／透析", ("透析", "腎病", "腎衰", "腎損傷", "尿毒")),
    ("糖尿病／代謝", ("糖尿病", "高血鉀", "代謝", "甲狀腺")),
    ("精神／心理", ("焦慮", "憂鬱", "思覺", "失智", "認知", "正念", "賦權")),
    ("產科／婦兒", ("產婦", "剖腹", "懷孕", "孕婦", "婦", "兒童", "新生兒", "嬰幼", "兒科", "童", "少女", "子宮", "乳癌")),
    ("ICU／重症／急診", ("加護", "重症", "急診", "ICU", "撤除維生", "休克")),
    ("傷口／皮膚／燒傷", ("燒傷", "壓傷", "皮膚", "傷口", "造瘻", "造口", "截肢")),
    ("感染／免疫", ("感染", "愛滋", "弧菌", "蛇咬", "毒蛇", "蜂窩", "敗血")),
    ("骨折／外傷", ("骨折", "脊髓", "外傷")),
    ("末期／安寧／決策", ("末期", "安寧", "撤除維生", "決策衝突", "生命回顧", "醫病共享")),
    ("罕見疾病", ("法布瑞", "克氏症候群", "卵黃囊瘤", "周產期心肌病變")),
]


def categorize(title: str) -> list[str]:
    hits = []
    for name, kws in CATEGORIES:
        if any(kw in title for kw in kws):
            hits.append(name)
    return hits or ["未分類"]


def _get_or_create_dx(con, name_zh: str) -> int:
    row = con.execute(
        "SELECT dx_id FROM nursing_diagnoses WHERE name_zh = ?", (name_zh,)
    ).fetchone()
    if row:
        return row[0]
    cur = con.execute(
        "INSERT INTO nursing_diagnoses (name_zh) VALUES (?)", (name_zh,)
    )
    return cur.lastrowid


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    parser.add_argument("--write", action="store_true",
                        help="把分類結果寫進 nursing_diagnoses + report_nursing_diagnoses")
    args = parser.parse_args()

    from .adapters import get as get_adapter
    adapter = get_adapter(args.journal)

    con = storage.connect()
    journal_id = storage.get_journal_id(con, adapter.journal_name_zh)

    rows = con.execute(
        "SELECT report_id, title_zh FROM case_reports WHERE journal_id = ?",
        (journal_id,),
    ).fetchall()

    total = len(rows)
    bucket = Counter()
    multi = 0
    uncat_titles = []
    if args.write:
        con.execute(
            """DELETE FROM report_nursing_diagnoses
               WHERE report_id IN (SELECT report_id FROM case_reports WHERE journal_id = ?)""",
            (journal_id,),
        )

    for report_id, title in rows:
        cats = categorize(title)
        if "未分類" in cats:
            uncat_titles.append(title)
        if len(cats) > 1:
            multi += 1
        for c in cats:
            bucket[c] += 1
        if args.write:
            for seq, cat in enumerate(cats, start=1):
                dx_id = _get_or_create_dx(con, f"主題：{cat}")
                con.execute(
                    """INSERT OR IGNORE INTO report_nursing_diagnoses
                       (report_id, dx_id, seq) VALUES (?, ?, ?)""",
                    (report_id, dx_id, seq),
                )
    if args.write:
        con.commit()
        print(f"[write] 已寫入 {total} 篇的主題分類\n")

    print(f"{adapter.journal_name_zh}：{total} 篇  （{multi} 篇跨多個分類）\n")
    print(f"{'分類':<18}  篇數  占比")
    print(f"{'-' * 18}  ----  ----")
    for name, n in bucket.most_common():
        pct = n / total * 100
        print(f"{name:<18}  {n:>4}  {pct:5.1f}%")

    if uncat_titles:
        print(f"\n未分類（{len(uncat_titles)} 篇，要的話補關鍵詞）：")
        for t in uncat_titles:
            print(f"  - {t[:60]}")


if __name__ == "__main__":
    main()
