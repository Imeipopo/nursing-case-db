"""下載 case_reports 裡 has_full_text=1 的 PDF 到本地。

存放路徑：<repo>/pdfs/<journal_slug>/<vol>-<iss>/<filename>.pdf
寫入 full_texts.pdf_path（相對路徑），方便後續 PDF 解析。

用法：
    python -m crawler.download_pdfs --journal tzuchi
    python -m crawler.download_pdfs --journal tzuchi --limit 5
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from . import storage

REPO_ROOT = Path(__file__).resolve().parent.parent
PDF_ROOT = REPO_ROOT / "pdfs"

HEADERS = {"User-Agent": "nursing-case-db-research/0.1 (academic)"}

JOURNAL_SLUG = {
    "慈濟護理雜誌": "tzuchi",
}


def local_path(journal_slug: str, vol: str | None, iss: str | None, url: str) -> Path:
    filename = Path(urlparse(url).path).name or "unnamed.pdf"
    issue_dir = f"{vol or 'novol'}-{iss or 'noiss'}"
    return PDF_ROOT / journal_slug / issue_dir / filename


def download(url: str, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(url, headers=HEADERS, timeout=60, stream=True)
    r.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    return dest.stat().st_size


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True, help="adapter 名稱（例如 tzuchi）")
    parser.add_argument("--limit", type=int, default=0, help="只下載前 N 篇")
    args = parser.parse_args()

    from .adapters import get as get_adapter
    adapter = get_adapter(args.journal)
    slug = JOURNAL_SLUG.get(adapter.journal_name_zh, args.journal)

    con = storage.connect()
    journal_id = storage.get_journal_id(con, adapter.journal_name_zh)

    rows = con.execute(
        """SELECT report_id, volume, issue, source_url
           FROM case_reports
           WHERE journal_id = ? AND has_full_text = 1
             AND report_id NOT IN (SELECT report_id FROM full_texts WHERE pdf_path IS NOT NULL)""",
        (journal_id,),
    ).fetchall()

    if args.limit:
        rows = rows[: args.limit]

    print(f"[plan] {adapter.journal_name_zh} 待下載 {len(rows)} 篇")

    ok = 0
    for report_id, vol, iss, url in rows:
        dest = local_path(slug, vol, iss, url)
        rel = dest.relative_to(REPO_ROOT)
        if dest.exists():
            size = dest.stat().st_size
            print(f"  = 已存在 {rel} ({size} bytes)")
        else:
            try:
                size = download(url, dest)
            except requests.HTTPError as e:
                print(f"  ! 失敗 {url}：{e}")
                continue
            print(f"  + {rel} ({size} bytes)")
            time.sleep(1.0)
        con.execute(
            """INSERT OR REPLACE INTO full_texts (report_id, pdf_path)
               VALUES (?, ?)""",
            (report_id, str(rel)),
        )
        con.commit()
        ok += 1

    print(f"\n[done] 成功 {ok}/{len(rows)} 篇")


if __name__ == "__main__":
    main()
