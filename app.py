"""
REAL-TIME HAND MOVEMENT TRACKING SYSTEM
=======================================
Run with:   python app.py

Detects your real hand through the webcam (MediaPipe, 21 landmarks) and shows a
virtual hand that moves exactly like it. Also detects finger open/close and the
gestures: open palm, closed fist, thumbs up, peace sign, pointing finger.

Keys:  Q / ESC = quit     S = toggle smoothing     L = toggle landmark overlay
"""
from __future__ import annotations

import importlib.util
import os
import platform
import subprocess
import sys

# ============================================================================
# 1. AUTOMATIC DEPENDENCY CHECK / INSTALL
# ============================================================================
# MediaPipe is listed first: its install also brings a compatible OpenCV + NumPy.
# No version pin: the latest MediaPipe that supports YOUR Python is installed.
REQUIRED_PACKAGES = [
    ("mediapipe", "mediapipe"),
    ("cv2", "opencv-python"),
    ("numpy", "numpy"),
]


def _pip_install(spec: str) -> None:
    print(f"[SETUP] Installing {spec} ... (this can take a minute)")
    subprocess.check_call([sys.executable, "-m", "pip", "install", spec])


def ensure_dependencies() -> None:
    if sys.version_info < (3, 8):
        sys.exit("[ERROR] Python 3.8 or newer is required.")

    for module_name, pip_spec in REQUIRED_PACKAGES:
        if importlib.util.find_spec(module_name) is None:
            try:
                _pip_install(pip_spec)
            except (subprocess.CalledProcessError, OSError) as exc:
                sys.exit(
                    f"[ERROR] Could not install '{pip_spec}' automatically ({exc}).\n"
                    "        Check your internet connection, then run again."
                )
            importlib.invalidate_caches()


ensure_dependencies()

# ============================================================================
# 2. IMPORTS (safe now)
# ============================================================================
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import urllib.request  # noqa: E402
from collections import Counter, deque  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402

try:  # noqa: E402
    import cv2
    import numpy as np
    import mediapipe as mp
except Exception as exc:  # pragma: no cover
    sys.exit(f"[ERROR] A required library failed to import: {exc}\n"
             "        Try:  python -m pip install --upgrade --force-reinstall mediapipe")

try:
    from mediapipe.tasks import python as mp_python  # noqa: E402
    from mediapipe.tasks.python import vision as mp_vision  # noqa: E402
except Exception as exc:  # pragma: no cover
    sys.exit(f"[ERROR] This MediaPipe install has no Tasks API: {exc}\n"
             "        Try:  python -m pip install --upgrade mediapipe")

# ============================================================================
# 3. CONFIGURATION (works out of the box, nothing to edit)
# ============================================================================
WINDOW_NAME = "Real-Time Hand Movement Tracking"
CAMERA_INDEX = None            # None = auto-detect (tries 0..3)
FRAME_WIDTH, FRAME_HEIGHT = 640, 480
MAX_HANDS = 2
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_FILENAME = "hand_landmarker.task"   # downloaded automatically on first run
MIN_DETECTION_CONF = 0.6
MIN_TRACKING_CONF = 0.5
MIRROR_VIEW = True             # selfie view: your left = screen left
SMOOTH_MIN_CUTOFF = 1.2        # lower = smoother at rest
SMOOTH_BETA = 8.0              # higher = less lag in fast movement
MAX_MISSED_FRAMES = 5          # keep a hand briefly when detection drops out

FONT = cv2.FONT_HERSHEY_SIMPLEX
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]
FINGERTIPS = {4, 8, 12, 16, 20}
FINGERS = {
    "Thumb": (1, 2, 3, 4),
    "Index": (5, 6, 7, 8),
    "Middle": (9, 10, 11, 12),
    "Ring": (13, 14, 15, 16),
    "Pinky": (17, 18, 19, 20),
}
FINGER_NAMES = list(FINGERS.keys())
NON_THUMB = FINGER_NAMES[1:]

