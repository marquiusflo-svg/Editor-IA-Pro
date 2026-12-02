"""VFX finish (from Pivyt premium topic 8): 8-frame blend to 30 fps, glitch slices and red/blue split on
chosen frames, the cinematic finishing stack and -16 LUFS sound. Edit GLITCH for your hits.
Premium topic 8: post-process the 240 fps render into the final.
1. Motion blur: blend 8 frames -> 30 fps.
2. Glitch on the hits (frame-exact at 30 fps): horizontal slices shifted sideways and a red/blue split,
   for 2-6 frames, then clean.
3. The finishing stack (Kaydeevfx): black point and an S-curve, cool mids, chromatic aberration at the
   edges only, a vignette.
4. Sound: limiter, two-pass loudness to -16 LUFS, true peak -2.
Usage: python3 post.py ../raw/render240.mp4 ../exports/prem08_vfx_vNN.mp4"""
import json
import subprocess
import sys

T0 = 20.5
# (edit time, frames, strength): cuts carried by a glitch, the drop, two big hits
GLITCH = [(25.90 - T0, 3, 1.0), (29.54 - T0, 6, 1.6), (33.61 - T0, 3, 1.0), (38.97 - T0, 3, 1.0), (36.83 - T0, 2, 0.8)]
STRIPS = [(130, 60, 70), (300, 26, -110), (470, 90, 50), (610, 18, -160), (760, 70, 90), (900, 30, -60)]   # (y, height, x shift)


def win(scale=1.0):
    return "+".join("between(t,%.3f,%.3f)" % (t, t + n / 30 - 0.001) for t, n, s in GLITCH if s >= scale)


def main(src, out):
    f = ["[0:v]tmix=frames=8,fps=30,split=%d[base]%s" % (len(STRIPS) + 1, "".join("[s%d]" % i for i in range(len(STRIPS))))]
    last = "[base]"
    for i, (y, h, dx) in enumerate(STRIPS):
        f.append("[s%d]crop=1920:%d:0:%d[c%d]" % (i, h, y, i))
        f.append("%s[c%d]overlay=x=%d:y=%d:enable='%s'[g%d]" % (last, i, dx, y, win(), i))
        last = "[g%d]" % i
    # red/blue split on the glitch frames, stronger on the drop
    f.append("%srgbashift=rh=-14:bh=14:enable='%s',rgbashift=rh=-12:bh=12:enable='%s'[rgb]" % (last, win(), win(1.5)))
    # edge-only chromatic aberration, always on: a split copy shown only near the frame edges
    f.append("[rgb]split=2[m][e]")
    f.append("[e]rgbashift=rh=-5:bh=5,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='255*clip((hypot((X-W/2)/(W/2),(Y-H/2)/(H/2))-0.55)/0.5,0,1)'[ea]")
    f.append("[m][ea]overlay=format=auto[ca]")
    # black point + S-curve, cool mids, vignette
    f.append("[ca]curves=all='0/0 0.07/0.0 0.25/0.2 0.5/0.5 0.78/0.82 1/1',colorbalance=rm=-0.05:gm=0.0:bm=0.07,eq=saturation=1.12,vignette=angle=PI/4.6,format=yuv420p[v]")
    fc = ";".join(f)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[v]", "-an",
                    "-c:v", "libx264", "-b:v", "12M", "-maxrate", "14M", "-bufsize", "24M", "-preset", "slow", "post_v.mp4"], check=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-vn", "-af", "alimiter=limit=0.89", "-ar", "48000", "post_a.wav"], check=True)
    meas = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", "post_a.wav", "-af", "loudnorm=I=-16:TP=-2:print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    d = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    ln = "loudnorm=I=-16:TP=-2:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true" % (
        d["input_i"], d["input_tp"], d["input_lra"], d["input_thresh"], d["target_offset"])
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "post_v.mp4", "-i", "post_a.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", ln + ",aresample=48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
