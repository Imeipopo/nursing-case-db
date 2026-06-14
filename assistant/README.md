# Assistant — 護理個案報告寫作輔助

MVP 路徑：B 模式生成草稿 → A 模式改寫 → 檢查送出。

## 當前進度（2026-06-14）

資料端骨架完成：

- `assistant/search.py` — 關鍵詞／診斷搜尋相似個案
- `assistant/recommend.py` — 期刊推薦
- `assistant/citations.py` — 引用候選池
- `assistant/__init__.py`

可用 CLI 跑：

```bash
python -m assistant.search 糖尿病 --limit 10
python -m assistant.recommend 糖尿病 心血管 --words 5000 --top 5
python -m assistant.citations 糖尿病 --top 5
```

## 待做（依優先序）

### 第一階段：B 模式（草稿生成）
- [ ] `assistant/draft.py` — 接收個案資料、呼叫 Claude API、生結構化草稿
- [ ] 整合 `search.py` + `citations.py` 的結果當 LLM context
- [ ] 8 段標準骨架：摘要、前言、文獻查證、個案介紹、護理評估、護理問題與措施、結果評值、討論

### 第二階段：A 模式（改寫輔助）
- [ ] `assistant/rewrite.py` — 段落即時建議（節制 API 呼叫頻率）
- [ ] 並排比對 UI（草稿 vs 學弟妹改寫）

### 第三階段：檢查
- [ ] `assistant/checks.py` — 字數、結構、引用驗證、相似度
- [ ] 相似度 < 60% 才能匯出

### 第四階段：介面
- [ ] Flask／FastAPI 後端
- [ ] 簡易 HTML 表單 + 並排編輯介面
- [ ] 匯出 Word 檔（python-docx）

### 第五階段：付費／部署
- [ ] 使用次數計算
- [ ] 付款整合
- [ ] 部署（Railway／Cloudflare）

## 技術選擇

- LLM：Claude Sonnet 4.6（性價比甜蜜點）
- Prompt cache：DB 上下文重複使用，70-90% 成本節省
- 後端：FastAPI（async 支援好，文件自動產出）
- 前端：先做 HTMX + Tailwind（不要 SPA，學弟妹用瀏覽器直接開）

## 倫理紅線

詳見 `feedback_airiti_tos.md`（爬蟲面）跟以下這條（寫作面）：

- ✅ 結構建議、引用推薦、邏輯回饋、潤稿
- ✅ 生成「改寫用」草稿，但**強制學弟妹改寫**（相似度檢查）
- ❌ 直接生成可投稿全文、未經改寫匯出
