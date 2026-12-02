"""Flow link finder: split a video into shots, measure each shot's motion at its start and end,
and score which shot ends link into which shot starts (optionally mirrored).

Per frame pair: block phase-correlation on a 4x3 grid -> flow vectors -> least-squares fit of
pan (dx, dy) and zoom (s: >0 pushing in, <0 pulling out). Subject position = centroid of edge
energy. Link score rewards same pan direction and speed, same zoom sign, and the subject in the
same place across the cut.

Usage: python3 flow_links.py <video> <out.json> [--sheet sheet.jpg]"""
import json
import subprocess
import sys

import numpy as np

W, H = 480, 270
GX, GY, B = 4, 3, 64


def frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=%d:%d" % (W, H), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            return
        yield np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)


CENTERS = [(int((i + 0.5) * W / GX), int((j + 0.5) * H / GY)) for j in range(GY) for i in range(GX)]
WIN = np.outer(np.hanning(B), np.hanning(B))


def block_shift(a, b):
    fa, fb = np.fft.fft2(a * WIN), np.fft.fft2(b * WIN)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-6
    c = np.abs(np.fft.ifft2(r))
    y, x = np.unravel_index(np.argmax(c), c.shape)
    if y > B // 2: y -= B
    if x > B // 2: x -= B
    return -x, -y, c.max()


def frame_motion(prev, cur):
    pts, vec = [], []
    for cx, cy in CENTERS:
        a = prev[cy - B // 2: cy + B // 2, cx - B // 2: cx + B // 2]
        b = cur[cy - B // 2: cy + B // 2, cx - B // 2: cx + B // 2]
        if a.std() < 4:
            continue
        dx, dy, conf = block_shift(a, b)
        if conf > 0.08:
            pts.append((cx - W / 2, cy - H / 2)); vec.append((dx, dy))
    if len(pts) < 4:
        return None
    P, V = np.array(pts), np.array(vec, float)
    # v = t + s * p  (s = zoom per frame)
    A = np.zeros((2 * len(P), 3)); y = V.reshape(-1)
    A[0::2, 0] = 1; A[1::2, 1] = 1; A[0::2, 2] = P[:, 0]; A[1::2, 2] = P[:, 1]
    sol, *_ = np.linalg.lstsq(A, y, rcond=None)
    return sol   # dx, dy, s


def centroid(img):
    gx = np.abs(np.diff(img, axis=1))[:-1]; gy = np.abs(np.diff(img, axis=0))[:, :-1]
    e = gx + gy
    e = np.where(e > np.percentile(e, 90), e, 0)
    ys, xs = np.mgrid[0:e.shape[0], 0:e.shape[1]]
    t = e.sum() + 1e-6
    return float((xs * e).sum() / t / W), float((ys * e).sum() / t / H)


def main():
    path, out = sys.argv[1], sys.argv[2]
    fps = float(eval(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", path],
                                    capture_output=True, text=True).stdout.strip()))
    diffs, motion, cents, thumbs = [], [], [], {}
    prev = None
    for i, f in enumerate(frames(path)):
        if prev is not None:
            diffs.append(float(np.abs(f - prev).mean()))
            motion.append(frame_motion(prev, f))
        else:
            diffs.append(0.0); motion.append(None)
        cents.append(centroid(f) if i % 2 == 0 else cents[-1])
        prev = f
    d = np.array(diffs)
    cuts = [0] + [i for i in range(2, len(d) - 2) if d[i] > 22 and d[i] > 4 * np.median(d[max(0, i - 30): i + 30])] + [len(d)]
    shots = []
    span = int(0.3 * fps)
    for a, b in zip(cuts, cuts[1:]):
        if b - a < int(0.5 * fps):
            continue
        def summ(lo, hi):
            # mean, not median: anime repeats frames (drawn on 2s/3s), so most frame pairs show no motion
            m = [motion[k] if motion[k] is not None else np.zeros(3) for k in range(lo, hi)]
            if not m:
                return [0.0, 0.0, 0.0]
            m = np.mean(np.array(m), axis=0)
            return [float(m[0] * fps / W), float(m[1] * fps / H), float(m[2] * fps)]   # screen widths/s, heights/s, zoom/s
        st = summ(a + 1, min(b, a + 1 + span)); en = summ(max(a + 1, b - span), b)
        shots.append({"i": len(shots), "t0": a / fps, "t1": b / fps, "start": st, "end": en,
                      "c_start": cents[min(a + 2, b - 1)], "c_end": cents[b - 2]})
    # link scores: end of A into start of B, B optionally mirrored
    links = []
    for A in shots:
        for Bs in shots:
            if Bs["i"] == A["i"] or abs(Bs["i"] - A["i"]) == 1:
                continue
            for flip in (False, True):
                bs = list(Bs["start"]); bc = list(Bs["c_start"])
                if flip:
                    bs[0] = -bs[0]; bc[0] = 1 - bc[0]
                va, vb = np.array(A["end"][:2]), np.array(bs[:2])
                na, nb = np.linalg.norm(va), np.linalg.norm(vb)
                if na < 0.02 or nb < 0.02:
                    move = 0.0
                else:
                    move = float(va @ vb / (na * nb)) * min(na, nb) / max(na, nb) ** 0.5
                zoom = 0.5 if A["end"][2] * bs[2] > 0 and min(abs(A["end"][2]), abs(bs[2])) > 0.02 else 0.0
                place = 1 - min(1.0, float(np.hypot(A["c_end"][0] - bc[0], A["c_end"][1] - bc[1])) / 0.4)
                links.append({"a": A["i"], "b": Bs["i"], "flip": flip, "score": round(move + zoom + 0.6 * place, 3),
                              "move": round(move, 2), "zoom": zoom, "place": round(place, 2)})
    links.sort(key=lambda l: -l["score"])
    json.dump({"fps": fps, "shots": shots, "links": links}, open(out, "w"), indent=1)
    print("%d shots; best links:" % len(shots))
    for l in links[:25]:
        print("  %3d -> %3d%s  score %.2f (move %.2f zoom %.1f place %.2f)" % (l["a"], l["b"], " (flipped)" if l["flip"] else "", l["score"], l["move"], l["zoom"], l["place"]))


if __name__ == "__main__":
    main()
