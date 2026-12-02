"""Velocity engine v2 (Twixtor-style): retime the real frames first, then interpolate.

1. The speed curve (slow between hits, peaking on each hit) gives every real source frame a new
   time on the edit timeline.
2. Those frames go into ffmpeg as a variable-frame-rate stream (concat list with per-frame durations).
3. minterpolate (motion compensated) fills in frames at SUB fps, evenly spaced in output time, so
   slow motion moves in even steps.
4. tmix averages the sub-frames inside the shutter, then fps=60 keeps one per output frame: real
   motion blur when fast, a soft touch when slow.

v1 blended neighbouring interpolated frames instead; a head tracked through slow motion moved in
uneven steps (8, 0, 9, 6, 3 px...). Usage: python3 velocity2.py plan.json out.mp4 [segment index]"""
import json
import math
import subprocess
import sys
from pathlib import Path

SUB = 180            # interpolation rate; 3 sub-frames per 60 fps output frame
SHUTTER_SUB = 2      # sub-frames averaged per output frame (2 of 3 = a 240-degree shutter)


def speed_at(t, hits, slow, fast, width):
    return slow + (fast - slow) * sum(math.exp(-((t - h) / width) ** 2) for h in hits)


def warp(seg, slow, fast, width, step=1 / 2400):
    """Fine table of (edit time, source time)."""
    t, s, tab = seg["t0"], seg["start"], []
    while t <= seg["t1"] + 0.05:
        tab.append((t, s))
        s += speed_at(t + step / 2, seg["hits"], slow, fast, width) * step
        t += step
    return tab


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


def render_segment(seg, plan, outdir: Path, i):
    w, h, fps = plan["w"], plan["h"], plan["fps"]
    tab = warp(seg, plan["slow"], plan["fast"], plan["width"])
    s_end = tab[-1][1]
    src_fps = seg["src_fps"]
    fdir = outdir / ("frames%d" % i)
    fdir.mkdir(parents=True, exist_ok=True)
    z, cx, cy = seg.get("zoom", 1.0), seg.get("cx", 0.5), seg.get("cy", 0.5)
    sw, sh = int(w * z), int(h * z)
    crop = "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d:(iw-%d)*%.3f:(ih-%d)*%.3f" % (sw, sh, w, h, w, cx, h, cy)
    k0 = int(math.floor(seg["start"] * src_fps))
    k1 = int(math.ceil(s_end * src_fps)) + 2
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.4f" % (k0 / src_fps), "-i", seg["src"], "-frames:v", str(k1 - k0 + 1),
                    "-vf", crop, "-start_number", str(k0), str(fdir / "f%05d.png")], check=True)
    files = sorted(fdir.glob("f*.png"))
    lines = ["ffconcat version 1.0"]
    times = [edit_time_of(int(f.stem[1:]) / src_fps, tab) for f in files]
    for f, ta, tb in zip(files, times, times[1:]):
        lines += ["file '%s'" % f.name, "duration %.6f" % max(1e-4, tb - ta)]
    lines += ["file '%s'" % files[-1].name]
    (fdir / "list.txt").write_text("\n".join(lines) + "\n")
    first = times[0]                      # edit time of the first real frame (at or before t0)
    out = outdir / ("seg%d.mp4" % i)
    vf = ("minterpolate=fps=%d:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none,"
          "tmix=frames=%d,fps=%d,trim=start=%.4f:duration=%.4f,setpts=PTS-STARTPTS") % (SUB, SHUTTER_SUB, fps, seg["t0"] - first, seg["t1"] - seg["t0"])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(fdir / "list.txt"), "-vf", vf,
                    "-an", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", str(out)], check=True)
    print("segment %d: %s source %.2f-%.2f s -> edit %.2f-%.2f s" % (i, Path(seg["src"]).name, seg["start"], s_end, seg["t0"], seg["t1"]), flush=True)
    return out


def main():
    plan = json.load(open(sys.argv[1]))
    out = Path(sys.argv[2])
    only = int(sys.argv[3]) if len(sys.argv) > 3 else None
    work = out.parent / "tmp2"
    segs = [render_segment(s, plan, work, i) for i, s in enumerate(plan["segments"]) if only is None or i == only]
    if only is None:
        (work / "segs.txt").write_text("".join("file '%s'\n" % p.name for p in segs))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "segs.txt"), "-c", "copy", str(out)], check=True)


if __name__ == "__main__":
    main()
