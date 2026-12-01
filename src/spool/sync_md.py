#!/usr/bin/env python3
"""
anki_sync_md.py - Bidirectional Markdown (.cards.md) <-> AnkiConnect sync tool.

Pure Python 3 stdlib implementation.
Supports:
  - YAML-like file frontmatter (deck, tags, status, model, source)
  - Code-fence-aware `---` card splitting
  - Per-card HTML comment directives:
      <!-- anki-id: 123 -->, <!-- anki-hash: abc1234567 -->,
      <!-- deck: ... -->, <!-- tags: ... -->, <!-- status: draft|approved|suspend|delete|deleted -->,
      <!-- model: Basic|Cloze|Polyglot|... -->,
      <!-- audio: front|back [lang] [voice] -->,
      <!-- source: VaultName/rel/path.md -->
  - Basic (Q:/A:), Cloze ({{c1::...}} + optional Extra:), and custom multi-field note types
  - MathJax ($...$, $$...$$), fenced code blocks, inline formatting, lists, links
  - Local image uploads (![alt](path) and ![[file.png]]) via storeMediaFile
  - Offline Kokoro ONNX audio synthesis (kokoro-tts) via <!-- audio: ... -->
  - Obsidian obsidian://open?... backlinks for notes inside ~/Documents/Knowledge/Vaults/
  - Quality gate: skips `status: draft` by default; `--push-drafts-suspended` tags `ai-draft` & suspends
  - Content hashing to skip unchanged notes; safe deletion via `<!-- status: delete -->`
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_ANKICONNECT_URL = "http://localhost:8765"
VAULTS_ROOT = Path.home() / "Documents" / "Knowledge" / "Vaults"
KOKORO_BIN = Path.home() / ".local" / "bin" / "kokoro-tts"
KOKORO_MODEL = Path.home() / "Software" / "TTS" / "kokoro" / "kokoro-v1.0.onnx"
KOKORO_VOICES = Path.home() / "Software" / "TTS" / "kokoro" / "voices-v1.0.bin"

KOKORO_LANG_DEFAULTS: Dict[str, Tuple[str, str]] = {
    "en": ("en-us", "af_heart"),
    "en-us": ("en-us", "af_heart"),
    "en-gb": ("en-gb", "bf_emma"),
    "ja": ("ja", "jf_alpha"),
    "jp": ("ja", "jf_alpha"),
    "cmn": ("cmn", "zf_xiaoxiao"),
    "zh": ("cmn", "zf_xiaoxiao"),
    "zh-tw": ("cmn", "zf_xiaoxiao"),
    "zh-cn": ("cmn", "zf_xiaoxiao"),
    "ja-jp": ("ja", "jf_alpha"),
    "fr": ("fr-fr", "ff_siwis"),
    "fr-fr": ("fr-fr", "ff_siwis"),
    "it": ("it", "if_sara"),
}

# Offline non-Kokoro TTS: piper voice models (preferred) then espeak-ng.
PIPER_BIN = Path.home() / ".local" / "bin" / "piper"
PIPER_MODEL_DIRS = (
    Path.home() / ".local" / "share" / "omarchy-tts" / "engines" / "piper",
    Path.home() / ".local" / "share" / "piper",
)
# espeak voice name -> piper model directory name (when they differ)
PIPER_LANG_DIR_NAMES = {"he": "hebrew", "iw": "hebrew"}
ESPEAK_NG_BIN = "espeak-ng"

DIRECTIVE_RE = re.compile(
    r"<!--\s*(anki-id|anki-hash|anki-mod|deck|tags|status|model|audio|source|replaces-nid|external-id|occlusions)\s*:\s*(.*?)\s*-->",
    re.IGNORECASE,
)
CLOZE_RE = re.compile(r"\{\{c\d+::")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


@dataclass
class CardBlock:
    index: int
    raw_text: str
    anki_id: Optional[int] = None
    anki_hash: Optional[str] = None
    anki_mod: Optional[int] = None
    occlusions: Optional[str] = None
    deck: str = "Default"
    tags: List[str] = field(default_factory=list)
    status: str = "approved"
    model: Optional[str] = None
    audio: Optional[str] = None
    source: Optional[str] = None
    external_id: Optional[str] = None
    body: str = ""


class AnkiConnectError(RuntimeError):
    """Raised when AnkiConnect returns an error or cannot be reached."""


class AnkiConnectClient:
    """Minimal HTTP JSON-RPC client for AnkiConnect v6."""

    def __init__(self, url: str = DEFAULT_ANKICONNECT_URL, timeout: float = 10.0) -> None:
        self.url = url
        self.timeout = timeout
        self._created_decks: set[str] = set()

    def invoke(self, action: str, **params: Any) -> Any:
        payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self.url} ({exc.reason}). Is Anki running?"
            ) from exc
        except Exception as exc:
            raise AnkiConnectError(f"AnkiConnect request failed for '{action}': {exc}") from exc

        if not isinstance(data, dict) or "error" not in data:
            raise AnkiConnectError(f"Malformed AnkiConnect response for '{action}': {data}")
        if data["error"] is not None:
            raise AnkiConnectError(f"AnkiConnect '{action}' error: {data['error']}")
        return data.get("result")

    def ensure_deck(self, deck_name: str, dry_run: bool = False) -> None:
        if dry_run or deck_name in self._created_decks:
            return
        self.invoke("createDeck", deck=deck_name)
        self._created_decks.add(deck_name)


def parse_tags_value(raw: str) -> List[str]:
    """Parse tags from `[a, b]`, `a, b`, or `a b`."""
    cleaned = raw.strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    parts = re.split(r"[\s,]+", cleaned)
    seen: set[str] = set()
    result: List[str] = []
    for part in parts:
        tag = part.strip().strip("'\"")
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Extract optional leading YAML-like frontmatter delimited by `---`."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text

    end_idx: Optional[int] = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    meta: Dict[str, Any] = {}
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip().lower()
        if "#" in val and "[" not in val:
            val = val.split("#", 1)[0]
        elif "#" in val and "]" in val:
            after_bracket = val.split("]", 1)[1]
            if "#" in after_bracket:
                val = val[: val.index("]") + 1]
        val = val.strip().strip("'\"")
        if key == "tags":
            meta["tags"] = parse_tags_value(val)
        else:
            meta[key] = val

    body = "".join(lines[end_idx + 1 :])
    return meta, body


def split_card_blocks(body: str) -> List[str]:
    """Split markdown body on standalone `---` lines outside fenced code blocks."""
    blocks: List[str] = []
    current: List[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in body.splitlines(keepends=True):
        stripped = line.strip()
        fence_match = FENCE_OPEN_RE.match(line)
        if not in_fence:
            if fence_match:
                marker = fence_match.group(1)
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif stripped == "---":
                chunk = "".join(current)
                if chunk.strip():
                    blocks.append(chunk)
                current = []
                continue
        else:
            if stripped.startswith(fence_char * fence_len) and stripped == fence_char * len(stripped):
                in_fence = False
                fence_char = ""
                fence_len = 0

        current.append(line)

    tail = "".join(current)
    if tail.strip():
        blocks.append(tail)
    return blocks


def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> CardBlock:
    """Parse directives and metadata from a single card block."""
    deck = str(defaults.get("deck") or "Default")
    tags = list(defaults.get("tags") or [])
    status = str(defaults.get("status") or "approved").lower()
    model: Optional[str] = defaults.get("model")
    audio: Optional[str] = defaults.get("audio")
    source: Optional[str] = defaults.get("source")
    external_id: Optional[str] = None
    anki_id: Optional[int] = None
    anki_hash: Optional[str] = None
    anki_mod: Optional[int] = None
    occlusions: Optional[str] = None

    for match in DIRECTIVE_RE.finditer(raw_block):
        key = match.group(1).lower()
        val = match.group(2).strip()
        if key == "anki-id":
            try:
                anki_id = int(val)
            except ValueError:
                pass
        elif key == "anki-hash" and val:
            anki_hash = val
        elif key == "anki-mod":
            try:
                anki_mod = int(val)
            except ValueError:
                pass
        elif key == "occlusions" and val:
            occlusions = val
        elif key == "deck" and val:
            deck = val
        elif key == "tags":
            for t in parse_tags_value(val):
                if t not in tags:
                    tags.append(t)
        elif key == "status" and val:
            status = val.lower()
        elif key == "model" and val:
            model = val
        elif key == "audio" and val:
            audio = val
        elif key == "source" and val:
            source = val
        elif key == "external-id" and val:
            external_id = val

    body_clean = DIRECTIVE_RE.sub("", raw_block).strip()
    return CardBlock(
        index=index,
        raw_text=raw_block,
        anki_id=anki_id,
        anki_hash=anki_hash,
        anki_mod=anki_mod,
        occlusions=occlusions,
        deck=deck,
        tags=tags,
        status=status,
        model=model,
        audio=audio,
        source=source,
        external_id=external_id,
        body=body_clean,
    )


def resolve_local_media(
    ref: str,
    md_dir: Path,
    client: Optional[AnkiConnectClient],
    dry_run: bool,
) -> str:
    """Resolve and optionally upload a local image reference via AnkiConnect storeMediaFile."""
    ref_clean = ref.strip().split("|", 1)[0].strip()
    if re.match(r"^(https?|data):", ref_clean, re.IGNORECASE):
        return ref_clean

    candidates = [
        (md_dir / ref_clean),
        (md_dir / "attachments" / ref_clean),
        (md_dir / "assets" / ref_clean),
        Path(ref_clean).expanduser(),
    ]
    found: Optional[Path] = None
    for cand in candidates:
        if cand.is_file():
            found = cand.resolve()
            break

    if found is None:
        return os.path.basename(ref_clean)

    data = found.read_bytes()
    digest = hashlib.sha1(data).hexdigest()[:8]
    safe_name = f"omarchy_{digest}_{found.name}"

    if not dry_run and client is not None:
        b64 = base64.b64encode(data).decode("ascii")
        client.invoke("storeMediaFile", filename=safe_name, data=b64)

    return safe_name


def md_to_anki_html(
    text: str,
    md_dir: Path,
    client: Optional[AnkiConnectClient],
    dry_run: bool,
) -> str:
    """Convert Markdown subset to Anki-safe HTML while protecting code, MathJax, and Cloze."""
    if not text.strip():
        return ""

    tokens: Dict[str, str] = {}

    def stash(html_fragment: str) -> str:
        key = f"\x00ANKITOKEN{len(tokens)}\x00"
        tokens[key] = html_fragment
        return key

    work = text.strip()

    def repl_fence(m: re.Match[str]) -> str:
        lang = m.group(1).strip()
        code = html.escape(m.group(2))
        cls = f' class="language-{html.escape(lang)}"' if lang else ""
        return stash(f"<pre><code{cls}>{code}</code></pre>")

    work = re.sub(r"```([^\n]*)\n(.*?)```", repl_fence, work, flags=re.DOTALL)

    def repl_display_math(m: re.Match[str]) -> str:
        return stash(f"\\[{m.group(1).strip()}\\]")

    work = re.sub(r"\$\$(.+?)\$\$", repl_display_math, work, flags=re.DOTALL)

    def repl_inline_math(m: re.Match[str]) -> str:
        return stash(f"\\({m.group(1)}\\)")

    work = re.sub(r"(?<!\\)\$([^\n$]+?)(?<!\\)\$", repl_inline_math, work)

    def repl_inline_code(m: re.Match[str]) -> str:
        return stash(f"<code>{html.escape(m.group(1))}</code>")

    work = re.sub(r"`([^`\n]+?)`", repl_inline_code, work)

    def repl_obsidian_img(m: re.Match[str]) -> str:
        target = resolve_local_media(m.group(1), md_dir, client, dry_run)
        return stash(f'<img src="{html.escape(target)}">')

    work = re.sub(r"!\[\[([^\]]+)\]\]", repl_obsidian_img, work)

    def repl_md_img(m: re.Match[str]) -> str:
        alt = html.escape(m.group(1))
        target = resolve_local_media(m.group(2), md_dir, client, dry_run)
        return stash(f'<img src="{html.escape(target)}" alt="{alt}">')

    work = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_md_img, work)

    work = re.sub(r"\{\{c\d+::", lambda m: stash(m.group(0)), work)
    work = work.replace("}}", stash("}}"))

    work = work.replace("<br>", stash("<br>")).replace("<br/>", stash("<br>"))
    work = html.escape(work)

    work = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
        work,
    )

    work = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", work)
    work = re.sub(r"__(.+?)__", r"<b>\1</b>", work)
    work = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", work)
    work = re.sub(r"(?<![\w])_(?!\s)([^_\n]+?)(?<!\s)_(?![\w])", r"<i>\1</i>", work)

    out_lines: List[str] = []
    list_mode: Optional[str] = None
    in_blockquote = False

    def close_list() -> None:
        nonlocal list_mode
        if list_mode:
            out_lines.append(f"</{list_mode}>")
            list_mode = None

    def close_blockquote() -> None:
        nonlocal in_blockquote
        if in_blockquote:
            out_lines.append("</blockquote>")
            in_blockquote = False

    for raw_line in work.splitlines():
        ul_match = re.match(r"^\s*[-*]\s+(.*)$", raw_line)
        ol_match = re.match(r"^\s*\d+\.\s+(.*)$", raw_line)
        bq_match = re.match(r"^\s*&gt;\s?(.*)$", raw_line)
        if ul_match:
            close_blockquote()
            if list_mode != "ul":
                close_list()
                out_lines.append("<ul>")
                list_mode = "ul"
            out_lines.append(f"<li>{ul_match.group(1)}</li>")
        elif ol_match:
            close_blockquote()
            if list_mode != "ol":
                close_list()
                out_lines.append("<ol>")
                list_mode = "ol"
            out_lines.append(f"<li>{ol_match.group(1)}</li>")
        elif bq_match:
            close_list()
            if not in_blockquote:
                out_lines.append("<blockquote>")
                in_blockquote = True
            bq_text = bq_match.group(1)
            if bq_text.strip():
                out_lines.append(bq_text + "<br>")
        else:
            close_list()
            close_blockquote()
            if raw_line.strip() == "":
                out_lines.append("<br>")
            else:
                out_lines.append(raw_line + "<br>")

    close_list()
    close_blockquote()
    rendered = "\n".join(out_lines)
    rendered = re.sub(r"(<br>\s*)+$", "", rendered).strip()

    for _ in range(3):
        changed = False
        for key, val in tokens.items():
            if key in rendered:
                rendered = rendered.replace(key, val)
                changed = True
        if not changed:
            break

    return rendered


def extract_fields(
    card: CardBlock,
    md_dir: Path,
    client: Optional[AnkiConnectClient],
    dry_run: bool,
) -> Tuple[str, Dict[str, str]]:
    """Determine note model (Basic, Cloze, or custom) and render Anki fields."""
    body = card.body.strip()

    if card.model and card.model.lower() not in ("basic", "cloze"):
        field_matches = list(re.finditer(r"(?m)^([A-Za-z][A-Za-z0-9 _-]{0,30}):\s*", body))
        if not field_matches:
            raise ValueError(
                f"Card #{card.index + 1} (model '{card.model}') has no 'FieldName:' headers."
            )
        fields: Dict[str, str] = {}
        for i, m in enumerate(field_matches):
            fname = m.group(1).strip()
            start = m.end()
            end = field_matches[i + 1].start() if i + 1 < len(field_matches) else len(body)
            fields[fname] = md_to_anki_html(body[start:end].strip(), md_dir, client, dry_run)
        if card.occlusions:
            # Image Occlusion shapes are raw JSON — must bypass HTML escaping
            fields["Occlusion"] = card.occlusions
        return card.model, fields

    is_cloze = (
        (card.model and card.model.lower() == "cloze")
        or (not card.model and bool(CLOZE_RE.search(body)))
    )

    if is_cloze:
        extra_match = re.search(r"(?m)^Extra:\s*", body)
        if extra_match:
            text_part = body[: extra_match.start()].strip()
            extra_part = body[extra_match.end() :].strip()
        else:
            text_part = body
            extra_part = ""
        return "Cloze", {
            "Text": md_to_anki_html(text_part, md_dir, client, dry_run),
            "Extra": md_to_anki_html(extra_part, md_dir, client, dry_run),
        }

    q_match = re.search(r"(?m)^Q:\s*", body)
    a_match = re.search(r"(?m)^A:\s*", body)
    if q_match and a_match and a_match.start() > q_match.start():
        front_raw = body[q_match.end() : a_match.start()].strip()
        back_raw = body[a_match.end() :].strip()
    elif a_match:
        front_raw = body[: a_match.start()].strip()
        back_raw = body[a_match.end() :].strip()
    else:
        raise ValueError(
            f"Card #{card.index + 1} is not Cloze and is missing 'Q:' / 'A:' markers."
        )

    extra_match = re.search(r"(?m)^Extra:\s*", back_raw)
    if extra_match:
        back_main = back_raw[: extra_match.start()].strip()
        back_extra = back_raw[extra_match.end() :].strip()
        back_html = md_to_anki_html(back_main, md_dir, client, dry_run)
        if back_extra:
            back_html += (
                '<hr><div class="anki-extra">'
                + md_to_anki_html(back_extra, md_dir, client, dry_run)
                + "</div>"
            )
    else:
        back_html = md_to_anki_html(back_raw, md_dir, client, dry_run)
    return "Basic", {
        "Front": md_to_anki_html(front_raw, md_dir, client, dry_run),
        "Back": back_html,
    }


def html_to_plain_speech(raw_html: str) -> str:
    """Strip HTML, cloze markers, tags, and leading [context anchors] for TTS."""
    text = re.sub(r"\{\{c\d+::(.*?)(?:::[^}]*)?\}\}", r"\1", raw_html, flags=re.DOTALL)
    text = re.sub(r"\[sound:[^\]]+\]", "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    # Drop a leading "[domain / anchor]" context tag so TTS never speaks the
    # English anchor (e.g. "[zh-TW / Greetings] 你好" -> "你好").
    text = re.sub(r"^\s*\[[^\]]*\]\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _find_piper_model(lang_base: str) -> Optional[Path]:
    """Locate a piper voice model for a language (e.g. he -> hebrew/nakdimon.onnx)."""
    dir_name = PIPER_LANG_DIR_NAMES.get(lang_base, lang_base)
    for root in PIPER_MODEL_DIRS:
        lang_dir = root / dir_name
        if lang_dir.is_dir():
            models = sorted(lang_dir.glob("*.onnx"))
            if models:
                return models[0]
    return None


def _synthesize_offline_tts(
    lang_base: str,
    speech_text: str,
    fields: Dict[str, str],
    target_field: str,
    client: Optional["AnkiConnectClient"],
    dry_run: bool,
) -> None:
    """Synthesize speech for non-Kokoro languages via piper (preferred) or espeak-ng.

    Uploads the audio with `storeMediaFile` and attaches `[sound:...]` to the
    target field — identical end state to the Kokoro path.
    """
    digest = hashlib.sha1(f"{lang_base}:{speech_text}".encode("utf-8")).hexdigest()[:10]
    filename = f"tts_{lang_base}_{digest}.wav"
    if dry_run:
        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()
        return

    piper_model = _find_piper_model(lang_base)
    espeak = shutil.which(ESPEAK_NG_BIN)
    piper_bin = PIPER_BIN if PIPER_BIN.is_file() else shutil.which("piper")

    with tempfile.TemporaryDirectory(prefix="anki_tts_") as tmpdir:
        out_wav = Path(tmpdir) / filename
        proc: Optional[subprocess.CompletedProcess] = None
        if piper_model is not None and piper_bin:
            try:
                proc = subprocess.run(
                    [str(piper_bin), "--model", str(piper_model), "--output_file", str(out_wav)],
                    input=speech_text.encode("utf-8"),
                    capture_output=True,
                    timeout=60,
                )
            except (subprocess.TimeoutExpired, OSError):
                proc = None  # fall through to espeak-ng
        if (proc is None or proc.returncode != 0 or not out_wav.is_file()) and espeak:
            try:
                proc = subprocess.run(
                    [espeak, "-v", lang_base, "-w", str(out_wav), "--", speech_text],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            except (subprocess.TimeoutExpired, OSError) as exc:
                print(f"[WARN] espeak-ng failed to run: {exc}", file=sys.stderr)
                proc = None
        if proc is None or proc.returncode != 0 or not out_wav.is_file():
            print(
                f"[WARN] offline TTS failed for '{speech_text[:30]}' ({lang_base}); "
                "no piper model or espeak-ng available — card left text-only.",
                file=sys.stderr,
            )
            return
        if client is not None:
            b64 = base64.b64encode(out_wav.read_bytes()).decode("ascii")
            client.invoke("storeMediaFile", filename=filename, data=b64)
        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()



def maybe_generate_kokoro_audio(
    audio_directive: str,
    model_name: str,
    fields: Dict[str, str],
    client: Optional[AnkiConnectClient],
    dry_run: bool,
    kokoro_bin: Optional[Path] = None,
) -> None:
    """Synthesize offline audio via kokoro-tts and attach [sound:...] to target field."""
    # Optional explicit speech payload: `<!-- audio: back zh | 你好 -->` speaks
    # exactly the payload (target-language only) instead of the whole field, so
    # English glosses/notes on the back are never fed to a zh/ja/he TTS voice.
    payload: Optional[str] = None
    if "|" in audio_directive:
        audio_directive, raw_payload = audio_directive.split("|", 1)
        payload = raw_payload.strip() or None
    parts = audio_directive.strip().split()
    if not parts:
        return
    target_key_raw = parts[0].lower()
    lang_key = parts[1].lower() if len(parts) > 1 else "en-us"
    lang_code, default_voice = KOKORO_LANG_DEFAULTS.get(lang_key, (lang_key, "af_heart"))
    voice = parts[2] if len(parts) > 2 else default_voice

    target_field: Optional[str] = None
    for k in fields:
        if k.lower() == target_key_raw:
            target_field = k
            break
    if target_field is None:
        if target_key_raw == "front" and "Text" in fields:
            target_field = "Text"
        elif target_key_raw == "back" and "Extra" in fields:
            target_field = "Extra"
        elif fields:
            target_field = next(iter(fields))
    if not target_field:
        return

    speech_text = payload if payload else html_to_plain_speech(fields[target_field])
    if not speech_text:
        return

    if lang_key not in KOKORO_LANG_DEFAULTS:
        # Kokoro has no voice for this language (e.g. Hebrew). NOTE: Anki's
        # {{tts lang:Field}} is card-TEMPLATE syntax — inside a field value it
        # renders literally with zero audio — so we synthesize offline instead:
        # piper voice model if available, else espeak-ng. Payload (after `|`)
        # is honored so English glosses are never spoken.
        base_lang = lang_key.split("-")[0].split("_")[0]
        _synthesize_offline_tts(
            base_lang, speech_text, fields, target_field, client, dry_run
        )
        return

    digest = hashlib.sha1(f"{lang_code}:{voice}:{speech_text}".encode("utf-8")).hexdigest()[:10]
    filename = f"kokoro_{lang_code}_{digest}.mp3"

    if dry_run:
        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()
        return

    exe = str(kokoro_bin) if kokoro_bin else (shutil.which("kokoro-tts") or str(KOKORO_BIN))
    if not os.path.isfile(exe):
        print(f"[WARN] kokoro-tts not found at {exe}; skipping audio.", file=sys.stderr)
        return

    with tempfile.TemporaryDirectory(prefix="anki_kokoro_") as tmpdir:
        in_txt = Path(tmpdir) / "input.txt"
        out_mp3 = Path(tmpdir) / filename
        in_txt.write_text(speech_text, encoding="utf-8")
        cmd = [
            exe,
            str(in_txt),
            str(out_mp3),
            "--format",
            "mp3",
            "--lang",
            lang_code,
            "--voice",
            voice,
        ]
        if KOKORO_MODEL.is_file() and KOKORO_VOICES.is_file():
            cmd.extend(["--model", str(KOKORO_MODEL), "--voices", str(KOKORO_VOICES)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not out_mp3.is_file():
            print(
                f"[WARN] kokoro-tts failed for '{speech_text[:30]}': {proc.stderr.strip()}",
                file=sys.stderr,
            )
            return
        if client is not None:
            b64 = base64.b64encode(out_mp3.read_bytes()).decode("ascii")
            client.invoke("storeMediaFile", filename=filename, data=b64)
        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()


def resolve_obsidian_source(card_source: Optional[str], file_path: Path) -> Optional[Tuple[str, str]]:
    """Return (vault_name, rel_file_path) if source is known or file is inside ~/Documents/Knowledge/Vaults."""
    if card_source:
        cleaned = card_source.strip().lstrip("/")
        if "/" in cleaned:
            vault, rel = cleaned.split("/", 1)
            return vault, rel
    try:
        rel_to_vaults = file_path.resolve().relative_to(VAULTS_ROOT.resolve())
        parts = rel_to_vaults.parts
        if len(parts) >= 2:
            return parts[0], "/".join(parts[1:])
    except ValueError:
        pass
    return None


def append_obsidian_backlink(
    model_name: str,
    fields: Dict[str, str],
    vault_name: str,
    rel_file: str,
) -> None:
    """Append an obsidian://open deep link to Back/Extra (or last field)."""
    target_field = None
    if model_name == "Basic" and "Back" in fields:
        target_field = "Back"
    elif model_name == "Cloze" and "Extra" in fields:
        target_field = "Extra"
    elif fields:
        target_field = list(fields.keys())[-1]
    if not target_field:
        return

    vault_q = urllib.parse.quote(vault_name, safe="")
    file_q = urllib.parse.quote(rel_file, safe="")
    label = html.escape(Path(rel_file).name)
    link_html = (
        '<div class="anki-source" style="font-size:0.75em;opacity:0.6;margin-top:8px;">'
        f'<a href="obsidian://open?vault={vault_q}&file={file_q}">Source: {label}</a>'
        "</div>"
    )
    existing = fields[target_field].strip()
    fields[target_field] = f"{existing}\n{link_html}".strip() if existing else link_html


