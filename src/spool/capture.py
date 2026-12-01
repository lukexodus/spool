#!/usr/bin/env python3
"""
anki_capture.py - Agentic flashcard drafter & Hyprland hotkey capture tool.

Pure Python 3 stdlib implementation.
Defaults to Loom Shuttle (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle`) using
your existing web interface profiles at zero API cost, with automatic failover
on transient provider errors (exit codes 10, 11, 12, 15).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Entry-point bootstrap: when run as a symlinked script (~/.local/bin/anki-capture),
# the repo's src/ dir is not on sys.path — add it so `from spool import ...` works.
_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)


DEFAULT_INBOX_PATH = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-inbox.cards.md"
VAULTS_ROOT = Path.home() / "Documents" / "Knowledge" / "Vaults"
SHUTTLE_CHAIN = ("cl-shuttle", "cg-shuttle", "ds-shuttle")
SHUTTLE_TRANSIENT_CODES = {10, 11, 12, 15}

DOMAIN_GUIDANCE: Dict[str, str] = {
    "auto": (
        "Infer the domain from the input. Produce atomic, high-signal flashcards following "
        "SuperMemo's 20 Rules of Formulating Knowledge (minimum information principle, one fact "
        "per card, clear context, no vague prompts)."
    ),
    "tech": (
        "Domain: Computer Science / Software Engineering. Focus on mental models, architectural "
        "trade-offs, failure modes, and key primitives. Leave ephemeral syntax and boilerplate out."
    ),
    "ctf": (
        "Domain: Cybersecurity / CTF. Focus on vulnerability classes, exploitation primitives, "
        "detection/bypass conditions, and diagnostic heuristics ('Given symptom X, what is the vector?')."
    ),
    "cvg": (
        "Domain: Polymath / Cross-Disciplinary (Finance, Economics, Law, Engineering, Systems). "
        "Extract core first-principles mechanisms, causal models, and decision frameworks."
    ),
    "jp": (
        "Domain: Japanese. Front: Japanese word or i+1 sentence with context. "
        "Back: Furigana reading, pitch accent pattern (e.g. [0], [1], [2] or H/L), natural English "
        "meaning, and brief nuance/mnemonic."
    ),
    "he": (
        "Domain: Modern Hebrew (first priority, before Biblical). Front: Unvoweled Modern Hebrew "
        "word or sentence. Back: Full Niqqud (voweled), Shoresh (root), Binyan (if verb), "
        "transliteration, and English meaning."
    ),
    "zh": (
        "Domain: Traditional Mandarin (Taiwan). Front: Traditional Chinese characters only. "
        "Back: Pinyin with tone marks ONLY (NEVER use Bopomofo/Zhuyin), Taiwan usage note if "
        "distinct from Mainland Mandarin, and English meaning."
    ),
    "scripture": (
        "Domain: Scriptures & Theology. Create progressive Cloze deletions or contextual anchor "
        "cards preserving book/chapter/verse references."
    ),
}


def infer_vault_metadata(file_path: Path) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Infer (deck, domain, source) from a file path inside ~/Documents/Knowledge/Vaults."""
    try:
        rel = file_path.resolve().relative_to(VAULTS_ROOT.resolve())
    except ValueError:
        return None, None, None

    parts = rel.parts
    if not parts:
        return None, None, None

    vault = parts[0]
    source_str = f"{vault}/{'/'.join(parts[1:])}" if len(parts) > 1 else vault
    sub = parts[1] if len(parts) > 1 else ""

    if vault == "cvg":
        if sub in ("Business_Management", "Economics", "Finance_Capital_Markets"):
            return "CVG::Business-Econ-Finance", "cvg", source_str
        if sub == "Law_Governance_Risk":
            return "CVG::Law-Governance-Risk", "cvg", source_str
        if sub in ("Energy_Infrastructure_Engineering", "Manufacturing_Engineering"):
            return "CVG::Engineering-Infrastructure", "cvg", source_str
        return "CVG::Sciences-Books", "cvg", source_str

    if vault == "@CA":
        return "Tech::CA-CTF", "ctf", source_str

    if vault == "Luke's Dev":
        return "Tech::Lukes-Dev", "tech", source_str

    if vault == "Luke's":
        return "Scriptures::Reading-Anchors", "scripture", source_str

    return None, None, source_str


