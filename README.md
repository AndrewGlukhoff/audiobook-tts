
# 🎧 Audiobook TTS Pipeline (Russian)

Pipeline for generating high-quality Russian audiobooks from text files using open-source TTS models with automatic normalization, stress placement, and yo-restoration.

## 🚀 Features
- **Yo-restoration**: Automatic `е` → `ё` replacement using `eyo`.
- **Text Normalization**: Numbers, dates, and abbreviations via `ru-normalizr`.
- **Hybrid Stress Placement**: Combination of `ruaccent` (dictionary/context) and `silero` (fallback) using `stressonnx`.
- **TTS-Friendly Output**: Handles monosyllables, removes hyphens, and prevents word swallowing.
- **Extensible**: Easy to add custom exceptions via `exceptions.txt`.

## 🛠 Tech Stack
- Python 3.11, Conda
- [stressonnx](https://github.com/TigreGotico/stressonnx) (ruaccent-silero hybrid)
- [ru-normalizr](https://github.com/...) 
- [Silero TTS](https://github.com/snakers4/silero-models)
- [eyo](https://github.com/...)


## 📦 Installation

### Option 1: Using Conda (Recommended)
This project uses Conda to manage system dependencies like `ffmpeg` and Python 3.11.

```bash
conda env create -f environment.yml
conda activate kokoro
```

checklist
```bash
python -c "
import importlib.metadata as m

packages = [
    'mlx', 'mlx_audio', 'misaki', 'phonemizer', 'soundfile',
    'silero_stress', 'stressonnx', 'razdel', 'omegaconf',
    'rutextnorm', 'ru_normalizr', 'torch', 'torchaudio',
    'onnxruntime', 'numpy', 'scipy'
]

for pkg in packages:
    try:
        print(f'{pkg:20s} {m.version(pkg)}')
    except m.PackageNotFoundError:
        print(f'{pkg:20s} НЕ НАЙДЕН')
    except Exception as e:
        print(f'{pkg:20s} ошибка: {e}')
"
```

### System Dependencies (macOS)
This project requires `ffmpeg`, `espeak-ng`, and Node.js (for the `eyo` utility). 

**macOS:**
```bash
# Install espeak-ng (required for phonemizer)
brew install espeak-ng

# Install ffmpeg (if not already installed)
brew install ffmpeg
```

**Node.js:**
You need Node.js (v18+) to install `eyo`. If you don't have it, install it via Homebrew or nvm:
```bash
# Option 1: Homebrew
brew install node

# Option 2: nvm (recommended for developers)
nvm install --lts
```

**Install `eyo`:
```bash
npm install -g eyo
```

## 🚦 Usage
1. Prepare text (yo + structural edits + normalize + report):
   `python scripts/prepare_text.py`
2. Place stress marks (custom stress + ruaccent-silero stress + custom yo + monosyllables stress + hyphens + report):
   `python scripts/apply_stress.py`
3. Generate audio:
   `python scripts/generate_final_audio.py`



## ⚙️ Pipeline Architecture

The pipeline consists of three sequential scripts. Below is a detailed breakdown of what happens at each stage.

### 1. `prepare_text.py` — Text Preparation
- **Yo-restoration**: Runs `eyo --only-safe` (`sample_chapter.txt` → `01_yo.txt`).
- **Structural Edits** (`01_yo.txt` → `01_5_fixed.txt`):
   - Replaces `P.S.` with `Постскриптум.`
   - Replaces ` (` with `, (` (to create a pause before parentheses).
   - Replaces list markers (`1)`, `2.`) with ordinal words (`первое)`, `второе.`).
- **Normalization**: Runs `ru-normalizr` for numbers, dates, and abbreviations (`01_5_fixed.txt` → `02_normalized.txt`).
- **Report**: Runs `rutextnorm.flag_uncertain` on `01_yo.txt` to generate `03_uncertain_for_review.txt`. This report flags ambiguous abbreviations and foreign words for manual review. (Note: Some of these might already be resolved by the structural edits and normalization steps).

### 2. `apply_stress.py` — Stress Placement
- **Custom Stress Exceptions**: Applies replacements from `exceptions.txt` (block `# Ударения`) **before** calling `stress()`.
- **Hybrid Stress Model**: Calls `stressonnx.stress(text, "ru", model="ruaccent-silero", notation="plus")` (`02_normalized.txt` → `text`).
- **Custom Yo Exceptions**: Applies replacements from `exceptions.txt` (block `# Ё-фикация`) **after** `stress()` to remove erroneous "ё" inserted by the `silero` model inside the hybrid.
- **Monosyllable Handling**: The `stress_monosyllables` function adds `+` to single-vowel words (to prevent Silero TTS from swallowing them). It guards against `++` by checking for existing `+`.
- **Hyphen Replacement**: Replaces `-` with a space for correct TTS reading.
- **Report**: The `find_unmarked_words` function searches the final text for words with 2+ vowels but no `+` (`stress_unmarked.txt`).
- **Final file**: `02_5_stressed.txt`.

### 3. `generate_final_audio.py` — Audio Generation
- Reads `02_5_stressed.txt`.
- Splits the text into chunks of 800 characters (Silero V5 limit).
- Synthesizes audio using Silero TTS (v5_ru, voice `kseniya`) with `put_accent=False` and `put_yo=False` (since stress marks are already in place).
- Concatenates the audio chunks and saves `final_audio.wav`.

### 📝 Reviewing Reports
- **`03_uncertain_for_review.txt`**: Check if the uncertain items (ambiguous abbreviations, foreign words) were resolved in `02_normalized.txt`. If not, manually correct the code or add an exception.
- **`stress_unmarked.txt`**: Check the pronunciation of words in this report. If they sound wrong, add them to `exceptions.txt` (block `# Ударения`).
- **Listen to the final audio**: You can listen to `final_audio.wav` while reading `02_5_stressed.txt` to catch any remaining errors.



## 📂 Structure
- `scripts/` — core pipeline scripts.
- `config/exceptions.txt` — custom stress/yo exceptions.
- `output/` — generated files (ignored in git).
- `docs/` — detailed documentation and examples.

## 📝 Note
The pipeline uses `ruaccent-silero` hybrid for stress placement, which balances accuracy and context-awareness. Output is optimized for Silero V5 TTS.

[![Listen on SoundCloud](https://img.shields.io/badge/Listen%20on-SoundCloud-orange?logo=soundcloud&logoColor=white)](https://soundcloud.com/andrew-glukhoff/audiobook-tts-pipeline-russian)