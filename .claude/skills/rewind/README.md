# Rewind

Reverse-engineer the editing style of any video into numbers you can rebuild.

Rewind is an agent skill (Claude Code) plus a small command-line analyser. Give it an edit
(a velocity edit, a flow edit, an ad, a trailer) and it measures what the style is made of:

- **Rhythm:** tempo, beat grid, kicks, drops, shot lengths in beats.
- **Sync:** whether the cuts ride the hits or the beat grid (always against chance), whether motion
  peaks ride the music (velocity), flash timing.
- **Transitions:** every cut timed from where its flash, dip or blur starts, and classed.
- **Camera:** pan in and out of every shot, zoom pulses, shake, repeated frames.
- **Effects and look:** flashes, soft brightness pulses, colour split, blur at cuts, per-shot grade,
  letterbox, vignette.

It writes a style card (`REWIND.md`), `report.json`, a frame per shot, frame strips around every
cut and a timeline. Then it helps you rebuild the style on new footage with the included tools and
compare the result with the reference.

```
python3 scripts/rewind.py analyze edit.mp4 --out edit-rewind
python3 scripts/rewind.py compare edit.mp4 ours.mp4 --out compare
```

Needs python3 (3.9+), numpy, Pillow and ffmpeg.

## Install as a skill

```
git clone https://github.com/jplob/rewind ~/.claude/skills/rewind
```

Then ask for it by name (`/rewind`) or describe the task ("break down this edit").

## Layout

| Path | What |
|---|---|
| `SKILL.md` | The workflow the agent follows |
| `scripts/rewind.py` | The analyser (`analyze`, `compare`) |
| `scripts/vendor/` | Vendored audio analysis from revideo (MIT) |
| `tools/` | Rebuild tools: speed-ramp engine, slot-filling retimer, motion link finder, patch tracker |
| `references/` | What each measure means, style fingerprints, how to rebuild |

Licence: MIT. Credits: `CREDITS.md`.
