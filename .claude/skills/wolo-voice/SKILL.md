---
name: wolo-voice
description: Narration for WoloByte videos with the owner's own cloned voice, generated locally on the RTX 3060 with Chatterbox Multilingual (MIT license, Spanish). Writes one WAV per scene, the full voice track, and a timing JSON (frames per scene, start frames, approximate word captions) that drops straight into a Remotion composition such as GTAStory. Use whenever the user asks for voice, voz, narración, locución, voiceover, "con mi voz", to clone or re-record the voice, to regenerate one scene's line, or to sync a video's scenes to its narration.
---

# wolo-voice: the owner's voice, scene by scene

Local voice cloning with **Chatterbox Multilingual** (Resemble AI, **MIT**). Runs on the owner's GPU (RTX 3060,
12 GB), no credits, no cloud. Output is watermarked by Chatterbox (Perth, inaudible): that is expected, leave it.
Upstream marked Chatterbox "retired research" in Aug 2026: the code still works but gets no fixes, so the install
pins versions (`scripts/setup.ps1`).

Only clone the **owner's own voice** (or a voice whose owner gave consent). Never someone else's.

## Paths

| What | Where |
|---|---|
| venv (shared by all worktrees) | `~/.wolo-voice/venv` (`WOLO_VOICE_HOME` to move it) |
| Runner | `.claude/skills/wolo-voice/scripts/wolo-voice.ps1 <command>` (PowerShell, from repo root) |
| Reference voice clip | `public/voice/ref/wolo.wav` (git-ignored: `public/voice/`) |
| Voice scripts (input) | `voice-scripts/<video>.json` (format: `example.voice.json`) |
| Output | `public/voice/<video>/` → `scene-NN-id.wav`, `voice.wav`, `voice.m4a`, `timing.json`, `raw/` (cache) |
| Model weights | Hugging Face cache (`~/.cache/huggingface`), ~3 GB, downloaded on first run |

## Steps

1. **Installed?** `wolo-voice.ps1 check` must say `cuda True` and the RTX 3060. If not installed or CUDA is
   False: `powershell -ExecutionPolicy Bypass -File .claude/skills/wolo-voice/scripts/setup.ps1` (run it in the
   background, it takes several minutes).
2. **Reference clip** (once, or when the owner wants a different tone). Ask the owner for a recording of their
   own voice in Spanish: 10-30 s, quiet room, energetic "TikTok narrator" delivery, no music. Then
   `wolo-voice.ps1 prep-ref RECORDING.(m4a|mp3|wav|mp4) --out public/voice/ref/wolo.wav [--start S]`
   → clean mono 24 kHz, ~10 s (the model only uses the first 10 s, so pick the best 10 s with `--start`).
   Same language as the output matters: a Spanish reference avoids a foreign accent.
3. **Write the voice script** `voice-scripts/<video>.json`, one entry per scene (house style: 6 scenes, ~5 s,
   hook → context → contrast → immersion → question/verdict → close). Write `text` as it should look **on
   screen** ("GTA 6", "@WoloByte"); spoken forms are applied automatically ("je te a seis", "Wolo Bait", "je te a cinco"…). Plain "GTA" is read as "CTA" by the model; "je te a" is the owner-approved spelling.
   Extra fixes go in `"pronounce"`; a whole different spoken line goes in `"say"`. Before writing the close,
   ASK the owner which CTA (comment question or like for part 2), as CLAUDE.md requires.
4. **Generate**
   ```powershell
   .claude/skills/wolo-voice/scripts/wolo-voice.ps1 generate voice-scripts/<video>.json --ts src/compositions/<video>Voice.ts --ts-const <VIDEO>_VOICE
   ```
   Prints a table of frames per scene and any WARNING lines. A warning means a take is suspiciously long or short
   (Chatterbox sometimes repeats, mumbles or cuts a word): re-roll that scene only.
