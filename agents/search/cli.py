"""python -m agents.search.cli "waterproof shoe under 150" [k]"""
from __future__ import annotations

import sys

from .index import SearchIndex


def main() -> None:
    if len(sys.argv) < 2:
        print('usage: python -m agents.search.cli "<query>" [k]')
        raise SystemExit(1)

    query = sys.argv[1]
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    index = SearchIndex()
    response = index.search_detailed(query, k)

    print(f"query:       {response.query}")
    print(f"keywords:    {response.keywords}")
    print(f"constraints: {response.constraints}")
    print("results:")
    for r in response.results:
        print(f"  {r.product_id}  score={r.score:.3f}  matched={r.matched_keywords}")


if __name__ == "__main__":
    main()
