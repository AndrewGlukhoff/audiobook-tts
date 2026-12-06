#!/usr/bin/env python3
"""
Финальная озвучка текста с ударениями (02_5_stressed.txt) через Silero V5.
Ударения уже расставлены в формате '+', поэтому put_accent=False, put_yo=False.
"""

import re
import sys
from pathlib import Path

import torch
import soundfile as sf

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "output" / "02_5_stressed.txt"  # <-- изменено
OUTPUT_FILE = BASE_DIR / "output" / "final_audio.wav"

MODEL_ID = "v5_ru"
VOICE = "kseniya"
SAMPLE_RATE = 48000
MAX_CHARS_PER_CHUNK = 800

torch.backends.quantized.engine = "qnnpack"
device = torch.device("cpu")
torch.set_num_threads(4)


def split_into_chunks(text: str, max_chars: int = MAX_CHARS_PER_CHUNK):
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            parts = re.split(r"(?<=,)\s+", sentence)
            for part in parts:
                if len(current) + len(part) + 1 <= max_chars:
                    current += (" " if current else "") + part
                else:
                    if current:
                        chunks.append(current)
                    current = part
            continue
        if len(current) + len(sentence) + 1 <= max_chars:
            current += (" " if current else "") + sentence
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


def main() -> int:
    if not INPUT_FILE.exists():
        print(f"❌ Входной файл не найден: {INPUT_FILE}", file=sys.stderr)
        return 1

    print(f"📖 Чтение текста из: {INPUT_FILE}")
    text = INPUT_FILE.read_text(encoding="utf-8")
    print(f"📏 Длина текста: {len(text)} символов.")

    print("🔪 Разбивка на фрагменты...")
    chunks = split_into_chunks(text)
    print(f"   ✅ Получено {len(chunks)} фрагментов.")

    print(f"\n📥 Загрузка модели Silero TTS ({MODEL_ID}, голос: {VOICE})...")
    model, _ = torch.hub.load(
        repo_or_dir="snakers4/silero-models",
        model="silero_tts",
        language="ru",
        speaker=MODEL_ID,
    )
    model.to(device)

    print(f"\n🎙️  Генерация аудио (put_accent=False, put_yo=False)...")
    audio_chunks = []
    for i, chunk in enumerate(chunks):
        print(f"   [{i+1}/{len(chunks)}] {chunk[:60]}...")
        try:
            audio = model.apply_tts(
                text=chunk,
                speaker=VOICE,
                sample_rate=SAMPLE_RATE,
                put_accent=False,  # <-- изменено
                put_yo=False,      # <-- изменено
            )
            audio_chunks.append(audio)
        except Exception as e:
            print(f"   ⚠️  Пропуск фрагмента (ошибка): {e}")

    if not audio_chunks:
        print("❌ Не удалось сгенерировать ни одного фрагмента.", file=sys.stderr)
        return 1

    print("\n🔗 Склеивание аудио...")
    full_audio = torch.cat(audio_chunks)
    sf.write(OUTPUT_FILE, full_audio.numpy(), SAMPLE_RATE)

    duration = len(full_audio) / SAMPLE_RATE
    print(f"\n🎉 Готово! Аудио сохранено в: {OUTPUT_FILE}")
    print(f"⏱️  Длительность: {duration/60:.1f} мин.")
    print(f"🎧 Прослушать: afplay {OUTPUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
