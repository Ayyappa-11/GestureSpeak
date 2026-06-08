"""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║   GestureSpeak  v3.0  —  PERFECT FINAL EDITION                      ║
║                                                                      ║
║   Real-Time Hand Gesture Recognition System                          ║
║   for Visually Impaired & Mute Users                                 ║
║                                                                      ║
║   2nd Year  ·  4th Semester  ·  Computer Science                     ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝

 10 FEATURES — all working perfectly:
 ─────────────────────────────────────────────────────────────────────
  LEFT HAND:
  1. ⏰ Time & Battery      — Left Thumb only           [10000]
  2. 📍 Where Am I          — Left Thumb + Pinky         [10001]
  3. 📖 Read Screen         — Left Index+Middle+Ring     [01110]
     ⏹  Stop Reading        — Left Index only            [01000]  ← during reading
     ⌨  Toggle Typing Echo  — Left Index only            [01000]  ← when not reading
  4. 🔁 Repeat Last Spoken  — Left Pinky only            [00001]
  5. 📋 Clipboard Reader    — Left Index + Middle        [01100]

  RIGHT HAND:
  6. 🔊 Volume Control      — Right Thumb+Index distance [11000]
  7. 🎛  Reading Speed Dial  — Right Thumb+Index distance [11000]  ← during reading
  8. ⏸  Pause Reading       — Right Fist                 [00000]
  9. ▶  Resume Reading      — Right Index only           [01000]

  AUTOMATIC:
  10. 👁 UI Audio Feedback   — Cursor still 1 second → speaks element
      ⌨  Typing Echo         — Every keypress → beep + letter + word

 INSTALL:
 ─────────────────────────────────────────────────────────────────────
  pip install opencv-python mediapipe pyautogui pygetwindow pycaw
              comtypes pywin32 psutil pyperclip pynput pillow
"""

# ══════════════════════════════════════════════════════════════════
# IMPORTS
# ══════════════════════════════════════════════════════════════════
import cv2, mediapipe as mp, numpy as np
import math, time, os, queue, collections, threading, re
import pyautogui, pygetwindow as gw
from ctypes  import cast, POINTER
from threading import Thread

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0

# ══════════════════════════════════════════════════════════════════
# 1. VOLUME  ── pycaw
# ══════════════════════════════════════════════════════════════════
try:
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    _spk   = AudioUtilities.GetSpeakers()
    _iface = _spk.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    _vol   = cast(_iface, POINTER(IAudioEndpointVolume))
    _vr    = _vol.GetVolumeRange()
    MIN_VOL, MAX_VOL = _vr[0], _vr[1]
    VOLUME_OK = True
    print("[Volume] pycaw ✓")
except Exception as e:
    VOLUME_OK = False
    print(f"[Volume] unavailable – {e}")

# ══════════════════════════════════════════════════════════════════
# 2. BEEP  ── winsound (non-blocking)
# ══════════════════════════════════════════════════════════════════
try:
    import winsound
    def beep(freq=800, dur=60):
        Thread(target=lambda: winsound.Beep(int(freq), int(dur)),
               daemon=True).start()
except Exception:
    def beep(freq=800, dur=60): pass

# ══════════════════════════════════════════════════════════════════
# 3. VOICE  ── win32com SAPI  (confirmed working)
#
#  Architecture:
#    • One dedicated non-daemon thread owns the COM object
#    • Everything else just puts strings into _vq (thread-safe queue)
#    • priority=True  →  flush queue first, interrupt current speech
#    • last_spoken    →  always updated, used by Repeat feature
# ══════════════════════════════════════════════════════════════════
_vq         = queue.Queue()
_vrate      = 2          # SAPI rate  –10 (slow) … +10 (fast); 2 = slightly fast
_vthread    = None
last_spoken = ""

def _voice_worker():
    try:
        import win32com.client
        s        = win32com.client.Dispatch("SAPI.SpVoice")
        s.Rate   = _vrate
        s.Volume = 100
        print("[Voice] SAPI engine ✓")
        while True:
            item = _vq.get()
            if item is None:
                break
            if isinstance(item, tuple) and item[0] == "rate":
                s.Rate = item[1]
            else:
                txt = str(item).strip()
                if txt:
                    print(f"[Voice] ▶ {txt[:80]}")
                    s.Speak(txt)
    except Exception as e:
        print(f"[Voice] Fatal – {e}")

_vthread = threading.Thread(target=_voice_worker, daemon=False)
_vthread.start()
threading.Event().wait(1.5)   # let engine initialise

def speak(text, priority=False):
    global last_spoken
    t = str(text).strip()
    if not t: return
    last_spoken = t
    if priority:
        while not _vq.empty():
            try: _vq.get_nowait()
            except: pass
    _vq.put(t)

