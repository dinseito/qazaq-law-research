#!/usr/bin/env python3
"""Преобразует сохраненный браузером JSON с полным текстом акта adilet в npa/<act>.md.

JSON: {"code", "url", "snapshot_at", "status", "title", "text"}.
  python3 tools/npa_from_json.py gk-op qlr_npa_K940001000_.json "Гражданский кодекс РК (Общая часть) от 27.12.1994"
  python3 tools/npa_from_json.py np-vs-2008-2 qlr_npa_P08000002S_.json "НП ВС РК от 10.07.2008 № 2 ..." --points
"""
import argparse
import json
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def clean(s):
    s = re.sub(r"Примечание ИЗПИ![^\n]*(\n[^\n]+)*", "", s)
    s = re.split(r"\n(?:Глава|ГЛАВА|Параграф|Подраздел|РАЗДЕЛ|Раздел) [^\n]*\n", s + "\n")[0]
    s = re.split(r"\n(?:Президент\n|Поиск в тексте|© 20\d\d )", s)[0]
    s = re.sub(r"\n{2,}", "\n", s)
    s = re.sub(r"[ \t ]+", " ", s)
    return s.strip()


def split(text, points):
    pat = r"\n(\d+(?:-\d+)?)\. " if points else r"\nСтатья (\d+(?:-\d+)?)\. "
    idx = list(re.finditer(pat, text))
    units = {}
    for k, m in enumerate(idx):
        end = idx[k + 1].start() if k + 1 < len(idx) else len(text)
        s = clean(text[m.start() + 1:end])
        if len(s) > len(units.get(m.group(1), "")):
            units[m.group(1)] = s
    return units


def keynum(u):
    return [int(x) for x in u.split("-")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("act")
    ap.add_argument("json_path")
    ap.add_argument("title")
    ap.add_argument("--points", action="store_true")
    a = ap.parse_args()
    d = json.loads(pathlib.Path(a.json_path).read_text(encoding="utf-8"))
    text = d["text"]
    if a.points:
        start = text.find("постановляет:")
        text = text[start:] if start > 0 else text
    units = split(text, a.points)
    meta = {
        "act": a.act, "title": a.title, "adilet_code": d["code"], "url": d["url"].split("?")[0],
        "status_on_adilet": d.get("status"), "snapshot_at": d["snapshot_at"][:10],
        "scope": f"весь акт ({len(units)} {'пунктов' if a.points else 'статей'})",
        "note": "Официальный текст, ст. 8 подп. 1 Закона РК «Об авторском праве и смежных правах». "
                "Пометки «Примечание ИЗПИ» удалены, сноски об изменениях сохранены.",
    }
    body = []
    for u in sorted(units, key=keynum):
        s = units[u]
        if a.points:
            body.append(f"## Пункт {u}\n\n{s}\n")
        else:
            first, _, rest = s.partition("\n")
            body.append(f"## {first}\n\n{rest}\n")
    out = "---\n" + yaml.dump(meta, allow_unicode=True, sort_keys=False, width=1000) + "---\n\n" + "\n".join(body)
    (ROOT / "npa" / f"{a.act}.md").write_text(out, encoding="utf-8")
    print(a.act, len(units))


if __name__ == "__main__":
    main()
