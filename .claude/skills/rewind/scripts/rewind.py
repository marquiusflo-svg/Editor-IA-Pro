#!/usr/bin/env python3
"""Rewind: reverse-engineer the editing style of any video into numbers you can rebuild.

    python3 rewind.py analyze <video> [--out DIR] [--start S] [--duration D]
    python3 rewind.py compare <reference video or report.json> <yours video or report.json>

`analyze` measures, frame by frame and against the music:
  rhythm   tempo, beat grid, kicks, drops (loudness jumps), cut lengths in beats
  cuts     hard cuts, flash frames, cut-to-kick offsets
  camera   pan (dx, dy), zoom, shake (high-frequency jitter), whips, zoom pulses
  speed    motion energy curve and whether its peaks ride the beat (velocity), repeated frames (anime)
  fx       colour split (RGB shift), sharpness dips (transition blur), brightness flashes
  look     per-shot grade: contrast, saturation, warmth, black and white points, letterbox, vignette
and writes REWIND.md (the style card), report.json, shots.jpg, timeline.png and cut strips.

Needs only python3 (3.9+), numpy, Pillow and ffmpeg. Built from the Pivyt premium-editing training;
the audio analysis is vendored from revideo (MIT). See CREDITS.md."""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vendor import revideo_audio as rv_audio  # noqa: E402

AW, AH = 480, 270          # analysis size for 16:9; swapped for vertical sources
GX, GY, B = 4, 3, 64       # block grid for the zoom fit
SR = 22050


# ---------------------------------------------------------------- probing and reading
def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", path],
                         capture_output=True, text=True).stdout
    d = json.loads(out)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    has_audio = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path],
                                    capture_output=True, text=True).stdout.strip())
    return {"width": int(st["width"]), "height": int(st["height"]), "fps": float(num) / float(den),
            "duration": float(d["format"]["duration"]), "has_audio": has_audio}


def read_frames(path, w, h, start=None, dur=None):
    cmd = ["ffmpeg", "-v", "error"]
    if start:
        cmd += ["-ss", str(start)]
    cmd += ["-i", path]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-vf", "scale=%d:%d" % (w, h), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            p.stdout.close()
            p.wait()
            return
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)


# ---------------------------------------------------------------- per-frame measures
def phase_shift(a, b, win):
    fa, fb = np.fft.fft2(a * win), np.fft.fft2(b * win)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-6
    c = np.abs(np.fft.ifft2(r))
    y, x = np.unravel_index(np.argmax(c), c.shape)
    h, w = a.shape
    if y > h // 2:
        y -= h
    if x > w // 2:
        x -= w
    return -x, -y, float(c.max())     # + = content moved right / down


