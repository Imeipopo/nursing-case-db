"""華藝（Airiti Library）相關工具。

職責跟 crawler/ 套件分開，因為：
- 華藝是 SPA、要等 JS render，必須走 Playwright，不適合塞進通用爬蟲架構
- 登入態管理屬於這套件獨有的概念
- 抓到的資料最後還是寫回同一個 nursing_cases.db
"""
