"""SQLite 寫入層。

職責：
- 把 Article 轉成 case_reports 的 INSERT
- 去重：同一個 journal_id + source_url 已存在就跳過
- 不做 schema migration，schema 由 schema.sql / seed.sql 負責
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .base import Article

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_journal_id(con: sqlite3.Connection, name_zh: str) -> int:
    row = con.execute(
        "SELECT journal_id FROM journals WHERE name_zh = ?", (name_zh,)
    ).fetchone()
    if row is None:
        raise RuntimeError(f"journals 表找不到 {name_zh}，先跑 seed.sql")
    return row[0]


def reset_journal(con: sqlite3.Connection, journal_id: int) -> None:
    sub = "SELECT report_id FROM case_reports WHERE journal_id = ?"
    con.execute(f"DELETE FROM full_texts WHERE report_id IN ({sub})", (journal_id,))
    con.execute(f"DELETE FROM report_nursing_diagnoses WHERE report_id IN ({sub})", (journal_id,))
    con.execute(f"DELETE FROM report_frameworks WHERE report_id IN ({sub})", (journal_id,))
    con.execute(f"DELETE FROM report_authors WHERE report_id IN ({sub})", (journal_id,))
    con.execute(f"DELETE FROM case_subjects WHERE report_id IN ({sub})", (journal_id,))
    con.execute("DELETE FROM case_reports WHERE journal_id = ?", (journal_id,))
    con.commit()


def upsert(con: sqlite3.Connection, journal_id: int, art: Article) -> bool:
    """已存在回傳 False，新插入回傳 True。"""
    existing = con.execute(
        "SELECT report_id FROM case_reports WHERE journal_id = ? AND source_url = ?",
        (journal_id, art.source_url),
    ).fetchone()
    if existing:
        return False
    con.execute(
        """INSERT INTO case_reports
           (journal_id, title_zh, title_en, pub_year, pub_month, volume, issue,
            pages, doi, source_url, has_full_text, fetched_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
        (
            journal_id,
            art.title_zh,
            art.title_en,
            art.pub_year,
            art.pub_month,
            art.volume,
            art.issue,
            art.pages,
            art.doi,
            art.source_url,
            art.has_full_text,
        ),
    )
    return True


def count_for_journal(con: sqlite3.Connection, journal_id: int) -> int:
    return con.execute(
        "SELECT COUNT(*) FROM case_reports WHERE journal_id = ?", (journal_id,)
    ).fetchone()[0]
