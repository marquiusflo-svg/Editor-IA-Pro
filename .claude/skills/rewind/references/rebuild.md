# Rebuilding a style

Rewind gives the numbers; HyperFrames and these tools build the edit. Work in this order.

## 1. Music

Measure your track the same way: put it under any picture (`ffmpeg -f lavfi -i color=black:s=480x270 -i track.wav
-shortest track.mp4`) and run `rewind.py analyze track.mp4`. Decide what the cuts ride, as the
reference does: the hits or the beat grid. Place the drop. Re-measure kicks after the drop.

## 2. Footage

Pick footage with the kind of motion the reference uses: for velocity, real-speed action with a
peak moment per clip (shot at 50 fps or more, or slow-motion clips); for flow, clips with links
(`tools/flow_links.py video links.json` finds pan, zoom and position matches, mirrored too).
Burned-in subtitles: crop them off.

## 3. Timing

- **Velocity:** `tools/velocity.py plan.json out.mp4`: per clip, a start time, the edit window and
  the hits; slow and fast speeds from the reference card.
- **Flow / slot filling, anime:** `tools/flow_retime.py plan.json out.mp4 [segments]`: drops repeated
  frames, solves each shot's speed to fill its slot, fast into and out of cuts; `pre` filter for
  crops and flips.
- Retime the real frames, then interpolate (never interpolate first and blend).

## 4. Moves and effects (HyperFrames, GSAP)

- Zoom entrance per cut, shakes per shot (decaying wave + random, own values each), zoom pulses
  on hits, flashes 2-3 frames, colour split on big hits, blur peaking on the cut.
- Whips: the frame moves the same way the content moves, across the cut; directional blur via an
  SVG filter switched with `tl.set`.
- Filters always list the same functions (`brightness(1) blur(0px)`), or a frame goes black.
- Overscale the footage 10-15% so moves never show an edge.

- Shake only where something earns it (an impact, a landing, a big hit), decaying within 1-2 beats.
  Calm drift is slow and smooth, never random per frame. Check jitter on a shot that is still in the
  source: it should be about 0 px a frame unless you meant it.

## 5. Check

- `rewind.py compare ref.mp4 ours.mp4`: close the biggest gaps first.
- Scan for black frames; measure the motion on both sides of each cut in the finished render (no
  reversals); measure cut offsets against the hits or grid you chose.
- Loudness to -16 LUFS; delivery encode about 8-12 Mbps.
