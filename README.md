# Nursing Case Reports DB

台灣護理個案報告／PICO 文獻摘要層資料庫。

收錄全國 17+ 本護理期刊近 10 年的個案報告與實證護理（PICO）文章
標題、卷期、DOI／DocID，配合 SQLite schema 方便做趨勢分析、
投稿決策、護理問題分布研究。

## 涵蓋

| 來源 | 內容 | 取得方式 |
|---|---|---|
| 慈濟護理雜誌 | 標題 + PDF 全文 | 官網公開資料 |
| 華藝（Airiti） | 標題 + 摘要層（無全文） | 公開 Publication 頁面 |

**本工具不協助下載付費內容**。華藝全文需依個人或機構授權自行於華藝官網下載。

## 架構

```
crawler/
  base.py          # JournalAdapter 介面 + Article dataclass
  storage.py       # SQLite 寫入 + 去重
  run.py           # CLI 入口
  adapters/
    tzuchi.py      # 慈濟護理雜誌
  classify.py      # 題目關鍵詞分類（case_report / ebn_pico / 主題）
  download_pdfs.py # 從 source_url 抓 PDF（僅慈濟公開的）
  parse_pdfs.py    # pdfplumber 抽字數、圖表數
  report.py        # 統計報告產生器

airiti/
  scrape.py        # 華藝摘要層爬蟲（5-10s 禮貌間隔，無登入）
  sample_titles.py # 探勘單期所有標題的小工具

schema.sql, seed.sql     # SQLite schema + 初始期刊資料
journals_comparison.md   # 各期刊比較表
```

## 設計選擇

- Adapter 介面：每本期刊一支 adapter，主流程不動
- 兩層資料：摘要層（公開可爬）+ 全文層（依授權狀況另行處理）
- 規範化分類：主題（topic）vs 類型（kind）分開，方便交叉查詢
- 禮貌爬蟲：所有對外請求 5 秒以上間隔，固定 UA，不重試被擋

## 用法

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
sqlite3 nursing_cases.db < schema.sql
sqlite3 nursing_cases.db < seed.sql

# 爬慈濟（官網）
python -m crawler.run --journal tzuchi
python -m crawler.download_pdfs --journal tzuchi
python -m crawler.parse_pdfs --journal tzuchi
python -m crawler.classify --journal tzuchi --write

# 爬華藝某本（摘要層）
python -m airiti.scrape --pid 0258-4727 --journal "榮總護理" \
    --year-from 2017 --year-to 2026

# 統計報告
python -m crawler.report > REPORT.md
```

## 不公開的部分

`airiti/download.py` 及 `airiti/login.py` 用於從華藝下載付費 PDF，
這需要使用者個人或機構的合法授權，且自動化下載通常違反華藝 ToS。
**這部分不放在公開 repo，請依授權狀況自行手動下載**。

## License

MIT