def read_clipboard_wayland() -> str:
    """Read primary selection first, then standard clipboard via wl-paste."""
    for args in (["wl-paste", "--primary", "--no-newline"], ["wl-paste", "--no-newline"]):
        try:
            proc = subprocess.run(args, capture_output=True, text=True, timeout=3)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return ""


def run_ocr_capture(ocr_lang: str = "eng") -> str:
    """Capture screen region via grim + slurp and OCR with tesseract."""
    try:
        slurp = subprocess.run(["slurp"], capture_output=True, text=True, timeout=30)
        if slurp.returncode != 0 or not slurp.stdout.strip():
            raise RuntimeError("Region selection cancelled.")
        geom = slurp.stdout.strip()
        grim = subprocess.run(["grim", "-g", geom, "-"], capture_output=True, timeout=10)
        if grim.returncode != 0:
            raise RuntimeError(f"grim failed: {grim.stderr.decode(errors='replace')}")
        tess = subprocess.run(
            ["tesseract", "--dpi", "145", "-l", ocr_lang, "-", "-"],
            input=grim.stdout,
            capture_output=True,
            timeout=20,
        )
        if tess.returncode != 0:
            raise RuntimeError(f"tesseract failed: {tess.stderr.decode(errors='replace')}")
        return tess.stdout.decode("utf-8", errors="replace").strip()
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing OCR dependency: {exc.filename}") from exc


def build_prompt(source_text: str, domain: str, is_document: bool) -> str:
    """Construct the SuperMemo-aligned .cards.md generation prompt."""
    guidance = DOMAIN_GUIDANCE.get(domain, DOMAIN_GUIDANCE["auto"])
    card_count_hint = "4 to 10 high-signal cards" if is_document else "1 to 3 atomic cards"
    return (
        "You are an expert spaced-repetition flashcard synthesizer.\n"
        f"{guidance}\n\n"
        f"Generate {card_count_hint} from the source material below.\n"
        "Output ONLY valid card blocks using this exact Markdown format (NO YAML frontmatter, "
        "NO intro/outro chatter, NO outer code fences):\n"
        "- Separate multiple cards with a line containing exactly `---`\n"
        "- For Q&A cards, use:\n"
        "  Q: <concise question>\n"
        "  A: <concise answer>\n"
        "- For Cloze cards, use `{{c1::...}}` and optional `Extra:` line.\n"
        "- Use `$...$` or `$$...$$` for MathJax if needed.\n\n"
        "SOURCE MATERIAL:\n"
        f"{source_text.strip()}\n"
    )


def strip_outer_code_fence(text: str) -> str:
    """Strip accidental ```markdown ... ``` wrapper and web-UI chrome around LLM output."""
    stripped = text.strip()
    m = re.match(r"^```[a-zA-Z0-9_-]*\n(.*)\n```$", stripped, flags=re.DOTALL)
    if m:
        stripped = m.group(1).strip()
    # Remove Private Use Area icon glyphs (e.g. Claude UI icons) and trailing 'just now'
    stripped = re.sub(r"[\uE000-\uF8FF]+", "", stripped)
    stripped = re.sub(r"\n?\s*just now\s*$", "", stripped, flags=re.IGNORECASE).strip()
    # Drop leading non-card preamble lines before first Q: / {{c1:: / ---
    lines = stripped.splitlines()
    start_idx = 0
    for idx, ln in enumerate(lines):
        clean_ln = re.sub(r"^#{1,6}\s+", "", ln.strip())
        if clean_ln.startswith("Q:") or re.match(r"^\{\{c\d+::", clean_ln) or clean_ln == "---":
            start_idx = idx
            break
    lines = lines[start_idx:]
    # Normalize `## Q: ... A: ...` -> separate `Q:` and `A:` lines
    norm_lines: List[str] = []
    for ln in lines:
        ln_clean = re.sub(r"^#{1,6}\s+(?=(?:Q:|A:|\{\{c\d+::))", "", ln.strip())
        inline_qa = re.match(r"^(Q:\s*.*?)\s+(A:\s*.*)$", ln_clean)
        if inline_qa:
            norm_lines.append(inline_qa.group(1).strip())
            norm_lines.append(inline_qa.group(2).strip())
        else:
            norm_lines.append(ln_clean)
    return "\n".join(norm_lines).strip()


