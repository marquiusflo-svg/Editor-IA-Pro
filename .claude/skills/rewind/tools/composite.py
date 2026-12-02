"""Composite a cut-out subject into a new plate with ffmpeg (from Pivyt premium topic 7).
Edit SHOTS for your plates and cut-outs (cut-outs: HyperFrames remove-background -> cut/<name>.webm, source in cut/<name>_src.mp4).
Layers, back to front: the plate (cropped to 16:9, graded, blurred a little like a lens focused on
the subject) -> haze -> reflection (wet ground only) -> the cut-out subject, colour-matched to the
plate at partial strength -> light wrap (the blurred plate's light on the subject's inner edge) ->
rim light from the side the light comes from -> foreground cloud in front of the subject.
Usage: python3 comp.py [shot ...]   (writes shots/<name>.mp4)"""
import subprocess
import sys
from pathlib import Path

import numpy as np

PX = "../raw/px/"
W, H, FPS = 1920, 1080, 25

# name: plate, plate start, crop (x, y, w) of the plate (16:9 window), cut-out, media start, duration,
#       subject scale (height in px of the cut-out frame), subject x (centre), subject bottom y,
#       match strength, plate grade, plate blur, rim (colour, side: +1 right / -1 left, strength), foreground cloud from y (0-1), reflection
SHOTS = {
    "s1": dict(plate="b_clouds2", ps=2.0, crop=(0, 430, 1080), cut="c1", ms=0.0, dur=5.6, sh=1600, sx=700, sb=1520,
               k=0.45, grade="eq=contrast=1.08:saturation=1.1:gamma=0.95", blur=3, rim=("ffb070", 1, 0.9), fg=0.7, refl=False),
    "s2": dict(plate="b_peak", ps=1.0, crop=(0, 420, 1080), cut="c2", ms=0.0, dur=4.9, sh=2350, sx=1350, sb=1900, flip=True, half=300,
               k=0.5, grade="eq=contrast=1.05:saturation=0.95:gamma=0.97", blur=3, rim=("dfeaff", -1, 0.7), fg=0.78, refl=False),
    "s3": dict(plate="b_dunes", ps=3.0, crop=(0, 0, 1920), cut="c3", ms=0.5, dur=2.1, sh=1450, sx=1050, sb=1260, erode=6, alpha_min=140, half=240,
               k=0.55, grade="eq=contrast=1.1:saturation=1.15:gamma=0.92", blur=2, rim=("ffa060", 1, 0.45), fg=None, refl=False, dark=0.5),
    "s4": dict(plate="b_rain", ps=12.0, crop=(0, 0, 1920), cut="c4", ms=0.0, dur=2.4, sh=1250, sx=1000, sb=1200, half=190,
               k=0.6, grade="eq=contrast=1.1:saturation=1.2:gamma=0.9", blur=2, rim=("ff2a4a", -1, 0.9), rim2=("2a6bff", 1, 0.9),
               fg=None, refl=False, dark=0.42),
    "s5": dict(plate="b_sunclouds", ps=2.0, crop=(0, 467, 720), cut="c5", ms=0.0, dur=2.8, sh=1500, sx=1000, sb=1450,
               k=0.45, grade="eq=contrast=1.06:saturation=1.05:gamma=0.97", blur=3, rim=("fff0d0", -1, 0.8), fg=0.74, refl=False),
    "s6": dict(plate="b_clouds2", ps=8.0, crop=(0, 600, 1080), cut="c1", ms=3.0, dur=2.2, sh=2500, sx=1050, sb=1950,
               k=0.45, grade="eq=contrast=1.08:saturation=1.1:gamma=0.95", blur=4, rim=("ffb070", 1, 0.9), fg=0.75, refl=False),
    "s7": dict(plate="b_sunclouds", ps=6.0, crop=(0, 433, 720), cut="c6", ms=0.0, dur=2.0, sh=1700, sx=960, sb=1500,
               k=0.45, grade="eq=contrast=1.06:saturation=1.05:gamma=0.97", blur=3, rim=("fff0d0", -1, 0.8), fg=0.7, refl=False),
}


