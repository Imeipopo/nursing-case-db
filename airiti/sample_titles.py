"""不做分類、單純把指定期刊近 N 期所有文章標題印出來，方便看關鍵詞特徵。

用法：
    python -m airiti.sample_titles --pid 17283143 --issues 3
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from airiti.scrape import fetch_issue_articles

PROFILE_DIR = Path(__file__).resolve().parent / ".profile"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", required=True)
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--issues", type=int, default=3)
    args = parser.parse_args()

    url = (
        f"https://www.airitilibrary.com/Publication/Information?PublicationID={args.pid}"
        f"&type=%e6%9c%9f%e5%88%8a&tabName=2"
    )

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=True,
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.select_option("select#資訊頁_出版年sel", value=f"{args.year}_")
        time.sleep(2)
        opts = page.eval_on_selector_all(
            "select#資訊頁_卷期代碼名稱sel option",
            "els => els.map(e => ({value: e.value, text: e.textContent.trim()}))",
        )
        issues = [o for o in opts if o["value"]][: args.issues]
        ctx.close()

    for opt in issues:
        print(f"\n=== {opt['text']} ===")
        try:
            arts = fetch_issue_articles(args.pid, args.year, opt["value"])
        except Exception as e:
            print(f"  ! {e}")
            continue
        for doc_id, title in arts:
            print(f"  {title[:80]}")


if __name__ == "__main__":
    main()