def compute_card_hash(
    deck: str,
    model_name: str,
    fields: Dict[str, str],
    tags: List[str],
    audio: Optional[str],
    status: Optional[str] = None,
) -> str:
    payload = json.dumps(
        {
            "deck": deck,
            "model": model_name,
            "fields": fields,
            "tags": sorted(tags),
            "audio": audio or "",
            # REV-006: status is part of the hash — flipping suspend<->approved
            # must not be skipped as "unchanged"
            "status": status or "",
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:10]


def upsert_directive(raw_block: str, name: str, value: str) -> str:
    """Insert or update a single HTML comment directive at the top of a card block."""
    directive = f"<!-- {name}: {value} -->"
    pattern = re.compile(rf"<!--\s*{re.escape(name)}\s*:.*?-->", re.IGNORECASE)
    matches = list(pattern.finditer(raw_block))
    if matches:
        # REV-004: replace the first occurrence and drop any later duplicates
        # (previously duplicates trailed the block forever)
        first = matches[0]
        tail = pattern.sub("", raw_block[first.end():])
        return raw_block[: first.start()] + directive + tail
    leading_ws = raw_block[: len(raw_block) - len(raw_block.lstrip("\n"))]
    rest = raw_block.lstrip("\n")
    return f"{leading_ws}{directive}\n{rest}"


def mark_block_deleted(raw_block: str) -> str:
    """Strip anki-id/anki-hash/anki-mod and rewrite status: delete -> status: deleted."""
    out = re.sub(r"<!--\s*anki-id\s*:.*?-->\n?", "", raw_block, flags=re.IGNORECASE)
    out = re.sub(r"<!--\s*anki-hash\s*:.*?-->\n?", "", out, flags=re.IGNORECASE)
    out = re.sub(r"<!--\s*anki-mod\s*:.*?-->\n?", "", out, flags=re.IGNORECASE)
    out = re.sub(
        r"<!--\s*status\s*:\s*delete\s*-->",
        "<!-- status: deleted -->",
        out,
        flags=re.IGNORECASE,
    )
    # N4 (round-8): the delete status may come from FILE frontmatter (no
    # per-block directive to rewrite) — upsert the tombstone regardless, so
    # the next sync sees `deleted` instead of re-attempting the delete.
    return upsert_directive(out, "status", "deleted")


def sync_note_tags(client: AnkiConnectClient, note_id: int, target_tags: List[str]) -> None:
    """Update tags on an existing Anki note."""
    try:
        client.invoke("updateNoteTags", note=note_id, tags=target_tags)
        return
    except AnkiConnectError:
        pass

    info = client.invoke("notesInfo", notes=[note_id])
    if not info or not isinstance(info, list) or not info[0]:
        return
    current_tags = set(info[0].get("tags") or [])
    desired = set(target_tags)
    to_add = sorted(desired - current_tags)
    to_remove = sorted(current_tags - desired)
    if to_add:
        client.invoke("addTags", notes=[note_id], tags=" ".join(to_add))
    if to_remove:
        client.invoke("removeTags", notes=[note_id], tags=" ".join(to_remove))


def suspend_note_cards(client: AnkiConnectClient, note_id: int) -> None:
    """Suspend all cards belonging to a note ID."""
    card_ids = client.invoke("findCards", query=f"nid:{note_id}")
    if card_ids:
        client.invoke("suspend", cards=card_ids)


def unsuspend_note_cards(client: AnkiConnectClient, note_id: int) -> None:
    """REV-006: un-suspend all cards of a note (approved cards must not stay suspended)."""
    card_ids = client.invoke("findCards", query=f"nid:{note_id}")
    if card_ids:
        client.invoke("unsuspend", cards=card_ids)


def _note_mod(client: AnkiConnectClient, note_id: int) -> Optional[int]:
    """Best-effort fetch of a note's `mod` timestamp (used for anki-mod directives)."""
    try:
        info = client.invoke("notesInfo", notes=[note_id])
    except AnkiConnectError:
        return None
    if info and isinstance(info, list) and info[0]:
        mod = info[0].get("mod")
        if mod is not None:
            return int(mod)
    return None


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically overwrite a file via temporary sibling + os.replace."""
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def sync_file(
    file_path: Path,
    client: Optional[AnkiConnectClient],
    push_drafts_suspended: bool = False,
    dry_run: bool = False,
    recreate_missing: bool = False,
    force_update: bool = False,
    no_audio: bool = False,
    no_backlinks: bool = False,
    delete_superseded: bool = False,
    auto_approve: bool = False,
) -> Dict[str, int]:
    """Parse and sync a single `.cards.md` file with AnkiConnect."""
    stats = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "deleted": 0,
        "skipped_draft": 0,
        "errors": 0,
    }
    raw_content = file_path.read_text(encoding="utf-8")
    meta, body = parse_frontmatter(raw_content)

    fm_prefix = ""
    if meta:
        lines = raw_content.splitlines(keepends=True)
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                fm_prefix = "".join(lines[: idx + 1])
                break

    raw_blocks = split_card_blocks(body)
    updated_blocks: List[str] = []
    file_modified = False
    md_dir = file_path.parent
    superseded_nids: set[int] = set()

    # F4 (REV-007): the try/except moved INSIDE the loop — one bad block must
    # not abort the remaining blocks; AnkiConnect (connectivity) errors are
    # flushed and re-raised so main() still reports [FATAL] and exits 2.
    def _flush() -> None:
        """Write processed blocks (+ untouched remainder) iff the file changed."""
        if file_modified and not dry_run:
            if len(updated_blocks) < len(raw_blocks):
                updated_blocks.extend(raw_blocks[len(updated_blocks):])
            joined = "\n---\n".join(b.strip("\n") for b in updated_blocks)
            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
            atomic_write_text(file_path, new_content)

    for idx, raw_block in enumerate(raw_blocks):
        try:
                card = parse_card_block(raw_block, idx, meta)
                effective_status = card.status
                orig_block = raw_block  # F5 (round-8): error paths restore the draft
                if auto_approve and effective_status == "draft":
                    # audit#2: persist the approval — the note is pushed ACTIVE;
                    # leaving `status: draft` on disk desyncs every later hash
                    # (sync_md and pull both re-derive draft + ai-draft → false
                    # md_changed). The block is rewritten below either way.
                    raw_block = upsert_directive(raw_block, "status", "approved")
                    if raw_block != orig_block:
                        file_modified = True  # flush the approval even on the unchanged path
                    card = parse_card_block(raw_block, idx, meta)
                    effective_status = "approved"

                if effective_status == "deleted":
                    updated_blocks.append(raw_block)
                    continue

                if effective_status == "delete":
                    if card.anki_id is None:
                        updated_blocks.append(mark_block_deleted(raw_block) if not dry_run else raw_block)
                        if not dry_run:
                            file_modified = True
                        stats["deleted"] += 1
                        continue
                    if dry_run:
                        print(f"[DRY-RUN DELETE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
                        stats["deleted"] += 1
                        updated_blocks.append(raw_block)
                        continue
                    assert client is not None
                    client.invoke("deleteNotes", notes=[card.anki_id])
                    updated_blocks.append(mark_block_deleted(raw_block))
                    file_modified = True
                    stats["deleted"] += 1
                    print(f"[DELETED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
                    continue

                if effective_status == "draft" and not push_drafts_suspended:
                    stats["skipped_draft"] += 1
                    updated_blocks.append(raw_block)
                    continue

                should_suspend = (effective_status == "suspend") or (
                    effective_status == "draft" and push_drafts_suspended
                )
                effective_tags = list(card.tags)
                if effective_status == "draft" and push_drafts_suspended and "ai-draft" not in effective_tags:
                    effective_tags.append("ai-draft")

                if delete_superseded and effective_status != "draft":
                    for m_rep in re.finditer(r"<!--\s*replaces-nid\s*:\s*(\d+)\s*-->", raw_block, re.IGNORECASE):
                        superseded_nids.add(int(m_rep.group(1)))
                    for t in effective_tags:
                        m_src = re.match(r"^source-nid-(\d+)$", t)
                        if m_src:
                            superseded_nids.add(int(m_src.group(1)))

                try:
                    model_name, fields = extract_fields(card, md_dir, client, dry_run)
                except ValueError as exc:
                    print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
                    stats["errors"] += 1
                    updated_blocks.append(orig_block)  # F5: never persist a phantom approval
                    continue

                if not no_backlinks:
                    src_info = resolve_obsidian_source(card.source, file_path)
                    if src_info is not None:
                        append_obsidian_backlink(model_name, fields, src_info[0], src_info[1])

                card_hash = compute_card_hash(card.deck, model_name, fields, effective_tags, card.audio,
                                              status=effective_status)  # REV-006

                if card.anki_id is not None and card.anki_hash == card_hash and not force_update:
                    stats["unchanged"] += 1
                    updated_blocks.append(raw_block)
                    continue

                if card.audio and not no_audio:
                    maybe_generate_kokoro_audio(card.audio, model_name, fields, client, dry_run)

                if card.anki_id is None:
                    if dry_run:
                        print(
                            f"[DRY-RUN CREATE] {file_path.name} #{idx + 1} -> deck='{card.deck}' "
                            f"model='{model_name}' tags={effective_tags}"
                        )
                        stats["created"] += 1
                        updated_blocks.append(raw_block)
                    else:
                        assert client is not None
                        client.ensure_deck(card.deck, dry_run=False)
                        try:
                            note_id = client.invoke(
                                "addNote",
                                note={
                                    "deckName": card.deck,
                                    "modelName": model_name,
                                    "fields": fields,
                                    "options": {"allowDuplicate": False},
                                    "tags": effective_tags,
                                },
                            )
                        except AnkiConnectError as exc:
                            # REV-004: keep going; the file is still flushed below with prior anki-ids intact
                            print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
                            stats["errors"] += 1
                            updated_blocks.append(orig_block)  # F5: never persist a phantom approval
                            continue
                        # F4(c): stamp the created id and append IMMEDIATELY — a later
                        # suspend/mod failure must not orphan the created note (the
                        # outer handlers only append when the slot is still empty, so
                        # this stamped block is what gets flushed to disk)
                        new_block = upsert_directive(raw_block, "anki-id", str(int(note_id)))
                        if len(updated_blocks) < idx + 1:
                            updated_blocks.append(new_block)
                        else:
                            updated_blocks[idx] = new_block
                        file_modified = True
                        if should_suspend:
                            suspend_note_cards(client, int(note_id))
                        new_block = upsert_directive(new_block, "anki-hash", card_hash)
                        mod_val = _note_mod(client, int(note_id))
                        if mod_val is not None:
                            new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
                        updated_blocks[idx] = new_block
                        stats["created"] += 1
                        print(f"[CREATED] {file_path.name} #{idx + 1} -> anki-id={note_id} ({card.deck})")
                else:
                    if dry_run:
                        print(
                            f"[DRY-RUN UPDATE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id} "
                            f"tags={effective_tags}"
                        )
                        stats["updated"] += 1
                        updated_blocks.append(raw_block)
                    else:
                        assert client is not None
                        try:
                            info = client.invoke("notesInfo", notes=[card.anki_id])
                            exists = bool(
                                info and isinstance(info, list) and info[0] and info[0].get("noteId")
                            )
                            if not exists:
                                raise AnkiConnectError(f"Note ID {card.anki_id} does not exist in Anki")
                            client.invoke(
                                "updateNoteFields",
                                note={"id": card.anki_id, "fields": fields},
                            )
                            sync_note_tags(client, card.anki_id, effective_tags)
                            # REV-004: honor <!-- deck: ... --> changes on existing notes
                            _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
                            if _cids:
                                _cinfo = client.invoke("cardsInfo", cards=_cids) or []
                                _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
                                if _cur_deck and _cur_deck != card.deck:
                                    client.ensure_deck(card.deck, dry_run=False)
                                    client.invoke("changeDeck", cards=_cids, deck=card.deck)
                                    print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
                            if should_suspend:
                                suspend_note_cards(client, card.anki_id)
                            else:
                                # REV-006: a card previously pushed suspended must be
                                # unsuspended once approved
                                unsuspend_note_cards(client, card.anki_id)
                            new_block = upsert_directive(raw_block, "anki-hash", card_hash)
                            # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
                            # else the next spool-pull falsely flags anki_changed/conflict
                            mod_val = _note_mod(client, card.anki_id)
                            if mod_val is not None:
                                new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
                            if new_block != raw_block:
                                file_modified = True
                            updated_blocks.append(new_block)
                            stats["updated"] += 1
                            print(f"[UPDATED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
                        except AnkiConnectError as exc:
                            if recreate_missing and "does not exist" in str(exc):
                                client.ensure_deck(card.deck, dry_run=False)
                                new_id = client.invoke(
                                    "addNote",
                                    note={
                                        "deckName": card.deck,
                                        "modelName": model_name,
                                        "fields": fields,
                                        "options": {"allowDuplicate": False},
                                        "tags": effective_tags,
                                    },
                                )
                                # F2 (round-8): stamp + append IMMEDIATELY after addNote —
                                # a later suspend/mod failure must not orphan the recreated
                                # note (same window REV-007 closed for the create branch).
                                # No unsuspend needed: a brand-new note's cards are never
                                # suspended (the old unsuspend call was a no-op at best).
                                new_block = upsert_directive(raw_block, "anki-id", str(int(new_id)))
                                if len(updated_blocks) < idx + 1:
                                    updated_blocks.append(new_block)
                                else:
                                    updated_blocks[idx] = new_block
                                file_modified = True
                                if should_suspend:
                                    suspend_note_cards(client, int(new_id))
                                new_block = upsert_directive(new_block, "anki-hash", card_hash)
                                mod_val = _note_mod(client, int(new_id))
                                if mod_val is not None:
                                    new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
                                updated_blocks[idx] = new_block
                                stats["created"] += 1
                                print(
                                    f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
                                )
                            else:
                                print(
                                    f"[ERROR] {file_path.name} #{idx + 1} (anki-id={card.anki_id}): {exc}. "
                                    "Tip: pass --recreate-missing to re-add deleted notes.",
                                    file=sys.stderr,
                                )
                                stats["errors"] += 1
                                # REV-009 (F8): raw_block may have been rewritten to
                                # `status: approved` by --auto-approve; a failed block must
                                # keep its original draft status (never a phantom approval).
                                updated_blocks.append(orig_block)

        except AnkiConnectError as exc:
            # F4: flush what we have (created anki-ids survive), then
            # re-raise so main()'s [FATAL] exit-2 still works
            if len(updated_blocks) < idx + 1:
                updated_blocks.append(orig_block)  # F5: never persist a phantom approval
            stats["errors"] += 1
            _flush()
            raise
        except Exception as exc:  # REV-006/007: isolate one bad block
            print(f"[ERROR] {file_path.name} block: {type(exc).__name__}: {exc}", file=sys.stderr)
            stats["errors"] += 1
            if len(updated_blocks) < idx + 1:  # N3: never double-append
                updated_blocks.append(orig_block)  # F5: never persist a phantom approval

    _flush()  # normal path (the AnkiConnectError branch flushes itself, then raises)



    if delete_superseded and superseded_nids:
        if stats.get("errors", 0) > 0:
            # REV-004: never delete a superseded note when any replacement in this file failed
            print(f"[SKIP DELETE SUPERSEDED] {len(superseded_nids)} old note(s) kept — this file had sync errors",
                  file=sys.stderr)
        else:
            sorted_nids = sorted(superseded_nids)
            if dry_run:
                print(f"[DRY-RUN DELETE SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")
            elif client is not None:
                client.invoke("deleteNotes", notes=sorted_nids)
                stats["deleted"] += len(sorted_nids)
                print(f"[DELETED SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")

    return stats


def collect_target_files(paths: List[str], scan: "VaultScan | None" = None) -> List[Path]:
    """Expand files and directories into a sorted list of `.cards.md` paths.

    FUT-020: pass a `VaultScan` to reuse one directory walk across lint, drafts and the
    doctor checks; without one the behaviour (and the WARN on a missing path) is unchanged.
    """
    if scan is not None:
        return scan.files()
    targets: List[Path] = []
    for p_str in paths:
        p = Path(p_str).expanduser().resolve()
        if p.is_file():
            targets.append(p)
        elif p.is_dir():
            targets.extend(sorted(p.rglob("*.cards.md")))
        else:
            print(f"[WARN] Path not found: {p_str}", file=sys.stderr)
    return targets


DEFAULT_SCAN_ROOTS = [
    str(Path.home() / "Documents" / "Knowledge" / "Flashcards"),
    str(Path.home() / "Documents" / "Knowledge" / "Vaults"),
]


def pick_files_fzf(files: List[Path]) -> List[Path]:
    """Let user multi-select .cards.md files with fzf + bat preview."""
    if not shutil.which("fzf"):
        print("Error: 'fzf' is required for --pick.", file=sys.stderr)
        return []
    proc = subprocess.run(
        [
            "fzf",
            "-m",
            "--header=Tab: multi-select | Enter: sync selected",
            "--preview",
            "bat --color=always --style=plain --language=markdown {} 2>/dev/null || cat {}",
            "--preview-window=right:55%:wrap",
        ],
        input="\n".join(str(f) for f in files),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []
    return [Path(line.strip()) for line in proc.stdout.splitlines() if line.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-sync-md",
        description="Bidirectional Markdown (.cards.md) <-> AnkiConnect sync tool.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        default=DEFAULT_SCAN_ROOTS,
        help="Files or directories to sync (default: Flashcards + Vaults).",
    )
    parser.add_argument(
        "--pick",
        action="store_true",
        help="Interactively select which .cards.md files to sync using fzf.",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_ANKICONNECT_URL,
        help=f"AnkiConnect HTTP endpoint (default: {DEFAULT_ANKICONNECT_URL}).",
    )
    parser.add_argument(
        "--push-drafts-suspended",
        action="store_true",
        help="Also sync cards with `status: draft`, adding tag `ai-draft` and suspending them.",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Treat `status: draft` cards as `approved` and sync them active (no review gate).",
    )
    parser.add_argument(
        "--recreate-missing",
        action="store_true",
        help="Recreate notes in Anki if their `<!-- anki-id: ... -->` no longer exists.",
    )
    parser.add_argument(
        "--force-update",
        action="store_true",
        help="Force AnkiConnect update even when `<!-- anki-hash: ... -->` matches.",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Skip offline Kokoro TTS generation for `<!-- audio: ... -->` directives.",
    )
    parser.add_argument(
        "--no-backlinks",
        action="store_true",
        help="Do not append Obsidian `obsidian://open?...` source backlinks.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without calling mutating AnkiConnect actions or modifying files.",
    )
    parser.add_argument(
        "--delete-superseded",
        action="store_true",
        help="Delete old Anki notes referenced by `<!-- replaces-nid: ... -->` or `source-nid-<id>` tags once approved cards sync.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    files = collect_target_files(args.paths)
    if args.pick and files:
        files = pick_files_fzf(files)
        if not files:
            print("No files selected.")
            return 0
    if not files:
        print("No .cards.md files found.", file=sys.stderr)
        return 1

    client = None if args.dry_run else AnkiConnectClient(url=args.url)
    totals = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "deleted": 0,
        "skipped_draft": 0,
        "errors": 0,
    }

    for fpath in files:
        try:
            res = sync_file(
                fpath,
                client=client,
                push_drafts_suspended=args.push_drafts_suspended,
                dry_run=args.dry_run,
                recreate_missing=args.recreate_missing,
                force_update=args.force_update,
                no_audio=args.no_audio,
                no_backlinks=args.no_backlinks,
                delete_superseded=args.delete_superseded,
                auto_approve=args.auto_approve,
            )
        except AnkiConnectError as exc:
            print(f"[FATAL] {exc}", file=sys.stderr)
            return 2
        for k in totals:
            totals[k] += res[k]

    print(
        f"Sync complete: created={totals['created']} updated={totals['updated']} "
        f"unchanged={totals['unchanged']} deleted={totals['deleted']} "
        f"skipped_draft={totals['skipped_draft']} errors={totals['errors']}"
    )
    return 1 if totals["errors"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
