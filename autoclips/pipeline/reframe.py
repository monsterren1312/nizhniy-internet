"""«Камера следит за лицом»: находим лицо в кадрах и плавно ведём вертикальный кадр за ним.

Бесплатно и локально (OpenCV). Если лиц нет — ведём за самым «подвижным» местом кадра,
а если и движения нет — оставляем центр.
"""
import logging
from pathlib import Path

log = logging.getLogger(__name__)
_cascade = None


def _detector():
    global _cascade
    if _cascade is None:
        import cv2
        _cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    return _cascade


def track(video: Path, start: float, dur: float, src_w: int, src_h: int, fps: float = 2.0) -> list[tuple[float, float]] | None:
    """Ключевые точки [(t, центр_x 0..1)] относительно начала клипа. None — если следить не за чем."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return None
    det = _detector()
    pts, prev = [], None
    n = max(2, int(dur * fps))
    for i in range(n + 1):
        t = min(dur, i / fps)
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + t) * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        small = cv2.resize(frame, (640, int(640 * frame.shape[0] / frame.shape[1])))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        faces = det.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=6, minSize=(40, 40))
        cx = None
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])        # самое крупное лицо
            cx = (x + w / 2) / small.shape[1]
        elif prev is not None:
            diff = cv2.absdiff(gray, prev)                                # где больше всего движения
            col = diff.sum(axis=0).astype("float64")
            if col.sum() > diff.size * 6:
                k = np.convolve(col, np.ones(81) / 81, mode="same")
                cx = float(np.argmax(k)) / small.shape[1]
        prev = gray
        pts.append((t, cx))
    cap.release()
    found = [(t, c) for t, c in pts if c is not None]
    if len(found) < max(2, len(pts) * 0.3):
        return None
    # заполняем пропуски ближайшим известным значением и сглаживаем (камера не должна дёргаться)
    out, last = [], found[0][1]
    for t, c in pts:
        last = c if c is not None else last
        out.append([t, last])
    for _ in range(3):
        out = [[t, (out[max(0, i - 1)][1] + 2 * c + out[min(len(out) - 1, i + 1)][1]) / 4]
               for i, (t, c) in enumerate(out)]
    # мёртвая зона: мелкие движения не двигают камеру
    res, cur = [], out[0][1]
    for t, c in out:
        if abs(c - cur) > 0.04:
            cur = c
        res.append((round(t, 2), round(cur, 4)))
    return res


def crop_x_expr(points: list[tuple[float, float]], crop_w: str, in_w: str = "iw") -> str:
    """Выражение ffmpeg для x кропа, плавно интерполирующее между ключевыми точками."""
    def x_of(c):
        return f"max(0,min({in_w}-{crop_w},{c}*{in_w}-{crop_w}/2))"
    pts = []
    for i, (t, c) in enumerate(points):   # на «плато» оставляем только края — выражение короче
        if 0 < i < len(points) - 1 and points[i - 1][1] == c == points[i + 1][1]:
            continue
        pts.append((t, c))
    expr = x_of(pts[-1][1])
    for (t0, c0), (t1, c1) in reversed(list(zip(pts, pts[1:]))):
        if t1 <= t0:
            continue
        seg = f"({c0}+({c1}-{c0})*(t-{t0})/{t1 - t0:.3f})"
        expr = f"if(lt(t,{t1}),{x_of(seg)},{expr})"
    return expr
