#!/usr/bin/env python3
"""Снимок статей НПА с adilet.zan.kz в npa/<act>.md.

Для мейнтейнеров. adilet отдает текст только после выполнения JavaScript, поэтому
нужен браузерный движок:

  pip install playwright pyyaml && playwright install chromium
  python3 tools/snapshot_npa.py zakon-too Z980000220_ 2 8 11 21 28 29 31 34 37-1 50
  python3 tools/snapshot_npa.py np-vs-2008-2 P08000002S_ --points 3 4 5 6

Без списка единиц снимается весь акт. Скрипт перезаписывает файл; сравните изменения
через git diff и проверьте сноски об изменениях перед коммитом.

Статус: в версии 0.1 не протестирован. Снимки 0.1 сделаны тем же алгоритмом вручную
через встроенный браузер. Если adilet ограничит доступ с серверов GitHub Actions,
запускайте скрипт локально.
"""
import argparse
import datetime
import pathlib
import re

import yaml
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


def fetch_text(code):
    url = f"https://adilet.zan.kz/rus/docs/{code}"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(url, wait_until="networkidle", timeout=90000)
        page.wait_for_timeout(3000)
        text = page.inner_text("body")
        b.close()
    return url, text


def split_units(text, points):
    pattern = r"\n(\d+(?:-\d+)?)\. " if points else r"\nСтатья (\d+(?:-\d+)?)\. "
    idx = list(re.finditer(pattern, text))
    units = {}
    for k, m in enumerate(idx):
        end = idx[k + 1].start() if k + 1 < len(idx) else len(text)
        s = text[m.start() + 1:end]
        s = re.sub(r"Примечание ИЗПИ![^\n]*(\n[^\n]+)*", "", s)
        s = re.sub(r"\n(Глава|ГЛАВА|Параграф|Подраздел|Раздел|РАЗДЕЛ) [\s\S]*$", "", s)
        s = re.sub(r"\n{2,}", "\n", s)
        s = re.sub(r"[ \t]+", " ", s).strip()
        units.setdefault(m.group(1), s)
    return units


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("act")
    ap.add_argument("code")
    ap.add_argument("units", nargs="*")
    ap.add_argument("--points", action="store_true", help="структурная единица: пункт (для НП ВС)")
    ap.add_argument("--title", default=None)
    a = ap.parse_args()

    url, text = fetch_text(a.code)
    status = re.search(r"\n(Обновленный|Действующий|Утративший силу|Новый)\n", text)
    units = split_units(text, a.points)
    wanted = a.units or list(units)
    missing = [u for u in wanted if u not in units]
    if missing:
        print("Не найдены единицы:", ", ".join(missing))

    meta = {
        "act": a.act,
        "title": a.title or text.split("\n")[1].strip(),
        "adilet_code": a.code,
        "url": url,
        "status_on_adilet": status.group(1) if status else None,
        "snapshot_at": datetime.date.today().isoformat(),
        "scope": "весь акт" if not a.units else "выборка: " + ", ".join(wanted),
        "note": "Официальный текст. Пометки «Примечание ИЗПИ» удалены, сноски об изменениях сохранены.",
    }
    label = "Пункт" if a.points else "Статья"
    body = []
    for u in wanted:
        if u in units:
            first, _, rest = units[u].partition("\n")
            heading = f"## {label} {u}" if a.points else f"## {first}"
            content = units[u] if a.points else rest
            body.append(f"{heading}\n\n{content}\n")
    out = "---\n" + yaml.dump(meta, allow_unicode=True, sort_keys=False) + "---\n\n" + "\n".join(body)
    path = ROOT / "npa" / f"{a.act}.md"
    path.write_text(out, encoding="utf-8")
    print(f"Записано {path} ({len(body)} единиц)")


if __name__ == "__main__":
    main()