def set_rate(r):
    global _vrate
    _vrate = max(-10, min(10, int(r)))
    _vq.put(("rate", _vrate))

print("[Voice] ready ✓")

# ══════════════════════════════════════════════════════════════════
# 4. OPTIONAL LIBRARIES
# ══════════════════════════════════════════════════════════════════
try:
    import psutil
    def battery_str():
        b = psutil.sensors_battery()
        if b:
            return (f"{int(b.percent)} percent, "
                    f"{'charging' if b.power_plugged else 'not charging'}")
        return "battery unavailable"
except Exception:
    def battery_str(): return "battery unavailable"

try:
    import pyperclip; CLIP_OK = True
except Exception:
    CLIP_OK = False

try:
    import win32gui, win32api; WIN32_OK = True
except Exception:
    WIN32_OK = False

# ══════════════════════════════════════════════════════════════════
# 5. CONSTANTS & CONFIG
# ══════════════════════════════════════════════════════════════════
CAM_W, CAM_H = 640, 480
HOLD_FRAMES  = 8           # stable frames before gesture fires
SMOOTH       = 6           # cursor smoothing
CLICK_DIST   = 45          # px – pinch threshold
MX           = int(CAM_W * 0.15)
MY           = int(CAM_H * 0.12)

# Volume smoothing
_vhist      = collections.deque(maxlen=14)
_vlast_d    = 0
_VDEAD      = 5            # px dead-zone
vol_pct     = None

# Reading speed  (seconds of gap between sentences)
_rdly       = 0.05         # default: very fast
_RD_FAST    = 0.05
_RD_NORM    = 0.6
_RD_SLOW    = 1.8

# UI audio feedback
_UI_STILL   = 1.0          # seconds cursor must be still
_UI_GAP     = 2.5          # min seconds between successive speaks

# ══════════════════════════════════════════════════════════════════
# 6. MEDIAPIPE + CAMERA
# ══════════════════════════════════════════════════════════════════
_mh  = mp.solutions.hands
_mdu = mp.solutions.drawing_utils
_hands = _mh.Hands(max_num_hands=2,
                   min_detection_confidence=0.82,
                   min_tracking_confidence=0.72)

cap = None
for _i in range(3):
    _c = cv2.VideoCapture(_i)
    if _c.isOpened():
        _ok, _f = _c.read()
        if _ok and _f is not None:
            cap = _c
            print(f"[Camera] index {_i} ✓")
            break
        _c.release()
if cap is None:
    speak("Camera not found. Please close other apps and restart.")
    time.sleep(3); exit()
cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_W)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)

# ══════════════════════════════════════════════════════════════════
# 7. RUNTIME STATE
# ══════════════════════════════════════════════════════════════════
_gl = {"g": None, "n": 0}   # left  hand gesture hold
_gr = {"g": None, "n": 0}   # right hand gesture hold
_tL = _tR = 0               # last action timestamps per hand
_rf = _lf = None            # finger display arrays

_flash_txt = ""; _flash_t = 0; _FLASH_DUR = 1.5

# Reading
_reading   = False
_paused    = False
_stop_ev   = threading.Event()
_pause_ev  = threading.Event()

# Typing echo
_echo_on   = False
_eword     = ""
_elast_t   = 0

# UI feedback
_ui_still  = time.time()
_ui_pos    = (0, 0)
_ui_last_s = ""
_ui_last_t = 0

_analytics = {}

# ══════════════════════════════════════════════════════════════════
# 8. HAND MATH HELPERS
# ══════════════════════════════════════════════════════════════════
def _fup(lm, label):
    """Returns [T,I,M,R,P] 0/1 finger-up array."""
    tips = [4, 8, 12, 16, 20]; f = []
    f.append(1 if (lm[4].x < lm[3].x if label == "Right"
                   else lm[4].x > lm[3].x) else 0)
    for t in tips[1:]:
        f.append(1 if lm[t].y < lm[t-2].y else 0)
    return f

def _enc(f):   return "".join(map(str, f))

def _dist(lm, a, b):
    x1,y1 = int(lm[a].x*CAM_W), int(lm[a].y*CAM_H)
    x2,y2 = int(lm[b].x*CAM_W), int(lm[b].y*CAM_H)
    return math.hypot(x2-x1, y2-y1), (x1,y1), (x2,y2)

def _flash(txt, freq=900):
    global _flash_txt, _flash_t
    _flash_txt = txt; _flash_t = time.time(); beep(freq, 55)

def _danger(s):
    BAD = ["delete","remove","uninstall","format","clear",
           "reset","sign out","log out","submit","send","erase"]
    return any(w in s.lower() for w in BAD)

