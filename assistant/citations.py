"""引用候選池——給定主題，找 DB 裡可引用的歷史個案／文獻。

目前只用 DB 裡的標題層資料；之後可整合 PubMed、衛福部指引等外部源。
"""

from __future__ import annotations

from .search import CaseHit, search_by_keywords


def candidates(keywords: list[str], top_n: int = 10) -> list[CaseHit]:
    """從 DB 抓主題相關的引用候選。重點是：每一筆都有 source_url，學弟妹要能點過去驗證。"""
    return search_by_keywords(keywords, limit=top_n)


def format_citation(hit: CaseHit) -> str:
    """生成接近 APA 7 的引用骨架（缺作者欄位，學弟妹要自己補）。"""
    year = hit.year or "n.d."
    vol_iss = f"{hit.volume or '?'}({hit.issue or '?'})"
    url = hit.source_url or ""
    return f"[作者]. ({year}). {hit.title}. 《{hit.journal}》, {vol_iss}. {url}"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("keywords", nargs="+")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    cs = candidates(args.keywords, top_n=args.top)
    print(f"找到 {len(cs)} 篇候選引用：\n")
    for c in cs:
        print(format_citation(c))
        print()
