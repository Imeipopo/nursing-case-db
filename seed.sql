-- 已查證的初始資料

INSERT INTO journals (name_zh, name_en, publisher, issn, website, open_access_level, indexed_in_airiti, has_independent_site, notes) VALUES
('護理雜誌', 'The Journal of Nursing', '台灣護理學會 (TWNA)', '0047-262x',
 'https://www.twna.org.tw/', 'abstract_only', 1, 1,
 '台灣護理界主流期刊；研究類、個案報告、護理新知皆收'),
('慈濟護理雜誌', 'Tzu Chi Nursing Journal', '慈濟', '1683-1624',
 'https://nursing.tzuchi.com.tw/', 'full', 1, 1,
 '官網提供 PDF 與 e-Book 免費取用'),
('新臺北護理期刊', NULL, '臺北醫學大學護理學院', '1563-1230',
 NULL, 'abstract_only', 1, 0, '投稿須知待補'),
('台灣專科護理師學刊', 'Journal of Taiwan Nurse Practitioners', '台灣專科護理師學會', '2410-325X',
 NULL, 'abstract_only', 1, 0, '投稿須知待補'),
('台大護理雜誌', NULL, '國立臺灣大學醫學院附設醫院護理部', NULL,
 'https://www.ntuh.gov.tw/nurse/', 'unknown', 0, 1,
 '官網有個案報告投稿格式範本 PDF'),
('長庚護理雜誌', NULL, '長庚紀念醫院護理部', NULL,
 'https://www1.cgmh.org.tw/nursing/', 'unknown', 0, 1,
 '可回溯 1990 年第 1 卷起'),
('榮總護理', NULL, '臺北榮民總醫院護理部', NULL,
 'https://wd.vghtpe.gov.tw/vghnur/', 'unknown', 1, 1, '待補'),
('領導護理', NULL, NULL, NULL, NULL, 'unknown', 1, 0, '待補'),
('源遠護理', NULL, NULL, NULL, NULL, 'unknown', 1, 0, '待補'),
('若瑟醫護雜誌', NULL, NULL, NULL, NULL, 'unknown', 1, 0, '待補'),
('護理暨健康照護研究', NULL, NULL, NULL, NULL, 'unknown', 1, 0, '待補'),
('實證護理', NULL, NULL, NULL, NULL, 'unknown', 1, 0, '待補');

-- 投稿須知（先放護理雜誌已查證的部分）
INSERT INTO submission_guidelines
  (journal_id, revision_date, word_limit, abstract_char_limit, figure_table_limit,
   ref_count_typical, ref_format, irb_required, assessment_framework, source_url, raw_notes)
SELECT journal_id, '2024-01-01', 5000, NULL, 5, 15, 'APA7', 1, NULL,
       'https://www.twna.org.tw/WebPad/WebPad.aspx?1x8jyHnXeNRh79y6BEi3Cg==',
       '研究類稿件需 IRB/CRB 審查證明；個案報告約 15 篇參考文獻'
FROM journals WHERE name_zh = '護理雜誌';

-- 常用護理理論／評估架構先建好
INSERT INTO nursing_frameworks (name) VALUES
('Gordon 11 項功能性健康型態'),
('Roy 適應模式'),
('Orem 自我照顧理論'),
('Watson 關懷理論'),
('Neuman 系統模式'),
('Henderson 14 項基本需要');