5. **Wire into Remotion.** The TS module exports the timing object:
   ```ts
   import {GTA6_X_VOICE as V} from "./gta6XVoice";
   export const STORY_TIMING = [...V.timing];            // frames per scene = narration + pads
   export const STORY_CAPTIONS = [...V.captions];         // approx word timings (see below)
   export const STORY_VOICE = V.track;                    // "voice/<video>/voice.wav" (staticFile path)
   ```
   Or per scene: `<Sequence from={s.startFrame} durationInFrames={s.durationInFrames}><Audio src={staticFile(s.file)} /></Sequence>`.
   Composition length = `V.totalFrames`. Then `npm run typecheck` and preview.
6. **Tell the owner what to listen to**: you cannot hear. Say which scenes were re-rolled and which had warnings,
   and ask them to check those in Studio.

## Iterating on one scene

- Re-roll with new takes: `generate SCRIPT --only cierre --takes 3` → `raw/NN-cierre.t1/t2/t3.*.wav`
  (also listed in `timing.json` → `scenes[i].takes`). The owner listens, then set `"take": 2` on that scene
  and run `generate SCRIPT` again (no GPU work: everything is cached).
- Changing text/params/seed of one scene only regenerates that scene; others come from the `raw/` cache.
- `--force` regenerates the `--only` scenes even when cached.
- Timing is recomputed on every run, so after any change re-run `generate` (with `--ts`) and the video re-syncs.

## Tuning (per scene or in `defaults`)

| Key | Default | Effect |
|---|---|---|
| `exaggeration` | 0.75 | emotion/energy (owner-approved: less robotic). Above ~0.85 gets unstable and faster |
| `cfgWeight` | 0.3 | adherence/pacing. Low (0.3) = looser, more human rhythm; 0 if the reference is not Spanish |
| `temperature` | 0.9 | variation. Lower to 0.7-0.8 if takes come out erratic |
| `seed` | 7 | same seed + same text = same take |
| `padStart` / `padEnd` | 0.15 / 0.35 s | silence before/after each line inside its scene (breathing room for cuts) |
| `minSceneSeconds` / `minFrames` | 0 | force a scene to last at least this long (e.g. the close holding the CTA) |
| `lufs` | -16 | loudness of each line (TikTok/IG voice level) |
| `model` | `es-latam` | `es-latam` = Latin American Spanish finetune (owner-approved; no Spain accent). `es-es` = Spain. `v3`/`v2` = general multilingual (sounds Spain-Spanish) |

## timing.json

```jsonc
{
  "fps": 30, "sampleRate": 24000, "totalFrames": 912, "totalSeconds": 30.4,
  "track": "voice/<video>/voice.wav",          // path for staticFile()
  "timing": [150, 141, ...],                     // frames per scene, drop-in for GTAStory `timing`
  "scenes": [{ "id": "hook", "file": "voice/<video>/scene-01-hook.wav", "startFrame": 0,
               "durationInFrames": 150, "speechStartFrame": 5, "speechEndFrame": 139,
               "speechSeconds": 4.45, "text": "...", "spoken": "...", "take": 1, "takes": [...], "seed": 7 }],
  "captions": [{"text": "¿De", "start": 5, "end": 11}, ...],   // GTAStory StoryWord format, global frames
  "captionsApprox": true
}
```

Each scene WAV is exactly `durationInFrames` long, and `voice.wav` is their concatenation, so the track and the
scene cuts can never drift apart.

**Captions are an estimate** (words spread over the spoken span, weighted by length and punctuation). For 5 s
scenes they read fine; if the owner wants exact karaoke sync, transcribe `voice.wav` with a Spanish Whisper model
(note: `scripts/transcribe.ts` uses `medium.en`, English-only; switch it to `medium` for Spanish) and replace
`captions`, keeping on-screen spellings ("GTA 6", "@WoloByte").

## Troubleshooting

- `cuda False`: torch CPU wheel got installed; re-run `setup.ps1` (it re-forces the cu124 build).
- Out of memory: close other GPU apps (games, OBS, Stable Diffusion); the model needs ~5-7 GB.
- Accent sounds foreign: the reference is not Spanish or is noisy → new reference, or `cfgWeight` 0-0.3.
- Words skipped/repeated or trailing noise: re-roll with `--takes 3`, lower `temperature`, shorten the line.
- Odd pronunciation of names/English words: add a phonetic spelling in `"pronounce"` ("Red Dead 2": "Red Ded dos",
  "hype": "jaip").