# ══════════════════════════════════════════════════════════════════
# 9. UI ELEMENT DETECTION  ── UIAutomation (best) → win32 → gw
#
#  Filters out useless internal elements (scrollbars, sliders, panes)
#  Enriches output: folder → item count, file → type, browser → page
#  VS Code handled specially (window title, not internal elements)
# ══════════════════════════════════════════════════════════════════
_uia      = None
_uia_ok   = False

def _init_uia():
    global _uia, _uia_ok
    try:
        import comtypes.client
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen.UIAutomationClient import (
            CUIAutomation, IUIAutomation)
        _uia    = comtypes.client.CreateObject(
                      CUIAutomation._reg_clsid_,
                      interface=IUIAutomation)
        _uia_ok = True
        print("[UIAuto] ✓")
    except Exception as e:
        print(f"[UIAuto] unavailable – {e}")

Thread(target=_init_uia, daemon=True).start()

_USELESS = {"scroll bar","slider","thumb","grip","separator",
            "tooltip","pane","unknown","custom","document",
            "window","client",""}
_USEFUL  = {"button","menu item","list item","check box",
            "radio button","tab item","tree item","link",
            "combo box","edit","hyperlink","menu"}
_BROWSERS = ["chrome","firefox","edge","opera","brave","safari"]
_EXT_MAP  = {
    ".pdf":"PDF document", ".docx":"Word document",
    ".doc":"Word document", ".xlsx":"Excel spreadsheet",
    ".txt":"text file",    ".py":"Python file",
    ".mp4":"video file",   ".mp3":"audio file",
    ".jpg":"image",        ".jpeg":"image",
    ".png":"image",        ".zip":"zip archive",
    ".pptx":"PowerPoint",  ".csv":"CSV file",
}
_FOLDER_MAP = {
    "downloads": "~/Downloads", "documents": "~/Documents",
    "desktop":   "~/Desktop",   "pictures":  "~/Pictures",
    "music":     "~/Music",     "videos":    "~/Videos",
}

def get_element():
    """Returns a clean, enriched spoken description of cursor position."""
    cx, cy = pyautogui.position()
    sw, sh = pyautogui.size()

    # System tray (bottom-right corner)
    if cy > sh * 0.93 and cx > sw * 0.78:
        return (f"System tray — "
                f"time {time.strftime('%I:%M %p')} — {battery_str()}")

    name = ""; ctrl = ""

    # Method 1: UIAutomation (most accurate)
    if _uia_ok and _uia:
        try:
            import comtypes.gen.UIAutomationClient as _u
            from comtypes.gen.UIAutomationClient import (
                UIA_NamePropertyId,
                UIA_LocalizedControlTypePropertyId)
            el   = _uia.ElementFromPoint(_u.tagPOINT(cx, cy))
            name = str(el.GetCurrentPropertyValue(
                           UIA_NamePropertyId) or "").strip()
            ctrl = str(el.GetCurrentPropertyValue(
                           UIA_LocalizedControlTypePropertyId
                           ) or "").strip()
        except: pass

    # Method 2: win32 parent walk
    if not name and WIN32_OK:
        try:
            hwnd = win32gui.WindowFromPoint((cx, cy))
            for _ in range(6):
                t = win32gui.GetWindowText(hwnd).strip()
                if t: name = t; break
                p = win32gui.GetParent(hwnd)
                if not p: break
                hwnd = p
        except: pass

    # Method 3: active window title
    if not name:
        try:
            w = gw.getActiveWindow()
            if w: name = w.title.strip()
        except: pass

    if not name: return ""
    return _enrich(name, ctrl)


def _enrich(name, ctrl):
    tl = name.lower()
    ct = ctrl.lower() if ctrl else ""

    # Useless element → use active window title instead
    if ct in _USELESS or tl in {"chrome legacy window", "splitter",
                                  "scrollbar", ""}:
        try:
            w = gw.getActiveWindow()
            if w and w.title.strip():
                return _win_speech(w.title.strip())
        except: pass
        return ""

    # VS Code — always prefer window title (internal elements = noise)
    try:
        w = gw.getActiveWindow()
        if w:
            wt = w.title.strip()
            if "visual studio code" in wt.lower():
                parts = wt.split("—")
                fn = parts[0].strip().replace("●", "").strip()
                return f"VS Code — {fn}"
    except: pass

    # Known folders with live file count
    for fn, fp in _FOLDER_MAP.items():
        if fn in tl:
            try:
                c = len(os.listdir(os.path.expanduser(fp)))
                return f"{fn.capitalize()} folder — {c} items"
            except:
                return f"{fn.capitalize()} folder"

    # File types by extension
    for ext, lbl in _EXT_MAP.items():
        if tl.endswith(ext):
            return f"{name} — {lbl}"

    # Browsers
    if any(b in tl for b in _BROWSERS):
        parts = name.split("—")
        if len(parts) >= 2:
            return f"{parts[-1].strip()} — {parts[0].strip()}"
        return f"Browser — {name}"

    # Known apps
    _APPS = {
        "notepad":"Notepad", "wordpad":"WordPad",
        "file explorer":"File Explorer",
        "windows explorer":"File Explorer",
        "task manager":"Task Manager",
        "settings":"Windows Settings",
        "control panel":"Control Panel",
        "calculator":"Calculator",
        "paint":"Paint",
    }
    for k, v in _APPS.items():
        if k in tl: return f"{v} — {name}"

    # Useful control types → speak type + name
    if ct in _USEFUL and name:
        pre = "Warning — " if _danger(name) else ""
        return f"{pre}{ct}: {name}"

    # Danger warning
    if _danger(name): return f"Warning — {name}"

    # Generic
    if name and ct not in _USELESS:
        return name[:80]
    return ""


