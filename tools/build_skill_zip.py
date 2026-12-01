"""Сборка архива для установки навыка в Claude.

Claude принимает архив навыка не больше чем из 200 файлов, а в репозитории
каждая карточка лежит в своем файле. Скрипт собирает карточки каждого блока
в один файл doctrine/cards/<блок>.yaml (несколько YAML-документов через ---)
и не включает в архив файлы, которые нужны только мейнтейнерам.

Запуск: python3 tools/build_skill_zip.py [путь к архиву]
"""
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME = "qazaq-law-research"
SKIP_DIRS = {".git", ".github", "tools", "evals", "dist"}
SKIP_FILES = {"CONTRIBUTING.md"}
LIMIT = 200


def main():
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / f"{NAME}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    cards_dir = ROOT / "doctrine" / "cards"
    entries = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS or rel.name in SKIP_FILES or "__pycache__" in rel.parts:
            continue
        if cards_dir in p.parents:
            continue
        entries[f"{NAME}/{rel.as_posix()}"] = p.read_bytes()
    for block in sorted(d for d in cards_dir.iterdir() if d.is_dir()):
        parts = [f.read_text(encoding="utf-8").strip() + "\n" for f in sorted(block.glob("*.yaml"))]
        entries[f"{NAME}/doctrine/cards/{block.name}.yaml"] = "---\n".join(parts).encode("utf-8")
    if len(entries) > LIMIT:
        sys.exit(f"В архиве {len(entries)} файлов, больше лимита {LIMIT}")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    print(f"{out}: {len(entries)} файлов")


if __name__ == "__main__":
    main()
