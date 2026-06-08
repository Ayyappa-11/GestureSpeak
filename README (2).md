# GestureSpeak 🤟
### Real-Time Hand Gesture Recognition System for Visually Impaired & Mute Users

> *"Imagine waking up blind tomorrow. You cannot see your screen. You cannot speak to anyone. GestureSpeak lets you control your entire computer using only your hands."*

---

## 📌 About The Project

**GestureSpeak** is a real-time hand gesture recognition system built for visually impaired and mute users. It uses a standard webcam to detect hand gestures and converts them into computer actions — speaking everything aloud using text-to-speech.

No special hardware needed. No expensive equipment. Just a webcam and your hands.

Built as a 2nd Year · 4th Semester Computer Science Project.

---

## 🎯 Problem Statement

- **1 in 7 people** worldwide live with some form of disability
- Blind and mute people struggle to use computers independently
- Existing screen readers cost thousands of rupees
- They require complex keyboard shortcuts that blind users cannot see

**GestureSpeak solves this — completely free.**

---

## 💡 How It Works

```
Webcam captures hand
        ↓
MediaPipe detects 21 landmarks on hand
        ↓
Finger positions calculated (up/down)
        ↓
Gesture pattern matched
        ↓
Action executed + spoken aloud via TTS
```

---

## ✨ Features

### Left Hand Gestures
| # | Feature | Gesture | What It Does |
|---|---------|---------|--------------|
| 1 | ⏰ Time & Battery | Thumb only | Speaks current time and battery percentage |
| 2 | 📍 Where Am I | Thumb + Pinky | Speaks which app/window is currently open |
| 3 | 📖 Read Screen | Index+Middle+Ring | Reads entire screen content aloud |
| 4 | 🔁 Repeat Last | Pinky only | Replays the last thing spoken |
| 5 | 📋 Clipboard Reader | Index + Middle | Speaks whatever text is copied |
| 6 | ⌨ Typing Echo | Index only (toggle) | Speaks every key pressed + builds words |

### Right Hand Gestures
| # | Feature | Gesture | What It Does |
|---|---------|---------|--------------|
| 7 | 🔊 Volume Control | Thumb+Index distance | Spread fingers = louder, close = quieter |
| 8 | 🎛 Reading Speed | Thumb+Index distance | Controls reading speed during read mode |
| 9 | ⏸ Pause Reading | Fist | Pauses screen reading |
| 10 | ▶ Resume Reading | Index only | Resumes paused reading |

### Automatic (No Gesture Needed)
| # | Feature | Trigger | What It Does |
|---|---------|---------|--------------|
| 11 | 👁 UI Audio Feedback | Cursor still 1 second | Speaks name of any button, icon, or element |
| 12 | ⌨ Typing Echo | Every keypress | Beep + letter + full word on space |

---

## 🧠 Technical Innovation

### 1. UIAutomation Element Detection
Uses the **same Windows UIAutomation API as NVDA screen reader** to accurately detect and speak:
- Button labels (*"Button: Submit"*)
- Folder contents (*"Downloads folder — 47 items"*)
- File types (*"Resume.pdf — PDF document"*)
- Browser pages (*"Chrome — YouTube homepage"*)
- App context (*"VS Code — editing main.py"*)

### 2. Stable Volume Control
Uses **rolling average + dead zone** algorithm to eliminate hand trembling:
```python
# 14-frame rolling average eliminates micro-trembles
# 5px dead zone ignores tiny movements
# Result: perfectly stable volume dial
```

### 3. Smart Typing Echo
- Physical keyboard → beep + speaks letter
- Space → speaks full word built so far
- Backspace → speaks deleted letter
- Every key type has a **unique beep frequency**:
  - Letters: 900Hz (sharp click)
  - Space: 600Hz (medium)
  - Enter: 1100Hz (high)
  - Backspace: 300Hz (low warning)

### 4. Context-Aware Reading
- Automatically focuses target window
- Tries clipboard first (Ctrl+A → Ctrl+C)
- Falls back to OCR (pytesseract) if clipboard fails
- Splits text into natural sentences
- Speed controlled live by right-hand gesture

---

