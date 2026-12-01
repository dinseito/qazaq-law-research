"""Общие функции загрузки данных навыка qazaq-law-research."""
import csv
import pathlib
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("Нужен PyYAML: pip install pyyaml")

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_yaml(path):
    return yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))


def load_sources():
    return {s["id"]: s for s in load_yaml(ROOT / "doctrine" / "sources.yaml")}


def load_cards():
    """Карточки лежат по одной в файле (репозиторий) или пачкой по блокам
    в doctrine/cards/<блок>.yaml (архив для установки в Claude, лимит 200 файлов)."""
    cards = []
    for p in sorted((ROOT / "doctrine" / "cards").rglob("*.yaml")):
        rel = str(p.relative_to(ROOT))
        docs = [d for d in yaml.safe_load_all(p.read_text(encoding="utf-8")) if d]
        bundled = len(docs) > 1 or p.parent.name == "cards"
        for c in docs:
            c["_path"] = f"{rel}#{c.get('id')}" if bundled else rel
            c["_block"] = p.stem if bundled else p.parent.name
            cards.append(c)
    return cards


def load_concepts():
    return {c["id"]: c for c in load_yaml(ROOT / "concepts" / "vocabulary.yaml")}


def load_crosswalk():
    rows = {}
    with open(ROOT / "crosswalks" / "crosswalk.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[(r["act"], r["article"], r["point"], r["edition"])] = r
    return rows


def load_npa():
    """Возвращает {act: {"meta": dict, "units": {номер: текст}}}."""
    acts = {}
    for p in sorted((ROOT / "npa").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
        meta = yaml.safe_load(m.group(1))
        body = m.group(2)
        units = {}
        for um in re.finditer(r"^## (?:Статья|Пункт) ([\d-]+)[^\n]*\n(.*?)(?=^## |\Z)", body, re.S | re.M):
            units[um.group(1)] = body[um.start():um.end()].strip()
        acts[meta["act"]] = {"meta": meta, "units": units, "path": str(p.relative_to(ROOT))}
    return acts


def cite_source(s):
    """Библиографическая строка источника."""
    authors = ", ".join(s.get("authors", []))
    parts = [f"{authors} {s.get('title', '')}".strip()]
    for key in ("container", "publisher"):
        if s.get(key):
            parts.append(s[key])
    if s.get("issue"):
        parts.append(f"№ {s['issue']}")
    year = s.get("year") or s.get("date")
    if year and str(year)[:4] not in " ".join(parts):
        parts.append(str(year))
    if s.get("pages"):
        parts.append(f"с. {s['pages']}" if not str(s["pages"]).endswith("с.") else str(s["pages"]))
    out = []
    for p in parts:
        p = p.strip().rstrip(".")
        if p and not any(p in o for o in out):
            out.append(p)
    res = ""
    for o in out:
        res += o if not res else (" " if res[-1] in "?!" else ". ") + o
    return res + ("" if res.endswith(("?", "!")) else ".")


def best_url(s):
    order = {"publisher": 0, "author": 1, "university": 2, "aggregator": 3, "unknown": 4}
    urls = sorted(s.get("urls") or [], key=lambda u: order.get(u.get("host"), 9))
    return urls[0] if urls else None
