# ✍️ AI Air Writing Recognition System

Write letters, numbers, and words **in the air with your finger**. No touchscreen, keyboard, or mouse. A webcam tracks your hand in real time, and a deep-learning model turns your finger movements into digital text.

<!-- Add a screenshot or GIF of the app here, e.g.:
![Demo](assets/demo.gif)
-->

## ✨ Features

- **Real-time hand tracking**: MediaPipe detects 21 hand landmarks and follows your index fingertip.
- **Air writing**: smooth neon ink that follows your finger, with jitter filtering.
- **AI handwriting recognition**: a CNN trained on EMNIST recognizes digits `0–9` plus uppercase `A–Z` and lowercase `a–z` letters.
- **Personal handwriting learning**: Teach mode stores samples of *your* writing style and matches new letters against them for much higher accuracy.
- **Gesture controls**: write, pause, add a space, delete, clear, and save, all hands-free.
- **Clean output panel**: shows only the recognized text, which you can copy or save to a file.
- **Zero setup**: required packages install automatically on the first run.

## 🖐️ Gestures

| Gesture | Action |
|---|---|
| ☝️ Index finger up | Write |
| ✌️ Two fingers up | Pen up (stop writing / move) |
| ⏱️ Pause ~3 s with pen up | Recognize the letter |
| 🖐️ Open palm (hold) | Add a space |
| 🤟 Three fingers (hold) | Delete the last character |
| ✊ Closed fist (hold) | Clear everything |
| 👍 Thumbs up (hold) | Save to `saved_text/` and copy to the clipboard |

## 🚀 Getting Started

**Requirements:** Python 3.10–3.12 and a webcam.

```bash
git clone https://github.com/<your-username>/AI-Air-Writing.git
cd AI-Air-Writing
pip install -r requirements.txt     # optional: the app also installs packages itself
python air_writing.py
```

On the **first run**, the app downloads the EMNIST dataset (~560 MB) and trains the recognition model once. For a quicker first setup (about 3–6 minutes on CPU), use:

```bash
python air_writing.py --fast
```

After that, the app starts in seconds.

### 🎯 Best accuracy: teach it your handwriting

```bash
python air_writing.py --teach            # all letters and digits, 3 samples each
python air_writing.py --teach HELOWRD    # only specific characters
```

The app shows a character, you write it in the air, and it remembers your style.

## ⚙️ Options

| Option | Description |
|---|---|
| `--camera 1` | Use a different webcam |
| `--mode UPPER` | `UPPER` (default), `LOWER`, `AUTO` (mixed case), or `DIGITS` |
| `--delay 4` | Seconds to wait after writing before a letter is recognized |
| `--teach [CHARS]` | Teach mode |
| `--forget` | Delete your saved handwriting samples |
| `--fast` | Quick first-time training |
| `--retrain` | Retrain the recognition model |

## 🧠 How It Works

1. **Hand tracking**: each webcam frame is mirrored and passed to MediaPipe, which returns 21 hand landmarks.
2. **Gesture detection**: finger states are computed from landmark distances relative to the wrist, which makes them rotation-tolerant. They are then stabilized with a majority vote over recent frames.
3. **Stroke capture**: the index fingertip is smoothed with a speed-adaptive filter and recorded as strokes.
4. **Preprocessing**: the strokes are cleaned and re-rendered into a 28×28 image in EMNIST style, with the character centered, scaled, and given a uniform stroke width.
5. **Recognition**: a CNN (with BatchNorm and dropout, trained on EMNIST ByClass with augmentation) predicts the character. The prediction is averaged over several renderings of the same strokes.
6. **Personalization**: CNN feature embeddings are compared with your taught samples (nearest neighbour), and the result is blended with the CNN prediction.

## 🛠️ Tech Stack

Python · OpenCV · MediaPipe · PyTorch · torchvision · NumPy

## 📁 Project Structure

```
AI-Air-Writing/
├── air_writing.py      # complete application (tracking, gestures, model, UI)
├── requirements.txt
├── README.md
├── LICENSE
├── models/             # created automatically (trained model, your samples)
├── data/               # EMNIST dataset (downloaded automatically)
└── saved_text/         # saved outputs
```

## 💡 Tips

- Write **large** (about face-sized) and at a steady speed.
- Use good lighting and keep your hand 50–80 cm from the camera.
- Keep your index finger up while you think: a letter is never cut while the finger is raised.

## 📄 License

MIT License. See [LICENSE](LICENSE).
