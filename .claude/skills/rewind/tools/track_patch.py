"""Track one patch through a clip by template matching (sum of squared differences), frame by frame.
Usage: python3 track.py <video> <x0> <y0> <x1> <y1> <out.json>   (box around a textured, always-visible patch)
Writes the patch centre per frame. Re-anchors the template every frame, but blends in the first
frame's patch so slow drift can't creep in."""
import json
import subprocess
import sys

import numpy as np

W, H = 1080, 1920
SEARCH = 28            # px searched around the last position, each way


def frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)


def main():
    path, x0, y0, x1, y1, out = sys.argv[1], *map(int, sys.argv[2:6]), sys.argv[6]
    tw, th = x1 - x0, y1 - y0
    first = tmpl = None
    x, y = x0, y0
    pts = []
    for i, f in enumerate(frames(path)):
        if first is None:
            first = tmpl = f[y0:y1, x0:x1].copy()
            pts.append((x0 + tw / 2, y0 + th / 2, 0.0))
            continue
        best = None
        for dy in range(-SEARCH, SEARCH + 1):
            yy = y + dy
            if yy < 0 or yy + th > H:
                continue
            band = f[yy:yy + th]
            # vectorised over dx: compare against every horizontal offset in the window
            for dx in range(-SEARCH, SEARCH + 1, 1):
                xx = x + dx
                if xx < 0 or xx + tw > W:
                    continue
                d = band[:, xx:xx + tw] - tmpl
                e = float((d * d).mean())
                if best is None or e < best[0]:
                    best = (e, xx, yy)
        e, x, y = best
        tmpl = 0.7 * f[y:y + th, x:x + tw] + 0.3 * first
        pts.append((x + tw / 2, y + th / 2, round(e, 1)))
    json.dump(pts, open(out, "w"))
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    print("frames", len(pts), "x %.0f..%.0f  y %.0f..%.0f  worst match error %.0f" % (min(xs), max(xs), min(ys), max(ys), max(p[2] for p in pts)))


if __name__ == "__main__":
    main()
