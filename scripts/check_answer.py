#!/usr/bin/env python3
"""Проверка ответа навыка по формату, без модели. Код возврата 1, если есть ошибки.

  python3 scripts/check_answer.py evals/sample_q02.md
  python3 scripts/check_answer.py ответ.md другой.md

Проверяет то, что SKILL.md требует в разделе «Проверка перед выдачей» и что можно
проверить по тексту: место в каждой ссылке, список источников, длину цитат,
строку покрытия, обязательное предупреждение, длинное тире. Верность пересказа и
страниц скрипт не проверяет: это работа юриста.
"""

import re
import sys

WARNING = (
    "> **Внимание.** Ответ подготовлен ИИ. Перед использованием сверьте каждую цитату, "
    "изложение позиций авторов, номера страниц, реквизиты нормативных актов и выводы с "
    "первоисточниками по ссылкам в списке источников. Карточки со статусом draft юристом "
    "не проверены. Ответ не является юридической консультацией."
)
MAX_QUOTE_WORDS = 15
REF = re.compile(r"\[([^\[\]]+)\]")
NUM_PLACE = re.compile(r"^(?:цит\. по:\s*)?(\d+)(?:,\s*(.+))?$")
# Заголовки на русском и казахском, с точкой или двоеточием и без них.
SOURCES_HEAD = re.compile(
    r"^\s*(?:#+\s*)?(?:\*\*)?(?:Источники|Дереккөздер)[.:]?(?:\*\*)?[.:]?\s*$", re.MULTILINE
)
COVERAGE = re.compile(r"^\s*(?:#+\s*|\*\*)(?:Покрытие|Қамту)\b", re.MULTILINE)
ENTRY = re.compile(r"^\s*(\d+)\.\s+(.+)$", re.MULTILINE)
PLAIN_QUOTE = re.compile(r'"([^"\n]*)"|“([^”\n]*)”')
ACT_WORD = re.compile(
    r"(?:закон|кодекс|приказ|постановлени|правил|указ|заң|бұйрық|бұйрығ|қаулы|ереже)[^:.«»\n]*(?:\d\.\d[^:«»\n]*)?$",
    re.IGNORECASE,
)


def quotes(body):
    """Цитаты: (начало, текст). «Елочки» берутся целиком, вместе с вложенными."""
    found = []
    depth = start = 0
    for i, ch in enumerate(body):
        if ch == "\n":
            depth = 0  # незакрытая кавычка не тянется в следующий абзац
        elif ch == "«":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "»" and depth:
            depth -= 1
            if depth == 0:
                found.append((start, body[start + 1 : i]))
    spans = [(s, s + len(q) + 2) for s, q in found]
    for m in PLAIN_QUOTE.finditer(body):
        if not any(s <= m.start() < e for s, e in spans):
            found.append((m.start(), m.group(1) or m.group(2) or ""))
    return found


def is_act_title(before, q):
    """Название акта: перед кавычкой слово «Закон», «приказ» и т. п., а само название
    начинается с «О», «Об» или заканчивается на «туралы»."""
    named = re.match(r"Об? ", q) or q.rstrip().endswith("туралы")
    return bool(named and ACT_WORD.search(before))