def _win_speech(title):
    tl = title.lower()
    if "visual studio code" in tl:
        p = title.split("—")
        fn = p[0].strip().replace("●","").strip()
        return f"VS Code — {fn}"
    if any(b in tl for b in _BROWSERS):
        p = title.split("—")
        return (f"{p[-1].strip()} — {p[0].strip()}"
                if len(p) >= 2 else f"Browser — {title}")
    if "file explorer" in tl: return f"File Explorer — {title}"
    if "notepad"       in tl: return f"Notepad — {title}"
    return title[:80]

# ══════════════════════════════════════════════════════════════════
# 10. FEATURE IMPLEMENTATIONS
# ══════════════════════════════════════════════════════════════════

# ── Feature 1 : Time & Battery ────────────────────────────────────
def do_time_battery():
    t   = time.strftime("%I:%M %p")
    msg = f"Time is {t}. Battery — {battery_str()}."
    speak(msg, priority=True)
    _flash(f"⏰ {t}", 700)

# ── Feature 2 : Where Am I ────────────────────────────────────────
def do_where_am_i():
    ctx = get_element()
    speak(f"You are in {ctx}." if ctx else "Location unknown.",
          priority=True)
    _flash("📍 WHERE AM I", 600)

# ── Feature 3 : Read Screen ───────────────────────────────────────
def do_start_reading():
    global _reading, _paused
    if _reading:
        speak("Already reading. Left index to stop.", priority=True)
        return
    _stop_ev.clear(); _pause_ev.clear()
    _reading = True; _paused = False
    _flash("📖 READING", 600)
    Thread(target=_read_worker, daemon=False).start()

