#!/usr/bin/env python3
"""Сводка корпуса: авторы, источники, понятия с покрытием. Используется для README и references/authors.md.

  python3 scripts/stats.py            # краткая сводка
  python3 scripts/stats.py --authors  # таблица авторов в Markdown
"""
import collections
import sys

from _lib import load_cards, load_concepts, load_npa, load_sources


def main():
    cards, sources, concepts, acts = load_cards(), load_sources(), load_concepts(), load_npa()
    by_author = collections.defaultdict(lambda: {"cards": 0, "sources": set(), "primary": 0})
    for c in cards:
        s = sources.get(c["source_id"], {})
        for a in s.get("authors", []):
            name = a.replace(" (отв. ред.)", "")
            by_author[name]["cards"] += 1
            by_author[name]["sources"].add(c["source_id"])
            if c.get("evidence") == "primary":
                by_author[name]["primary"] += 1
    if "--authors" in sys.argv:
        print("| Автор | Позиций | из них по самому источнику | Источников |")
        print("|---|---|---|---|")
        for a, d in sorted(by_author.items(), key=lambda x: -x[1]["cards"]):
            print(f"| {a} | {d['cards']} | {d['primary']} | {len(d['sources'])} |")
        return
    covered = sum(1 for k in concepts if any(k in (c.get("concepts") or []) for c in cards))
    print(f"Карточек: {len(cards)}; источников: {len(sources)}; авторов: {len(by_author)}; "
          f"понятий: {len(concepts)} (с позициями: {covered}); актов в снимках: {len(acts)}")
    print("По блокам:", dict(collections.Counter(c["_block"] for c in cards)))
    print("По виду доказательства:", dict(collections.Counter(c.get("evidence") for c in cards)))


if __name__ == "__main__":
    main()