def invoke_shuttle(
    cmd: str,
    prompt: str,
    validate_only: bool = False,
    profile: Optional[str] = None,
    model: Optional[str] = None,
    effort: Optional[str] = None,
    thinking: bool = False,
    headless: bool = False,
) -> Tuple[int, str, str]:
    """Invoke a Loom Shuttle CLI (CONTRACT v1.1) via JSON stdin/stdout."""
    payload: Dict[str, object] = {"prompt": prompt, "headless": headless}
    if profile:
        payload["profile"] = profile
    if model:
        payload["model"] = model
    if effort:
        payload["effort"] = effort
    if thinking:
        payload["thinking"] = True

    cli_args = [cmd]
    if validate_only:
        cli_args.append("--validate-only")

    proc = subprocess.run(
        cli_args,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=180,
    )
    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()

    if proc.returncode != 0:
        return proc.returncode, "", stderr or stdout

    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return 1, "", f"{cmd} returned invalid JSON: {exc}"

    if not data.get("ok"):
        return 1, "", f"{cmd} returned ok=false: {data.get('error')} {data.get('message')}"

    if validate_only:
        return 0, stdout, ""

    return 0, str(data.get("text") or "").strip(), ""


def _pick_ollama_model() -> str:
    """Query local Ollama /api/tags and pick the best available chat model."""
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as resp:
            models = [m.get("name", "") for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
        chat_models = [m for m in models if m and "embed" not in m.lower()]
        for pref in ("llama3.1:8b-instruct-q4_K_M", "qwen2.5:7b"):
            if pref in chat_models:
                return pref
        if chat_models:
            return chat_models[0]
    except Exception:
        pass
    return "qwen2.5:7b"


def invoke_ollama(prompt: str, model: Optional[str] = None) -> str:
    """Call local Ollama HTTP API."""
    chosen_model = model or os.environ.get("ANKI_OLLAMA_MODEL") or _pick_ollama_model()
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",
        data=json.dumps({"model": chosen_model, "prompt": prompt, "stream": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data.get("response") or "").strip()


def invoke_claude_cli(prompt: str) -> str:
    """Explicit opt-in paid Claude CLI backend."""
    proc = subprocess.run(["claude", "-p", prompt], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"claude exited with {proc.returncode}")
    return proc.stdout.strip()


def make_raw_draft(source_text: str) -> str:
    """Offline raw `.cards.md` fallback template."""
    snippet = source_text.strip()
    # REV-006: a bare `---` in the source would split the card block on sync
    snippet = re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", snippet)
    return f"Q: [DRAFT — refine question]\nA:\n{snippet}"


def generate_cards_markdown(
    source_text: str,
    domain: str,
    backend: str,
    is_document: bool,
    validate_shuttle: bool = False,
    profile: Optional[str] = None,
    model: Optional[str] = None,
    effort: Optional[str] = None,
    thinking: bool = False,
    custom_prompt: Optional[str] = None,
    headless: bool = False,
) -> Tuple[str, str]:
    """Synthesize `.cards.md` blocks using the selected backend chain."""
    prompt = custom_prompt if custom_prompt else build_prompt(source_text, domain, is_document)

    if backend == "none":
        return make_raw_draft(source_text), "none"

    if backend == "claude":
        text = strip_outer_code_fence(invoke_claude_cli(prompt))
        return text, "claude"

    if backend == "ollama":
        text = strip_outer_code_fence(invoke_ollama(prompt, model=model))
        return text, "ollama"

    if backend in SHUTTLE_CHAIN:
        if not shutil.which(backend):
            raise RuntimeError(f"Requested backend '{backend}' not found on PATH.")
        rc, text, err = invoke_shuttle(
            backend,
            prompt,
            validate_only=validate_shuttle,
            profile=profile,
            model=model,
            effort=effort,
            thinking=thinking,
            headless=headless,
        )
        if rc != 0:
            raise RuntimeError(f"{backend} failed (exit {rc}): {err}")
        return (text if validate_shuttle else strip_outer_code_fence(text)), backend

    for shuttle_cmd in SHUTTLE_CHAIN:
        if not shutil.which(shuttle_cmd):
            continue
        try:
            rc, text, err = invoke_shuttle(
                shuttle_cmd,
                prompt,
                validate_only=validate_shuttle,
                profile=profile,
                model=model,
                effort=effort,
                thinking=thinking,
                headless=headless,
            )
            if rc == 0 and text:
                return (text if validate_shuttle else strip_outer_code_fence(text)), shuttle_cmd
            if rc in SHUTTLE_TRANSIENT_CODES:
                print(
                    f"[WARN] {shuttle_cmd} transient failure (exit {rc}: {err}); failing over...",
                    file=sys.stderr,
                )
                continue
            print(f"[WARN] {shuttle_cmd} failed (exit {rc}: {err}); failing over...", file=sys.stderr)
        except subprocess.TimeoutExpired:
            print(f"[WARN] {shuttle_cmd} timed out; failing over...", file=sys.stderr)
            continue

    if validate_shuttle:
        raise RuntimeError("No Loom shuttle binary found on PATH for --validate-shuttle.")

    if backend == "auto":
        return make_raw_draft(source_text), "none"

    raise RuntimeError("All Loom shuttle providers failed or are unavailable.")


def _sanitize_directive_value(v: object) -> str:
    """REV-005/007: directive values must never inject newlines or comment
    terminators. Loop to a FIXED POINT — single-pass replace lets nested tokens
    like `<!<!---- ... ---->>` re-form a live `<!-- ... -->` after removal."""
    out = re.sub(r"[\r\n]+", " ", str(v))
    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = out.replace("<!--", "").replace("-->", "")
        if nxt == out:
            return out
        out = nxt
    return out


def write_cards_output(
    out_path: Path,
    cards_md: str,
    deck: str,
    tags: List[str],
    append: bool,
    force: bool,
    source: Optional[str] = None,
    status: str = "draft",
    allowed_replaces_nids: Optional[set] = None,
) -> int:
    """Write or append drafted cards to target `.cards.md` file. Returns card count.

    `allowed_replaces_nids` (REV-005): `replaces-nid` directives are stripped unless
    the nid is in this set — leech_doctor/leech_sweep pass the NIDs they analyzed so
    `anki-sync-md --delete-superseded` keeps working; everyone else gets a clean strip.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # REV-004: split on real card-block separators (code-fence safe) and strip any
    # LLM/source-injected gate directives — generated blocks are drafts unless the
    # caller explicitly passes status="approved" (LEARNING-CONSTITUTION §1)
    from spool import sync_md as _sync_md
    # N2: value pattern (.*?) matches DIRECTIVE_RE — [^>]* let values containing '>' slip through
    _gate_re = re.compile(
        r"<!--\s*(status|anki-id|anki-hash|anki-mod|tags|deck|model|source|audio|occlusions|external-id)\s*:.*?-->",
        re.IGNORECASE | re.DOTALL,
    )
    # REV-006: `tags`/`deck` are also stripped from untrusted LLM output — a trailing
    # `<!-- deck: ... -->` would override the caller's --deck, and `source-nid-*` tags
    # would trigger --delete-superseded deletions (allowlist still governs replaces-nid)
    _replaces_re = re.compile(r"<!--\s*replaces-nid\s*:\s*(.*?)-->", re.IGNORECASE | re.DOTALL)

    def _keep_replaces(m: "re.Match[str]") -> str:
        if allowed_replaces_nids is None:
            return ""
        return m.group(0) if m.group(1).strip() in allowed_replaces_nids else ""

    # REV-009 (F2): strip gate/replaces directives BEFORE splitting. A crafted
    # `<!-- status: x -->---` line hides a block separator from split_card_blocks;
    # stripping first turns it into a real separator that is then stamped, instead
    # of letting the fragment inherit an approved frontmatter status at sync time.
    sanitized = cards_md
    while True:  # F6/F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = _replaces_re.sub(_keep_replaces, _gate_re.sub("", sanitized))
        if nxt == sanitized:
            break
        sanitized = nxt
    card_chunks = [c.strip() for c in _sync_md.split_card_blocks(sanitized) if c.strip()]

    deck_v = _sanitize_directive_value(deck)
    tag_str = ", ".join(_sanitize_directive_value(x) for x in tags) if tags else "ai-draft"
    src_v = _sanitize_directive_value(source) if source else ""

    appending_to_existing = append and out_path.exists() and bool(
        out_path.read_text(encoding="utf-8").strip()
    )
    # REV-004/005: stamp per-block status (an approved-frontmatter file must never
    # auto-approve new drafts); on append to an existing file also stamp deck/tags/
    # source per block, otherwise the file's frontmatter silently wins and the
    # caller's --deck/--tags/--source are lost
    stamped = []
    for c in card_chunks:
        head = [f"<!-- status: {status} -->"]
        if appending_to_existing:
            head.append(f"<!-- deck: {deck_v} -->")
            head.append(f"<!-- tags: [{tag_str}] -->")
            if src_v:
                head.append(f"<!-- source: {src_v} -->")
        stamped.append("\n".join(head) + "\n\n" + c)
    normalized = "\n\n---\n\n".join(stamped)

    source_line = f"source: {src_v}\n" if src_v else ""
    frontmatter = f"---\ndeck: {deck_v}\ntags: [{tag_str}]\n{source_line}status: {status}\n---\n\n"

    if out_path.exists():
        if append:
            existing = out_path.read_text(encoding="utf-8").rstrip()
            if existing:
                _sync_md.atomic_write_text(out_path, f"{existing}\n\n---\n\n{normalized}\n")
            else:
                _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")
        elif force:
            _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")
        else:
            raise FileExistsError(
                f"Output file already exists: {out_path} (use --force or --append)."
            )
    else:
        _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")

    return len(card_chunks)


def send_notification(title: str, body: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", title, body], check=False)


def open_in_editor(path: Path) -> None:
    editor = os.environ.get("EDITOR") or "nvim"
    # REV-005: $EDITOR may carry flags ("code --wait") — split before appending the path
    import shlex
    argv = shlex.split(editor) + [str(path)]
    if sys.stdin.isatty():
        subprocess.run(argv, check=False)
    elif shutil.which("foot"):
        subprocess.Popen(["foot", "-e", *argv])


def pick_vault_note_fzf() -> Optional[Path]:
    """Interactively pick a Markdown note from ~/Documents/Knowledge/Vaults using fzf."""
    if not shutil.which("fzf"):
        raise RuntimeError("'fzf' is required for --pick.")
    notes = sorted(
        p for p in VAULTS_ROOT.rglob("*.md")
        if not p.name.endswith(".cards.md") and ".Trash" not in p.parts and ".stversions" not in p.parts
    )
    if not notes:
        raise RuntimeError(f"No Markdown notes found under {VAULTS_ROOT}")
    proc = subprocess.run(
        [
            "fzf",
            "--header=Pick a vault note to draft flashcards from",
            "--preview",
            "bat --color=always --style=plain --language=markdown {} 2>/dev/null || head -n 60 {}",
            "--preview-window=right:55%:wrap",
        ],
        input="\n".join(str(p) for p in notes),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-capture",
        description="Draft .cards.md flashcards using Loom Shuttle web profiles (zero API cost).",
    )
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--ocr", action="store_true", help="Capture screen region via grim/slurp/tesseract.")
    src.add_argument("--file", type=Path, help="Read a Markdown note and create a sidecar .cards.md.")
    src.add_argument("--pick", action="store_true", help="Pick a Markdown note from Knowledge/Vaults via fzf.")

    parser.add_argument(
        "--ocr-lang",
        default="eng",
        help="Tesseract language(s) for --ocr, e.g. eng, jpn, chi_tra, heb, jpn+eng (default: eng).",
    )
    parser.add_argument(
        "--domain",
        default="auto",
        choices=list(DOMAIN_GUIDANCE.keys()),
        help="Prompt specialization preset (default: auto).",
    )
    parser.add_argument(
        "--backend",
        default=os.environ.get("ANKI_LLM_BACKEND", "auto"),
        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
        help="LLM backend (default: auto -> cl-shuttle -> cg-shuttle -> ds-shuttle -> none; ollama must be chosen explicitly).",
    )
    parser.add_argument("--deck", default=None, help="Target deck name in frontmatter.")
    parser.add_argument("--tags", default="", help="Comma-separated tags for frontmatter.")
    parser.add_argument("--out", type=Path, default=None, help="Explicit output .cards.md path.")
    parser.add_argument("--append", action="store_true", help="Append to existing output file.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing output file.")
    parser.add_argument("--edit", action="store_true", help="Open output file in $EDITOR after drafting.")
    parser.add_argument("--no-notify", action="store_true", help="Suppress notify-send desktop notification.")
    parser.add_argument(
        "--validate-shuttle",
        action="store_true",
        help="Run Loom shuttle --validate-only offline check and print JSON without calling Chromium.",
    )
    parser.add_argument("--profile", default=None, help="Optional Loom shuttle profile override.")
    parser.add_argument("--model", default=None, help="Optional model override for shuttle/ollama.")
    parser.add_argument(
        "--effort",
        default=None,
        choices=["low", "medium", "high", "extra", "max"],
        help="Optional Loom shuttle reasoning effort.",
    )
    parser.add_argument("--thinking", action="store_true", help="Enable Loom shuttle thinking mode.")
    parser.add_argument(
        "--headless",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Run Loom shuttle browser headlessly (default: False / visible to avoid Cloudflare).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    is_document = False
    inferred_deck: Optional[str] = None
    inferred_domain: Optional[str] = None
    inferred_source: Optional[str] = None

    if args.ocr:
        try:
            source_text = run_ocr_capture(ocr_lang=args.ocr_lang)
        except (RuntimeError, subprocess.TimeoutExpired) as exc:  # REV-006: OCR timeouts
            print(f"[ERROR] {exc}", file=sys.stderr)
            if not args.no_notify:
                send_notification("Anki Capture Failed", str(exc))
            return 1
    elif args.pick:
        try:
            picked = pick_vault_note_fzf()
        except RuntimeError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        if not picked:
            return 0
        args.file = picked
        source_text = picked.read_text(encoding="utf-8")
        is_document = True
        inferred_deck, inferred_domain, inferred_source = infer_vault_metadata(picked)
    elif args.file:
        src_path = args.file.expanduser().resolve()
        if not src_path.is_file():
            print(f"[ERROR] File not found: {src_path}", file=sys.stderr)
            return 1
        source_text = src_path.read_text(encoding="utf-8")
        is_document = True
        inferred_deck, inferred_domain, inferred_source = infer_vault_metadata(src_path)
    elif not sys.stdin.isatty():
        source_text = sys.stdin.read().strip()
    else:
        source_text = read_clipboard_wayland()

    if not source_text.strip():
        msg = "No input text found (clipboard empty or stdin empty)."
        print(f"[ERROR] {msg}", file=sys.stderr)
        if not args.no_notify:
            send_notification("Anki Capture", msg)
        return 1

    chosen_domain = inferred_domain if (args.domain == "auto" and inferred_domain) else args.domain

    try:
        cards_md, used_backend = generate_cards_markdown(
            source_text=source_text,
            domain=chosen_domain,
            backend=args.backend,
            is_document=is_document,
            validate_shuttle=args.validate_shuttle,
            profile=args.profile,
            model=args.model,
            effort=args.effort,
            thinking=args.thinking,
            headless=args.headless,
        )
    except Exception as exc:
        print(f"[ERROR] Generation failed: {exc}", file=sys.stderr)
        if not args.no_notify:
            send_notification("Anki Capture Failed", str(exc))
        return 1

    if args.validate_shuttle:
        print(cards_md)
        return 0

    inbox_env = os.environ.get("ANKI_INBOX_MD")
    default_inbox = Path(inbox_env).expanduser() if inbox_env else DEFAULT_INBOX_PATH

    if args.out:
        out_path = args.out.expanduser()
        append_mode = args.append
    elif args.file:  # REV-003: --pick sets args.file in the input phase; resolve output from it here
        src_path = args.file.expanduser().resolve()
        out_path = src_path.with_suffix(".cards.md")
        append_mode = args.append
    else:
        out_path = default_inbox
        append_mode = True

    deck = args.deck or inferred_deck or ("Inbox" if not args.file else "Default")
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []

    try:
        count = write_cards_output(
            out_path=out_path,
            cards_md=cards_md,
            deck=deck,
            tags=tags,
            append=append_mode,
            force=args.force,
            source=inferred_source,
        )
    except FileExistsError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    summary = f"Drafted {count} card(s) via {used_backend} -> {out_path}"
    print(summary)
    if not args.no_notify:
        send_notification("Anki Draft Ready", f"{count} card(s) via {used_backend} -> {out_path.name}")
    if args.edit:
        open_in_editor(out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
