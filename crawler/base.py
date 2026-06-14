"""JournalAdapter 介面定義。

每本期刊寫一支 adapter 實作這三個方法：
- journal_name_zh：期刊中文名，用來去 journals 表查 journal_id
- iter_articles：產出所有候選個案報告（generator，方便邊抓邊存）

adapter 不負責寫 DB，DB 交給 storage.py 統一處理。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterator


@dataclass
class Article:
    """一筆要寫入 case_reports 的資料。

    欄位對齊 schema.sql 的 case_reports；adapter 只填得到的，其餘留 None。
    去重 key 由 storage 決定（目前用 journal_id + source_url）。
    """

    title_zh: str
    source_url: str
    pub_year: int | None = None
    pub_month: int | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    title_en: str | None = None
    doi: str | None = None
    has_full_text: int = 0


class JournalAdapter(ABC):
    @property
    @abstractmethod
    def journal_name_zh(self) -> str: ...

    @abstractmethod
    def iter_articles(self, *, limit: int = 0) -> Iterator[Article]:
        """產出所有要入庫的個案報告。limit > 0 時只跑前 N 期，方便除錯。"""
