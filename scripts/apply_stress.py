#!/usr/bin/env python3
"""
Расстановка ударений через ruaccent-silero + ручные исключения.

Порядок:
1. Применяем исключения из блока "# Ударения" (ДО stress, без '+' в ключах).
2. Расставляем ударения через ruaccent-silero (формат '+').
3. Применяем исключения из блока "# Ё-фикация" (ПОСЛЕ stress, с '+' в ключах).
4. Добавляем '+' в односложные слова (с защитой от ++).
5. Заменяем дефисы на пробелы.
6. Формируем отчёт о словах с 2+ гласными, оставшихся без ударения.
"""

import re
import sys
from pathlib import Path

from stressonnx import stress #, analyze

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "output" / "02_normalized.txt"
EXCEPTIONS_FILE = BASE_DIR / "config" / "exceptions.txt"
STRESSED_FILE = BASE_DIR / "output" / "02_5_stressed.txt"
REPORT_FILE = BASE_DIR / "output" / "stress_unmarked.txt"

VOWELS = set("аеёиоуыэюяАЕЁИОУЫЭЮЯ")


def count_vowels(word: str) -> int:
    return sum(1 for ch in word if ch in VOWELS)


def load_exceptions(path: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """
    Читает файл исключений, разделяя на два блока:
    - "# Ударения" — применяется ДО stress (без '+' в ключах).
    - "# Ё-фикация" — применяется ПОСЛЕ stress (с '+' в ключах).
    """
    if not path.exists():
        print(f"⚠️  Файл исключений не найден: {path}. Пропускаем.")
        return [], []

    stress_exceptions = []
    yo_exceptions = []
    current_block = None

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            if "Ударения" in line:
                current_block = "stress"
            elif "Ё-фикация" in line or "ё-фикация" in line.lower():
                current_block = "yo"
            continue
        if "->" not in line:
            print(f"⚠️  Некорректная строка в exceptions.txt: {line}")
            continue
        old, new = line.split("->", 1)
        old, new = old.strip(), new.strip()
        if current_block == "stress":
            stress_exceptions.append((old, new))
        elif current_block == "yo":
            yo_exceptions.append((old, new))
        else:
            print(f"⚠️  Строка вне блока: {line}")

    return stress_exceptions, yo_exceptions


def apply_exceptions(text: str, exceptions: list[tuple[str, str]]) -> str:
    """Применяет замены из списка исключений."""
    for old, new in exceptions:
        text = text.replace(old, new)
    return text


def stress_monosyllables(text: str, notation: str = "plus") -> str:
    """
    Добавляет ударение в слова, состоящие из одной гласной.
    Слова, уже содержащие '+', не трогаются (регулярка включает '+').
    """
    def process_word(match):
        word = match.group(0)
        if "+" in word:  # уже размечено — не трогаем
            return word
        vowel_positions = [i for i, ch in enumerate(word) if ch in VOWELS]
        if len(vowel_positions) == 1:
            i = vowel_positions[0]
            if notation == "plus":
                return word[:i] + "+" + word[i:]
            else:
                return word[:i + 1] + "\u0301" + word[i + 1:]
        return word

    # '+' включён в регулярку, чтобы уже размеченные слова попадали целиком
    return re.sub(r"[а-яА-ЯёЁ+]+", process_word, text)

def find_unmarked_words(text: str) -> list[tuple[str, str]]:
    """Находит слова с 2+ гласными, но без '+', в финальном тексте."""
    unmarked = []
    # Включаем '+' в регулярку, чтобы слова с ударением попадали целиком
    for match in re.finditer(r"[а-яА-ЯёЁ+]+", text):
        word = match.group(0)
        if "+" in word:  # уже размечено — пропускаем
            continue
        vowel_count = count_vowels(word)
        if vowel_count >= 2:
            start = match.start()
            end = match.end()
            ctx_start = max(0, start - 60)
            ctx_end = min(len(text), end + 60)
            context = text[ctx_start:ctx_end].replace("\n", " ")
            unmarked.append((word, context))
    return unmarked


def main() -> int:
    if not INPUT_FILE.exists():
        print(f"❌ Нет файла: {INPUT_FILE}", file=sys.stderr)
        return 1

    print(f"📖 Чтение: {INPUT_FILE}")
    text = INPUT_FILE.read_text(encoding="utf-8")
    print(f"📏 Длина: {len(text)} символов.\n")

    # 1. Загружаем исключения
    stress_exceptions, yo_exceptions = load_exceptions(EXCEPTIONS_FILE)
    print(f"🔧 Загружено исключений: ударения={len(stress_exceptions)}, ё-фикация={len(yo_exceptions)}\n")

    # 2. Применяем ударения ДО stress
    if stress_exceptions:
        print("🔧 Применение исключений (ударения, до stress)...")
        text = apply_exceptions(text, stress_exceptions)
        print("   ✅ Готово.\n")

    # 3. Расстановка ударений через гибрид
    print("🎯 Расстановка ударений (ruaccent-silero, формат '+')...")
    stressed_text = stress(text, "ru", model="ruaccent-silero", notation="plus")
    print("   ✅ Готово.\n")

    # 4. Применяем ё-фикацию ПОСЛЕ stress
    if yo_exceptions:
        print("🔧 Применение исключений (ё-фикация, после stress)...")
        stressed_text = apply_exceptions(stressed_text, yo_exceptions)
        print("   ✅ Готово.\n")

    # 5. Добавляем '+' в односложные слова
    print("🔤 Добавление ударений в односложные слова...")
    stressed_text = stress_monosyllables(stressed_text, notation="plus")
    print("   ✅ Готово.\n")

    # 6. Заменяем дефисы на пробелы
    print("🔀 Замена дефисов на пробелы...")
    stressed_text = stressed_text.replace("-", " ")
    print("   ✅ Готово.\n")

    STRESSED_FILE.write_text(stressed_text, encoding="utf-8")
    print(f"✅ Сохранено: {STRESSED_FILE}\n")

    # 7. Отчёт о словах с 2+ гласными без ударения (по исходному тексту)
    print("🔍 Поиск слов без ударения (с 2+ гласными)...")
    unmarked = find_unmarked_words(stressed_text)

    if unmarked:
        lines = [
            f"# Слова с 2+ гласными, оставшиеся без ударения\n",
            f"# Всего: {len(unmarked)}\n",
            "\n" + "=" * 70 + "\n",
        ]
        for word, ctx in unmarked:
            lines.append(
                f"Слово: «{word}»\n"
                f"  Контекст: ...{ctx}...\n"
                f"{'-' * 70}\n"
            )
        REPORT_FILE.write_text("".join(lines), encoding="utf-8")
        print(f"   ⚠️  Найдено {len(unmarked)} слов. Отчёт: {REPORT_FILE}")
    else:
        REPORT_FILE.write_text("Все слова с 2+ гласными получили ударение.\n", encoding="utf-8")
        print("   ✅ Все слова с 2+ гласными получили ударение.")

    print(f"\n🎉 Готово.")
    print(f"   Для озвучки: {STRESSED_FILE}")
    print(f"   Для проверки: {REPORT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())