FINGER_COLORS = {  # BGR
    "Thumb": (90, 90, 255),
    "Index": (60, 200, 255),
    "Middle": (110, 230, 120),
    "Ring": (255, 180, 60),
    "Pinky": (230, 90, 200),
}
BG_COLOR = (26, 24, 22)
GRID_COLOR = (38, 36, 33)
SKIN = (120, 140, 190)
SKIN_EDGE = (90, 105, 150)
TRAIL_COLOR = (200, 160, 60)
OPEN_COLOR = (90, 220, 90)
CLOSED_COLOR = (60, 140, 255)

EPS = 1e-6
ON_THRESHOLD = 0.55   # openness above => finger becomes "open"
OFF_THRESHOLD = 0.40  # openness below => finger becomes "closed"


# ============================================================================
# 4. WEBCAM (threaded, low latency, robust)
# ============================================================================
class CameraError(RuntimeError):
    """Raised when the webcam cannot be opened or stops delivering frames."""


class ThreadedCamera:
    MAX_CONSECUTIVE_FAILURES = 60

    def __init__(self, index=None, width=640, height=480, fps=30):
        self.index = index
        self.width, self.height, self.fps = width, height, fps
        self.active_index = None
        self._cap = None
        self._thread = None
        self._stop = threading.Event()
        self._cond = threading.Condition()
        self._frame = None
        self._frame_id = 0
        self._last_id = 0
        self._failed = False

    @staticmethod
    def _backends():
        system = platform.system()
        if system == "Windows":
            return [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
        if system == "Darwin":
            return [cv2.CAP_AVFOUNDATION, cv2.CAP_ANY]
        return [cv2.CAP_V4L2, cv2.CAP_ANY]

    def open(self):
        self.release()
        indices = [self.index] if self.index is not None else [0, 1, 2, 3]
        for idx in indices:
            for backend in self._backends():
                cap = cv2.VideoCapture(idx, backend)
                if not cap.isOpened():
                    cap.release()
                    continue
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                cap.set(cv2.CAP_PROP_FPS, self.fps)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

                ok = False
                for _ in range(15):  # some cameras need warm-up reads
                    ok, frame = cap.read()
                    if ok and frame is not None and frame.size > 0:
                        break
                    ok = False
                    time.sleep(0.05)

                if ok:
                    self._cap = cap
                    self.active_index = idx
                    self._start_thread()
                    return
                cap.release()
        raise CameraError(
            "Could not open a webcam. Make sure it is connected, not used by "
            "another program (Zoom, Teams, browser...), and that camera access "
            "is allowed in Windows Settings > Privacy > Camera."
        )

    def _start_thread(self):
        self._stop.clear()
        self._failed = False
        self._frame = None
        self._frame_id = 0
        self._last_id = 0
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        failures = 0
        while not self._stop.is_set():
            cap = self._cap
            if cap is None:
                break
            try:
                ok, frame = cap.read()
            except cv2.error:
                ok, frame = False, None
            if ok and frame is not None and frame.size > 0:
                failures = 0
                with self._cond:
                    self._frame = frame
                    self._frame_id += 1
                    self._cond.notify_all()
            else:
                failures += 1
                time.sleep(0.01)
                if failures >= self.MAX_CONSECUTIVE_FAILURES:
                    with self._cond:
                        self._failed = True
                        self._cond.notify_all()
                    break

    def read(self, timeout=1.0):
        """Newest unseen frame, None on timeout, CameraError if camera died."""
        with self._cond:
            self._cond.wait_for(
                lambda: self._frame_id != self._last_id or self._failed
                or self._stop.is_set(),
                timeout=timeout,
            )
            if self._failed:
                raise CameraError("The webcam stopped delivering frames.")
            if self._frame_id == self._last_id or self._frame is None:
                return None
            self._last_id = self._frame_id
            return self._frame.copy()

    def release(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self.active_index = None


# ============================================================================
# 5. SMOOTHING + MOTION
# ============================================================================
class OneEuroFilter:
    """Adaptive low-pass filter: smooth when still, responsive when moving."""

    def __init__(self, min_cutoff=1.2, beta=8.0, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self):
        self._x_prev = None
        self._dx_prev = None
        self._t_prev = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2.0 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        x = np.asarray(x, dtype=np.float64)
        if self._x_prev is None:
            self._x_prev, self._dx_prev, self._t_prev = x.copy(), np.zeros_like(x), t
            return x.copy()
        dt = max(t - self._t_prev, 1e-3)
        dx = (x - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev
        speed = np.linalg.norm(dx_hat, axis=-1, keepdims=True)
        a = self._alpha(self.min_cutoff + self.beta * speed, dt)
        x_hat = a * x + (1.0 - a) * self._x_prev
        self._x_prev, self._dx_prev, self._t_prev = x_hat, dx_hat, t
        return x_hat


class MotionEstimator:
    """Wrist movement direction (screen space): UP / DOWN / LEFT / RIGHT / STILL."""

    def __init__(self, window=0.3, threshold=0.15):
        self.window, self.threshold = window, threshold
        self._samples = deque()

    def update(self, xy, t):
        self._samples.append((t, float(xy[0]), float(xy[1])))
        while self._samples and t - self._samples[0][0] > self.window:
            self._samples.popleft()
        if len(self._samples) < 3:
            return "STILL"
        t0, x0, y0 = self._samples[0]
        t1, x1, y1 = self._samples[-1]
        dt = max(t1 - t0, 1e-3)
        vx, vy = (x1 - x0) / dt, (y1 - y0) / dt
        parts = []
        if vy < -self.threshold:
            parts.append("UP")
        elif vy > self.threshold:
            parts.append("DOWN")
        if vx < -self.threshold:
            parts.append("LEFT")
        elif vx > self.threshold:
            parts.append("RIGHT")
        return "-".join(parts) if parts else "STILL"


# ============================================================================
# 6. FINGER STATE + GESTURE RECOGNITION
# ============================================================================
def _angle_deg(a, b, c):
    v1, v2 = a - b, c - b
    denom = np.linalg.norm(v1) * np.linalg.norm(v2) + EPS
    return float(np.degrees(np.arccos(np.clip(np.dot(v1, v2) / denom, -1.0, 1.0))))


def _remap(value, lo, hi):
    return float(np.clip((value - lo) / (hi - lo), 0.0, 1.0))


@dataclass
class HandState:
    openness: dict = field(default_factory=dict)  # finger -> 0 (closed) .. 1 (open)
    extended: dict = field(default_factory=dict)  # finger -> bool
    gesture: str = "Unknown"
    events: list = field(default_factory=list)    # e.g. ["Index opened"]


class GestureAnalyzer:
    """One instance per tracked hand (keeps hysteresis + gesture voting state)."""

    def __init__(self, history=5):
        self._extended = {n: False for n in FINGER_NAMES}
        self._initialised = False
        self._history = deque(maxlen=history)

    def analyze(self, lm):
        """`lm`: (21, 3) array in pixel-like units."""
        openness = self._compute_openness(lm)
        extended, events = self._update_extended(openness)
        self._history.append(self._classify(lm, extended, openness))
        gesture = Counter(self._history).most_common(1)[0][0]
        return HandState(openness, extended, gesture, events)

    @staticmethod
    def _compute_openness(lm):
        palm_w = np.linalg.norm(lm[5] - lm[17]) + EPS
        out = {}
        angle = _angle_deg(lm[2], lm[3], lm[4])
        spread = np.linalg.norm(lm[4] - lm[5]) / palm_w
        out["Thumb"] = 0.7 * _remap(spread, 0.45, 1.0) + 0.3 * _remap(angle, 125, 170)
        for name in NON_THUMB:
            mcp, pip, _dip, tip = FINGERS[name]
            angle = _angle_deg(lm[mcp], lm[pip], lm[tip])
            reach = np.linalg.norm(lm[tip] - lm[0]) / (np.linalg.norm(lm[mcp] - lm[0]) + EPS)
            out[name] = 0.5 * _remap(angle, 80, 165) + 0.5 * _remap(reach, 1.0, 1.75)
        return out

    def _update_extended(self, openness):
        events, new_state = [], {}
        for name in FINGER_NAMES:
            was_open = self._extended[name]
            is_open = openness[name] > (OFF_THRESHOLD if was_open else ON_THRESHOLD)
            new_state[name] = is_open
            if self._initialised and is_open != was_open:
                events.append(f"{name} {'opened' if is_open else 'closed'}")
        self._extended = new_state
        self._initialised = True
        return dict(new_state), events

    @staticmethod
    def _classify(lm, ext, openness):
        four = [ext[n] for n in NON_THUMB]
        thumb = ext["Thumb"]

        if thumb and not any(four):
            vec = lm[4] - lm[2]
            if -vec[1] > 0.6 * (np.linalg.norm(vec) + EPS):  # thumb points up
                return "Thumbs up"
            return "Unknown"
        if all(four) and openness["Thumb"] > 0.3:
            return "Open palm"
        if not any(four) and not thumb:
            return "Closed fist"
        if ext["Index"] and ext["Middle"] and not ext["Ring"] and not ext["Pinky"]:
            return "Peace sign"
        if ext["Index"] and not ext["Middle"] and not ext["Ring"] and not ext["Pinky"]:
            return "Pointing finger"
        return "Unknown"


# ============================================================================
# 7. MEDIAPIPE TRACKER + PER-HAND SESSION
# ============================================================================
@dataclass
class Detection:
    label: str            # "Left" / "Right" (the user's real hand)
    score: float
    landmarks: "np.ndarray"  # (21, 3) normalized


def _model_candidates():
    """Places where the model file may live (first writable one is used)."""
    here = os.path.dirname(os.path.abspath(__file__))
    return [
        os.path.join(here, MODEL_FILENAME),
        os.path.join(os.path.expanduser("~"), ".hand_tracking", MODEL_FILENAME),
        os.path.join(tempfile.gettempdir(), MODEL_FILENAME),
    ]


def ensure_model():
    """Return the model file bytes, downloading the model once if needed."""
    for path in _model_candidates():
        if os.path.isfile(path) and os.path.getsize(path) > 100_000:
            with open(path, "rb") as f:
                return f.read()

    print("[SETUP] Downloading hand tracking model (about 7 MB, first run only)...")
    try:
        req = urllib.request.Request(MODEL_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except Exception as exc:
        raise RuntimeError(
            f"Could not download the hand model ({exc}).\n"
            f"        Check your internet connection, or download it manually from:\n"
            f"        {MODEL_URL}\n"
            f"        and save it as '{MODEL_FILENAME}' next to app.py."
        )
    if len(data) < 100_000:
        raise RuntimeError("The downloaded model file looks incomplete. Run again.")

    for path in _model_candidates():
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            print(f"[SETUP] Model saved to {path}")
            break
        except OSError:
            continue
    return data


class HandTracker:
    """MediaPipe Tasks HandLandmarker in VIDEO mode (continuous tracking)."""

    def __init__(self):
        model_bytes = ensure_model()
        options = mp_vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=model_bytes),
            running_mode=mp_vision.RunningMode.VIDEO,
            num_hands=MAX_HANDS,
            min_hand_detection_confidence=MIN_DETECTION_CONF,
            min_hand_presence_confidence=MIN_DETECTION_CONF,
            min_tracking_confidence=MIN_TRACKING_CONF,
        )
        self._landmarker = mp_vision.HandLandmarker.create_from_options(options)
        self._last_ts = -1

    def process(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))

        ts = int(time.perf_counter() * 1000)
        if ts <= self._last_ts:       # timestamps must strictly increase
            ts = self._last_ts + 1
        self._last_ts = ts

        result = self._landmarker.detect_for_video(mp_image, ts)
        detections = []
        if not result.hand_landmarks:
            return detections
        for lms, handed in zip(result.hand_landmarks, result.handedness):
            arr = np.array([[p.x, p.y, p.z] for p in lms], dtype=np.float64)
            if arr.shape != (21, 3):
                continue
            cat = handed[0]
            detections.append(Detection(cat.category_name, float(cat.score), arr))
        return detections

    def close(self):
        self._landmarker.close()


class HandSession:
    """Everything remembered about one tracked hand between frames."""

    def __init__(self, label):
        self.label = label
        self.filter = OneEuroFilter(SMOOTH_MIN_CUTOFF, SMOOTH_BETA)
        self.analyzer = GestureAnalyzer()
        self.motion = MotionEstimator()
        self.trail = deque(maxlen=30)
        self.events = deque(maxlen=6)
        self.landmarks = None
        self.state = None
        self.direction = "STILL"
        self.score = 0.0
        self.missed = 0

    def update(self, raw, score, t, width, height, smooth=True):
        self.landmarks = self.filter(raw, t) if smooth else raw.copy()
        self.score = score
        self.missed = 0
        px = self.landmarks * np.array([width, height, width])
        self.state = self.analyzer.analyze(px)
        self.direction = self.motion.update(self.landmarks[0, :2], t)
        self.trail.append((float(self.landmarks[0, 0]), float(self.landmarks[0, 1])))
        for event in self.state.events:
            self.events.append((f"{self.label}: {event}", t + 1.5))

    def active_events(self, t):
        while self.events and self.events[0][1] < t:
            self.events.popleft()
        return [text for text, _ in self.events]


# ============================================================================
# 8. RENDERING
# ============================================================================
def put_text(img, text, org, scale=0.55, color=(255, 255, 255), thickness=1):
    cv2.putText(img, text, org, FONT, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
    cv2.putText(img, text, org, FONT, scale, color, thickness, cv2.LINE_AA)


def _dim(color, factor):
    return tuple(int(c * factor) for c in color)


def draw_camera_overlay(frame, session):
    """21 landmarks + connections + bounding box + gesture label on the live feed."""
    h, w = frame.shape[:2]
    pts = [(int(x * w), int(y * h)) for x, y in session.landmarks[:, :2]]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (0, 255, 0), 2, cv2.LINE_AA)
    for i, p in enumerate(pts):
        if i in FINGERTIPS:
            cv2.circle(frame, p, 6, (0, 0, 255), -1, cv2.LINE_AA)
        else:
            cv2.circle(frame, p, 3, (255, 255, 255), -1, cv2.LINE_AA)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = max(min(xs) - 15, 0), max(min(ys) - 15, 0)
    x1, y1 = min(max(xs) + 15, w - 1), min(max(ys) + 15, h - 1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), (255, 200, 0), 1)
    put_text(frame, f"{session.label}: {session.state.gesture}",
             (x0, max(y0 - 8, 18)), 0.6, (255, 220, 0), 2)


