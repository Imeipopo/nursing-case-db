-- 台灣護理個案報告資料庫 schema v0.1
-- 設計原則：
-- 1. 分層：摘要層（abstract）公開可爬；全文層（full_text）視授權狀況補
-- 2. 規範化護理問題與護理措施，方便後續做「哪些護理問題最容易過稿」的分析
-- 3. 期刊投稿須知獨立成表，方便比較
-- 4. 用 SQLite，所以保守用 TEXT/INTEGER/REAL，不用 ENUM
-- 建議檔名：nursing_cases.db

PRAGMA foreign_keys = ON;

-- 期刊基本資料
CREATE TABLE journals (
    journal_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name_zh               TEXT NOT NULL,
    name_en               TEXT,
    publisher             TEXT,
    issn                  TEXT UNIQUE,
    website               TEXT,
    open_access_level     TEXT CHECK (open_access_level IN ('full', 'abstract_only', 'paywalled', 'unknown'))
                                 DEFAULT 'unknown',
    indexed_in_airiti     INTEGER DEFAULT 0,        -- 0/1
    has_independent_site  INTEGER DEFAULT 0,
    notes                 TEXT
);

-- 投稿須知（每本期刊一筆，可隨時間更新）
CREATE TABLE submission_guidelines (
    guideline_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_id            INTEGER NOT NULL REFERENCES journals(journal_id),
    revision_date         TEXT,                     -- ISO 日期
    word_limit            INTEGER,                  -- 正文字數上限
    abstract_char_limit   INTEGER,                  -- 摘要字數
    figure_table_limit    INTEGER,                  -- 圖表合計
    ref_count_typical     INTEGER,
    ref_format            TEXT,                     -- 例如 'APA7'
    irb_required          INTEGER,                  -- 0/1/-1 (未知)
    assessment_framework  TEXT,                     -- 例如 'Gordon 11 項'
    source_url            TEXT,
    raw_notes             TEXT
);

-- 個案報告主表（摘要層）
CREATE TABLE case_reports (
    report_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    journal_id            INTEGER NOT NULL REFERENCES journals(journal_id),
    title_zh              TEXT NOT NULL,
    title_en              TEXT,
    pub_year              INTEGER NOT NULL,
    pub_month             INTEGER,
    volume                TEXT,
    issue                 TEXT,
    pages                 TEXT,
    doi                   TEXT,
    airiti_id             TEXT,
    abstract_zh           TEXT,
    abstract_en           TEXT,
    keywords_zh           TEXT,                     -- 以分號分隔
    keywords_en           TEXT,
    word_count_estimate   INTEGER,                  -- 從全文或摘要推估
    has_full_text         INTEGER DEFAULT 0,
    source_url            TEXT,
    fetched_at            TEXT,                     -- ISO datetime
    UNIQUE (journal_id, volume, issue, pages, title_zh)
);

-- 作者與單位（多對多）
CREATE TABLE authors (
    author_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name_zh               TEXT,
    name_en               TEXT,
    UNIQUE (name_zh, name_en)
);

CREATE TABLE institutions (
    institution_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name                  TEXT UNIQUE NOT NULL,
    type                  TEXT          -- 醫學中心/區域醫院/地區醫院/學校/其他
);

CREATE TABLE report_authors (
    report_id             INTEGER NOT NULL REFERENCES case_reports(report_id),
    author_id             INTEGER NOT NULL REFERENCES authors(author_id),
    institution_id        INTEGER REFERENCES institutions(institution_id),
    author_order          INTEGER,
    is_corresponding      INTEGER DEFAULT 0,
    PRIMARY KEY (report_id, author_id, author_order)
);

-- 主診斷／個案分類
CREATE TABLE icd_categories (
    category_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    code                  TEXT,                     -- ICD-10 大類碼
    name_zh               TEXT,
    name_en               TEXT
);

-- 護理問題（NANDA 或自由文字）
CREATE TABLE nursing_diagnoses (
    dx_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name_zh               TEXT UNIQUE NOT NULL,
    name_en               TEXT,
    nanda_code            TEXT
);

CREATE TABLE report_nursing_diagnoses (
    report_id             INTEGER NOT NULL REFERENCES case_reports(report_id),
    dx_id                 INTEGER NOT NULL REFERENCES nursing_diagnoses(dx_id),
    seq                   INTEGER,                  -- 第幾個護理問題
    PRIMARY KEY (report_id, dx_id)
);

-- 護理理論／評估架構
CREATE TABLE nursing_frameworks (
    framework_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name                  TEXT UNIQUE NOT NULL      -- Gordon 11、Roy、Orem、Watson...
);

CREATE TABLE report_frameworks (
    report_id             INTEGER NOT NULL REFERENCES case_reports(report_id),
    framework_id          INTEGER NOT NULL REFERENCES nursing_frameworks(framework_id),
    PRIMARY KEY (report_id, framework_id)
);

-- 個案基本特徵（給統計用）
CREATE TABLE case_subjects (
    report_id             INTEGER PRIMARY KEY REFERENCES case_reports(report_id),
    age_group             TEXT,         -- 新生兒/嬰幼兒/兒童/青少年/成人/老年
    sex                   TEXT,         -- M/F/Other
    main_diagnosis        TEXT,
    icd_category_id       INTEGER REFERENCES icd_categories(category_id),
    setting               TEXT          -- ICU/一般病房/門診/居家/長照
);

-- 全文層（拿得到才填）
CREATE TABLE full_texts (
    report_id             INTEGER PRIMARY KEY REFERENCES case_reports(report_id),
    pdf_path              TEXT,
    full_text_md          TEXT,         -- 解析後純文字（Markdown）
    word_count_actual     INTEGER,
    figure_count          INTEGER,
    table_count           INTEGER,
    ref_count             INTEGER,
    section_structure     TEXT          -- JSON 字串，存各段落字數
);

-- 索引
CREATE INDEX idx_reports_journal_year  ON case_reports (journal_id, pub_year);
CREATE INDEX idx_reports_title         ON case_reports (title_zh);
CREATE INDEX idx_rdx_dx                ON report_nursing_diagnoses (dx_id);

-- 範例查詢：「過去 10 年護理雜誌最常出現的護理問題 Top 10」
-- SELECT nd.name_zh, COUNT(*) AS n
-- FROM report_nursing_diagnoses rnd
-- JOIN case_reports cr ON cr.report_id = rnd.report_id
-- JOIN journals j ON j.journal_id = cr.journal_id
-- JOIN nursing_diagnoses nd ON nd.dx_id = rnd.dx_id
-- WHERE j.name_zh = '護理雜誌' AND cr.pub_year >= 2016
-- GROUP BY nd.dx_id
-- ORDER BY n DESC
-- LIMIT 10;
