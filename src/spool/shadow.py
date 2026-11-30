#!/usr/bin/env python3
"""
anki_shadow.py - Local active speaking & shadowing drill CLI.

Combines:
  1. Kokoro ONNX TTS (~/Software/TTS/kokoro/kokoro-v1.0.onnx) + mpv playback
  2. pw-record/arecord + ffmpeg + /usr/bin/whisper-cli local transcription
  3. Loom Shuttle pronunciation/grammar feedback
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spool import capture as anki_capture
from spool import sync_md as anki_sync_md


DEFAULT_WHISPER_MODEL = Path.home() / "Software" / "TTS" / "whisper-models" / "ggml-base.en.bin"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-shadow",
        description="Active speaking & shadowing drill using Kokoro TTS, Whisper, and Loom Shuttle.",
    )
    parser.add_argument("--text", required=True, help="Target phrase/sentence to shadow.")
    parser.add_argument(
        "--lang",
        default="en-us",
        help="Language code (en-us, en-gb, ja, cmn, fr-fr, it, he).",
    )
    parser.add_argument("--voice", default=None, help="Optional Kokoro voice override.")
    parser.add_argument("--seconds", type=int, default=6,
                        help="Recording duration in seconds, must be >= 1 (default: 6).")
    parser.add_argument(
        "--whisper-model",
        type=Path,
        default=DEFAULT_WHISPER_MODEL,
        help=f"Path to whisper.cpp GGML model (default: {DEFAULT_WHISPER_MODEL}).",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
        help="LLM backend for grading feedback (default: auto).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verify local TTS/Whisper/recorder binaries & models without recording audio.",
    )
    return parser


def whisper_lang_code(lang: str) -> Optional[str]:
    """F2: map --lang values (en-us, cmn, fr-fr, iw...) to whisper.cpp ISO-639-1
    codes; return None for English (whisper's default) so no -l is passed."""
    base = (lang or "").replace("_", "-").split("-")[0].lower()
    if base in ("", "en"):
        return None
    # common overrides: cmn->zh, iw->he, jp->ja (round-8 F7: 'jp' is not an
    # ISO-639-1 code; whisper.cpp rejects it)
    return {"cmn": "zh", "iw": "he", "jp": "ja"}.get(base, base)


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.seconds <= 0:  # F7: a non-positive recording window can never capture audio
        print("ERROR: --seconds must be >= 1.", file=sys.stderr)
        return 2
    wl = whisper_lang_code(args.lang)
    if wl and ".en." in str(args.whisper_model).lower():
        # F7: an English-only (.en) whisper model cannot transcribe other
        # languages — whisper.cpp silently garbles instead of failing
        print(
            f"ERROR: --lang {args.lang} needs -l {wl} but the whisper model "
            f"'{args.whisper_model}' is English-only (.en). Pass a multilingual "
            "--whisper-model (e.g. ggml-base.bin).",
            file=sys.stderr,
        )
        return 2
    lang_key = args.lang.lower()
    lang_code, default_voice = anki_sync_md.KOKORO_LANG_DEFAULTS.get(lang_key, (lang_key, "af_heart"))
    voice = args.voice or default_voice
    kokoro_supported = lang_key in anki_sync_md.KOKORO_LANG_DEFAULTS

    recorder = shutil.which("pw-record") or shutil.which("arecord")
    if recorder and Path(recorder).name == "pw-record" and shutil.which("timeout") is None:
        print("[ERROR] Missing 'timeout' binary (coreutils) — cannot bound pw-record.", file=sys.stderr)
        return 1
    whisper_bin = shutil.which("whisper-cli")
    ffmpeg_bin = shutil.which("ffmpeg")
    mpv_bin = shutil.which("mpv")
    kokoro_bin = shutil.which("kokoro-tts") or str(anki_sync_md.KOKORO_BIN)

    if args.dry_run:
        print(
            f"[DRY-RUN] text={args.text!r} lang={lang_code} voice={voice} "
            f"kokoro_supported={kokoro_supported} kokoro={os.path.isfile(kokoro_bin)} "
            f"whisper_cli={bool(whisper_bin)} whisper_model={args.whisper_model.is_file()} "
            f"recorder={recorder} ffmpeg={bool(ffmpeg_bin)} mpv={bool(mpv_bin)}"
        )
        return 0

    if not recorder or not whisper_bin or not ffmpeg_bin:
        print(
            "[ERROR] Missing audio pipeline tool(s): need pw-record/arecord, ffmpeg, and whisper-cli.",
            file=sys.stderr,
        )
        return 1
    if not args.whisper_model.is_file():
        print(f"[ERROR] Whisper model not found: {args.whisper_model}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="anki_shadow_") as tmpdir:
        tmp = Path(tmpdir)
        print(f"\nTarget ({args.lang}): {args.text}")

        if kokoro_supported and os.path.isfile(kokoro_bin) and anki_sync_md.KOKORO_MODEL.is_file():
            txt_p = tmp / "prompt.txt"
            tts_wav = tmp / "prompt.wav"
            txt_p.write_text(args.text, encoding="utf-8")
            subprocess.run(
                [
                    kokoro_bin,
                    str(txt_p),
                    str(tts_wav),
                    "--lang",
                    lang_code,
                    "--voice",
                    voice,
                    "--model",
                    str(anki_sync_md.KOKORO_MODEL),
                    "--voices",
                    str(anki_sync_md.KOKORO_VOICES),
                ],
                check=False,
                capture_output=True,
            )
            if tts_wav.is_file() and mpv_bin:
                subprocess.run([mpv_bin, "--no-video", str(tts_wav)], check=False)

        raw_rec = tmp / "raw.wav"
        norm_rec = tmp / "rec_16k.wav"
        print(f"Speak now ({args.seconds}s)...")
        # F2: ONE timeout wrapper (REV-006 double-wrapped pw-record); timeout exits
        # 124 (or 130 after SIGINT) on normal end-of-recording — only fail when we
        # also got no audio; the subprocess timeout bounds a hung recorder.
        if Path(recorder).name == "pw-record":
            rec_cmd = ["timeout", "-s", "INT", str(args.seconds), recorder, str(raw_rec)]
        else:
            rec_cmd = [recorder, "-d", str(args.seconds), "-f", "cd", str(raw_rec)]
        try:
            rec_proc = subprocess.run(rec_cmd, check=False, capture_output=True,
                                      timeout=args.seconds + 10)
        except subprocess.TimeoutExpired:
            print(f"ERROR: recorder '{recorder}' timed out — no audio captured", file=sys.stderr)
            return 1
        if (rec_proc.returncode not in (0, 124, 130)
                or not raw_rec.is_file() or raw_rec.stat().st_size == 0):
            print(f"ERROR: recorder '{recorder}' failed (rc={rec_proc.returncode}) — no audio captured",
                  file=sys.stderr)
            return 1
        try:
            ff_proc = subprocess.run(
                [ffmpeg_bin, "-y", "-i", str(raw_rec), "-ar", "16000", "-ac", "1", str(norm_rec)],
                check=False,
                capture_output=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            print("ERROR: ffmpeg timed out — cannot normalize recording", file=sys.stderr)
            return 1
        if ff_proc.returncode != 0 or not norm_rec.is_file():
            print(f"ERROR: ffmpeg failed (rc={ff_proc.returncode}) — cannot normalize recording",
                  file=sys.stderr)
            return 1
        whisper_cmd = [whisper_bin, "-m", str(args.whisper_model), "-f", str(norm_rec), "-nt"]
        wl = whisper_lang_code(getattr(args, "lang", "en"))
        if wl:  # F2: whisper.cpp wants ISO-639-1 2-letter codes; omit for English
            whisper_cmd += ["-l", wl]
        try:
            w_proc = subprocess.run(
                whisper_cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            print("ERROR: whisper-cli timed out (60s)", file=sys.stderr)
            return 1
        if w_proc.returncode != 0:
            print(f"ERROR: whisper-cli failed (rc={w_proc.returncode}): {w_proc.stderr.strip()[-300:]}",
                  file=sys.stderr)
            return 1
        transcript = w_proc.stdout.strip()
        print(f"Heard: {transcript or '(silence / unrecognized)'}")

        if args.backend != "none" and transcript:
            fb_prompt = (
                f"Compare the target phrase ({args.lang}) and the learner's spoken Whisper transcript.\n"
                "Give 2-3 concise bullet points on accuracy, pronunciation, or grammar.\n"
                f"Target: {args.text}\nTranscript: {transcript}\n"
            )
            fb, used = anki_capture.generate_cards_markdown(
                source_text=transcript,
                domain="auto",
                backend=args.backend,
                is_document=False,
                custom_prompt=fb_prompt,
            )
            print(f"\nFeedback ({used}):\n{fb}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
