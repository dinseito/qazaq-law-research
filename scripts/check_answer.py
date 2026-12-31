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
SOURCES_HEAD = re.compile(r"^\s*(\*\*Источники\*\*|#+\s*Источники)\s*$", re.MULTILINE)
ENTRY = re.compile(r"^\s*(\d+)\.\s+(.+)$", re.MULTILINE)
QUOTE = re.compile(r"«([^«»]*)»")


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

    for m in QUOTE.finditer(body):
        q = m.group(1)
        if body[max(0, m.start() - 6) : m.start()].endswith("разд. "):
            continue  # название раздела, а не цитата
        if len(q.split()) > MAX_QUOTE_WORDS:
            errors.append(f"цитата длиннее {MAX_QUOTE_WORDS} слов: «{q[:60]}…»")

    if "**Покрытие.**" not in body and "**Покрытие**" not in body:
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
