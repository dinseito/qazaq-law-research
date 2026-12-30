#!/usr/bin/env python3
"""Поиск карточек позиций по понятию, норме, автору или тексту.

Примеры:
  python3 scripts/find.py --list-concepts
  python3 scripts/find.py --concept dolya-v-too
  python3 scripts/find.py --concept dolya-v-too --related
  python3 scripts/find.py --norm gk-op:157
  python3 scripts/find.py --author Климкин
  python3 scripts/find.py --text перерегистрац
  python3 scripts/find.py --coverage

Карточки выдаются по весу: позиция по самому источнику раньше пересказа, норма без
изменений раньше измененной, новый источник раньше старого, монография и комментарий
раньше статьи и тезисов. Сортировка никого не исключает: если по теме большинство
позиций у одной школы, так и останется. Порядок файлов: --order file.
"""
import argparse
import re
import sys

from _lib import (best_url, cite_source, load_cards, load_concepts, load_crosswalk,
                  load_sources)

STATUS_RU = {"unchanged": "норма не менялась", "amended": "НОРМА ИЗМЕНЕНА",
             "moved": "НОРМА ПЕРЕНЕСЕНА", "repealed": "НОРМА УТРАТИЛА СИЛУ",
             "article-amended": "статья менялась после источника, затронут ли этот пункт, НЕ СВЕРЕНО",
             "unknown": "соответствие НЕ СВЕРЕНО"}


EVIDENCE_RANK = {"primary": 0, "author-compilation": 1, "secondary-quote": 2, "secondary-paraphrase": 3}
NORM_RANK = {"unchanged": 0, "article-amended": 1, "unknown": 1, "amended": 2, "moved": 2, "repealed": 3}
TYPE_RANK = {"monograph": 0, "collective-monograph": 0, "commentary": 0,
             "textbook": 1, "textbook-chapter": 1, "book": 1, "chapter": 1, "collection": 1,
             "collection-chapter": 1, "article": 1}


COLLECTIVE = "Коллектив авторов"


def clean_author(a):
    """Имя без пометки в скобках: «(отв. ред.)», «(ред.)», латинское написание."""
    return a if a.startswith(COLLECTIVE) else re.sub(r"\s*\([^)]*\)$", "", a)


def author_aliases(sources):
    """«Диденко А.» -> «Диденко А.Г.», если в корпусе ровно одно полное имя с такой
    фамилией и первым инициалом. При двух и более вариантах имя не меняется."""
    names = {clean_author(a) for s in sources.values() for a in s.get("authors", [])}
    aliases = {}
    for n in names:
        if re.fullmatch(r"\S+ \w\.", n):
            full = [m for m in names if re.fullmatch(re.escape(n) + r"\w\.", m)]
            if len(full) == 1:
                aliases[n] = full[0]
    return aliases


def card_authors(c, sources, aliases):
    """Автор позиции: для пересказа это тот, чья позиция, то есть авторы source_id."""
    names = [clean_author(a) for a in sources.get(c["source_id"], {}).get("authors", [])]
    return list(dict.fromkeys(aliases.get(n, n) for n in names))


def source_year(s):
    """Год источника; если поля year нет, берется год из date. Без даты: 0, в конец."""
    return int(str(s.get("year") or s.get("date") or 0)[:4])


def author_note(per_author, total):
    """Пометка о преобладании одного автора. Коллектив авторов одним автором не считается."""
    if total < 2:
        return ""
    if len(per_author) == 1 and not next(iter(per_author)).startswith(COLLECTIVE):
        return "; все позиции одного автора"
    top = [f"{a} ({n})" for a, n in per_author.items() if n > total / 2 and not a.startswith(COLLECTIVE)]
    if len(top) == 1:
        return f"; больше половины позиций у одного автора: {top[0]}"
    if top:
        return f"; больше половины позиций у соавторов: {', '.join(top)}"
    return ""


def weight(c, sources, xw):
    s = sources.get(c["source_id"], {})
    norms = c.get("norms_at_source") or []
    statuses = [(xw.get((n["act"], str(n["article"]), str(n.get("point") or ""), n.get("edition", ""))) or {}).get("status", "unknown")
                for n in norms] or ["unknown"]
    return (EVIDENCE_RANK.get(c.get("evidence"), 9),
            max(NORM_RANK.get(st, 1) for st in statuses),
            -source_year(s),
            TYPE_RANK.get(s.get("type"), 2),
            c["id"])


def norm_line(n, xw):
    point = n.get("point") or ""
    key = (n["act"], str(n["article"]), str(point), n.get("edition", ""))
    row = xw.get(key)
    label = f"{n['act']} ст. {n['article']}" + (f" п. {point}" if point else "") + f" ({n.get('edition', '?')})"
    if not row:
        return f"{label} -> строки в crosswalk нет: соответствие НЕ СВЕРЕНО"
    cur = f"{row['current_act']} ст. {row['current_article']}" + (f" п. {row['current_point']}" if row['current_point'] else "")
    note = f"; {row['change_note']}" if row["change_note"] else ""
    checked = f" [проверено {row['checked_at']}]" if row["checked_at"] else ""
    return f"{label} -> сейчас: {cur}: {STATUS_RU.get(row['status'], row['status'])}{note}{checked}"


