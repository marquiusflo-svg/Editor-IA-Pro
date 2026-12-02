"""wolo-voice: scene-by-scene narration with the owner's cloned voice (Chatterbox Multilingual, MIT).

Subcommands (run with the wolo-voice venv python, from the repo root):
  check                         GPU / install check
  prep-ref INPUT --out WAV      turn any recording into a clean ~10 s reference clip
  generate SCRIPT.json          one WAV per scene + full voice track + timing.json for Remotion

See ../SKILL.md for the script format.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

# Spoken forms for the channel (on screen "GTA 6", spoken "GTA seis"). Script "pronounce" entries are added on top.
BUILTIN_PRONOUNCE = {
    "@WoloByte": "Wolo Bait",
    "WoloByte": "Wolo Bait",
    "GTA 6": "GTA seis",
    "GTA VI": "GTA seis",
    "GTA 5": "GTA cinco",
    "GTA V": "GTA cinco",
    "GTA 4": "GTA cuatro",
    "GTA IV": "GTA cuatro",
}

CHUNK_CHARS = 260          # longer scene texts are split at sentence ends (model cap is ~40 s per call)
SPANISH_CHARS_PER_SEC = 15  # rough speaking rate, only used to flag suspicious takes


# ---------------------------------------------------------------- helpers
def die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def sha(data: bytes | str, n: int = 10) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha1(data).hexdigest()[:n]


def file_sha(path: Path) -> str:
    return sha(path.read_bytes(), 12)


def apply_pronounce(text: str, table: dict[str, str]) -> str:
    for key in sorted(table, key=len, reverse=True):
        pat = r"(?<![\w@])" + re.escape(key) + r"(?!\w)"
        text = re.sub(pat, table[key], text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def split_chunks(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    if len(text) <= limit:
        return [text]
    sentences = re.split(r"(?<=[.!?…])\s+", text)
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + 1 + len(s) > limit:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def rel_to_public(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to((root / "public").resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        die("ffmpeg not found on PATH (winget install Gyan.FFmpeg)")
    return exe


# ---------------------------------------------------------------- audio post-processing
def trim_silence(wav: np.ndarray, sr: int, top_db: float = 40.0, keep: float = 0.04) -> np.ndarray:
    import librosa

    if wav.size == 0:
        return wav
    _, (a, b) = librosa.effects.trim(wav, top_db=top_db, frame_length=1024, hop_length=256)
    k = int(keep * sr)
    return wav[max(0, a - k): min(len(wav), b + k)]


def normalize(wav: np.ndarray, sr: int, lufs: float) -> np.ndarray:
    try:
        import pyloudnorm as pyln

        if len(wav) > int(0.5 * sr):
            loud = pyln.Meter(sr).integrated_loudness(wav)
            if np.isfinite(loud):
                wav = wav * (10 ** ((lufs - loud) / 20))
    except ImportError:
        pass
    peak = float(np.max(np.abs(wav))) if wav.size else 0.0
    ceiling = 10 ** (-1.0 / 20)  # -1 dBFS
    if peak > ceiling:
        wav = wav * (ceiling / peak)
    return wav.astype(np.float32)


def fade(wav: np.ndarray, sr: int, ms: float = 8.0) -> np.ndarray:
    n = min(len(wav) // 2, int(sr * ms / 1000))
    if n > 0:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        wav[:n] *= ramp
        wav[-n:] *= ramp[::-1]
    return wav


# ---------------------------------------------------------------- approximate word captions
def approx_captions(display: str, pronounce: dict[str, str], start_f: int, end_f: int, offset_f: int) -> list[dict]:
    """Spread the on-screen words over the spoken span, weighted by spoken length + punctuation pauses.
    Multi-word keys like "GTA 6" stay one caption word. Good enough for 5 s scenes; refine with Whisper if needed."""
    keys = sorted((k for k in pronounce if " " in k), key=len, reverse=True)
    protected = display
    for i, k in enumerate(keys):
        protected = re.sub(r"(?<![\w@])" + re.escape(k) + r"(?!\w)", lambda m, i=i: m.group(0).replace(" ", " "), protected, flags=re.IGNORECASE)
    # split on ASCII whitespace only: str.split() would also break the protected
    words = [w.replace(" ", " ") for w in re.split(r"[ \t\r\n]+", protected.strip()) if w]
    if not words:
        return []
    weights = []
    for w in words:
        spoken = apply_pronounce(w, pronounce)
        letters = len(re.sub(r"[^\wáéíóúüñ]", "", spoken, flags=re.IGNORECASE)) or 1
        pause = 6 if re.search(r"[.!?…]$", w) else 3 if re.search(r"[,;:]$", w) else 0
        weights.append((letters + 1, pause))
    total = sum(a + p for a, p in weights)
    span = max(1, end_f - start_f)
    out, t = [], float(start_f)
    for w, (a, p) in zip(words, weights):
        s = t
        t += span * a / total
        out.append({"text": w, "start": offset_f + round(s), "end": offset_f + round(t)})
        t += span * p / total
    return out


# ---------------------------------------------------------------- model
_MODEL = None


def load_model(t3_model: str | None):
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("WARNING: CUDA not available, running on CPU (very slow). Run scripts/setup.ps1 again.")
    kwargs = {}
    if t3_model and "t3_model" in inspect.signature(ChatterboxMultilingualTTS.from_pretrained).parameters:
        kwargs["t3_model"] = t3_model
    elif t3_model:
        print(f"NOTE: installed chatterbox has no t3_model option; using its default checkpoint instead of {t3_model}")
    print(f"Loading Chatterbox Multilingual on {device} {kwargs or ''} (first run downloads ~3 GB)...")
    _MODEL = ChatterboxMultilingualTTS.from_pretrained(device, **kwargs)
    return _MODEL


def synth(model, text: str, lang: str, ref: Path, params: dict, seed: int) -> np.ndarray:
    import torch

    random.seed(seed)
    np.random.seed(seed % (2**32))
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    pieces = []
    for i, chunk in enumerate(split_chunks(text)):
        with torch.inference_mode():
            wav = model.generate(
                chunk,
                language_id=lang,
                audio_prompt_path=str(ref),
                exaggeration=params["exaggeration"],
                cfg_weight=params["cfgWeight"],
                temperature=params["temperature"],
            )
        arr = wav.squeeze(0).detach().cpu().numpy().astype(np.float32)
        if i:
            pieces.append(np.zeros(int(0.18 * model.sr), dtype=np.float32))
        pieces.append(arr)
    return np.concatenate(pieces)


# ---------------------------------------------------------------- commands
def cmd_check(_args) -> None:
    import torch

    print("python", sys.version.split()[0], "|", sys.executable)
    print("torch", torch.__version__, "| cuda", torch.cuda.is_available())
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        print("gpu", p.name, f"{p.total_memory / 2**30:.1f} GB")
    import chatterbox.mtl_tts as m

    from importlib.metadata import version

    print("chatterbox-tts", version("chatterbox-tts"), "|", m.__file__)
    print("ffmpeg", shutil.which("ffmpeg") or "MISSING")


def cmd_prep_ref(args) -> None:
    src, out = Path(args.input), Path(args.out)
    if not src.exists():
        die(f"not found: {src}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.wav")
    af = "highpass=f=70,lowpass=f=11000,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,loudnorm=I=-18:TP=-1.5:LRA=11"
    cmd = [ffmpeg(), "-y", "-hide_banner", "-loglevel", "error"]
    if args.start:
        cmd += ["-ss", str(args.start)]
    cmd += ["-i", str(src), "-t", str(args.seconds + 2), "-ac", "1", "-ar", "24000", "-af", af, str(tmp)]
    subprocess.run(cmd, check=True)
    import soundfile as sf

    wav, sr = sf.read(tmp, dtype="float32")
    tmp.unlink()
    wav = trim_silence(wav, sr, top_db=45)[: int(args.seconds * sr)]
    sf.write(out, fade(wav, sr, 20), sr)
    secs = len(wav) / sr
    print(f"reference: {out} ({secs:.1f} s, mono {sr} Hz)")
    if secs < 6:
        print("WARNING: under 6 s of speech; the clone will be weaker. Aim for 8-10 s of clean, expressive speech.")


def cmd_generate(args) -> None:
    import soundfile as sf

    root = Path.cwd()
    script_path = Path(args.script)
    spec = json.loads(script_path.read_text(encoding="utf-8-sig"))  # PowerShell writes a BOM
    fps = int(spec.get("fps", 30))
    lang = spec.get("language", "es")
    ref = Path(spec.get("voice", "public/voice/ref/wolo.wav"))
    if not ref.exists():
        die(f"reference voice not found: {ref}. Make one with: prep-ref YOUR_RECORDING --out {ref}")
    name = spec.get("name") or script_path.stem
    out_dir = Path(spec.get("outDir", f"public/voice/{name}"))
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    defaults = {"exaggeration": 0.5, "cfgWeight": 0.5, "temperature": 0.8, "seed": 7, **spec.get("defaults", {})}
    pad_start = float(spec.get("padStart", 0.15))
    pad_end = float(spec.get("padEnd", 0.35))
    min_scene = float(spec.get("minSceneSeconds", 0))
    lufs = float(spec.get("lufs", -16))
    t3_model = spec.get("model", "v3")
    pronounce = {**BUILTIN_PRONOUNCE, **spec.get("pronounce", {})}
    ref_hash = file_sha(ref)
    only = set(args.only.split(",")) if args.only else None
    scenes = spec.get("scenes") or die("script has no scenes")

    results, track, cursor, captions = [], [], 0, []
    sr = None
    warnings = []
    for idx, sc in enumerate(scenes):
        sid = str(sc.get("id", idx + 1))
        display = sc["text"].strip()
        spoken = apply_pronounce(sc.get("say", display), pronounce)
        params = {k: sc.get(k, defaults[k]) for k in ("exaggeration", "cfgWeight", "temperature", "seed")}
        n_takes = max(args.takes if (only is None or sid in only) else 1, int(sc.get("take", 1)))
        chosen = int(sc.get("take", 1))
        take_files = []
        for take in range(1, n_takes + 1):
            seed = int(params["seed"]) + 1000 * (take - 1)
            key = sha(json.dumps([spoken, lang, ref_hash, t3_model, params, seed], ensure_ascii=False))
            raw = raw_dir / f"{idx + 1:02d}-{sid}.t{take}.{key}.wav"
            want = only is None or sid in only
            if raw.exists() and not (args.force and want):
                pass
            elif take == chosen or (want and take <= args.takes):
                model = load_model(t3_model)
                print(f"[{idx + 1}/{len(scenes)}] {sid} take {take}: {spoken}")
                wav = synth(model, spoken, lang, ref, params, seed)
                sf.write(raw, wav, model.sr)
            else:
                continue
            take_files.append((take, raw))
        raw = dict(take_files)[chosen]

        wav, sr_ = sf.read(raw, dtype="float32")
        sr = sr or sr_
        speech = normalize(fade(trim_silence(wav, sr_), sr_), sr_, lufs)
        speech_s = len(speech) / sr_
        expected = max(0.6, len(spoken) / SPANISH_CHARS_PER_SEC)
        if speech_s > expected * 1.9 or speech_s < expected * 0.45:
            warnings.append(f"scene {sid}: {speech_s:.1f}s of audio for ~{expected:.1f}s of text (possible glitch/cut). Re-roll: --only {sid} --takes 3")

        frames = max(math.ceil((pad_start + speech_s + pad_end) * fps), math.ceil(min_scene * fps), int(sc.get("minFrames", 0)))
        total_len = round(frames * sr_ / fps)
        head = round(pad_start * sr_)
        scene_wav = np.zeros(total_len, dtype=np.float32)
        scene_wav[head: head + len(speech)] = speech[: total_len - head]
        scene_file = out_dir / f"scene-{idx + 1:02d}-{sid}.wav"
        sf.write(scene_file, scene_wav, sr_)
        track.append(scene_wav)

        s0 = round(pad_start * fps)
        s1 = round((pad_start + speech_s) * fps)
        captions += approx_captions(display, pronounce, s0, s1, cursor)
        results.append({
            "id": sid,
            "index": idx,
            "text": display,
            "spoken": spoken,
            "file": rel_to_public(scene_file, root),
            "startFrame": cursor,
            "durationInFrames": frames,
            "speechStartFrame": cursor + s0,
            "speechEndFrame": cursor + s1,
            "speechSeconds": round(speech_s, 3),
            "take": chosen,
            "takes": [rel_to_public(p, root) for _, p in sorted(take_files)],
            "seed": int(params["seed"]) + 1000 * (chosen - 1),
        })
        cursor += frames

    full = np.concatenate(track)
    track_wav = out_dir / "voice.wav"
    sf.write(track_wav, full, sr)
    track_rel = rel_to_public(track_wav, root)
    if shutil.which("ffmpeg"):
        m4a = out_dir / "voice.m4a"
        subprocess.run([ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(track_wav), "-c:a", "aac", "-b:a", "192k", str(m4a)], check=True)

    timing = {
        "name": name,
        "fps": fps,
        "sampleRate": sr,
        "language": lang,
        "totalFrames": cursor,
        "totalSeconds": round(cursor / fps, 3),
        "track": track_rel,
        "timing": [r["durationInFrames"] for r in results],
        "scenes": results,
        "captions": captions,
        "captionsApprox": True,
    }
    timing_path = out_dir / "timing.json"
    timing_path.write_text(json.dumps(timing, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.ts:
        ts = Path(args.ts)
        ts.parent.mkdir(parents=True, exist_ok=True)
        const = re.sub(r"\W", "_", args.ts_const or "VOICE")
        ts.write_text(
            "// Generated by the wolo-voice skill (scripts/wolo_voice.py). Do not edit by hand: re-run generate.\n"
            f"export const {const} = {json.dumps(timing, ensure_ascii=False, indent=2)} as const;\n",
            encoding="utf-8",
        )
        print(f"TS module: {ts}")

    print("\nscene  frames  seconds  text")
    for r in results:
        print(f"{r['id']:<6} {r['durationInFrames']:>6}  {r['durationInFrames'] / fps:>6.2f}  {r['text'][:60]}")
    print(f"total  {cursor:>6}  {cursor / fps:>6.2f}")
    print(f"\ntrack:  {track_wav}\ntiming: {timing_path}")
    for w in warnings:
        print("WARNING:", w)


def main() -> None:
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    import warnings

    warnings.filterwarnings("ignore", category=FutureWarning)
    warnings.filterwarnings("ignore", category=UserWarning)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    p = sub.add_parser("prep-ref")
    p.add_argument("input")
    p.add_argument("--out", default="public/voice/ref/wolo.wav")
    p.add_argument("--start", type=float, default=0.0, help="seconds to skip in the input")
    p.add_argument("--seconds", type=float, default=10.0)
    g = sub.add_parser("generate")
    g.add_argument("script")
    g.add_argument("--only", help="comma-separated scene ids to (re)generate; others reuse cached audio")
    g.add_argument("--takes", type=int, default=1, help="extra takes per selected scene (pick one with \"take\": N)")
    g.add_argument("--force", action="store_true", help="regenerate even if cached")
    g.add_argument("--ts", help="also write a TS module, e.g. src/compositions/myVideoVoice.ts")
    g.add_argument("--ts-const", default="VOICE")
    args = ap.parse_args()
    {"check": cmd_check, "prep-ref": cmd_prep_ref, "generate": cmd_generate}[args.cmd](args)


if __name__ == "__main__":
    main()
