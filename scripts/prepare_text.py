#!/usr/bin/env python3
"""
Конвейер подготовки текста для озвучки:
1. Ёфикация (eyo --only-safe)
1.5. Исправление маркеров списков (1) -> первое) и P.S. -> постскриптум
2. Нормализация чисел/дат/сокращений (ru-normalizr, режим TTS)
3. Проверка неопределённостей (rutextnorm.flag_uncertain) — только отчёт, без автозамены
"""

import re
import subprocess
import sys
from pathlib import Path

from ru_normalizr import Normalizer
from rutextnorm import flag_uncertain

# ---------- Настройки путей ----------
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

INPUT_FILE = INPUT_DIR / "sample_chapter.txt"
YO_FILE = OUTPUT_DIR / "01_yo.txt"
FIXED_FILE = OUTPUT_DIR / "01_5_fixed.txt"
NORMALIZED_FILE = OUTPUT_DIR / "02_normalized.txt"
REVIEW_FILE = OUTPUT_DIR / "03_uncertain_for_review.txt"

# Причины неопределённости, которые нас интересуют
REASONS_TO_REPORT = {
    "ambiguous abbreviation",
    "foreign word",
}

# Словарь порядковых числительных для списков
ORDINAL_MAP = {
    "1": "первое",
    "2": "второе",
    "3": "третье",
    "4": "четвёртое",
    "5": "пятое",
    "6": "шестое",
    "7": "седьмое",
    "8": "восьмое",
    "9": "девятое",
    "10": "десятое",
}


def step1_yoficate(src: Path, dst: Path) -> None:
    """Запускает eyo --only-safe и сохраняет результат в dst."""
    print(f"🔤 Шаг 1: Ёфикация ({src.name} → {dst.name})...")
    result = subprocess.run(
        ["eyo", "--only-safe", str(src)],
        capture_output=True,
        text=True,
        check=True,
    )
    dst.write_text(result.stdout, encoding="utf-8")
    yo_count = dst.read_text(encoding="utf-8").count("ё")
    print(f"   ✅ Готово. Букв «ё» в файле: {yo_count}")


def step1_5_fix_lists(src: Path, dst: Path) -> None:
    """
    Заменяет маркеры списков 1) 2) 3) и 1. 2. 3. на порядковые числительные.
    Также заменяет P.S. на 'Постскриптум.'.
    Обрабатывает только маркеры в начале строки (с учётом отступов).
    """
    print(f"🔢 Шаг 1.5: Исправление списков и P.S. ({src.name} → {dst.name})...")
    text = src.read_text(encoding="utf-8")

    # 1. Замена P.S. (до любых других обработок)
    text = text.replace("P.S.", "Постскриптум.")
    text = text.replace("P. S.", "Постскриптум.")

    # 2. Пауза перед скобками: " (" -> ", ("
    text = text.replace(" (", ", (")

    # 3. Маркеры списков: число + ) или число + . в начале строки
    #    ^\s*  — начало строки и возможные отступы
    #    (\d{1,2})  — число от 1 до 99 (для списков реально до 10)
    #    ([.)])  — символ ) или .
    #    \s  — пробел после маркера (чтобы не задеть 1.5 или 3.14)
    pattern = re.compile(r"^(\s*)(\d{1,2})([.)])\s", re.MULTILINE)

    replaced_count = 0

    def replacer(m: re.Match) -> str:
        nonlocal replaced_count
        indent, num, punct = m.group(1), m.group(2), m.group(3)
        if num in ORDINAL_MAP:
            replaced_count += 1
            return f"{indent}{ORDINAL_MAP[num]}{punct} "
        return m.group(0)

    fixed = pattern.sub(replacer, text)
    dst.write_text(fixed, encoding="utf-8")
    print(f"   ✅ Заменено маркеров списков: {replaced_count}")


def step2_normalize(src: Path, dst: Path) -> None:
    """Нормализует текст через ru-normalizr в режиме TTS."""
    print(f"🧮 Шаг 2: Нормализация чисел/дат ({src.name} → {dst.name})...")
    normalizer = Normalizer()
    text = src.read_text(encoding="utf-8")
    normalized = normalizer.normalize(text)
    dst.write_text(normalized, encoding="utf-8")
    print(f"   ✅ Готово. Символов: {len(normalized)}")


def step3_flag_uncertain(src: Path, dst: Path) -> None:
    """
    Запускает flag_uncertain на ёфицированном тексте (до исправления списков),
    чтобы видеть исходные неопределённости, и формирует отчёт для ручной проверки.
    """
    print(f"🔍 Шаг 3: Поиск неопределённостей ({src.name} → {dst.name})...")
    text = src.read_text(encoding="utf-8")
    spans = flag_uncertain(text)

    relevant = [
        (start, end, original, reason)
        for start, end, original, reason in spans
        if any(reason.startswith(r) for r in REASONS_TO_REPORT)
    ]

    if not relevant:
        dst.write_text("Неопределённостей не найдено.\n", encoding="utf-8")
        print("   ✅ Неопределённостей не найдено.")
        return

    lines = [
        "# Отчёт о неопределённостях\n",
        f"# Всего найдено: {len(relevant)} фрагментов\n",
        f"# Причины: {', '.join(sorted(REASONS_TO_REPORT))}\n",
        "\n" + "=" * 70 + "\n",
    ]

    relevant.sort(key=lambda x: x[0])

    for start, end, original, reason in relevant:
        ctx_start = max(0, start - 80)
        ctx_end = min(len(text), end + 80)
        context = text[ctx_start:ctx_end].replace("\n", " ")
        line_no = text[:start].count("\n") + 1

        lines.append(
            f"[{reason}]\n"
            f"  Фрагмент:  «{original}»\n"
            f"  Строка:    {line_no}\n"
            f"  Контекст:  ...{context}...\n"
            f"{'-' * 70}\n"
        )

    dst.write_text("".join(lines), encoding="utf-8")
    print(f"   ⚠️  Найдено {len(relevant)} фрагментов. Отчёт: {dst.name}")


def main() -> int:
    if not INPUT_FILE.exists():
        print(f"❌ Входной файл не найден: {INPUT_FILE}", file=sys.stderr)
        return 1

    try:
        step1_yoficate(INPUT_FILE, YO_FILE)
        step1_5_fix_lists(YO_FILE, FIXED_FILE)
        step2_normalize(FIXED_FILE, NORMALIZED_FILE)
        step3_flag_uncertain(YO_FILE, REVIEW_FILE)
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка при выполнении внешней команды: {e}", file=sys.stderr)
        if e.stderr:
            print(e.stderr, file=sys.stderr)
        return 1
    except Exception as e:
        print(f"❌ Неожиданная ошибка: {e}", file=sys.stderr)
        return 1

    print("\n🎉 Конвейер завершён.")
    print(f"   Для озвучки используйте: {NORMALIZED_FILE}")
    print(f"   Для ручной проверки:     {REVIEW_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
