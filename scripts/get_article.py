#!/usr/bin/env python3
"""Текст статьи или пункта из снимка НПА.

Примеры:
  python3 scripts/get_article.py --list
  python3 scripts/get_article.py gk-op 157
  python3 scripts/get_article.py np-vs-2008-2 6
"""
import sys

from _lib import load_npa


def main():
    acts = load_npa()
    if len(sys.argv) < 2 or sys.argv[1] == "--list":
        for act, d in acts.items():
            m = d["meta"]
            print(f"{act:15} снимок {m['snapshot_at']}  {m['title']}")
            print(f"{'':15} {m['url']}  единицы: {', '.join(d['units'])}")
        return
    act = sys.argv[1]
    if act not in acts:
        sys.exit(f"Акта {act} нет в снимках. Список: --list")
    d, m = acts[act], acts[act]["meta"]
    print(f"[{m['title']}]")
    print(f"[снимок {m['snapshot_at']}, статус на adilet: {m.get('status_on_adilet')}, {m['url']}]")
    print(f"[объем снимка: {m.get('scope')}]\n")
    if len(sys.argv) < 3:
        print("Единицы в снимке: " + ", ".join(d["units"]))
        return
    unit = sys.argv[2]
    if unit not in d["units"]:
        sys.exit(f"Единицы {unit} нет в снимке. Сверить текст на adilet: {m['url']}")
    print(d["units"][unit])


if __name__ == "__main__":
    main()