class VirtualHandRenderer:
    """Stylised virtual hand that mirrors the real hand's landmarks."""

    PALM_IDX = [0, 1, 5, 9, 13, 17]
    KNUCKLE_BRIDGES = [(5, 9), (9, 13), (13, 17), (0, 1), (0, 17), (1, 5)]

    def __init__(self, width, height):
        self.w, self.h = width, height
        self._bg = self._make_background()

    def _make_background(self):
        bg = np.full((self.h, self.w, 3), BG_COLOR, dtype=np.uint8)
        for x in range(0, self.w, 40):
            cv2.line(bg, (x, 0), (x, self.h), GRID_COLOR, 1)
        for y in range(0, self.h, 40):
            cv2.line(bg, (0, y), (self.w, y), GRID_COLOR, 1)
        cv2.rectangle(bg, (0, 0), (self.w - 1, self.h - 1), (70, 66, 60), 1)
        put_text(bg, "VIRTUAL HAND", (12, 24), 0.7, (255, 255, 255), 2)
        return bg

    def render(self, sessions, t):
        canvas = self._bg.copy()
        if not sessions:
            msg = "No hand detected"
            size = cv2.getTextSize(msg, FONT, 0.8, 2)[0]
            put_text(canvas, msg, ((self.w - size[0]) // 2, self.h // 2),
                     0.8, (180, 180, 180), 2)
            return canvas
        for s in sessions:
            self._draw_trail(canvas, s)
            self._draw_hand(canvas, s)
        self._draw_hud(canvas, sessions, t)
        return canvas

    def _draw_trail(self, canvas, s):
        trail = list(s.trail)
        n = len(trail)
        for j in range(1, n):
            a = (int(trail[j - 1][0] * self.w), int(trail[j - 1][1] * self.h))
            b = (int(trail[j][0] * self.w), int(trail[j][1] * self.h))
            cv2.line(canvas, a, b, _dim(TRAIL_COLOR, j / n), 2, cv2.LINE_AA)

    def _draw_hand(self, canvas, s):
        lm = s.landmarks
        arr = np.column_stack((lm[:, 0] * self.w, lm[:, 1] * self.h)).astype(np.int32)
        pts = [(int(x), int(y)) for x, y in arr]
        base = max(6, int(float(np.linalg.norm(arr[9] - arr[0])) * 0.2))

        # Palm: translucent fill + outline
        hull = cv2.convexHull(arr[self.PALM_IDX])
        overlay = canvas.copy()
        cv2.fillConvexPoly(overlay, hull, SKIN)
        cv2.addWeighted(overlay, 0.6, canvas, 0.4, 0, canvas)
        cv2.polylines(canvas, [hull], True, SKIN_EDGE, 2, cv2.LINE_AA)
        for a, b in self.KNUCKLE_BRIDGES:
            cv2.line(canvas, pts[a], pts[b], SKIN_EDGE, max(3, int(base * 0.9)), cv2.LINE_AA)
        cv2.circle(canvas, pts[0], int(base * 0.9), SKIN_EDGE, -1, cv2.LINE_AA)  # wrist

        # Fingers: bright when open, dim when closed
        for name in FINGER_NAMES:
            chain = FINGERS[name]
            is_open = s.state.extended[name]
            color = FINGER_COLORS[name] if is_open else _dim(FINGER_COLORS[name], 0.55)
            cv2.circle(canvas, pts[chain[0]], max(3, int(base * 0.5)), color, -1, cv2.LINE_AA)
            for i in range(len(chain) - 1):
                a, b = pts[chain[i]], pts[chain[i + 1]]
                thick = max(3, int(base * (1.0 - 0.14 * i)))
                cv2.line(canvas, a, b, color, thick, cv2.LINE_AA)
                cv2.circle(canvas, b, max(2, thick // 2), color, -1, cv2.LINE_AA)
            depth = float(np.clip(1.0 - lm[chain[-1], 2] * 3.0, 0.8, 1.4))
            rad = int(base * 0.55 * depth)
            cv2.circle(canvas, pts[chain[-1]], rad, color, -1, cv2.LINE_AA)
            if is_open:
                cv2.circle(canvas, pts[chain[-1]], rad + 3, (255, 255, 255), 1, cv2.LINE_AA)

        for p in pts:
            cv2.circle(canvas, p, 2, (255, 255, 255), -1, cv2.LINE_AA)
        put_text(canvas, s.label,
                 (pts[0][0] - 20, min(pts[0][1] + int(base * 1.8) + 14, self.h - 4)),
                 0.5, (200, 200, 200))

    def _draw_hud(self, canvas, sessions, t):
        y = 50
        for s in sessions:
            for text in s.active_events(t):
                put_text(canvas, text, (12, y), 0.5, (150, 255, 255))
                y += 20
        slot_w = self.w // 2
        for i, s in enumerate(sessions[:2]):
            x0, y0 = 12 + i * slot_w, self.h - 78
            put_text(canvas, f"{s.label}: {s.state.gesture}", (x0, y0), 0.6, (255, 220, 0), 2)
            put_text(canvas, f"Moving: {s.direction}", (x0, y0 + 20), 0.5, (200, 200, 200))
            for k, name in enumerate(FINGER_NAMES):
                bx, by = x0 + k * 58, y0 + 32
                val = s.state.openness[name]
                color = OPEN_COLOR if s.state.extended[name] else CLOSED_COLOR
                cv2.rectangle(canvas, (bx, by), (bx + 48, by + 8), (60, 60, 60), -1)
                cv2.rectangle(canvas, (bx, by), (bx + int(48 * val), by + 8), color, -1)
                put_text(canvas, name[:3], (bx, by + 24), 0.4, (200, 200, 200))


# ============================================================================
# 9. MAIN APPLICATION
# ============================================================================
def _status_screen(message, sub=""):
    img = np.full((FRAME_HEIGHT, FRAME_WIDTH * 2, 3), BG_COLOR, dtype=np.uint8)
    put_text(img, message, (30, FRAME_HEIGHT // 2 - 10), 0.9, (80, 180, 255), 2)
    if sub:
        put_text(img, sub, (30, FRAME_HEIGHT // 2 + 25), 0.55, (200, 200, 200))
    return img


def _reconnect(cam, attempts=5):
    """Try to reopen a lost webcam. Returns True on success."""
    for n in range(1, attempts + 1):
        cv2.imshow(WINDOW_NAME, _status_screen(
            "Webcam lost - reconnecting...", f"Attempt {n}/{attempts}   (press Q to quit)"))
        key = cv2.waitKey(1500) & 0xFF
        if key in (ord("q"), 27):
            return False
        try:
            cam.open()
            print("[INFO] Webcam reconnected.")
            return True
        except CameraError:
            continue
    return False


def main():
    print("=" * 60)
    print(" REAL-TIME HAND MOVEMENT TRACKING SYSTEM")
    print(" Keys: Q/ESC quit | S smoothing on/off | L landmark overlay on/off")
    print("=" * 60)

    cam = ThreadedCamera(CAMERA_INDEX, FRAME_WIDTH, FRAME_HEIGHT)
    try:
        print("[INFO] Initializing webcam...")
        cam.open()
        print(f"[INFO] Webcam opened (index {cam.active_index}).")
    except CameraError as exc:
        print(f"[ERROR] {exc}")
        return 1

    try:
        print("[INFO] Loading hand tracking model...")
        tracker = HandTracker()
    except Exception as exc:
        print(f"[ERROR] Could not start hand tracking: {exc}")
        cam.release()
        return 1

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_AUTOSIZE)
    sessions = {}
    renderer = None
    smooth, show_landmarks = True, True
    fps, last_t = 0.0, time.perf_counter()
    print("[INFO] Tracking started. Show your hand to the camera.")

    try:
        while True:
            try:
                frame = cam.read(timeout=1.0)
            except CameraError as exc:
                print(f"[WARNING] {exc} Trying to reconnect...")
                sessions.clear()
                if not _reconnect(cam):
                    print("[ERROR] Could not recover the webcam. Exiting.")
                    break
                continue

            if frame is None:  # no new frame yet
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                continue

            if MIRROR_VIEW:
                frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]
            if renderer is None or (renderer.w, renderer.h) != (w, h):
                renderer = VirtualHandRenderer(w, h)

            t = time.perf_counter()
            detections = tracker.process(frame)

            # ---- update per-hand sessions
            seen = set()
            for det in detections:
                label = det.label
                if label in seen:  # two hands given the same label -> flip one
                    label = "Left" if label == "Right" else "Right"
                if label in seen:
                    continue
                seen.add(label)
                session = sessions.get(label)
                if session is None:
                    session = sessions[label] = HandSession(label)
                session.update(det.landmarks, det.score, t, w, h, smooth)
            for label in list(sessions):
                if label not in seen:
                    sessions[label].missed += 1
                    if sessions[label].missed > MAX_MISSED_FRAMES:
                        del sessions[label]

            ordered = sorted(sessions.values(), key=lambda s: s.label)

            # ---- camera view
            view = frame
            if show_landmarks:
                for s in ordered:
                    draw_camera_overlay(view, s)

            # ---- virtual hand panel
            virtual = renderer.render(ordered, t)

            # ---- FPS + status
            dt = max(t - last_t, 1e-6)
            last_t = t
            inst = 1.0 / dt
            fps = inst if fps == 0.0 else 0.9 * fps + 0.1 * inst

            if ordered:
                status = f"TRACKING ({len(ordered)} hand{'s' if len(ordered) > 1 else ''})"
                status_color = (90, 255, 90)
            else:
                status = "SEARCHING FOR HAND..."
                status_color = (60, 160, 255)
            put_text(view, f"FPS: {fps:4.1f}", (10, 25), 0.7, (0, 255, 255), 2)
            put_text(view, status, (10, 52), 0.6, status_color, 2)
            put_text(view, f"Smoothing: {'ON' if smooth else 'OFF'}   [S] [L] [Q]",
                     (10, h - 12), 0.45, (210, 210, 210))
            put_text(virtual, f"FPS: {fps:4.1f}", (w - 110, 24), 0.55, (0, 255, 255), 1)

            cv2.imshow(WINDOW_NAME, np.hstack((view, virtual)))

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                smooth = not smooth
                for s in sessions.values():
                    s.filter.reset()
            if key == ord("l"):
                show_landmarks = not show_landmarks
            try:
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    break  # window closed with the X button
            except cv2.error:
                break
    except KeyboardInterrupt:
        pass
    finally:
        tracker.close()
        cam.release()
        cv2.destroyAllWindows()
        print("[INFO] Application closed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())