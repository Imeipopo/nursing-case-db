"""階段一分析：題材熱區、護理理論／場域／診斷排行、年度趨勢、期刊題材偏好。

輸入：nursing_cases.db（1,438 筆，1,422 有摘要 + keywords）
輸出：終端機文字報告 + Markdown 檔（analysis/phase1_report.md）

不做 LLM 分析，純規則 + 統計，先把全景畫出來。
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "nursing_cases.db"
OUT_PATH = Path(__file__).resolve().parent / "phase1_report.md"

# 護理理論／評估架構關鍵字（從學界常用清單）
FRAMEWORKS = {
    "Gordon 十一項": ["Gordon", "十一項", "功能性健康型態", "11項"],
    "Roy 適應模式": ["Roy", "羅氏", "適應模式"],
    "Orem 自我照顧": ["Orem", "自我照顧理論", "自我照顧不足"],
    "Watson 關懷理論": ["Watson", "Swanson", "關懷理論", "華森"],
    "Maslow 需求層次": ["Maslow", "馬斯洛", "需求層次"],
    "Neuman 系統模式": ["Neuman", "紐曼", "系統模式"],
    "King 達成目標": ["King", "金恩", "達成目標"],
    "Peplau 人際關係": ["Peplau", "皮普羅"],
    "Henderson 14 項": ["Henderson", "韓德森", "亨德森"],
    "Kolcaba 舒適": ["Kolcaba", "舒適理論", "comfort theory"],
    "預期性悲傷／哀傷": ["預期性哀傷", "預期性悲傷", "預期性失落"],
    "醫病共享決策 SDM": ["醫病共享決策", "shared decision", "SDM"],
    "復原力／韌性": ["復原力", "韌性", "resilience"],
}

# 護理場域
SETTINGS = {
    "急診": ["急診", "ER", "emergency"],
    "加護病房 ICU": ["加護", "ICU", "重症"],
    "安寧 / 末期": ["安寧", "末期", "臨終", "hospice"],
    "居家 / 社區": ["居家", "社區", "出院準備"],
    "長照 / 護理之家": ["長期照護", "長照", "護理之家", "日照中心"],
    "手術房 / 圍術期": ["手術", "術後", "圍術", "全期"],
    "門診 / OPD": ["門診", "OPD", "個案管理"],
    "精神 / 心理": ["精神", "思覺失調", "憂鬱", "焦慮症", "躁鬱"],
    "婦產 / 產後": ["產婦", "孕婦", "產後", "周產", "妊娠"],
    "兒科 / 新生兒": ["兒童", "病童", "新生兒", "早產", "嬰幼兒", "學齡"],
    "腫瘤 / 化療": ["癌", "腫瘤", "化療", "化學治療", "放射"],
    "透析 / 腎臟": ["透析", "腹膜透析", "血液透析", "腎臟移植"],
}

# 大類病種（從 keywords 中找）
DISEASES = {
    "糖尿病": ["糖尿病", "DM", "Diabetes"],
    "高血壓": ["高血壓"],
    "心血管 / 心衰竭": ["心衰竭", "心肌梗塞", "冠心", "心臟衰竭"],
    "腦中風": ["腦中風", "中風", "stroke", "CVA"],
    "COPD / 氣喘": ["慢性阻塞性肺病", "COPD", "氣喘"],
    "腎臟病 / CKD": ["腎臟病", "CKD", "腎衰竭", "末期腎臟病", "ESRD"],
    "肺癌": ["肺癌", "肺腺癌"],
    "乳癌": ["乳癌"],
    "大腸直腸癌": ["大腸癌", "直腸癌", "結腸"],
    "肝癌": ["肝癌"],
    "白血病 / 淋巴瘤": ["白血病", "淋巴瘤"],
    "頭頸癌 / 口腔癌": ["鼻咽癌", "口腔癌", "頭頸"],
    "失智症": ["失智", "Alzheimer"],
    "憂鬱症 / 焦慮症": ["憂鬱症", "焦慮症", "廣泛性焦慮", "重度憂鬱", "重鬱"],
    "思覺失調": ["思覺失調"],
    "外傷 / 骨折": ["骨折", "脊髓損傷", "外傷"],
    "COVID-19": ["COVID", "新冠"],
    "脊髓損傷": ["脊髓損傷"],
}

# 常見護理診斷詞（NANDA 中文常用）
DIAGNOSES = [
    "焦慮", "恐懼", "疼痛", "急性疼痛", "慢性疼痛",
    "活動無耐力", "潛在危險性感染", "感染", "體液容積過量", "體液容積缺失",
    "氣體交換障礙", "氣體交換功能障礙", "呼吸道清除功能失效",
    "皮膚完整性受損", "口腔黏膜完整性受損", "組織灌流不足",
    "睡眠型態紊亂", "營養少於身體需要量", "營養多於身體需要量",
    "預期性哀傷", "預期性悲傷", "無望感", "無力感", "絕望",
    "身體心像紊亂", "自尊紊亂", "自我照顧能力缺失", "自我照顧不足",
    "抉擇衝突", "決策衝突", "知識缺失", "知識不足", "衛教需求",
    "悲傷", "哀傷", "壓力性適應失調", "因應能力失調",
    "家庭因應能力失調", "照顧者角色緊張", "照顧者負荷過重",
    "便秘", "腹瀉", "排尿型態改變", "排泄型態紊亂",
    "跌倒危險性", "潛在危險性跌倒", "受傷危險性",
    "思考過程紊亂", "感覺改變",
]


def count_hits(haystack: str, needles: list[str]) -> int:
    return sum(1 for n in needles if n.lower() in haystack.lower())


def section(title: str) -> str:
    return f"\n## {title}\n\n"


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    rows = con.execute(
        """SELECT cr.report_id, cr.title_zh, cr.abstract_zh, cr.keywords_zh,
                  cr.pub_year, j.name_zh AS journal
           FROM case_reports cr
           JOIN journals j ON j.journal_id = cr.journal_id
           WHERE cr.abstract_zh IS NOT NULL OR cr.keywords_zh IS NOT NULL"""
    ).fetchall()
    total = len(rows)

    framework_count: Counter = Counter()
    setting_count: Counter = Counter()
    disease_count: Counter = Counter()
    diag_count: Counter = Counter()
    journal_diseases: dict[str, Counter] = {}
    year_count: Counter = Counter()
    year_disease: dict[int, Counter] = {}

    for r in rows:
        blob = " ".join(filter(None, [r["title_zh"], r["abstract_zh"] or "", r["keywords_zh"] or ""]))
        kw_blob = (r["keywords_zh"] or "") + " " + (r["title_zh"] or "")
        year = r["pub_year"] or 0
        journal = r["journal"]

        for fw, kws in FRAMEWORKS.items():
            if count_hits(blob, kws):
                framework_count[fw] += 1
        for st, kws in SETTINGS.items():
            if count_hits(blob, kws):
                setting_count[st] += 1
        hits_this = []
        for ds, kws in DISEASES.items():
            if count_hits(blob, kws):
                disease_count[ds] += 1
                hits_this.append(ds)
                year_disease.setdefault(year, Counter())[ds] += 1
        if hits_this:
            jc = journal_diseases.setdefault(journal, Counter())
            for d in hits_this:
                jc[d] += 1
        for dx in DIAGNOSES:
            if dx in blob:
                diag_count[dx] += 1
        if year:
            year_count[year] += 1

    out = []
    out.append("# 階段一分析報告\n")
    out.append(f"資料範圍：{total} 篇個案報告（22 本期刊）\n")
    out.append(f"年份範圍：{min(year_count) if year_count else 'NA'}-{max(year_count) if year_count else 'NA'}\n")

    out.append(section("1. 護理理論／評估架構使用排行"))
    out.append("| 理論 | 篇數 | 佔比 |\n|---|---|---|\n")
    for fw, n in framework_count.most_common():
        out.append(f"| {fw} | {n} | {n/total*100:.1f}% |\n")

    out.append(section("2. 護理場域分佈"))
    out.append("| 場域 | 篇數 | 佔比 |\n|---|---|---|\n")
    for st, n in setting_count.most_common():
        out.append(f"| {st} | {n} | {n/total*100:.1f}% |\n")

    out.append(section("3. 病種分佈"))
    out.append("| 病種 | 篇數 | 佔比 |\n|---|---|---|\n")
    for ds, n in disease_count.most_common():
        out.append(f"| {ds} | {n} | {n/total*100:.1f}% |\n")

    out.append(section("4. 常見護理診斷（高頻字）Top 25"))
    out.append("| 護理診斷 | 篇數 |\n|---|---|\n")
    for dx, n in diag_count.most_common(25):
        out.append(f"| {dx} | {n} |\n")

    out.append(section("5. 年度趨勢（每年篇數）"))
    out.append("| 年份 | 篇數 |\n|---|---|\n")
    for y in sorted(year_count):
        out.append(f"| {y} | {year_count[y]} |\n")

    out.append(section("6. 各期刊題材偏好（Top 3 病種）"))
    out.append("| 期刊 | Top 病種 |\n|---|---|\n")
    for j, c in sorted(journal_diseases.items(), key=lambda x: -sum(x[1].values())):
        top3 = ", ".join(f"{d}({n})" for d, n in c.most_common(3))
        out.append(f"| {j} | {top3} |\n")

    text = "".join(out)
    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(text, encoding="utf-8")
    print(text)
    print(f"\n[done] 報告寫到 {OUT_PATH}")


if __name__ == "__main__":
    main()