def frame(args, w, h, rgba=False):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error"] + args + ["-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba" if rgba else "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 4 if rgba else 3).astype(np.float32)


def plate_chain(c):
    x, y, w = c["crop"]
    return "crop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos,fps=%d,%s" % (w, round(w * 9 / 16), x, y, W, H, FPS, c["grade"])


def match_lut(c):
    """Colour transfer, measured: move the subject's per-channel mean and spread part of the way (k) to the plate's."""
    bg = frame(["-ss", str(c["ps"] + 0.5), "-i", PX + c["plate"] + ".mp4", "-vf", plate_chain(c)], W, H)
    sub = frame(["-c:v", "libvpx-vp9", "-ss", str(c["ms"] + 0.5), "-i", "cut/%s.webm" % c["cut"]], *cut_size(c["cut"]), rgba=True)
    a = sub[..., 3] > 200
    px = sub[..., :3][a]
    k = c["k"]
    exprs = []
    for ch in range(3):
        ms, ss = px[:, ch].mean(), px[:, ch].std() + 1e-3
        mb, sbd = bg[..., ch].mean(), bg[..., ch].std() + 1e-3
        tm = ms + k * (mb - ms)
        r = (sbd / ss) ** k
        d = c.get("dark", 1.0)
        exprs.append("clip((%.3f+(val-%.3f)*%.4f)*%.3f,0,255)" % (tm, ms, r, d))
    return "lutrgb=r='%s':g='%s':b='%s'" % tuple(exprs)


def cut_size(k):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                          "cut/%s_src.mp4" % k], capture_output=True, text=True).stdout.strip().split(",")
    return int(out[0]), int(out[1])