## 🛠 Tech Stack

| Technology | Purpose |
|------------|---------|
| Python 3.x | Core language |
| OpenCV | Webcam capture & HUD rendering |
| MediaPipe | Real-time hand landmark detection (21 points) |
| Windows SAPI (win32com) | Text-to-speech engine |
| UIAutomation (comtypes) | UI element detection |
| pycaw | System volume control |
| pynput | Global keyboard listener for typing echo |
| psutil | Battery & system information |
| pyperclip | Clipboard text reading |

---

## 🚀 Getting Started

### Prerequisites
- Windows 10 or 11
- Python 3.8 or higher
- Webcam

### Installation

**Step 1 — Clone the repository**
```bash
git clone https://github.com/yourusername/GestureSpeak.git
cd GestureSpeak
```

**Step 2 — Install dependencies**
```bash
pip install opencv-python mediapipe pyautogui pygetwindow pycaw comtypes pywin32 psutil pyperclip pynput pillow
```

**Step 3 — Run**
```bash
python gesture_control_pro.py
```

---

## 🎮 Usage Guide

### Basic Usage
1. Run the program — webcam window opens
2. Hold your **left hand** in front of webcam
3. Show gestures to control your computer
4. Everything is spoken aloud automatically

### Quick Gesture Reference
```
LEFT HAND:
  👍 Thumb only          → Time & Battery
  🤙 Thumb + Pinky       → Where Am I
  🖐 3 fingers (I+M+R)   → Read Screen
  🤏 Index + Middle      → Clipboard Reader
  🤙 Pinky only          → Repeat Last Spoken
  ☝ Index only           → Toggle Typing Echo

RIGHT HAND:
  👌 Thumb+Index spread  → Volume Up / Speed Up (reading)
  👌 Thumb+Index close   → Volume Down / Speed Down (reading)
  ✊ Fist                → Pause Reading
  ☝ Index only           → Resume Reading

AUTOMATIC:
  Cursor still 1 sec     → Speaks element under cursor
  Any keypress (echo ON) → Beep + speaks letter
```

---

## 🖥 System Architecture

```
┌─────────────────────────────────────────────────────┐
│                    GestureSpeak                      │
├──────────────┬──────────────────┬───────────────────┤
│   INPUT      │   PROCESSING     │   OUTPUT          │
│              │                  │                   │
│  Webcam  ───▶│  MediaPipe       │◀─── Voice (SAPI)  │
│              │  Hand Detection  │                   │
│  Keyboard ──▶│  Gesture Match   │◀─── Beep Sounds   │
│              │  UIAutomation    │                   │
│  Mouse    ──▶│  Context Speech  │◀─── HUD Display   │
│              │  Volume Control  │                   │
└──────────────┴──────────────────┴───────────────────┘
```

---

## 📊 Project Statistics

| Metric | Value |
|--------|-------|
| Total Features | 10 |
| Gesture Actions | 8 |
| Automatic Actions | 2 |
| Lines of Code | ~600 |
| Libraries Used | 12 |
| Supported OS | Windows 10/11 |

---

## 🔮 Future Scope

- **Air Handwriting Recognition** — Draw letters in air using deep learning
- **Multi-language TTS** — Support Tamil, Hindi, and other languages
- **Custom Gesture Training** — Users can define their own gestures
- **Mobile Version** — Android app using phone camera
- **Braille Output** — Connect to braille display devices

---

## 👤 Author

**[Your Name]**
- 2nd Year B.E. Computer Science & Engineering
- [Your College Name]
- GitHub: [@yourusername](https://github.com/yourusername)
- LinkedIn: [Your LinkedIn](https://linkedin.com/in/yourprofile)

---

## 🙏 Acknowledgements

- [MediaPipe](https://mediapipe.dev/) — Hand landmark detection
- [OpenCV](https://opencv.org/) — Computer vision library
- [pycaw](https://github.com/AndreMiras/pycaw) — Windows audio control
- Inspired by the need to make technology accessible for everyone

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).

---

<div align="center">

**⭐ If this project helped you, please give it a star! ⭐**

*Made with ❤️ for accessibility*

</div>