def check(text):
    errors, warnings = [], []
    head = SOURCES_HEAD.search(text)
    if not head:
        return ["нет раздела «Источники»"], warnings
    body, tail = text[: head.start()], text[head.end() :]
    entries = {int(n): line for n, line in ENTRY.findall(tail)}

    cited = []
    for m in REF.finditer(body):
        inner = m.group(1)
        parts = [p.strip() for p in inner.split(";")]
        first = NUM_PLACE.match(parts[0])
        if not first:
            continue  # не ссылка: например, [автор, год] в строке о несверенной привязке
        for p in parts:
            pm = NUM_PLACE.match(p)
            if not pm:
                continue  # продолжение места: [1, ст. 30 п. 1; ст. 32 п. 1]
            n, place = int(pm.group(1)), (pm.group(2) or "").strip()
            if not place:
                errors.append(
                    f"ссылка [{inner}]: у источника {n} нет места (страницы, раздела, пункта или «место не установлено»)"
                )
            cited.append(n)

    for n in dict.fromkeys(cited):
        if n not in entries:
            errors.append(
                f"источник {n} упомянут в тексте, но его нет в списке источников"
            )
    for n, line in entries.items():
        if n not in cited:
            warnings.append(
                f"источник {n} есть в списке, но в тексте на него нет ссылки"
            )
        if "http" not in line and "цит. по" not in line:
            errors.append(f"источник {n}: нет ни адреса, ни «цит. по:»")
    order = list(dict.fromkeys(cited))
    if order != sorted(order):
        warnings.append(
            f"номера источников идут не в порядке первого упоминания: {order}"
        )

    for start, q in quotes(body):
        before = body[max(0, start - 100) : start]
        if before.endswith("разд. ") or is_act_title(before, q):
            continue  # название раздела или акта, а не цитата
        if len(q.split()) > MAX_QUOTE_WORDS:
            errors.append(f"цитата длиннее {MAX_QUOTE_WORDS} слов: «{q[:60]}…»")

    if not COVERAGE.search(body):
        errors.append("нет строки о покрытии")
    if WARNING not in text:
        errors.append("нет обязательного предупреждения или оно изменено")
    if chr(0x2014) in text:
        errors.append("в тексте длинное тире")
    return errors, warnings


def selftest():
    good = (
        "Текст [1, с. 5] и «короткая цитата» [2, разд. «Глава 1», п. 3; цит. по: 1, с. 7].\n"
        "**Покрытие.** 2 позиции.\n**Источники**\n1. Книга. https://x\n2. Статья. Открытый текст не найден; цит. по: [1].\n"
        + WARNING
    )
    assert check(good) == ([], []), check(good)
    bad = (
        good.replace("[1, с. 5]", "[1]").replace("короткая цитата", "слово " * 16)
        + " [3, с. 1]"
    )
    errors, _ = check(bad.replace("[3, с. 1]", "") + "")
    assert any("нет места" in e for e in errors) and any(
        "длиннее" in e for e in errors
    ), errors
    errors, _ = check(good.replace("Текст [1, с. 5]", "Текст [3, с. 5]"))
    assert any("нет в списке" in e for e in errors), errors
    errors, _ = check(good.replace(WARNING, ""))
    assert any("предупреждения" in e for e in errors), errors

    def long_quote(s):
        return any("длиннее" in e for e in check(good.replace("«короткая цитата»", s))[0])

    many = "слово " * 16
    assert long_quote(f"«{many}«вложено» конец»"), "вложенные кавычки"
    assert long_quote(f'"{many}"') and long_quote(f"“{many}”"), "прямые кавычки"
    assert long_quote(f"в законе сказано: «О {many}»"), "цитата закона"
    assert not long_quote(f"Приказ Министра от 01.02.2020 № 5 «Об утверждении {many}»"), "название акта"
    assert not long_quote(f"«{many}туралы» заң".replace("«", "Заң «", 1)), "название акта на казахском"
    for head in ("**Источники:**", "**Источники.**", "**Источники**:", "## Источники", "**Дереккөздер**"):
        assert check(good.replace("**Источники**", head)) == ([], []), head
    assert check(good.replace("**Покрытие.**", "**Қамту.**")) == ([], [])
    assert any("покрытии" in e for e in check(good.replace("**Покрытие.**", ""))[0])
    print("selftest: ok")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    if not sys.argv[1:]:
        sys.exit(__doc__)
    failed = False
    for path in sys.argv[1:]:
        errors, warnings = check(open(path, encoding="utf-8").read())
        for w in warnings:
            print(f"{path}: ПРЕДУПРЕЖДЕНИЕ: {w}")
        for e in errors:
            print(f"{path}: ОШИБКА: {e}")
        print(f"{path}: ошибок {len(errors)}, предупреждений {len(warnings)}")
        failed |= bool(errors)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
