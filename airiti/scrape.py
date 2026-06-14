"""華藝（Airiti）期刊摘要層爬蟲。

流程：
1. 用 Playwright 載入期刊頁，操作「出版年」dropdown 列出每年的所有期數
2. 拿到該年所有 issueID 後，改用 requests 載入每期文章清單頁面（HTML server-side rendered）
3. 解出 DocID + 標題，做題目分類（case_report / ebn_pico / other）
4. 寫進 nursing_cases.db 的 case_reports；DocID 存到 airiti_id

請求節奏：每期之間隨機 5-10 秒（禮貌間隔）；切換年份用 Playwright，間隔短一點 OK。

用法：
    python -m airiti.scrape --pid 0047262x --journal "護理雜誌" --year-from 2017 --year-to 2026
"""

from __future__ import annotations

import argparse
import random
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from crawler import storage

PROFILE_DIR = Path(__file__).resolve().parent / ".profile"
BASE = "https://www.airitilibrary.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}

DOC_RE = re.compile(r"點擊篇名\('([^']+)'")
TITLE_RE = re.compile(r"var docID = '([^']+)';\s*var title = '([^']+)'")

CASE_POS_CARE = ("護理", "照護", "加護", "重症")
CASE_POS_SUBJ = ("一位", "病人", "病患", "患者", "個案", "病童", "產婦", "孕婦", "嬰兒", "新生兒")
CASE_POS_SUBJ_LOOSE = CASE_POS_SUBJ + (
    "案主", "婦女", "兒童", "少女", "少年", "老人", "長者", "成人", "青少年", "病者",
)
CASE_NEG = ("管理師", "撰寫", "送審", "完成率", "正確率", "前景", "討論會")
CASE_NEG_LOOSE = CASE_NEG + (
    "提升", "降低", "改善專案", "品質提升", "改善方案",
)

EBN_KEYWORDS = ("實證", "PICO", "最佳證據", "系統性回顧", "後設分析", "Meta-analysis", "Evidence-Based", "證據實踐")


def classify(title: str, loose: bool = False) -> str | None:
    if any(kw.lower() in title.lower() for kw in EBN_KEYWORDS):
        return "ebn_pico"
    subj = CASE_POS_SUBJ_LOOSE if loose else CASE_POS_SUBJ
    neg = CASE_NEG_LOOSE if loose else CASE_NEG
    if not any(k in title for k in CASE_POS_CARE):
        return None
    if not any(k in title for k in subj):
        return None
    if any(k in title for k in neg):
        return None
    if "經驗" in title:
        return "case_report"
    if loose and ("之護理" in title or "之照護" in title):
        return "case_report"
    return None


def parse_pub_date(label: str) -> tuple[int | None, int | None, str | None, str | None]:
    """從卷期 dropdown text 抽 (year, month, vol, issue)。
    例：'64卷6期 (2017/12)' → (2017, 12, '64', '6')
    """
    m = re.search(r"(\d+)\s*卷\s*(\d+)\s*期.*?\((\d{4})/(\d{1,2})\)", label)
    if not m:
        return (None, None, None, None)
    return (int(m.group(3)), int(m.group(4)), m.group(1), m.group(2))


def list_issues_for_year(page, year: int) -> list[dict]:
    """用 Playwright 切年份，回傳該年所有 issue (value+text)。"""
    page.select_option("select#資訊頁_出版年sel", value=f"{year}_")
    time.sleep(2)
    opts = page.eval_on_selector_all(
        "select#資訊頁_卷期代碼名稱sel option",
        "els => els.map(e => ({value: e.value, text: e.textContent.trim()}))",
    )
    return [o for o in opts if o["value"]]


def fetch_issue_articles(pid: str, year: int, issue_id: str) -> list[tuple[str, str]]:
    """純 requests 抓單一期的文章清單，回傳 [(docid, title), ...]。"""
    url = (
        f"{BASE}/Publication/Information?publicationID={pid}"
        f"&type=%E6%9C%9F%E5%88%8A&tabName=2&issueYear={year}&issueID={issue_id}"
    )
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return TITLE_RE.findall(r.text)


