"""Energy outline (from Pivyt premium topic 8): cut a shot to 16:9, cut the person out, and trace a glowing
outline from their matte on a transparent layer (shots/<n>_line.webm), frame-exact with the shot. Edit SHOTS.
Premium topic 8: prepare each shot (Pexels footage, licensed).
For every shot: cut the source to 16:9 1920x1080 at 30 fps (shots/<n>.mp4), cut the person out with the
local background remover, then turn the matte into an energy outline: the alpha grown by a few px minus
the alpha itself, blurred into a glow, on a transparent layer (shots/<n>_line.webm).
Usage: python3 prep.py [n ...]"""
import subprocess
import sys
from pathlib import Path

PX = "../raw/px/"
FPS = 30
CLI = str(Path.home() / ".claude/skills/hyperframes/scripts/plugin-cli.mjs")
# name: source, media start, length, crop y as a fraction for vertical sources (where the 16:9 window sits), speed (1 = real time)
SHOTS = {
    "a1": ("boxring", 7.0, 1.4, None, 1.0),
    "a2": ("kickbag", 2.0, 1.4, None, 1.0),
    "a3": ("flip", 0.6, 1.6, 0.18, 1.0),
    "a4": ("dunk", 6.0, 1.4, None, 1.0),
    "a5": ("neonlight", 2.0, 3.8, 0.58, 0.65),      # the break: slowed, a real light source (the neon tube)
    "b1": ("bdance", 1.5, 1.4, 0.45, 1.0),
    "b2": ("bag", 2.0, 0.8, None, 1.0),
    "b3": ("parkour", 4.5, 1.4, None, 1.0),
    "b4": ("dread", 37.0, 1.0, None, 1.0),
    "b5": ("boxv", 15.5, 1.4, 0.62, 1.0),
    "b6": ("skate", 9.5, 1.0, 0.55, 1.0),
    "b7": ("neondance", 4.0, 2.1, 0.5, 1.0),
    "b8": ("flip", 2.4, 1.4, 0.18, 1.0),
    "b9": ("runnight", 4.0, 1.7, 0.45, 1.0),
}


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip().split(",")
    return int(out[0]), int(out[1])


def prep(n):
    src, ms, ln, cy, speed = SHOTS[n]
    w, h = probe(PX + src + ".mp4")
    if h > w * 9 / 16 + 2:                                   # taller than 16:9: take a 16:9 window at cy
        ch = round(w * 9 / 16 / 2) * 2
        y = round((h - ch) * (cy if cy is not None else 0.5) / 2) * 2
        crop = "crop=%d:%d:0:%d," % (w, ch, y)
    else:
        crop = ""
    slow = "setpts=%.4f*PTS," % (1 / speed) if speed != 1.0 else ""
    Path("shots").mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(ms), "-t", "%.3f" % (ln * speed), "-i", PX + src + ".mp4", "-an",
                    "-vf", "%s%sscale=1920:1080:flags=lanczos,fps=%d" % (crop, slow, FPS), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                    "shots/%s.mp4" % n], check=True)
    subprocess.run(["node", CLI, "remove-background", "shots/%s.mp4" % n, "-o", "shots/%s_cut.webm" % n, "--quality", "balanced"],
                   check=True, capture_output=True, stdin=subprocess.DEVNULL)
    # energy outline: grow the matte, subtract the matte, glow it
    fc = ("[0:v]format=rgba,alphaextract,split=2[a][b];[b]dilation,dilation,dilation,dilation,dilation,dilation[d];"
          "[d][a]blend=all_expr='clip(A-B,0,255)',gblur=sigma=2.5,lut=y='clip(val*2.2,0,255)',split=2[e][g];"
          "[g]gblur=sigma=14,lut=y='clip(val*1.6,0,255)'[glow];[e][glow]blend=all_mode=lighten[m];"
          "[m]split=2[m1][m2];[m1]format=yuv444p,lutyuv=y=235:u=131:v=124[col];[col][m2]alphamerge,format=yuva420p[out]")
    # (the colour comes from the outline stream itself: a separate colour source drifted 1-2 frames out of sync)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-c:v", "libvpx-vp9", "-i", "shots/%s_cut.webm" % n, "-filter_complex", fc,
                    "-map", "[out]", "-shortest", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "4M", "-auto-alt-ref", "0", "-deadline", "realtime", "-cpu-used", "8",
                    "shots/%s_line.webm" % n], check=True)
    print("prepped", n)


if __name__ == "__main__":
    for n in (sys.argv[1:] or SHOTS):
        prep(n)
