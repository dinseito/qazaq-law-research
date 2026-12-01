#!/usr/bin/env python3
"""Проверка корпуса перед PR. Код возврата 1, если есть ошибки."""
import pathlib
import sys

import yaml

from _lib import ROOT, load_cards, load_concepts, load_crosswalk, load_npa, load_sources

POSITION_TYPES = {"interpretation", "critique", "de-lege-ferenda", "definition",
                  "practice-review", "legislative-history"}
EVIDENCE = {"primary", "author-compilation", "secondary-quote", "secondary-paraphrase"}
STATUSES = {"draft", "verified", "disputed-paraphrase"}
XW_STATUSES = {"unchanged", "amended", "article-amended", "moved", "repealed", "unknown"}
MAX_QUOTE_WORDS = 15
EM_DASH = chr(0x2014)


def main():
    errors, warnings = [], []
    no_norms, article_amended = 0, set()
    sources, concepts, xw, cards = load_sources(), load_concepts(), load_crosswalk(), load_cards()
    acts = load_npa()
    ids = {}

    for s in sources.values():
        if not s.get("authors"):
            errors.append(f"source {s['id']}: нет authors (ст. 19 Закона об авторском праве требует имя автора)")

    for r in xw.values():
        if r["status"] not in XW_STATUSES:
            errors.append(f"crosswalk {r['act']} ст. {r['article']}: неизвестный status {r['status']}")

    skill_md = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    fm = yaml.safe_load(skill_md.split("---")[1])
    if len(fm.get("description", "")) > 200:
        errors.append(f"SKILL.md: description {len(fm['description'])} символов, Claude принимает не больше 200")
    if len(fm.get("name", "")) > 64:
        errors.append("SKILL.md: name длиннее 64 символов")

    for c in cards:
        cid, path = c.get("id"), c["_path"]
        if not cid:
            errors.append(f"{path}: нет id")
            continue
        if cid in ids:
            errors.append(f"{path}: id {cid} уже есть в {ids[cid]}")
        ids[cid] = path
        if "#" not in path and pathlib.Path(path).stem != cid:
            errors.append(f"{path}: имя файла не совпадает с id")
        if c.get("source_id") not in sources:
            errors.append(f"{cid}: source_id {c.get('source_id')} нет в sources.yaml")
        loc = c.get("locator") or {}
        if not (loc.get("page") or loc.get("section") or loc.get("anchor")) and c.get("evidence") == "primary":
            errors.append(f"{cid}: нет ни page, ни section, ни anchor в locator")
        if c.get("position_type") not in POSITION_TYPES:
            errors.append(f"{cid}: position_type {c.get('position_type')} не из списка")
        if c.get("evidence") not in EVIDENCE:
            errors.append(f"{cid}: evidence {c.get('evidence')} не из списка")
        if c.get("evidence", "").startswith("secondary") or c.get("evidence") == "author-compilation":
            r = c.get("reported_in") or {}
            if r.get("source_id") not in sources:
                errors.append(f"{cid}: для {c.get('evidence')} нужен reported_in.source_id из sources.yaml")
        if c.get("status") not in STATUSES:
            errors.append(f"{cid}: status {c.get('status')} не из списка")
        th = c.get("thesis")
        if not th:
            errors.append(f"{cid}: нет thesis (короткий тезис до 12 слов)")
        elif len(th.split()) > 12:
            errors.append(f"{cid}: thesis длиннее 12 слов")
        if not c.get("position"):
            errors.append(f"{cid}: пустая position")
        q = (c.get("quote") or {}).get("text")
        if q and len(q.split()) > MAX_QUOTE_WORDS:
            errors.append(f"{cid}: цитата длиннее {MAX_QUOTE_WORDS} слов ({len(q.split())})")
        for con in c.get("concepts") or []:
            if con not in concepts:
                errors.append(f"{cid}: понятия {con} нет в concepts/vocabulary.yaml")
        if not c.get("concepts"):
            errors.append(f"{cid}: не указано ни одного понятия")
        for n in c.get("norms_at_source") or []:
            key = (n["act"], str(n["article"]), str(n.get("point") or ""), n.get("edition", ""))
            if key not in xw:
                errors.append(f"{cid}: нет строки crosswalk для {key}")
            elif xw[key]["status"] == "unknown":
                warnings.append(f"{cid}: соответствие {key[0]} ст. {key[1]} не сверено (unknown)")
            elif xw[key]["status"] == "article-amended":
                article_amended.add(key)
        if not c.get("norms_at_source"):
            no_norms += 1
        for cp in c.get("court_position") or []:
            if cp["act"] in acts and cp.get("point") and str(cp["point"]) not in acts[cp["act"]]["units"]:
                warnings.append(f"{cid}: {cp['act']} п. {cp['point']} нет в снимке НПА")

    for c in cards:
        for rel in ("disputes", "agrees_with"):
            for t in (c.get("relations") or {}).get(rel) or []:
                if t not in ids:
                    errors.append(f"{c['id']}: relations.{rel} ссылается на несуществующую карточку {t}")

    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in {".md", ".yaml", ".csv", ".py"} and "npa" not in p.parts and ".git" not in p.parts:
            if EM_DASH in p.read_text(encoding="utf-8"):
                errors.append(f"{p.relative_to(ROOT)}: длинное тире (используйте «–» или перестройте фразу)")

    for w in warnings:
        print("ПРЕДУПРЕЖДЕНИЕ:", w)
    for e in errors:
        print("ОШИБКА:", e)
    print(f"\nДолг сверки: карточек без norms_at_source: {no_norms}; "
          f"норм со статусом article-amended (статья менялась, пункт не сверен): {len(article_amended)}.")
    print(f"Карточек: {len(cards)}, источников: {len(sources)}, понятий: {len(concepts)}, "
          f"актов в снимках: {len(acts)}. Ошибок: {len(errors)}, предупреждений: {len(warnings)}.")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