def zoom_fit(prev, cur, centers, bwin):
    pts, vec = [], []
    for cx, cy in centers:
        a = prev[cy - B // 2: cy + B // 2, cx - B // 2: cx + B // 2]
        b = cur[cy - B // 2: cy + B // 2, cx - B // 2: cx + B // 2]
        if a.std() < 4:
            continue
        dx, dy, conf = phase_shift(a, b, bwin)
        if conf > 0.08:
            pts.append((cx - prev.shape[1] / 2, cy - prev.shape[0] / 2))
            vec.append((dx, dy))
    if len(pts) < 4:
        return 0.0
    P, V = np.array(pts, float), np.array(vec, float)
    A = np.zeros((2 * len(P), 3))
    A[0::2, 0] = 1; A[1::2, 1] = 1; A[0::2, 2] = P[:, 0]; A[1::2, 2] = P[:, 1]
    sol, *_ = np.linalg.lstsq(A, V.reshape(-1), rcond=None)
    return float(sol[2])              # > 0 = pushing in


TB = 24   # text block size at analysis resolution


def _pool(g, k):
    h, w = (g.shape[0] // k) * k, (g.shape[1] // k) * k
    return g[:h, :w].reshape(h // k, k, w // k, k).mean(axis=(1, 3))


def text_blocks(g):
    """Cells that look like lettering, checked at three scales (small captions to big display type):
    dense high-contrast strokes, several light/dark switches along rows and columns, a two-tone split.
    Returns cells on a fixed grid (1/20 of the width) so scales can be compared. No OCR: it finds
    where text is and when it changes, not what it says."""
    h, w = g.shape
    cell = w / 20.0
    out = set()
    for k in (1, 2, 4):
        gg = _pool(g, k) if k > 1 else g
        H, W = gg.shape
        for by in range(0, H - TB + 1, TB // 2):
            for bx in range(0, W - TB + 1, TB // 2):
                blk = gg[by: by + TB, bx: bx + TB]
                lo, hi = np.percentile(blk, 10), np.percentile(blk, 90)
                if hi - lo < 80:
                    continue
                binm = blk > (lo + hi) / 2
                frac = binm.mean()
                if not 0.12 < frac < 0.6:
                    continue
                sw = np.abs(np.diff(binm.astype(np.int8), axis=1)).sum(1).mean()
                vsw = np.abs(np.diff(binm.astype(np.int8), axis=0)).sum(0).mean()
                if sw >= 2.5 and vsw >= 1.8:
                    y0, x0 = by * k, bx * k
                    for yy in range(int(y0 // cell), int((y0 + TB * k) // cell) + 1):
                        for xx in range(int(x0 // cell), int((x0 + TB * k) // cell) + 1):
                            out.add(yy * 1000 + xx)
    return sorted(out)


def grad_structure(g, ux, uy):
    """Gradient energy along x, along y, radially and tangentially (for telling blur kinds apart)."""
    gx = g[1:-1, 2:] - g[1:-1, :-2]
    gy = g[2:, 1:-1] - g[:-2, 1:-1]
    rad = gx * ux + gy * uy
    tan = -gx * uy + gy * ux
    return float((gx * gx).mean()), float((gy * gy).mean()), float((rad * rad).mean()), float((tan * tan).mean())


def sharpness(g):
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def look(rgb):
    f = rgb.astype(np.float32) / 255
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx, mn = f.max(2), f.min(2)
    sat = np.where(mx > 0, (mx - mn) / (mx + 1e-6), 0)
    h, w = luma.shape
    centre = luma[h // 4: 3 * h // 4, w // 4: 3 * w // 4].mean()
    corners = np.mean([luma[: h // 6, : w // 6].mean(), luma[: h // 6, -w // 6:].mean(), luma[-h // 6:, : w // 6].mean(), luma[-h // 6:, -w // 6:].mean()])
    return {"luma": float(luma.mean()), "contrast": float(luma.std()), "sat": float(sat.mean()),
            "warmth": float((r - b).mean()), "black": float(np.percentile(luma, 2)), "white": float(np.percentile(luma, 98)),
            "vignette": float(max(0.0, centre - corners))}


def letterbox(rgb):
    luma = rgb.mean(2)
    rows = np.where(luma.mean(1) > 10)[0]
    cols = np.where(luma.mean(0) > 10)[0]
    if len(rows) == 0:
        return 0, 0
    return int(rows[0]), int(rgb.shape[0] - 1 - rows[-1]) if len(cols) else 0


# ---------------------------------------------------------------- analyze
def analyze(video, out, start=None, duration=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    info = probe(video)
    fps = info["fps"]
    vertical = info["height"] > info["width"]
    w, h = (AH, AW) if vertical else (AW, AH)
    centers = [(int((i + 0.5) * w / GX), int((j + 0.5) * h / GY)) for j in range(GY) for i in range(GX)]
    win = np.outer(np.hanning(h), np.hanning(w))
    bwin = np.outer(np.hanning(B), np.hanning(B))
    sw, sh = w // 2, h // 2
    swin = np.outer(np.hanning(sh), np.hanning(sw))

    yy, xx = np.mgrid[1:h - 1, 1:w - 1]
    rx, ry = xx - w / 2, yy - h / 2
    rn = np.hypot(rx, ry) + 1e-6
    UX, UY = rx / rn, ry / rn
    tiny = []
    rec = []
    prev = None
    thumbs = {}
    print("reading frames...", flush=True)
    for i, f in enumerate(read_frames(video, w, h, start, duration)):
        g = f.astype(np.float32).mean(2)
        r = {"i": i, "luma": float(g.mean()), "sharp": sharpness(g)}
        r["gx"], r["gy"], r["grad_rad"], r["grad_tan"] = grad_structure(g, UX, UY)
        r["white"] = float((g > 235).mean())
        tb = text_blocks(f.max(2).astype(np.float32))   # strongest channel: coloured type (orange on navy) keeps its contrast
        r["text_blocks"] = tb
        tiny.append(g[::5, ::5].astype(np.float64))
        small = f[::2, ::2].astype(np.float32)
        r["rgb_split"] = float(abs(phase_shift(small[..., 0], small[..., 2], swin)[0]))
        if prev is not None:
            r["diff"] = float(np.abs(g - prev).mean())
            r["hist"] = float(np.abs(np.histogram(g, 32, (0, 255))[0] - np.histogram(prev, 32, (0, 255))[0]).sum() / g.size)
            if r["diff"] > 0.6:
                dx, dy, _ = phase_shift(prev, g, win)
                r["dx"], r["dy"] = dx, dy
                r["zoom"] = zoom_fit(prev, g, centers, bwin)
            else:
                r["dx"] = r["dy"] = r["zoom"] = 0.0
                r["repeat"] = True
        else:
            r.update(diff=0.0, hist=0.0, dx=0.0, dy=0.0, zoom=0.0)
        if i % max(1, int(fps / 2)) == 0:
            r["look"] = look(f)
        thumbs[i] = None
        rec.append(r)
        prev = g
        if i % 300 == 0 and i:
            print("  %d frames" % i, flush=True)
    n = len(rec)
    t = np.arange(n) / fps
    diff = np.array([x["diff"] for x in rec]); hist = np.array([x["hist"] for x in rec]); luma = np.array([x["luma"] for x in rec])

    # ---- flashes: a brightness spike that comes back down within 4 frames
    flashes = []
    for i in range(2, n - 2):
        base = np.median(luma[max(0, i - 8): i - 1])
        if luma[i] - base > 35 and any(luma[j] - base < 15 for j in range(i + 1, min(n, i + 5))):
            if not flashes or i - flashes[-1] > 3:
                flashes.append(i)
    # ---- brightness pulses: a soft lift (6%+) that rises fast and fades within 0.8 s (velocity-style flash)
    pulses_b = []
    for i in range(3, n - 3):
        base = np.median(luma[max(0, i - int(fps)): max(1, i - 2)])
        if base > 12 and luma[i] > base * 1.06 and luma[i] == luma[max(0, i - 4): i + 5].max():
            back = any(luma[j] < base * 1.03 for j in range(i + 1, min(n, i + int(0.8 * fps))))
            if back and (not pulses_b or i - pulses_b[-1] > int(0.25 * fps)):
                pulses_b.append(i)
    # ---- cuts: picture change well above the local level, by both pixel and histogram measures
    cuts = []
    for i in range(1, n):
        loc = np.median(diff[max(0, i - 15): i + 15]) + 1e-3
        if diff[i] > 18 and diff[i] > 3.2 * loc and hist[i] > 0.18 and all(abs(i - f) > 1 for f in flashes):
            if not cuts or i - cuts[-1] > 3:
                cuts.append(i)
    # ---- transitions: a cut often starts a few frames earlier with a flash, a dip to black or a blur.
    # Time the cut from where the transition starts (that is the moment that should ride the music).
    sharp_all = np.array([x["sharp"] for x in rec]); sharp_rel = sharp_all / (np.median(sharp_all) + 1e-6)
    transitions = []
    for c in cuts:
        kind, t_start = "hard", c
        for j in range(max(1, c - 4), c):
            base = np.median(luma[max(0, j - 10): max(1, j - 1)])
            if luma[j] - base > 30:
                kind, t_start = "flash", j; break
            # a dip or a blur rides the music at its deepest point, not where it begins
            if luma[j] < base * 0.45 and base > 25:
                kind = "dip"; t_start = min(range(j, c + 1), key=lambda q: luma[q]); break
            if sharp_rel[j] < 0.25 and sharp_rel[max(0, j - 3)] > 0.5:
                kind = "blur"; t_start = min(range(j, min(n, c + 2)), key=lambda q: sharp_rel[q]); break
        detail = blur_kind(rec, max(0, t_start - 1), min(n - 1, c + 3), max(0, t_start - 12), max(1, t_start - 3))
        transitions.append({"frame": int(c), "start_frame": int(t_start), "kind": kind, "detail": detail})
    # ---- text: how much of the frame is lettering, and when it appears or changes
    tsets = [set(x["text_blocks"]) for x in rec]
    total_blocks = max(1, 20 * int(h / (w / 20.0)))
    text_share = np.array([len(t) / total_blocks for t in tsets])
    text_events = []
    near_cut = set(j for c in cuts for j in range(c - 1, c + 2))
    for i in range(1, n):
        if i in near_cut:
            continue
        # new lettering must still be there 3 frames later (busy footage flickers in and out) and
        # changes within 0.2 s are one event (letters of one word landing one after another)
        fresh = (tsets[i] - tsets[i - 1]) & tsets[min(n - 1, i + 3)]
        if len(fresh) >= 2 and len(fresh) >= 0.25 * max(1, len(tsets[i])):
            if not text_events or i - text_events[-1] > max(2, int(0.2 * fps)):
                text_events.append(i)
    ys = [b // 1000 for t in tsets for b in t]
    text_pos = None
    if ys:
        xs = [b % 1000 for t in tsets for b in t]
        text_pos = [round(float((np.mean(xs) + 0.5) / 20.0), 2), round(float((np.mean(ys) + 0.5) * (w / 20.0) / h), 2)]
    bounds = [0] + cuts + [n]
    # ---- camera motion per shot
    dx = np.array([x["dx"] for x in rec], float); dy = np.array([x["dy"] for x in rec], float); zm = np.array([x["zoom"] for x in rec], float)
    for c in cuts:                      # the cut frame itself is not motion
        dx[c] = dy[c] = zm[c] = 0
    repeat = np.array([1.0 if x.get("repeat") else 0.0 for x in rec])
    shots = []
    for a, b in zip(bounds, bounds[1:]):
        if b - a < 2:
            continue
        seg = slice(a + 1, b)
        px, py = dx[seg], dy[seg]
        k = max(3, int(fps * 0.25))
        smooth = lambda v: np.convolve(v, np.ones(k) / k, "same") if len(v) > k else v
        shake = float(np.sqrt(np.mean((px - smooth(px)) ** 2 + (py - smooth(py)) ** 2))) if b - a > 4 else 0.0
        mid = (a + b) // 2
        lk = [rec[j]["look"] for j in range(a, b) if "look" in rec[j]] or [look(np.zeros((4, 4, 3), np.uint8))]
        L = {k2: round(float(np.mean([x[k2] for x in lk])), 3) for k2 in lk[0]}
        span = max(2, int(0.3 * fps))
        shots.append({"i": len(shots), "f0": a, "f1": b, "t0": round(a / fps, 3), "t1": round(b / fps, 3), "len": round((b - a) / fps, 3),
                      "pan_px_per_s": [round(float(px.mean() * fps), 1), round(float(py.mean() * fps), 1)],
                      "start_pan": [round(float(dx[a + 1: a + 1 + span].mean() * fps), 1), round(float(dy[a + 1: a + 1 + span].mean() * fps), 1)],
                      "end_pan": [round(float(dx[max(a + 1, b - span): b].mean() * fps), 1), round(float(dy[max(a + 1, b - span): b].mean() * fps), 1)],
                      "zoom_per_s": round(float(zm[seg].mean() * fps), 3), "shake_px": round(shake, 2),
                      "repeat_ratio": round(float(repeat[seg].mean()), 2), "look": L, "mid": mid})
    # ---- zoom pulses: strong push-in velocity bursts
    zsm = np.convolve(zm, np.ones(3) / 3, "same") * fps
    pulses = [i for i in range(2, n - 2) if zsm[i] > 0.35 and zsm[i] == zsm[max(0, i - 4): i + 5].max()]
    # ---- colour-split frames and sharpness dips
    split = np.array([x["rgb_split"] for x in rec])
    split_frames = [i for i in range(n) if split[i] >= 3 and luma[i] > 15]
    sharp = np.array([x["sharp"] for x in rec])
    sharp_n = sharp / (np.median(sharp) + 1e-6)
    blur_at_cuts = [round(float(sharp_n[max(0, c - 2): c + 3].min()), 2) for c in cuts]
    motion = np.hypot(dx, dy) + np.abs(zm) * w * 0.5
    span_s = duration or (info["duration"] - (start or 0))
    lbs = []
    for frac in (0.3, 0.5, 0.7):
        fr_ = list(read_frames(video, w, h, (start or 0) + span_s * frac, 0.1))
        if fr_:
            lbs.append(letterbox(fr_[0]))
    lb = (min(x[0] for x in lbs), min(x[1] for x in lbs)) if lbs else (0, 0)   # a bar only counts if it is in every sample

    # ---- audio
    audio = None
    if info["has_audio"]:
        wav = str(out / "audio.wav")
        cmd = ["ffmpeg", "-v", "error", "-y"] + (["-ss", str(start)] if start else []) + ["-i", video] + (["-t", str(duration)] if duration else []) + ["-vn", "-ac", "1", "-ar", str(SR), wav]
        subprocess.run(cmd, check=True)
        audio = rv_audio.analyze(wav, [c / fps for c in cuts])
        audio.update(kicks_and_drops(wav))
        os.remove(wav)

    rep = {"video": os.path.abspath(video), "probe": info, "analysed_frames": n, "start": start, "duration": duration,
           "cuts": [round(c / fps, 4) for c in cuts], "flashes": [round(f / fps, 4) for f in flashes],
           "transitions": [{"t": round(x["frame"] / fps, 4), "starts": round(x["start_frame"] / fps, 4), "kind": x["kind"], "detail": x["detail"]} for x in transitions],
           "dissolves": [round(d / fps, 4) for d in find_dissolves(tiny, cuts, fps)],
           "text": {"events": [round(e / fps, 4) for e in text_events], "mean_share": round(float(text_share.mean()), 3),
                    "frames_with_text": round(float((text_share > 0.01).mean()), 2), "mean_position_xy": text_pos},
           "zoom_pulses": [round(p / fps, 4) for p in pulses], "brightness_pulses": [round(p / fps, 4) for p in pulses_b], "colour_split_frames": [round(s / fps, 4) for s in split_frames],
           "blur_at_cuts": blur_at_cuts, "letterbox_px": lb, "shots": shots, "audio": audio}
    rep["sync"] = sync_stats(rep, motion, fps)
    rep["summary"] = summarise(rep, motion, fps)
    json.dump(rep, open(out / "report.json", "w"), indent=1)
    draw_timeline(rep, motion, sharp_n, luma, fps, out / "timeline.png")
    shot_sheet(video, rep, w, h, out / "shots.jpg", start)
    cut_strips(video, rep, w, h, out / "strips.jpg", start, fps)
    (out / "REWIND.md").write_text(card(rep))
    print("wrote %s/REWIND.md, report.json, timeline.png, shots.jpg, strips.jpg" % out)
    return rep


def blur_kind(rec, a, b, ba, bb):
    """What the frames around a transition do: radial zoom blur, directional (whip) blur, plain blur, glow."""
    win = rec[a: b + 1]
    base = rec[ba: bb] or rec[a: a + 1]
    if not win:
        return "none"
    sh = min(x["sharp"] for x in win) / (np.median([x["sharp"] for x in base]) + 1e-6)
    white = max(x["white"] for x in win) - np.median([x["white"] for x in base])
    if white > 0.25:
        return "glow"
    if sh > 0.5:
        return "sharp"
    k = min(range(len(win)), key=lambda j: win[j]["sharp"])
    f, b0 = win[k], base[len(base) // 2]
    ratio = lambda x: (x["gx"] + 1e-6) / (x["gy"] + 1e-6)
    rt = lambda x: (x["grad_tan"] + 1e-6) / (x["grad_rad"] + 1e-6)
    if abs(math.log(ratio(f) / ratio(b0))) > 0.9:
        return "directional blur (%s)" % ("horizontal whip" if ratio(f) < ratio(b0) else "vertical whip")
    if math.log(rt(f) / rt(b0)) > 0.5:
        return "radial zoom blur"
    return "blur"


def find_dissolves(tiny, cuts, fps):
    """Gradual cross-fades: a big change across 6-24 frames, no hard cut inside, middle frame = blend of the ends."""
    out, n = [], len(tiny)
    cut_set = set(cuts)
    i = 0
    while i < n - 6:
        found = False
        for L in (8, 12, 18, 24):
            j = i + L
            if j >= n:
                break
            if any(c in cut_set for c in range(i + 1, j + 1)):
                break
            a, b = tiny[i], tiny[j]
            total = np.abs(a - b).mean()
            if total < 20:
                continue
            steps = [np.abs(tiny[k + 1] - tiny[k]).mean() for k in range(i, j)]
            if max(steps) > 0.5 * total:
                continue
            # every frame in between must be a straight mix of the two ends, the mix rising steadily
            d = (b - a).ravel(); dd = float(d @ d) + 1e-6
            alphas, worst = [], 0.0
            for k in range(i + 1, j):
                m = (tiny[k] - a).ravel()
                al = float(m @ d) / dd
                alphas.append(al)
                worst = max(worst, float(np.abs(m - al * d).mean()))
            rising = all(y >= x - 0.08 for x, y in zip(alphas, alphas[1:]))
            if worst < 0.18 * total and rising and alphas[0] < 0.35 and alphas[-1] > 0.65:
                out.append((i + j) // 2); i = j; found = True
                break
        i += 1 if not found else 0
    merged = []
    for x in out:                     # overlapping windows of one dissolve count once
        if merged and x - merged[-1] < 0.8 * fps:
            continue
        merged.append(x)
    return merged


def kicks_and_drops(wav):
    x = rv_audio.load_wav(wav)
    hop, n = 128, 1024
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, n)), n)[::hop]
    out_k, out_b = [], []
    for i in range(0, len(frames), 4096):
        S = np.log1p(np.abs(np.fft.rfft(frames[i: i + 4096] * np.hanning(n), axis=1)))
        out_k.append(S[:, 1:12].sum(1)); out_b.append(S.sum(1))
    low, full = np.concatenate(out_k), np.concatenate(out_b)
    fl, ff = np.maximum(np.diff(low), 0), np.maximum(np.diff(full), 0)
    fr = SR / hop

    def peaks(v, pct, gap):
        thr = np.percentile(v, pct)
        res, last = [], -9
        for i in range(1, len(v) - 1):
            if v[i] > thr and v[i] >= v[i - 1] and v[i] >= v[i + 1] and i / fr - last > gap:
                res.append(round(i / fr, 3)); last = i / fr
        return res
    rms = np.array([20 * np.log10(np.sqrt(np.mean(x[i: i + SR // 2] ** 2)) + 1e-9) for i in range(0, max(1, len(x) - SR // 2), SR // 4)])
    drops = []
    for i in range(4, len(rms) - 4):
        before, after = np.median(rms[i - 4: i]), np.median(rms[i: i + 4])
        if after - before >= 8 and (not drops or i * 0.25 - drops[-1] > 4):
            drops.append(round(i * 0.25, 2))
    z = (fl - fl.mean()) / (fl.std() + 1e-9)
    spec = np.fft.rfft(z, 2 * len(z)); ac = np.fft.irfft(spec * np.conj(spec))[: len(z)]
    lags = np.arange(len(ac)) / fr
    m = (lags >= 0.3) & (lags <= 1.0)          # 60-200 BPM
    kick_beat = float(lags[m][np.argmax(ac[m])]) if m.any() else None
    return {"kicks": peaks(fl, 98.0, 0.12), "hits": peaks(ff, 98.5, 0.12), "drops": drops,
            "kick_tempo_bpm": round(60 / kick_beat, 1) if kick_beat else None,
            "loudness_quarter_s_db": [round(float(v), 1) for v in rms]}


def nearest(ref, t):
    if not ref:
        return None
    r = np.array(ref)
    return float(r[np.argmin(np.abs(r - t))] - t)


def sync_stats(rep, motion, fps):
    a = rep["audio"]
    if not a:
        return None
    ons = sorted(set(a["kicks"] + a["hits"]))
    off = [nearest(ons, x["starts"]) for x in rep["transitions"]]   # from where each transition starts
    off_ms = [round(o * 1000) for o in off if o is not None]
    on_hit = [abs(o) <= 50 for o in off_ms]
    fl = [nearest(ons, f) for f in rep["flashes"]]
    # motion peaks vs onsets: do the fastest moments ride the music? (velocity)
    m = np.convolve(motion, np.ones(5) / 5, "same")
    peaks = [i for i in range(3, len(m) - 3) if m[i] == m[max(0, i - 6): i + 7].max() and m[i] > np.percentile(m, 85)]
    mo = [nearest(ons, p / fps) for p in peaks]
    # what does the editor cut to? compare against hits and against the beat grid, each with its chance level
    starts = [x["starts"] for x in rep["transitions"]]
    dur = rep["analysed_frames"] / fps
    rng = np.random.default_rng(1)

    def follows(ref):
        if not ref or not starts:
            return None
        R = np.array(ref)
        hit = float(np.mean([np.min(np.abs(R - x)) <= 0.05 for x in starts]))
        chance = float(np.mean([np.mean([np.min(np.abs(R - x)) <= 0.05 for x in rng.uniform(0, dur, len(starts))]) for _ in range(200)]))
        med = float(np.median([np.min(np.abs(R - x)) for x in starts]) * 1000)
        return {"within_50ms": round(hit, 2), "chance": round(chance, 2), "median_abs_ms": round(med)}
    grid = follows(a.get("beat_times"))
    tev = rep.get("text", {}).get("events", [])

    def follows_t(ref, times, tol=0.08):
        if not ref or not times:
            return None
        R = np.array(ref)
        hit = float(np.mean([np.min(np.abs(R - x)) <= tol for x in times]))
        chance = float(np.mean([np.mean([np.min(np.abs(R - x)) <= tol for x in rng.uniform(0, dur, len(times))]) for _ in range(200)]))
        return {"within_80ms": round(hit, 2), "chance": round(chance, 2), "count": len(times)}
    text_vs_hits = follows_t(sorted(set(a.get("onset_times", []) + ons)), tev)
    hits_f = follows(ons)
    beat = a.get("kick_tempo_bpm") or a.get("tempo_bpm_estimate")
    lengths_beats = [round(s["len"] / (60 / beat), 2) for s in rep["shots"]] if beat else None
    return {"cuts_vs_beat_grid": grid, "cuts_vs_hits": hits_f, "text_events_vs_onsets": text_vs_hits, "cut_offsets_ms": off_ms,
            "cuts_within_50ms": round(float(np.mean(on_hit)), 2) if on_hit else None,
            "median_cut_offset_ms": int(np.median(off_ms)) if off_ms else None,
            "flash_offsets_ms": [round(o * 1000) for o in fl if o is not None],
            "motion_peaks": [round(p / fps, 3) for p in peaks],
            "motion_peaks_within_80ms": round(float(np.mean([abs(o) <= 0.08 for o in mo if o is not None])), 2) if mo else None,
            "motion_peaks_chance": round(float(np.mean([np.mean([abs(nearest(ons, x)) <= 0.08 for x in rng.uniform(0, dur, max(1, len(peaks)))]) for _ in range(100)])), 2) if ons else None,
            "shot_lengths_in_beats": lengths_beats}


def minutes_t(rep, fps):
    return max(1e-6, rep["analysed_frames"] / fps / 60)


def summarise(rep, motion, fps):
    shots = rep["shots"]
    lens = np.array([s["len"] for s in shots]) if shots else np.array([0.0])
    sy = rep["sync"] or {}
    shake = np.array([s["shake_px"] for s in shots]) if shots else np.array([0.0])
    rep_ratio = np.mean([s["repeat_ratio"] for s in shots]) if shots else 0
    traits = []
    mp, mc = sy.get("motion_peaks_within_80ms"), sy.get("motion_peaks_chance")
    if mp is not None and mc is not None and mp >= max(0.5, mc + 0.2):
        traits.append("velocity: motion peaks ride the music (%.0f%% within 80 ms of a hit vs %.0f%% by chance)" % (mp * 100, mc * 100))
    for key, label in (("cuts_vs_hits", "cuts on the hits (kicks, snares, impacts)"), ("cuts_vs_beat_grid", "cuts on the beat grid (the count, not the loudest sounds)")):
        f = sy.get(key)
        if f and f["within_50ms"] >= max(0.45, f["chance"] + 0.2):
            traits.append("%s: %.0f%% within 50 ms vs %.0f%% by chance, median %d ms off" % (label, f["within_50ms"] * 100, f["chance"] * 100, f["median_abs_ms"]))
    if rep["flashes"]:
        traits.append("flash frames on hits (%d)" % len(rep["flashes"]))
    if len(rep["brightness_pulses"]) > 2:
        bo = [nearest(sorted(set((rep["audio"] or {}).get("kicks", []) + (rep["audio"] or {}).get("hits", []))), x) for x in rep["brightness_pulses"]]
        on = np.mean([abs(o) <= 0.08 for o in bo if o is not None]) if rep["audio"] else 0
        traits.append("soft brightness pulses (%d, %.0f%% on hits)" % (len(rep["brightness_pulses"]), on * 100))
    if len(rep["colour_split_frames"]) > 3:
        traits.append("colour-split twitch (%d frames)" % len(rep["colour_split_frames"]))
    if np.median(shake) > 1.2:
        traits.append("shaky camera (median %.1f px jitter per frame at analysis size)" % float(np.median(shake)))
    if len(rep["zoom_pulses"]) > 2:
        traits.append("zoom pulses (%d)" % len(rep["zoom_pulses"]))
    if rep["blur_at_cuts"] and np.median(rep["blur_at_cuts"]) < 0.6:
        traits.append("blur on transitions (sharpness drops to %.0f%% at the median cut)" % (np.median(rep["blur_at_cuts"]) * 100))
    if rep_ratio > 0.35:
        traits.append("repeated frames (%.0f%%): anime or a low-frame-rate look; drop repeats before retiming" % (rep_ratio * 100))
    if rep["letterbox_px"][0] > 4:
        traits.append("letterboxed (%d px bars at analysis size)" % rep["letterbox_px"][0])
    cuts_per_min = len(rep["cuts"]) / max(1e-6, rep["analysed_frames"] / fps) * 60
    minutes = max(1e-6, rep["analysed_frames"] / fps / 60)
    effects = len(rep["flashes"]) + len(rep["zoom_pulses"]) + len(rep["colour_split_frames"]) + len(rep["brightness_pulses"])
    beat_s = 60 / ((rep["audio"] or {}).get("kick_tempo_bpm") or 120)
    long_share = float(sum(x["len"] for x in shots if x["len"] >= 4 * beat_s) / max(1e-6, sum(x["len"] for x in shots))) if shots else 0
    details = [x["detail"] for x in rep["transitions"]]
    tx = rep.get("text") or {}
    tv = sy.get("text_events_vs_onsets")
    if tx.get("frames_with_text", 0) >= 0.3:
        line = "text on screen %.0f%% of the time, %d text changes (%.0f a minute)" % (tx["frames_with_text"] * 100, len(tx["events"]), len(tx["events"]) / minutes_t(rep, fps))
        if tv and tv["within_80ms"] >= max(0.4, tv["chance"] + 0.15):
            line += "; changes ride the music (%.0f%% within 80 ms of an onset vs %.0f%% by chance)" % (tv["within_80ms"] * 100, tv["chance"] * 100)
        traits.append(line)
    if rep["dissolves"]:
        traits.append("dissolves (%d)" % len(rep["dissolves"]))
    soft = sum(1 for d in details if d not in ("sharp", "none"))
    if details and soft / len(details) >= 0.5:
        mix = {}
        for d in details:
            mix[d] = mix.get(d, 0) + 1
        traits.append("soft transitions: %s" % ", ".join("%d %s" % (v, k) for k, v in sorted(mix.items(), key=lambda kv: -kv[1]) if k != "sharp"))
    if long_share >= 0.4:
        traits.append("long holds: %.0f%% of the time in shots of 4+ beats" % (long_share * 100))
    return {"shots": len(shots), "cuts_per_minute": round(cuts_per_min, 1), "shot_len_median_s": round(float(np.median(lens)), 2),
            "shot_len_p10_p90_s": [round(float(np.percentile(lens, 10)), 2), round(float(np.percentile(lens, 90)), 2)],
            "shake_median_px": round(float(np.median(shake)), 2), "repeat_ratio": round(float(rep_ratio), 2),
            "effects_per_minute": round(effects / minutes, 1), "long_hold_share": round(long_share, 2), "traits": traits}


# ---------------------------------------------------------------- pictures
def draw_timeline(rep, motion, sharp_n, luma, fps, path):
    n = len(motion)
    W, rows = 1600, [("music hits", 40), ("cuts / flashes", 40), ("motion", 90), ("sharpness", 60), ("brightness", 60)]
    H = sum(r[1] for r in rows) + 30 * len(rows)
    im = Image.new("RGB", (W, H), (18, 18, 20)); d = ImageDraw.Draw(im)
    X = lambda t: int(t * fps / max(1, n) * (W - 20)) + 10
    y = 0
    for name, hgt in rows:
        d.text((10, y + 4), name, fill=(200, 200, 200)); y0 = y + 22
        d.rectangle([10, y0, W - 10, y0 + hgt], outline=(60, 60, 60))
        if name == "music hits" and rep["audio"]:
            for b in rep["audio"]["beat_times"]:
                d.line([X(b), y0, X(b), y0 + hgt], fill=(60, 60, 90))
            for k in rep["audio"]["kicks"]:
                d.line([X(k), y0 + hgt // 2, X(k), y0 + hgt], fill=(240, 160, 60))
            for dr in rep["audio"]["drops"]:
                d.line([X(dr), y0, X(dr), y0 + hgt], fill=(255, 60, 60), width=3)
        if name == "cuts / flashes":
            for c in rep["cuts"]:
                d.line([X(c), y0, X(c), y0 + hgt], fill=(240, 240, 240))
            for f in rep["flashes"]:
                d.line([X(f), y0, X(f), y0 + hgt // 2], fill=(255, 230, 80), width=2)
        series = {"motion": motion, "sharpness": np.minimum(sharp_n, 2), "brightness": luma}.get(name)
        if series is not None and len(series) > 1:
            s = np.asarray(series, float); s = (s - s.min()) / (np.ptp(s) + 1e-9)
            pts = [(X(i / fps), y0 + hgt - int(v * hgt)) for i, v in enumerate(s)]
            d.line(pts, fill=(120, 200, 255), width=1)
        y = y0 + hgt + 8
    im.save(path)


def grab(video, t, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0, t), "-i", video, "-frames:v", "1", "-vf", "scale=%d:%d" % (w, h),
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return Image.frombytes("RGB", (w, h), raw) if len(raw) == w * h * 3 else Image.new("RGB", (w, h))


def shot_sheet(video, rep, w, h, path, start):
    shots = rep["shots"][:60]
    tw, th = (w // 2, h // 2)
    cols = 8 if w > h else 10
    rows = max(1, math.ceil(len(shots) / cols))
    im = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0)); d = ImageDraw.Draw(im)
    fps = rep["probe"]["fps"]
    for k, s in enumerate(shots):
        x, y = (k % cols) * tw, (k // cols) * th
        im.paste(grab(video, (start or 0) + s["mid"] / fps, tw, th), (x, y))
        d.rectangle([x, y, x + 70, y + 14], fill=(0, 0, 0)); d.text((x + 3, y + 2), "%d  %.2fs" % (s["i"], s["t0"]), fill=(255, 220, 0))
    im.save(path, quality=85)


def cut_strips(video, rep, w, h, path, start, fps):
    cuts = rep["cuts"][:24]
    if not cuts:
        return
    tw, th = (w // 3, h // 3)
    im = Image.new("RGB", (7 * tw, len(cuts) * th), (0, 0, 0)); d = ImageDraw.Draw(im)
    for r, c in enumerate(cuts):
        for k, off in enumerate(range(-3, 4)):
            im.paste(grab(video, (start or 0) + c + off / fps, tw, th), (k * tw, r * th))
        d.text((3, r * th + 2), "cut %.2fs" % c, fill=(255, 220, 0))
    im.save(path, quality=85)


# ---------------------------------------------------------------- the style card
def card(rep):
    s, a, sy = rep["summary"], rep["audio"], rep["sync"] or {}
    L = ["# Rewind style card", "", "Source: `%s`" % os.path.basename(rep["video"]),
         "Frames: %d at %.3f fps, %dx%d%s" % (rep["analysed_frames"], rep["probe"]["fps"], rep["probe"]["width"], rep["probe"]["height"],
                                            "" if not rep["start"] else " (from %ss)" % rep["start"]), "",
         "## Fingerprint", ""]
    L += ["- " + t for t in s["traits"]] or ["- (no strong edit traits measured)"]
    L += ["", "## Rhythm", ""]
    if a:
        L += ["- Tempo: about %s BPM from the kicks, %s BPM from all onsets (half or double time is possible); key guess %s" % (a.get("kick_tempo_bpm"), a.get("tempo_bpm_estimate"), (a.get("key_estimate") or {}).get("key")),
              "- Drops (loudness jumps of 8 dB or more): %s" % (", ".join("%.2fs" % x for x in a["drops"]) or "none"),
              "- Kicks found: %d; strong hits: %d" % (len(a["kicks"]), len(a["hits"]))]
    L += ["- Shots: %d, %.1f cuts a minute, median shot %.2fs (10th-90th percentile %.2f-%.2fs)" % (s["shots"], s["cuts_per_minute"], s["shot_len_median_s"], *s["shot_len_p10_p90_s"])]
    if sy.get("shot_lengths_in_beats"):
        L += ["- Shot lengths in beats: %s" % " ".join(str(x) for x in sy["shot_lengths_in_beats"][:40])]
    kinds = {}
    for x in rep["transitions"]:
        kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    L += ["- Transitions: " + (", ".join("%d %s" % (v, k) for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])) or "none")]
    det = {}
    for x in rep["transitions"]:
        det[x["detail"]] = det.get(x["detail"], 0) + 1
    L += ["- What the frames do at transitions: " + (", ".join("%d %s" % (v, k) for k, v in sorted(det.items(), key=lambda kv: -kv[1])) or "none"),
          "- Dissolves at: %s" % (", ".join("%.2fs" % d for d in rep["dissolves"]) or "none"),
          "- Text: on screen %s of frames, mean share of the frame %s, mean position (x, y) %s; changes at %s" % (
              (rep.get("text") or {}).get("frames_with_text"), (rep.get("text") or {}).get("mean_share"), (rep.get("text") or {}).get("mean_position_xy"),
              ", ".join("%.2fs" % e for e in (rep.get("text") or {}).get("events", [])[:40]) or "none"),
          "- Text changes vs onsets: %s" % ((rep["sync"] or {}).get("text_events_vs_onsets")),
          "- Restraint: %.1f effects a minute (flashes, pulses, zoom pulses, colour split); %.0f%% of the time in shots of 4+ beats" % (s["effects_per_minute"], s["long_hold_share"] * 100)]
    L += ["", "## Sync", ""]
    if sy:
        for key, label in (("cuts_vs_hits", "the hits"), ("cuts_vs_beat_grid", "the beat grid")):
            f = sy.get(key)
            if f:
                L.append("- Cuts vs %s: %.0f%% within 50 ms (chance %.0f%%), median %d ms off" % (label, f["within_50ms"] * 100, f["chance"] * 100, f["median_abs_ms"]))
        L += ["- Cuts are timed from where each transition starts; median offset to the nearest hit %s ms (+ = the hit comes after the cut)" % sy.get("median_cut_offset_ms"),
              "- Cut offsets (ms): %s" % " ".join("%+d" % o for o in sy["cut_offsets_ms"][:40]),
              "- Flash offsets (ms): %s" % (" ".join("%+d" % o for o in sy["flash_offsets_ms"]) or "no flashes"),
              "- Motion peaks within 80 ms of a hit: %s (chance %s; well above chance = velocity style)" % (sy.get("motion_peaks_within_80ms"), sy.get("motion_peaks_chance"))]
    else:
        L += ["- No audio track."]
    L += ["", "## Camera and effects", "",
          "- Shake: median %.2f px of jitter per frame (analysis size %s)" % (s["shake_median_px"], "270x480" if rep["probe"]["height"] > rep["probe"]["width"] else "480x270"),
          "- Zoom pulses at: %s" % (", ".join("%.2fs" % z for z in rep["zoom_pulses"][:30]) or "none"),
          "- Flash frames at: %s" % (", ".join("%.2fs" % f for f in rep["flashes"][:30]) or "none"),
          "- Soft brightness pulses at: %s" % (", ".join("%.2fs" % f for f in rep["brightness_pulses"][:30]) or "none"),
          "- Colour-split frames: %d" % len(rep["colour_split_frames"]),
          "- Sharpness at cuts (1.0 = normal): %s" % " ".join("%.2f" % b for b in rep["blur_at_cuts"][:30]),
          "- Repeated frames: %.0f%%" % (s["repeat_ratio"] * 100), "",
          "## Shots", "", "| # | start | length | pan in (px/s) | pan out (px/s) | zoom/s | shake | contrast | sat | warmth |", "|---|---|---|---|---|---|---|---|---|---|"]
    for x in rep["shots"][:60]:
        lk = x["look"]
        L.append("| %d | %.2f | %.2f | %+.0f, %+.0f | %+.0f, %+.0f | %+.2f | %.1f | %.2f | %.2f | %+.2f |" % (
            x["i"], x["t0"], x["len"], *x["start_pan"], *x["end_pan"], x["zoom_per_s"], x["shake_px"], lk["contrast"], lk["sat"], lk["warmth"]))
    L += ["", "Pictures: `shots.jpg` (one frame per shot), `strips.jpg` (3 frames either side of each cut), `timeline.png` (hits, cuts, motion, sharpness, brightness).",
          "", "Next: read the strips frame by frame at every cut, write what each transition does, then rebuild with the recipe in `references/rebuild.md`."]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- compare
def load_or_analyse(x, out):
    if x.endswith(".json"):
        return json.load(open(x))
    return analyze(x, out)


def fmt(f):
    return "%.0f%% (%.0f%%)" % (f["within_50ms"] * 100, f["chance"] * 100) if f else "-"


def compare(ref, yours, out):
    A = load_or_analyse(ref, Path(out) / "reference")
    Bv = load_or_analyse(yours, Path(out) / "yours")
    rows = [("cuts per minute", A["summary"]["cuts_per_minute"], Bv["summary"]["cuts_per_minute"]),
            ("median shot (s)", A["summary"]["shot_len_median_s"], Bv["summary"]["shot_len_median_s"]),
            ("cuts within 50 ms of a hit (chance)", fmt((A["sync"] or {}).get("cuts_vs_hits")), fmt((Bv["sync"] or {}).get("cuts_vs_hits"))),
            ("cuts within 50 ms of the beat grid (chance)", fmt((A["sync"] or {}).get("cuts_vs_beat_grid")), fmt((Bv["sync"] or {}).get("cuts_vs_beat_grid"))),
            ("median cut offset (ms)", (A["sync"] or {}).get("median_cut_offset_ms"), (Bv["sync"] or {}).get("median_cut_offset_ms")),
            ("motion peaks on hits", (A["sync"] or {}).get("motion_peaks_within_80ms"), (Bv["sync"] or {}).get("motion_peaks_within_80ms")),
            ("shake (px)", A["summary"]["shake_median_px"], Bv["summary"]["shake_median_px"]),
            ("flashes", len(A["flashes"]), len(Bv["flashes"])), ("zoom pulses", len(A["zoom_pulses"]), len(Bv["zoom_pulses"])),
            ("colour-split frames", len(A["colour_split_frames"]), len(Bv["colour_split_frames"]))]
    md = ["# Rewind compare", "", "| measure | reference | yours |", "|---|---|---|"] + ["| %s | %s | %s |" % r for r in rows]
    md += ["", "Reference traits: " + "; ".join(A["summary"]["traits"]), "", "Your traits: " + "; ".join(Bv["summary"]["traits"])]
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / "COMPARE.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


def main():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit("Rewind needs %s on the PATH." % tool)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze"); a.add_argument("video"); a.add_argument("--out", default=None)
    a.add_argument("--start", type=float, default=None); a.add_argument("--duration", type=float, default=None)
    c = sub.add_parser("compare"); c.add_argument("reference"); c.add_argument("yours"); c.add_argument("--out", default="rewind-compare")
    args = p.parse_args()
    if args.cmd == "analyze":
        analyze(args.video, args.out or (Path(args.video).stem + "-rewind"), args.start, args.duration)
    else:
        compare(args.reference, args.yours, args.out)


if __name__ == "__main__":
    main()