def print_card(c, sources, xw):
    s = sources.get(c["source_id"], {})
    loc = c.get("locator") or {}
    where = []
    if loc.get("page"):
        where.append(f"с. {loc['page']}")
    if loc.get("section"):
        where.append(f"разд. {loc['section']}")
    if loc.get("anchor"):
        where.append(f"опорная фраза: «{loc['anchor']}»")
    url = best_url(s)
    print(f"=== {c['id']}  [{c['status']}; {c['evidence']}; {c['position_type']}]")
    if c.get("thesis"):
        print(f"Тезис: {c['thesis']}")
    print(f"Источник: {cite_source(s)}")
    print(f"Место: {', '.join(where) or 'не указано'}")
    if url and url.get("access") in ("open", "free-view", "captcha"):
        print(f"Ссылка: {url['url']} (доступ: {url.get('access')}, размещено: {url.get('host')})")
    else:
        rs = sources.get((c.get("reported_in") or {}).get("source_id"), {})
        ru = best_url(rs) if rs else None
        if ru:
            print(f"Ссылка: открытого текста нет; в сноске дать «цит. по:» {cite_source(rs)} {ru['url']}")
        else:
            print("Ссылка: открытого текста нет, источника цитирования нет")
    if c.get("reported_in"):
        r = c["reported_in"]
        rs = sources.get(r.get("source_id"), {})
        names = {"page": "с.", "section": "разд.", "anchor": "опорная фраза:"}
        extra = ", ".join(f"{names.get(k, k)} {v}" for k, v in r.items() if k != "source_id")
        print(f"Известно по: {cite_source(rs)} ({extra})")
    print(f"Позиция: {c['position']}")
    if c.get("quote"):
        q = c["quote"]
        print(f"Цитата: «{q['text']}»" + (f" (с. {q['page']})" if q.get("page") else ""))
    for n in c.get("norms_at_source") or []:
        print("Норма в источнике: " + norm_line(n, xw))
    if not c.get("norms_at_source"):
        print("Норма в источнике: не указана; к какой редакции написана позиция, не проверялось")
    for cp in c.get("court_position") or []:
        print(f"Разъяснение ВС: {cp['act']}" + (f" п. {cp['point']}" if cp.get("point") else ""))
    rel = c.get("relations") or {}
    if rel.get("disputes"):
        print("Спорит с: " + ", ".join(rel["disputes"]))
    if rel.get("agrees_with"):
        print("Согласен с: " + ", ".join(rel["agrees_with"]))
    if c.get("notes"):
        print(f"Примечание: {c['notes']}")
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--concept")
    ap.add_argument("--related", action="store_true", help="добавить связанные понятия")
    ap.add_argument("--norm", help="act:article, например gk-op:157")
    ap.add_argument("--author")
    ap.add_argument("--text")
    ap.add_argument("--list-concepts", action="store_true")
    ap.add_argument("--order", choices=["weight", "file"], default="weight",
                    help="порядок выдачи: по весу (по умолчанию) или в порядке файлов")
    ap.add_argument("--coverage", action="store_true")
    a = ap.parse_args()

    cards, sources, concepts, xw = load_cards(), load_sources(), load_concepts(), load_crosswalk()

    if a.list_concepts or a.coverage:
        for cid, c in concepts.items():
            n = sum(cid in (k.get("concepts") or []) for k in cards)
            print(f"{cid:45} {n:3} карт.  {c['label_ru']}")
        return

    selected = cards
    if a.concept:
        if a.concept not in concepts:
            sys.exit(f"Понятия {a.concept} нет в словаре. Список: --list-concepts")
        wanted = {a.concept}
        if a.related:
            wanted |= set(concepts[a.concept].get("related") or [])
        selected = [c for c in selected if wanted & set(c.get("concepts") or [])]
        con = concepts[a.concept]
        print(f"# Понятие: {con['label_ru']} ({a.concept})")
        for n in con.get("norms") or []:
            print(f"Норма: {n['act']} ст. {n['article']}" + (f" п. {n['point']}" if n.get("point") else ""))
        for cp in con.get("court") or []:
            print(f"Разъяснение ВС: {cp['act']}" + (f" п. {cp['point']}" if cp.get("point") else ""))
        for h in con.get("history") or []:
            print(f"История: {h['date']}: {h['event']}")
        print()
    if a.norm:
        act, art = a.norm.split(":")
        selected = [c for c in selected if any(n["act"] == act and str(n["article"]) == art
                                                for n in c.get("norms_at_source") or [])]
    if a.author:
        selected = [c for c in selected
                    if any(a.author.lower() in au.lower() for au in sources.get(c["source_id"], {}).get("authors", []))]
    if a.text:
        t = a.text.lower()
        selected = [c for c in selected if t in (c.get("position") or "").lower()
                    or t in ((c.get("quote") or {}).get("text") or "").lower()]

    if a.order == "weight":
        selected = sorted(selected, key=lambda c: weight(c, sources, xw))
    srcs = {c["source_id"] for c in selected}
    aliases = author_aliases(sources)
    per_author = {}
    for c in selected:
        for au in card_authors(c, sources, aliases):
            per_author[au] = per_author.get(au, 0) + 1
    note = "" if a.author else author_note(per_author, len(selected))
    print(f"# Найдено карточек: {len(selected)}; источников: {len(srcs)}; авторов: {len(per_author)}{note}; "
          f"проверенных юристом: {sum(c['status'] == 'verified' for c in selected)}; "
          f"всего в корпусе: {len(cards)} карточек, {len(sources)} источников\n")
    for c in selected:
        print_card(c, sources, xw)


if __name__ == "__main__":
    main()