def build(name):
    c = SHOTS[name]
    cw, ch = cut_size(c["cut"])
    sh = c["sh"]
    swd = round(cw * sh / ch / 2) * 2
    sx = round(c["sx"] - swd / 2)
    sy = round(c["sb"] - sh)
    lut = match_lut(c)
    dur = c["dur"]
    rim_col, rim_side, rim_s = c["rim"]
    # rim gradient: bright on the side the light comes from
    cx0, half = c["sx"], c.get("half", 260)
    gx = ("(X-%d)/%d" % (cx0, half)) if rim_side > 0 else ("(%d-X)/%d" % (cx0, half))
    f = []
    f.append("[0:v]%s,trim=duration=%.3f,setpts=PTS-STARTPTS,split=3[bgs][wsrc][fgsrc]" % (plate_chain(c), dur))
    f.append("[bgs]gblur=sigma=%d[bg]" % c["blur"])
    f.append("[wsrc]gblur=sigma=40[wrap]")
    # subject on a transparent full-frame canvas
    f.append("[1:v]format=rgba,trim=duration=%.3f,setpts=PTS-STARTPTS,scale=%d:%d,%s%s[subj]" % (dur, swd, sh, lut, ",hflip" if c.get("flip") else ""))
    f.append("color=c=black@0:s=%dx%d:r=%d:d=%.3f,format=rgba[can]" % (W, H, FPS, dur))
    # shift the edge in (erode the matte twice, feather 1 px): no halo of the old studio background
    f.append("[can][subj]overlay=%d:%d:format=auto,split=2[S0][S0a]" % (sx, sy))
    # optional: drop half-transparent ghosts the remover leaves in motion blur (they show the old background)
    thr = ("lut=y='if(lt(val,%d),0,val)'," % c["alpha_min"]) if c.get("alpha_min") else ""
    f.append("[S0a]alphaextract,%s%sgblur=sigma=1.2[Aer]" % (thr, "erosion," * c.get("erode", 3)))
    f.append("[S0][Aer]alphamerge,split=4[S][Sa][Sb][Sr]")
    # alpha and inner-edge mask: the alpha minus its blur, where the subject meets the world
    f.append("[Sa]alphaextract,split=2[A1][A2]")
    f.append("[A2]gblur=sigma=5[Ab]")
    f.append("[A1][Ab]blend=all_expr='clip(A*(255-B)/255*2.2,0,255)',split=2[E][E2]")
    # light wrap: the blurred plate on the subject's edge
    f.append("[wrap][E]alphamerge,colorchannelmixer=aa=0.85[wrapE]")
    # rim light: a colour on the inner edge, on the light's side
    f.append("color=c=0x%s:s=%dx%d:r=%d:d=%.3f,format=rgb24[rimc]" % (rim_col, W, H, FPS, dur))
    f.append("color=c=gray:s=%dx%d:r=%d:d=%.3f,format=gray,geq=lum='255*clip((%s-0.1)/0.8,0,1)'[grad]" % (W, H, FPS, dur, gx))
    f.append("[E2][grad]blend=all_expr='A*B/255*%.2f'[Er]" % rim_s)
    f.append("[rimc][Er]alphamerge[rim]")
    rim2 = ""
    if c.get("rim2"):
        col2, side2, s2 = c["rim2"]
        gx2 = ("(X-%d)/%d" % (cx0, half)) if side2 > 0 else ("(%d-X)/%d" % (cx0, half))
        f.append("[Sb]alphaextract,split=2[B1][B2]")
        f.append("[B2]gblur=sigma=5[Bb]")
        f.append("[B1][Bb]blend=all_expr='clip(A*(255-B)/255*2.2,0,255)'[F]")
        f.append("color=c=0x%s:s=%dx%d:r=%d:d=%.3f,format=rgb24[rimc2]" % (col2, W, H, FPS, dur))
        f.append("color=c=gray:s=%dx%d:r=%d:d=%.3f,format=gray,geq=lum='255*clip((%s-0.1)/0.8,0,1)'[grad2]" % (W, H, FPS, dur, gx2))
        f.append("[F][grad2]blend=all_expr='A*B/255*%.2f'[Fr]" % s2)
        f.append("[rimc2][Fr]alphamerge[rimB]")
        rim2 = "[rimB]"
    else:
        f.append("[Sb]nullsink")
    # reflection on wet ground: the subject flipped under the feet, faint and blurred
    if c["refl"]:
        f.append("[Sr]vflip,colorchannelmixer=aa=0.28,gblur=sigma=4[rf0]")
        f.append("[bg][rf0]overlay=0:%d:format=auto[bg2]" % (2 * c["sb"] - 2 * H + 6))
        base = "[bg2]"
    else:
        f.append("[Sr]nullsink")
        base = "[bg]"
    f.append("%s[S]overlay=0:0:format=auto[c1]" % base)
    f.append("[c1][wrapE]overlay=0:0:format=auto[c2]")
    f.append("[c2][rim]overlay=0:0:format=auto[c3]")
    last = "[c3]"
    if rim2:
        f.append("[c3]%soverlay=0:0:format=auto[c3b]" % rim2)
        last = "[c3b]"
    # foreground cloud: the plate's own clouds, blurred, faded in below a line, in front of the subject
    if c["fg"] is not None:
        y0 = c["fg"]
        f.append("[fgsrc]gblur=sigma=34,eq=brightness=0.13:saturation=0.6,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='235*clip((Y/H-%.3f)/0.2,0,1)'[fg]" % y0)
        f.append("%s[fg]overlay=0:0:format=auto[c4]" % last)
        last = "[c4]"
    else:
        f.append("[fgsrc]nullsink")
    f.append("%sformat=yuv420p[out]" % last)
    Path("shots").mkdir(exist_ok=True)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(c["ps"]), "-i", PX + c["plate"] + ".mp4",
           "-c:v", "libvpx-vp9", "-ss", str(c["ms"]), "-i", "cut/%s.webm" % c["cut"],
           "-filter_complex", ";".join(f), "-map", "[out]", "-t", "%.3f" % dur, "-r", str(FPS),
           "-c:v", "libx264", "-crf", "14", "-preset", "medium", "shots/%s.mp4" % name]
    subprocess.run(cmd, check=True)
    print("built", name)


if __name__ == "__main__":
    for n in (sys.argv[1:] or SHOTS):
        build(n)
