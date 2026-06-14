"""慈濟護理雜誌 adapter。

官網 https://nursing.tzuchi.com.tw 結構單純：
- 目錄頁列出所有「第 X 卷 Y 期」連結
- 點進去就是該期文章清單，個案報告是 PDF 連結
- 用標題關鍵詞挑出個案報告
"""

from __future__ import annotations

import re
import time
from typing import Iterator
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from ..base import Article, JournalAdapter

BASE = "https://nursing.tzuchi.com.tw"
INDEX_URLS = (
    f"{BASE}/index.php/lists",                    # 22 卷以後（慈濟護理雜誌）
    f"{BASE}/index.php/suo-you-za-zhi",           # 5-21 卷（舊名「志為護理」）archive
)

CASE_POSITIVE_CARE = ("護理", "照護", "加護", "重症")
CASE_POSITIVE_SUBJECT = ("一位", "病人", "病患", "患者", "個案", "病童", "產婦", "孕婦", "嬰兒", "新生兒")
CASE_NEGATIVE = ("管理師", "撰寫", "送審", "完成率", "正確率", "馬拉松", "前景", "討論會")

HEADERS = {
    "User-Agent": "nursing-case-db-research/0.1 (academic, polite, 1 req/s)"
}

_CN_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}


def _cn_to_int(s: str) -> str:
    if not s:
        return ""
    if s.isdigit():
        return s
    if s in _CN_NUM:
        return str(_CN_NUM[s])
    if s.startswith("十"):
        return str(10 + _CN_NUM.get(s[1:], 0))
    if "十" in s:
        head, tail = s.split("十", 1)
        return str(_CN_NUM.get(head, 0) * 10 + _CN_NUM.get(tail, 0))
    return s


def _parse_volume_issue(label: str) -> tuple[str, str]:
    m = re.search(r"第([一二三四五六七八九十百\d]+)卷([一二三四五六七八九十\d]+)期", label)
    if not m:
        return ("", "")
    return (_cn_to_int(m.group(1)), _cn_to_int(m.group(2)))


def _is_case_report(title: str) -> bool:
    if "經驗" not in title:
        return False
    if not any(kw in title for kw in CASE_POSITIVE_CARE):
        return False
    if not any(kw in title for kw in CASE_POSITIVE_SUBJECT):
        return False
    if any(bad in title for bad in CASE_NEGATIVE):
        return False
    return True


def _split_title(raw: str) -> tuple[str, str | None]:
    """慈濟把「中文題目 文／作者 English Title」串在同一個 a 標籤裡。

    用 '文／' 切中英文邊界；切不到就整串當中文題目。
    """
    if "文／" in raw:
        zh, rest = raw.split("文／", 1)
        en_match = re.search(r"[A-Za-z][A-Za-z0-9 ,.&:\-–'’]{8,}", rest)
        return zh.strip(), (en_match.group(0).strip() if en_match else None)
    return raw.strip(), None


def _fetch(url: str) -> BeautifulSoup:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    r.encoding = r.apparent_encoding or "utf-8"
    return BeautifulSoup(r.text, "lxml")


class TzuchiAdapter(JournalAdapter):
    @property
    def journal_name_zh(self) -> str:
        return "慈濟護理雜誌"

    def iter_articles(self, *, limit: int = 0) -> Iterator[Article]:
        issues: list[tuple[str, str]] = []
        seen: set[str] = set()
        for index_url in INDEX_URLS:
            print(f"[index] 抓目錄頁 {index_url}")
            soup = _fetch(index_url)
            before = len(issues)
            for a in soup.find_all("a", href=True):
                text = (a.get_text() or "").strip()
                href = a["href"]
                if not text or "卷" not in text or "期" not in text:
                    continue
                url = urljoin(BASE, href)
                if url in seen:
                    continue
                seen.add(url)
                issues.append((text, url))
            print(f"[index]   本頁新增 {len(issues) - before} 期")

        print(f"[index] 合計 {len(issues)} 期")
        if limit:
            issues = issues[:limit]

        for label, url in issues:
            vol, iss = _parse_volume_issue(label)
            print(f"[issue] {label}  vol={vol} iss={iss}")
            try:
                page = _fetch(url)
            except requests.HTTPError as e:
                print(f"  ! 跳過：{e}")
                continue

            pub_year = (2001 + int(vol)) if vol else None

            for a in page.find_all("a", href=True):
                href = a["href"]
                title = (a.get_text() or "").strip()
                if not title or len(title) < 8:
                    continue
                is_pdf = href.lower().endswith(".pdf")
                is_paper = "/column/paper/" in href
                if not (is_pdf or is_paper):
                    continue
                if not _is_case_report(title):
                    continue
                title_zh, title_en = _split_title(title)
                art_vol, art_iss, art_year = vol, iss, pub_year
                m = re.search(r"/images/pdf/(\d+)-(\d+)/", href)
                if m:
                    art_vol, art_iss = m.group(1), m.group(2)
                    art_year = 2001 + int(art_vol)
                yield Article(
                    title_zh=title_zh,
                    title_en=title_en,
                    source_url=urljoin(BASE, href),
                    pub_year=art_year,
                    volume=art_vol or None,
                    issue=art_iss or None,
                    has_full_text=1 if is_pdf else 0,
                )

            time.sleep(1.0)
