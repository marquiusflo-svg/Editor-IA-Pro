---
name: rewind
description: Reverse-engineer the editing style of any video (velocity, flow, hit edits, vibe, ads, trailers, any edit) into measured numbers and a rebuild plan - what the cuts ride (hits or the beat grid), speed ramps, shakes, zoom pulses, flashes, transitions, colour split, grade - then rebuild the style on new footage and compare. Use to reverse, copy, study, break down, analyse or match an edit's style, or "how was this edited", "make ours edit like this".
---

# Rewind: reverse-engineer an edit style

Rewind turns an edit into numbers you can rebuild: not a pixel copy of one video, but the style,
so it can be applied to other footage. It measures; you look and decide. Every number comes with
the evidence (strips, timeline) to check it against.

Scripts live next to this file: `<REWIND>/scripts/rewind.py`, `<REWIND>/tools/`. Needs python3
(3.9+), numpy, Pillow and ffmpeg; nothing else.

## 1. Get the edit

- A file, or a link: `yt-dlp -f "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]" --merge-output-format mp4 -o ref.mp4 <url>`.
- Training only may use downloaded material (fan edits, ads, films); never reuse it in client work,
  never share it, and delete it when the study is done. Client work uses licensed or owned footage.
- Long video: study one section with `--start S --duration D` (a drop, the hook, the end card).

## 2. Measure

```
python3 <REWIND>/scripts/rewind.py analyze ref.mp4 --out ref-rewind
```

It writes `REWIND.md` (the style card), `report.json`, `shots.jpg` (a frame per shot),
`strips.jpg` (3 frames either side of each cut) and `timeline.png` (hits, cuts, motion,
sharpness, brightness). Read `references/measures.md` for what every number means and where it
is unreliable. The headline lines:

- **What the cuts ride:** the hits (kicks, snares, impacts) or the beat grid (the count). Always
  compared with chance; a number near chance means "not this".
- **Velocity:** whether motion peaks land on hits, against chance.
- **Transitions:** each cut timed from where its flash, dip or blur starts, and classed.
- **Camera:** pan in and out of every shot, zoom pulses, shake (jitter), repeated frames (anime).
- **Look:** per-shot contrast, saturation, warmth, letterbox, vignette.

## 3. Look

Numbers miss what a frame shows. Open `strips.jpg` and read every cut frame by frame: what happens
in the 3 frames before and after (flash, whip, zoom-through, mask, glow), which way things move,
how long a flash lasts. Watch the drop and the ending at full size. Check anything the card says
that surprises you; the measures have known blind spots (`references/measures.md`).

## 4. Write the style card

Add to `REWIND.md`, in plain words and numbers: the concept (what the edit is about), the rhythm
(cut lengths in beats, what the cuts ride), each transition type and when it is used, the camera
moves, the effects and their timing, the grade, the sound design. Match it to a known style in
`references/fingerprints.md` and note where it differs.

## 5. Rebuild

Follow `references/rebuild.md`: choose footage with the same kind of motion, mark the music the
same way, then build with the tools (`tools/velocity.py` speed ramps, `tools/flow_retime.py` for
anime and slot-filling, `tools/flow_links.py` to find motion links, `tools/track_patch.py` to pin
things to footage, `tools/composite.py` to put a cut-out subject into a new plate, `tools/energy_outline.py` for a glow traced
around a person, `tools/vfx_finish.py` for glitch, colour split and the finishing stack) in HyperFrames.

## 6. Compare

```
python3 <REWIND>/scripts/rewind.py compare ref.mp4 ours.mp4 --out compare
```

Side by side: cuts per minute, shot length, what the cuts ride, velocity, shake, flashes, zoom
pulses, colour split. Fix the biggest gap, render, compare once more, then stop. Report the
reference numbers next to ours when you hand the rebuild over.

## Lessons built in (from Pivyt's training)

- A drop can land off the intro's beat grid (one landed 70 ms late): measure the kicks after it.
- Anime repeats frames; average motion, never take the median, and drop repeats before retiming.
- Measure motion on the finished footage, not the source: ramps, flips and character motion change
  what is on screen. A whip goes the same way the content moves.
- Flashes are 2-3 frames; longer washes the frame out.
- GSAP filter tweens: every value lists the same functions, or a frame goes black.
- Put cuts on the measured hits of the real track (Rewind's `hits`), not on a calculated bar grid:
  rolling hi-hats make the grid drift by a third of a second.
- Compare like with like: shake and zoom pulses partly measure the footage (anime steps, zooms in the
  animation), not only the edit.
- Never add an effect just to move a number towards the reference. Close a gap only if the effect is
  right for the style, and judge it by watching it in motion. Shake is a reaction to an impact or a
  hit and settles within a beat or two; random per-frame jitter across a clip is never the answer
  (it was added once to raise a vibe edit's shake number and made it look cheap).
- Typography: time words to the sung onsets (a transcript's word times sat on the 16th-note grid in
  one test; nudge them only within 30 ms), and check the words themselves: transcripts mishear
  lyrics ("since it is" for "Sin City's"). In fast lines the camera must land each sung word in the
  centre; a slow glide along the line leaves new words at the frame edge and feels behind the voice.
- MoGraph: the local background remover (HyperFrames `remove-background`) only finds real people; on
  anime it removes the characters too. Use live-action cut-outs, or anime in shaped panels. Fit each
  landing shot to the person and the whole key word. A 2-frame flash spreads to about 4 frames after
  frame-blended motion blur: fade it in 0.03 s. Check what the moves ride: following the vocal reads
  as near-chance against the hits, the references ride the drums.
- Compositing: colour-match the subject to the plate by measured mean and spread at partial strength;
  erode the matte a few px; light wrap from the blurred plate on the inner edge; aim the rim light from
  the subject's own position (across the frame it reads as a sticker outline). Zero half-transparent
  alpha on motion-blurred subjects (ghosts of the old background). Check the first frame that lands on
  a drop. Grade per shot when one is much darker than the rest. Rewind's text measure reads particles
  and overlays as text in composite-heavy edits.
- Loops that call ffmpeg: pass `-nostdin`, or ffmpeg eats the loop's input (it silently renamed files).
- VFX: trace energy outlines from the person's matte (grown minus itself, glowed); build the colour from
  the same stream or it drifts 1-2 frames. A hyper slide moves both shots across together. Put glitch and
  colour split on in post at the final frame rate so they stay frame-exact. Each effect lands on a hit and
  decays within a beat; between hits the picture is clean.
