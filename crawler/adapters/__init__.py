"""期刊 adapter 註冊表。

要新增一本期刊：
1. 在這個目錄下新建 xxx.py，class 繼承 JournalAdapter
2. 在下面 ADAPTERS 字典登記一筆
"""

from __future__ import annotations

from ..base import JournalAdapter
from .tzuchi import TzuchiAdapter

ADAPTERS: dict[str, type[JournalAdapter]] = {
    "tzuchi": TzuchiAdapter,
}


def get(name: str) -> JournalAdapter:
    if name not in ADAPTERS:
        raise KeyError(f"未知 adapter：{name}，可用：{', '.join(ADAPTERS)}")
    return ADAPTERS[name]()