def insert_article(con, journal_id: int, doc_id: str, title: str,
                   pub_year: int | None, pub_month: int | None,
                   volume: str | None, issue: str | None) -> bool:
    # 用 airiti_id (= DocID) 當去重 key
    existing = con.execute(
        "SELECT report_id FROM case_reports WHERE journal_id = ? AND airiti_id = ?",
        (journal_id, doc_id),
    ).fetchone()
    if existing:
        return False
    source_url = f"{BASE}/Article/Detail?DocID={doc_id}"
    con.execute(
        """INSERT INTO case_reports
           (journal_id, title_zh, pub_year, pub_month, volume, issue,
            airiti_id, source_url, has_full_text, fetched_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, datetime('now'))""",
        (journal_id, title, pub_year or 0, pub_month, volume, issue,
         doc_id, source_url),
    )
    return True


def tag_article(con, journal_id: int, doc_id: str, tag: str) -> None:
    row = con.execute(
        "SELECT report_id FROM case_reports WHERE journal_id = ? AND airiti_id = ?",
        (journal_id, doc_id),
    ).fetchone()
    if not row:
        return
    report_id = row[0]
    dx_row = con.execute(
        "SELECT dx_id FROM nursing_diagnoses WHERE name_zh = ?", (f"類型：{tag}",)
    ).fetchone()
    if dx_row:
        dx_id = dx_row[0]
    else:
        cur = con.execute(
            "INSERT INTO nursing_diagnoses (name_zh) VALUES (?)", (f"類型：{tag}",)
        )
        dx_id = cur.lastrowid
    con.execute(
        "INSERT OR IGNORE INTO report_nursing_diagnoses (report_id, dx_id, seq) VALUES (?, ?, 0)",
        (report_id, dx_id),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", required=True, help="PublicationID（通常 = ISSN 去掉連字號）")
    parser.add_argument("--journal", required=True, help="journals 表的 name_zh")
    parser.add_argument("--year-from", type=int, required=True)
    parser.add_argument("--year-to", type=int, required=True)
    parser.add_argument("--sleep-min", type=float, default=5.0)
    parser.add_argument("--sleep-max", type=float, default=10.0)
    args = parser.parse_args()

    con = storage.connect()
    journal_id = storage.get_journal_id(con, args.journal)
    print(f"[start] {args.journal} (journal_id={journal_id}) {args.year_from}-{args.year_to}")

    # Step 1: 用 Playwright 拿 issueIDs per year
    landing = (
        f"{BASE}/Publication/Information?PublicationID={args.pid}"
        f"&type=%e6%9c%9f%e5%88%8a&tabName=2"
    )
    all_issues: list[tuple[int, dict]] = []  # (year, opt)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=True,
            viewport={"width": 1280, "height": 900},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(landing, wait_until="networkidle", timeout=60000)
        for year in range(args.year_to, args.year_from - 1, -1):
            try:
                issues = list_issues_for_year(page, year)
            except Exception as e:
                print(f"[year {year}] 取不到期數：{e}")
                continue
            print(f"[year {year}] {len(issues)} 期")
            for o in issues:
                all_issues.append((year, o))
        ctx.close()

    print(f"\n[plan] 合計 {len(all_issues)} 期要抓")

    # Step 2: requests 拿每期文章清單，分類入庫
    inserted = case_n = pico_n = 0
    for year, opt in all_issues:
        py, pm, vol, iss = parse_pub_date(opt["text"])
        py = py or year
        try:
            arts = fetch_issue_articles(args.pid, year, opt["value"])
        except Exception as e:
            print(f"  ! {opt['text']}：{e}")
            continue
        new_in_issue = 0
        for doc_id, title in arts:
            tag = classify(title)
            if tag is None:
                continue  # 跳過非個案／非 PICO
            if insert_article(con, journal_id, doc_id, title, py, pm, vol, iss):
                inserted += 1
                new_in_issue += 1
                if tag == "case_report":
                    case_n += 1
                else:
                    pico_n += 1
            tag_article(con, journal_id, doc_id, tag)
        con.commit()
        print(f"  {opt['text']}：{len(arts)} 篇候選 → 新增 {new_in_issue}")
        time.sleep(random.uniform(args.sleep_min, args.sleep_max))

    print(f"\n[done] 新增 {inserted} 筆（個案 {case_n}、PICO/實證 {pico_n}）")


if __name__ == "__main__":
    main()
