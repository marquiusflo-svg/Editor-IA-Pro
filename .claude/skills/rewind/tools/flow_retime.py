"""Flow retimer: each shot fills its music slot, fast into and out of the cuts, slower in between.

Built on the velocity engine (_tools/velocity.py) with three additions for anime flow edits:
- duplicate frames are dropped first (anime repeats each drawing 2-3 times; interpolating
  between identical frames would stall), keeping each drawing's real timestamp;
- the slow speed is solved per shot so the shot's available footage exactly fills its slot;
- per-shot pre-filter (subtitle crop, horizontal flip).
Usage: python3 flow_retime.py plan.json out.mp4"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

SUB, SHUTTER_SUB = 120, 2


def speed_at(t, cuts, slow, fast, width):
    return slow + (fast - slow) * sum(math.exp(-((t - c) / width) ** 2) for c in cuts)


def warp(t0, t1, start, cuts, slow, fast, width, step=1 / 2400):
    t, s, tab = t0, start, []
    while t <= t1 + 0.05:
        tab.append((t, s))
        s += speed_at(t + step / 2, cuts, slow, fast, width) * step
        t += step
    return tab


def solve_slow(seg, fast, width):
    """Slow speed so that the footage used ends at seg['end'] (bisection)."""
    lo, hi = 0.05, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2
        tab = warp(seg["t0"], seg["t1"], seg["start"], [seg["t0"], seg["t1"]], mid, max(fast, mid), width)
        used_end = [s for t, s in tab if t <= seg["t1"]][-1]
        if used_end > seg["end"]:
            hi = mid
        else:
            lo = mid
    return lo


def edit_time_of(src_t, tab):
    lo, hi = 0, len(tab) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if tab[mid][1] < src_t:
            lo = mid
        else:
            hi = mid
    (t0, s0), (t1, s1) = tab[lo], tab[hi]
    return t0 + (t1 - t0) * (src_t - s0) / max(1e-9, s1 - s0)


def render(seg, plan, work: Path, i):
    fps, fast, width = plan["fps"], plan["fast"], plan["width"]
    slow = solve_slow(seg, fast, width)
    tab = warp(seg["t0"], seg["t1"], seg["start"], [seg["t0"], seg["t1"]], slow, max(fast, slow), width)
    fdir = work / ("f%02d" % i)
    fdir.mkdir(parents=True, exist_ok=True)
    for old in fdir.glob("*.png"):
        old.unlink()
    pre = plan["pre"] + (",hflip" if seg.get("flip") else "")
    s0, s1 = seg["start"] - 0.05, tab[-1][1] + 0.1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.4f" % s0, "-t", "%.4f" % (s1 - s0), "-i", plan["src"], "-vf", pre,
                    str(fdir / "x%05d.png")], check=True)
    files = sorted(fdir.glob("x*.png"))
    src_fps = plan["src_fps"]
    # keep one frame per drawing
    kept, prev = [], None
    for k, f in enumerate(files):
        a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                      capture_output=True).stdout, np.uint8).astype(np.float32)
        if prev is None or np.abs(a - prev).mean() > 1.2:
            kept.append((f, s0 + (k + 0.5) / src_fps))
            prev = a
    times = [edit_time_of(t, tab) for _, t in kept]
    lines = ["ffconcat version 1.0"]
    for (f, _), ta, tb in zip(kept, times, times[1:]):
        lines += ["file '%s'" % f.name, "duration %.6f" % max(1e-4, tb - ta)]
    lines += ["file '%s'" % kept[-1][0].name]
    (fdir / "list.txt").write_text("\n".join(lines) + "\n")
    out = work / ("seg%02d.mp4" % i)
    vf = ("minterpolate=fps=%d:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none,tmix=frames=%d,fps=%d,"
          "trim=start=%.4f:duration=%.4f,setpts=PTS-STARTPTS") % (SUB, SHUTTER_SUB, fps, seg["t0"] - times[0], seg["t1"] - seg["t0"])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(fdir / "list.txt"), "-vf", vf,
                    "-an", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(out)], check=True)
    print("shot %d: source %.2f-%.2f (%d drawings) -> edit %.2f-%.2f, slow %.2fx fast %.2fx%s"
          % (i, seg["start"], seg["end"], len(kept), seg["t0"], seg["t1"], slow, max(fast, slow), " flipped" if seg.get("flip") else ""), flush=True)
    return out


def main():
    plan = json.load(open(sys.argv[1]))
    out = Path(sys.argv[2])
    work = out.parent / "tmp"
    only = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else None
    segs = [render(s, plan, work, i) if only is None or i in only else work / ("seg%02d.mp4" % i) for i, s in enumerate(plan["segments"])]
    (work / "segs.txt").write_text("".join("file '%s'\n" % p.name for p in segs))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "segs.txt"), "-c", "copy", str(out)], check=True)


if __name__ == "__main__":
    main()
