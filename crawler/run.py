"""爬蟲 CLI 入口。

用法：
    python -m crawler.run --list
    python -m crawler.run --journal tzuchi
    python -m crawler.run --journal tzuchi --limit 3 --reset
"""

from __future__ import annotations

import argparse

from . import storage
from .adapters import ADAPTERS, get


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true", help="列出已註冊的 adapter")
    parser.add_argument("--journal", help="要跑的 adapter 名稱（見 --list）")
    parser.add_argument("--limit", type=int, default=0, help="只抓前 N 期，除錯用")
    parser.add_argument("--reset", action="store_true",
                        help="清掉該期刊既有 case_reports 後重抓")
    args = parser.parse_args()

    if args.list:
        for name, cls in ADAPTERS.items():
            print(f"  {name:12s}  {cls().journal_name_zh}")
        return

    if not args.journal:
        parser.error("需要 --journal 或 --list")

    adapter = get(args.journal)
    con = storage.connect()
    journal_id = storage.get_journal_id(con, adapter.journal_name_zh)

    if args.reset:
        storage.reset_journal(con, journal_id)
        print(f"[reset] 清掉 {adapter.journal_name_zh} 既有資料")

    new_count = 0
    for art in adapter.iter_articles(limit=args.limit):
        added = storage.upsert(con, journal_id, art)
        if added:
            new_count += 1
            print(f"  + {art.title_zh[:40]}…")
        con.commit()

    total = storage.count_for_journal(con, journal_id)
    print(f"\n[done] 本次新增 {new_count} 筆；{adapter.journal_name_zh} 累計 {total} 筆")


if __name__ == "__main__":
    main()