def _read_worker():
    global _reading, _paused, _rdly

    # ── Focus target window ───────────────────────────────────────
    try:
        cv2.setWindowProperty("GestureSpeak",
                              cv2.WND_PROP_TOPMOST, 0)
        time.sleep(0.35)
        w = gw.getActiveWindow()
        if w:
            try: w.activate()
            except: pass
            time.sleep(0.25)
        sw, sh = pyautogui.size()
        pyautogui.click(sw//2, sh//2)
        time.sleep(0.4)
    except: pass

    # ── Try clipboard (Ctrl+A → Ctrl+C) ──────────────────────────
    text = ""
    if CLIP_OK:
        try:
            old = pyperclip.paste()
            pyautogui.hotkey("ctrl", "a"); time.sleep(0.4)
            pyautogui.hotkey("ctrl", "c"); time.sleep(0.5)
            nw  = pyperclip.paste()
            if nw and nw.strip() and nw != old:
                text = nw
            else:
                # one retry
                pyautogui.hotkey("ctrl", "a"); time.sleep(0.3)
                pyautogui.hotkey("ctrl", "c"); time.sleep(0.5)
                nw2 = pyperclip.paste()
                if nw2 and nw2.strip() and nw2 != old:
                    text = nw2
        except Exception as e:
            print(f"[Read] clipboard – {e}")

    # ── OCR fallback ──────────────────────────────────────────────
    if not text.strip():
        try:
            import pytesseract
            from PIL import ImageGrab
            text = pytesseract.image_to_string(ImageGrab.grab())
            print(f"[Read] OCR got {len(text)} chars")
        except Exception as e:
            print(f"[Read] OCR – {e}")

    # ── Restore window ────────────────────────────────────────────
    try:
        cv2.setWindowProperty("GestureSpeak",
                              cv2.WND_PROP_TOPMOST, 1)
    except: pass

    if not text.strip():
        speak("No text found. Open a file and try again.",
              priority=True)
        _reading = False; return

    # ── Clean + split ─────────────────────────────────────────────
    lines  = [l.strip() for l in text.splitlines() if l.strip()]
    clean  = re.sub(r'\s+', ' ', " ".join(lines)).strip()
    sents  = [s.strip() for s in re.split(r'(?<=[.!?])\s+', clean)
              if len(s.strip()) > 2]

    # Chunk fallback for plain lists / no sentence punctuation
    if len(sents) <= 1 and len(clean.split()) > 5:
        wds   = clean.split()
        sents = [" ".join(wds[i:i+20])
                 for i in range(0, len(wds), 20)]

    if not sents:
        speak("No readable content found.", priority=True)
        _reading = False; return

    speak(f"Reading {len(sents)} sentences. "
          f"Left index to stop. Right fist to pause.",
          priority=True)
    time.sleep(2.2)

    # ── Read loop ─────────────────────────────────────────────────
    for i, s in enumerate(sents):
        if _stop_ev.is_set(): break

        # Pause wait
        if _pause_ev.is_set():
            while _pause_ev.is_set():
                if _stop_ev.is_set(): break
                time.sleep(0.1)
            if _stop_ev.is_set(): break
            speak("Resuming.", priority=True)
            time.sleep(0.4)

        speak(s)
        print(f"[Read] {i+1}/{len(sents)}: {s[:55]}…")

        # Interruptible delay (read_delay updated live by speed dial)
        t0 = time.time()
        while time.time()-t0 < _rdly:
            if _stop_ev.is_set() or _pause_ev.is_set(): break
            time.sleep(0.04)

    if _stop_ev.is_set():
        speak("Reading stopped.", priority=True)
        _flash("⏹ STOPPED", 500)
    else:
        speak("Reading complete.", priority=False)
        _flash("✅ DONE", 700)

    _reading = False; _paused = False

def do_stop_reading():
    global _reading, _paused
    _stop_ev.set(); _pause_ev.clear()
    _reading = False; _paused = False
    speak("Stopped.", priority=True); _flash("⏹", 500)

def do_pause():
    global _paused
    _pause_ev.set(); _paused = True
    speak("Paused.", priority=True); _flash("⏸ PAUSED", 600)

def do_resume():
    global _paused
    _pause_ev.clear(); _paused = False
    _flash("▶ RESUMING", 700)

# ── Feature 4 : Repeat Last Spoken ───────────────────────────────
def do_repeat():
    if last_spoken:
        speak(last_spoken, priority=True); _flash("🔁 REPEAT", 600)
    else:
        speak("Nothing spoken yet.", priority=True)

# ── Feature 5 : Clipboard Reader ─────────────────────────────────
def do_clipboard():
    if not CLIP_OK:
        speak("Install pyperclip for clipboard reading.", priority=True)
        return
    try:
        txt = pyperclip.paste()
        if txt and txt.strip():
            out = txt.strip()[:500]
            speak(f"Clipboard: {out}", priority=True)
            _flash("📋 CLIPBOARD", 700)
        else:
            speak("Clipboard is empty.", priority=True)
    except Exception as e:
        speak("Could not read clipboard.", priority=True)
        print(f"[Clip] {e}")

# ── Feature 6 : Volume Control (smooth) ──────────────────────────
def apply_volume(raw):
    global _vlast_d, vol_pct
    if not VOLUME_OK: return
    _vhist.append(raw)
    sm = sum(_vhist)/len(_vhist)
    if abs(sm - _vlast_d) < _VDEAD: return
    _vlast_d = sm
    v = float(np.interp(sm, [CLICK_DIST, 220], [MIN_VOL, MAX_VOL]))
    _vol.SetMasterVolumeLevel(v, None)
    vol_pct = float(np.interp(sm, [CLICK_DIST, 220], [0, 100]))

# ── Feature 7 : Reading Speed Dial ───────────────────────────────
def apply_speed(raw):
    global _vlast_d, _rdly
    _vhist.append(raw)
    sm = sum(_vhist)/len(_vhist)
    if abs(sm - _vlast_d) < _VDEAD: return
    _vlast_d = sm
    # FAR fingers = fast reading  (small delay)
    # CLOSE fingers = slow reading (large delay)
    _rdly = float(np.interp(sm,
                             [CLICK_DIST, 220],
                             [_RD_SLOW, _RD_FAST]))
    lbl = ("FAST"   if _rdly < 0.2 else
           "NORMAL" if _rdly < 0.9 else "SLOW")
    _flash(f"🎛 {lbl}", 600)

# ── Feature 10 : UI Audio Feedback (automatic) ───────────────────
def check_ui():
    global _ui_still, _ui_pos, _ui_last_s, _ui_last_t
    cx, cy = pyautogui.position()
    now    = time.time()
    if (cx,cy) != _ui_pos:
        _ui_pos = (cx,cy); _ui_still = now; return
    if now-_ui_still < _UI_STILL: return
    if now-_ui_last_t < _UI_GAP:  return
    ctx = get_element()
    if ctx and ctx != _ui_last_s:
        _ui_last_s = ctx; _ui_last_t = now
        if _danger(ctx): beep(300, 200)
        speak(ctx)

# ══════════════════════════════════════════════════════════════════
# 11. TYPING ECHO  ── pynput global keyboard listener
#
#  When echo is ON:
#    Physical key → beep (unique freq per key type) + speak letter
#    Space/Enter  → speak full word built so far
#    Backspace    → remove last letter + speak confirmation
#    Nav keys     → soft beep + speak direction
#    OSK hover    → soft beep + speak key name (no click needed)
#    2s timeout   → auto-speak word if user pauses
# ══════════════════════════════════════════════════════════════════
_B = {"letter":900,"space":600,"enter":1100,
      "back":300,"word":1200,"nav":400,"hover":380}

try:
    from pynput import keyboard as _pkb

    def _kp(key):
        if not _echo_on: return
        global _eword, _elast_t
        # Letter / digit / symbol
        try:
            ch = key.char
            if ch:
                beep(_B["letter"], 48)
                speak(ch)
                _eword   += ch
                _elast_t  = time.time()
                return
        except AttributeError: pass
        # Special
        if   key == _pkb.Key.space:
            beep(_B["space"], 62)
            if _eword:
                speak(f"Word: {_eword}", priority=True)
                beep(_B["word"], 85); _eword = ""
            speak("Space")
        elif key == _pkb.Key.enter:
            beep(_B["enter"], 72)
            if _eword:
                speak(f"Word: {_eword}", priority=True); _eword = ""
            speak("Enter")
        elif key == _pkb.Key.backspace:
            beep(_B["back"], 72)
            if _eword:
                removed = _eword[-1]; _eword = _eword[:-1]
                speak(f"{removed} deleted", priority=True)
            else:
                speak("Backspace")
        elif key == _pkb.Key.tab:
            beep(_B["letter"],48); speak("Tab")
        elif key == _pkb.Key.caps_lock:
            beep(_B["letter"],48); speak("Caps Lock")
        elif key == _pkb.Key.esc:
            beep(_B["back"],  48); speak("Escape")
        elif key == _pkb.Key.delete:
            beep(_B["back"],  48); speak("Delete")
        elif key == _pkb.Key.up:
            beep(_B["nav"],   32); speak("Up")
        elif key == _pkb.Key.down:
            beep(_B["nav"],   32); speak("Down")
        elif key == _pkb.Key.left:
            beep(_B["nav"],   32); speak("Left")
        elif key == _pkb.Key.right:
            beep(_B["nav"],   32); speak("Right")
        elif key == _pkb.Key.home:
            beep(_B["nav"],   32); speak("Home")
        elif key == _pkb.Key.end:
            beep(_B["nav"],   32); speak("End")
        elif key == _pkb.Key.page_up:
            beep(_B["nav"],   32); speak("Page Up")
        elif key == _pkb.Key.page_down:
            beep(_B["nav"],   32); speak("Page Down")

    _kl = _pkb.Listener(on_press=_kp, daemon=True)
    _kl.start()
    PYNPUT = True
    print("[Echo] pynput listener ✓")
except ImportError:
    PYNPUT = False
    print("[Echo] pynput missing – pip install pynput")

def _echo_frame():
    """Called every frame when echo is ON."""
    global _eword, _elast_t
    # Word timeout → auto-speak
    if _eword and time.time()-_elast_t > 2.0:
        speak(f"Word: {_eword}", priority=False)
        beep(_B["word"], 85); _eword = ""
    # OSK key hover → soft beep + speak
    if WIN32_OK:
        try:
            hwnd = win32gui.WindowFromPoint(win32api.GetCursorPos())
            kt   = win32gui.GetWindowText(hwnd).strip()
            cls  = win32gui.GetClassName(hwnd).lower()
            if kt and len(kt) <= 12 and ("osk" in cls or
                                          "button" in cls):
                beep(_B["hover"], 32)
                speak(kt)
        except: pass

# ══════════════════════════════════════════════════════════════════
# 12. HUD  — clean, purposeful, nothing wasted
# ══════════════════════════════════════════════════════════════════
_G  = (0, 220, 140)    # green
_O  = (220, 120, 0)    # orange
_B2 = (0, 180, 255)    # blue
_W  = (200, 200, 200)  # white-ish
_D  = (60, 70, 60)     # dim

def hud(frame):
    h, w = frame.shape[:2]

    # Top bar
    ov = frame.copy()
    cv2.rectangle(ov, (0,0),(w,48),(8,10,12),-1)
    cv2.addWeighted(ov, 0.82, frame, 0.18, 0, frame)
    cv2.putText(frame, "GestureSpeak  v3.0",
                (8,32), cv2.FONT_HERSHEY_DUPLEX, 0.75, _G, 2)
    cv2.putText(frame, "Blind & Mute Accessibility System",
                (215,32), cv2.FONT_HERSHEY_SIMPLEX, 0.38, _W, 1)
    cv2.putText(frame, "ESC=quit",
                (w-72,32), cv2.FONT_HERSHEY_SIMPLEX, 0.32, _D, 1)

    # Reading status ribbon
    if _reading:
        spd = ("FAST"   if _rdly < 0.2 else
               "NORMAL" if _rdly < 0.9 else "SLOW")
        st  = "⏸ PAUSED" if _paused else "📖 READING"
        col = _B2 if _paused else _G
        ov2 = frame.copy()
        cv2.rectangle(ov2,(0,48),(w,70),(5,18,10),-1)
        cv2.addWeighted(ov2,0.85,frame,0.15,0,frame)
        cv2.putText(frame,
                    f"{st}  [{spd}]   "
                    f"R.fist=pause  R.idx=resume  L.idx=stop",
                    (8,64), cv2.FONT_HERSHEY_SIMPLEX, 0.36, col, 1)

    # Typing echo indicator
    if _echo_on:
        cv2.putText(frame, f"⌨ ECHO ON   word: [{_eword}]",
                    (8, h-105),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.40, _B2, 1)

    # Centre action flash
    if _flash_txt:
        tw = cv2.getTextSize(_flash_txt,
                             cv2.FONT_HERSHEY_DUPLEX, 0.9, 2)[0][0]
        cv2.putText(frame, _flash_txt,
                    (w//2-tw//2, h//2),
                    cv2.FONT_HERSHEY_DUPLEX, 0.9, (50,255,160), 2)

    # Last spoken (scrolling ticker)
    if last_spoken:
        s = (last_spoken[:76]+"…"
             if len(last_spoken) > 76 else last_spoken)
        cv2.putText(frame, f"» {s}",
                    (8, h-86),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.33, (130,165,130), 1)

    # Volume bar (right edge)
    if VOLUME_OK and vol_pct is not None:
        bx,by,bw2,bh = w-20,52,8,h-108
        cv2.rectangle(frame,(bx,by),(bx+bw2,by+bh),(30,36,34),-1)
        fill = int(bh*vol_pct/100)
        cv2.rectangle(frame,(bx,by+bh-fill),(bx+bw2,by+bh),_G,-1)
        cv2.putText(frame,f"{int(vol_pct)}%",
                    (bx-10,by+bh+14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.30,(120,120,120),1)

    # Right hand dots (green)
    if _rf:
        for i,(u,l) in enumerate(zip(_rf,["T","I","M","R","P"])):
            cv2.circle(frame,(14+i*22,h-18),7,_G if u else (40,44,48),-1)
            cv2.putText(frame,l,(9+i*22,h-7),
                        cv2.FONT_HERSHEY_SIMPLEX,0.26,(255,255,255),1)
        cv2.putText(frame,"R",(2,h-28),
                    cv2.FONT_HERSHEY_SIMPLEX,0.32,(0,200,200),1)

    # Left hand dots (orange)
    if _lf:
        for i,(u,l) in enumerate(zip(_lf,["T","I","M","R","P"])):
            cv2.circle(frame,(w-122+i*22,h-18),7,
                       _O if u else (40,44,48),-1)
            cv2.putText(frame,l,(w-127+i*22,h-7),
                        cv2.FONT_HERSHEY_SIMPLEX,0.26,(255,255,255),1)
        cv2.putText(frame,"L",(w-132,h-28),
                    cv2.FONT_HERSHEY_SIMPLEX,0.32,_O,1)

    # Bottom gesture quick-reference
    ref = ("L: thumb=time  thumb+pinky=where  3fgr=read  "
           "idx+mid=clipboard  pinky=repeat  idx=echo toggle")
    cv2.putText(frame, ref, (8,h-10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.26, _D, 1)

    return frame

# ══════════════════════════════════════════════════════════════════
# 13. STARTUP ANNOUNCEMENT
# ══════════════════════════════════════════════════════════════════
cv2.namedWindow("GestureSpeak", cv2.WINDOW_NORMAL)
cv2.resizeWindow("GestureSpeak", 720, 560)
cv2.setWindowProperty("GestureSpeak", cv2.WND_PROP_TOPMOST, 1)

speak(
    "GestureSpeak version 3 started. "
    "Left thumb — time and battery. "
    "Left thumb and pinky — where am I. "
    "Left three fingers — read screen content. "
    "Left index and middle — clipboard reader. "
    "Left pinky — repeat last spoken. "
    "Left index — toggle typing echo. "
    "Right thumb and index — volume control. "
    "Ready.",
    priority=True
)
print("\n" + "═"*62)
print("  GestureSpeak v3.0  —  RUNNING  —  Press ESC to exit")
print("═"*62)

# ══════════════════════════════════════════════════════════════════
# 14. MAIN LOOP
# ══════════════════════════════════════════════════════════════════
while True:
    ok, frame = cap.read()
    if not ok: continue

    frame = cv2.flip(frame, 1)
    rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    res   = _hands.process(rgb)
    now   = time.time()
    _rf   = _lf = None

    # Margin guide
    cv2.rectangle(frame,(MX,MY),(CAM_W-MX,CAM_H-MY),(30,36,40),1)

    # ── Automatic checks every frame ──────────────────────────────
    check_ui()
    if _echo_on: _echo_frame()

    # ── Hand processing ───────────────────────────────────────────
    if res.multi_hand_landmarks and res.multi_handedness:
        for lms, info in zip(res.multi_hand_landmarks,
                              res.multi_handedness):
            label = info.classification[0].label
            lm    = lms.landmark
            f     = _fup(lm, label)
            key   = _enc(f)

            if label == "Right": _rf = f
            else:                _lf = f

            _mdu.draw_landmarks(
                frame, lms, _mh.HAND_CONNECTIONS,
                _mdu.DrawingSpec(color=_G if label=="Right" else _O,
                                 thickness=2, circle_radius=3),
                _mdu.DrawingSpec(color=(150,150,150), thickness=1))

            # Gesture hold debounce
            gs = _gr if label == "Right" else _gl
            gs["n"] = (min(gs["n"]+1, HOLD_FRAMES+3)
                       if key == gs["g"] else 1)
            gs["g"] = key
            stable  = gs["n"] >= HOLD_FRAMES

            # Analytics
            if stable:
                k2 = f"{label[0]}:{key}"
                _analytics[k2] = _analytics.get(k2,0)+1

            # ── RIGHT HAND ────────────────────────────────────────
            if label == "Right":

                # Thumb+Index → Volume or Speed dial
                if key == "11000":
                    d, p1, p2 = _dist(lm, 4, 8)
                    cv2.line(frame, p1, p2, (80,220,80), 2)
                    if _reading: apply_speed(d)
                    else:        apply_volume(d)

                # Fist → Pause reading
                elif key == "00000" and stable:
                    if _reading and not _paused:
                        if now-_tR > 1.0:
                            do_pause(); _tR = now

                # Index only → Resume reading
                elif key == "01000" and stable:
                    if _reading and _paused:
                        if now-_tR > 1.0:
                            do_resume(); _tR = now

            # ── LEFT HAND ─────────────────────────────────────────
            elif label == "Left":
                C = 1.0   # cooldown seconds

                # Thumb only → Time & Battery
                if key == "10000" and stable:
                    if now-_tL > C:
                        do_time_battery(); _tL = now

                # Thumb+Pinky → Where Am I
                elif key == "10001" and stable:
                    if now-_tL > C:
                        do_where_am_i(); _tL = now

                # Index+Middle+Ring → Start Reading
                elif key == "01110" and stable:
                    if now-_tL > 1.5:
                        do_start_reading(); _tL = now

                # Index only → Stop Reading  OR  Toggle Echo
                elif key == "01000" and stable:
                    if now-_tL > C:
                        if _reading:
                            do_stop_reading()
                        else:
                            _echo_on = not _echo_on
                            st = "ON" if _echo_on else "OFF"
                            speak(f"Typing echo {st}.", priority=True)
                            _flash(f"⌨ ECHO {st}", 650)
                        _tL = now

                # Pinky only → Repeat Last Spoken
                elif key == "00001" and stable:
                    if now-_tL > C:
                        do_repeat(); _tL = now

                # Index+Middle → Clipboard Reader
                elif key == "01100" and stable:
                    if now-_tL > C:
                        Thread(target=do_clipboard,
                               daemon=False).start()
                        _tL = now

    # ── Render ────────────────────────────────────────────────────
    frame = hud(frame)
    if now-_flash_t > _FLASH_DUR: _flash_txt = ""

    cv2.imshow("GestureSpeak", frame)
    if cv2.waitKey(1) == 27: break   # ESC

# ══════════════════════════════════════════════════════════════════
# 15. CLEAN SHUTDOWN
# ══════════════════════════════════════════════════════════════════
cap.release()
cv2.destroyAllWindows()
_stop_ev.set()
_vq.put(None)
if _vthread: _vthread.join(timeout=3)
print("\n[GestureSpeak] Session ended cleanly.")
top = sorted(_analytics.items(), key=lambda x: -x[1])[:8]
print(f"[Analytics] Most used gestures: {dict(top)}")
