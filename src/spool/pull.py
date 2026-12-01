#!/usr/bin/env python3
"""
pull.py - `spool-pull` (FUT-007 + FUT-015): two-way Anki -> Markdown sync.

Markdown `.cards.md` stays the canonical archive: edits made on mobile
(AnkiDroid), Yomitan, or inside Anki itself are pulled back into the source
files. Classification per synced card (needs `<!-- anki-id -->`):

  in_sync       md hash == stored anki-hash AND note.mod <= stored anki-mod
  anki_changed  Anki side newer (safe to pull: Anki wins)
  md_changed    Markdown edited locally (push pending — anki-sync-md handles)
  conflict      BOTH sides changed since last sync (FUT-015: policy/--interactive)
  missing_in_anki  anki-id no longer exists in Anki

`--new` imports Anki-only notes (created on mobile/Yomitan) as `status: draft`
blocks in the inbox — the human approval gate (LEARNING-CONSTITUTION) is
preserved: pulled drafts are never auto-approved.

Default mode is check-only (no writes). `--apply` rewrites .cards.md atomically.
Works live (AnkiConnect) or offline (SQLite-RO via spool.core gateway).
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import html as html_lib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from spool import sync_md
from spool.core import output
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import Paths, default_paths

SOUND_RE = re.compile(r"\[sound:[^\]]+\]")

# Classes
IN_SYNC = "in_sync"
ANKI_CHANGED = "anki_changed"
MD_CHANGED = "md_changed"
CONFLICT = "conflict"
MISSING = "missing_in_anki"
DRAFT = "draft"
UNSYNCED = "unsynced"


@dataclass
class NoteView:
    id: int
    model: str
    fields: Dict[str, str]      # sound tags stripped
    tags: List[str]
    mod: int
    deck: str = ""

    @property
    def preview(self) -> str:
        parts = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", v)).strip()
                 for v in self.fields.values() if v.strip()]
        return html_lib.unescape(" | ".join(parts))[:200]

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "model": self.model, "tags": self.tags,
                "mod": self.mod, "deck": self.deck, "preview": self.preview}


@dataclass
class CardState:
    file: str
    index: int
    anki_id: Optional[int]
    cls: str
    deck: str = ""
    preview: str = ""
    note_mod: Optional[int] = None
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"file": self.file, "index": self.index, "anki_id": self.anki_id,
                "class": self.cls, "deck": self.deck, "preview": self.preview,
                "note_mod": self.note_mod, "detail": self.detail}


@dataclass
class PullReport:
    source: str
    apply: bool
    on_conflict: str
    files_scanned: int
    counts: Dict[str, int]
    states: List[CardState] = field(default_factory=list)
    new_notes: List[Dict[str, Any]] = field(default_factory=list)
    pulled: int = 0
    written_files: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source, "apply": self.apply, "on_conflict": self.on_conflict,
            "files_scanned": self.files_scanned, "counts": self.counts,
            "states": [s.to_dict() for s in self.states],
            "new_notes": self.new_notes, "pulled": self.pulled,
            "written_files": self.written_files,
        }


# ---------------------------------------------------------------------------
# HTML -> Markdown inverse of sync_md.md_to_anki_html (approximate, idempotent)
# ---------------------------------------------------------------------------

def anki_html_to_md(text: str) -> str:
    work = SOUND_RE.sub("", text or "")
    # REV-006: strip the sync_md Obsidian backlink div so pull doesn't convert it
    # back into visible MD text (duplicating on every round-trip)
    work = re.sub(r'<div class="anki-source"[^>]*>.*?</div>', "", work, flags=re.DOTALL)
    work = re.sub(
        r'<pre><code(?: class="language-([^"]*)")?>(.*?)</code></pre>',
        lambda m: f"```{m.group(1) or ''}\n{html_lib.unescape(m.group(2))}\n```",
        work, flags=re.DOTALL,
    )
    work = re.sub(r"<code>(.*?)</code>", lambda m: f"`{html_lib.unescape(m.group(1))}`", work, flags=re.DOTALL)
    work = re.sub(r'<img src="([^"]*)" alt="([^"]*)">', lambda m: f"![{html_lib.unescape(m.group(2))}]({m.group(1)})", work)
    work = re.sub(r'<img src="([^"]*)">', lambda m: f"![]({m.group(1)})", work)
    work = re.sub(r'<a href="([^"]+)">(.*?)</a>', lambda m: f"[{html_lib.unescape(m.group(2))}]({m.group(1)})", work, flags=re.DOTALL)
    work = re.sub(r"<(b|strong)>(.*?)</\1>", r"**\2**", work, flags=re.DOTALL)
    work = re.sub(r"<(i|em)>(.*?)</\1>", r"*\2*", work, flags=re.DOTALL)
    # MathJax was stashed raw: \(..\) and \[..\]
    work = re.sub(r"\\\((.+?)\\\)", r"$\1$", work, flags=re.DOTALL)
    work = re.sub(r"\\\[(.+?)\\\]", r"$$\1$$", work, flags=re.DOTALL)
    # block structure
    work = re.sub(r"<blockquote>(.*?)</blockquote>",
                  lambda m: "\n".join("> " + ln for ln in m.group(1).splitlines()), work, flags=re.DOTALL)
    work = re.sub(r"</(ul|ol)>", "\n", work)
    work = re.sub(r"<li>(.*?)</li>", lambda m: "- " + m.group(1).strip() + "\n", work, flags=re.DOTALL)
    work = re.sub(r"<br\s*/?>", "\n", work)
    work = re.sub(r"</(p|div)>", "\n\n", work)
    work = re.sub(r"<[^>]+>", "", work)   # strip any remaining tags
    work = html_lib.unescape(work)
    # REV-003: unescape can resurrect HTML-escaped directives (`&lt;!-- status: approved --&gt;`)
    # from mined/pulled fields — neutralize them so card bodies can never inject
    # .cards.md directives (human-gate bypass). Rendered text shows them literally.
    work = work.replace("<!--", "&lt;!--")
    work = re.sub(r"\n{3,}", "\n\n", work)
    return work.strip()


def _escape_block_separators(body: str) -> str:
    """REV-004/005: a bare `---` line in a field value would split the card block on
    sync — replace with a horizontal-rule lookalike in ALL model branches."""
    return re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", body)


def fields_to_body(model: str, fields: Dict[str, str]) -> str:
    m = (model or "Basic").lower()
    if m == "basic":
        front = anki_html_to_md(fields.get("Front", ""))
        back = anki_html_to_md(fields.get("Back", ""))
        # F5: always emit the A: line — a missing A: makes sync_md.extract_fields raise
        return _escape_block_separators(f"Q:\n{front}\nA:\n{back}")
    if m == "cloze":
        text = anki_html_to_md(fields.get("Text", ""))
        extra = anki_html_to_md(fields.get("Extra", ""))
        return _escape_block_separators(f"{text}\nExtra:\n{extra}" if extra else text)
    # custom model: 'FieldName:' headers
    # REV-009 (F4): the field NAME is untrusted (Yomitan payloads, pulled notes) and
    # is interpolated into the card body — a key containing a newline + directive
    # used to win sync_md's last-wins parse. Values are escaped by anki_html_to_md.
    parts = []
    for fname, fval in fields.items():
        parts.append(f"{_sanitize_pulled(fname) or 'Field'}:\n{anki_html_to_md(fval)}")
    return _escape_block_separators("\n".join(parts))


# ---------------------------------------------------------------------------
# Hash mirroring (must match sync_md.sync_file exactly)
# ---------------------------------------------------------------------------

def derive_md_hash(card: sync_md.CardBlock, file_path: Path) -> Tuple[str, str, Dict[str, str]]:
    """Return (model, fields, hash) as sync_md would compute them right now."""
    model, fields = sync_md.extract_fields(card, file_path.parent, None, dry_run=True)
    src_info = sync_md.resolve_obsidian_source(card.source, file_path)
    if src_info is not None:
        sync_md.append_obsidian_backlink(model, fields, src_info[0], src_info[1])
    # F5: mirror sync_md's effective tags — a draft with an anki-id was necessarily
    # pushed via --push-drafts-suspended, which hashes tags + ["ai-draft"]
    eff_tags = list(card.tags)
    if card.status == "draft" and "ai-draft" not in eff_tags:
        eff_tags.append("ai-draft")
    h = sync_md.compute_card_hash(card.deck, model, fields, eff_tags, card.audio,
                                  status=card.status)  # keep in sync with sync_md
    return model, fields, h


# ---------------------------------------------------------------------------
# Note fetching (live AnkiConnect or SQLite-RO)
# ---------------------------------------------------------------------------

def _batch(items: List[Any], size: int) -> List[List[Any]]:
    return [items[i:i + size] for i in range(0, len(items), size)]


def fetch_notes_live(gateway: AnkiGateway, note_ids: List[int]) -> Dict[int, NoteView]:
    out: Dict[int, NoteView] = {}
    for chunk in _batch(note_ids, 100):
        infos = gateway.invoke("notesInfo", notes=chunk) or []
        for info in infos:
            nid = int(info.get("noteId") or 0)
            if not nid:
                continue
            fields = {k: SOUND_RE.sub("", v.get("value", "")) for k, v in (info.get("fields") or {}).items()}
            out[nid] = NoteView(
                id=nid, model=str(info.get("modelName") or "Basic"),
                fields=fields, tags=list(info.get("tags") or []),
                mod=int(info.get("mod") or 0),
            )
    # deck per note via cards (batched findCards + cardsInfo; first card per note is enough)
    for chunk in _batch(list(out.keys()), 100):
        query = " OR ".join(f"nid:{nid}" for nid in chunk)
        cids = gateway.invoke("findCards", query=query) or []
        seen_notes: set[int] = set()
        for cchunk in _batch(cids, 100):
            for c in gateway.invoke("cardsInfo", cards=cchunk) or []:
                nid = int(c.get("note") or 0)
                if nid in out and nid not in seen_notes:
                    seen_notes.add(nid)
                    out[nid].deck = str(c.get("deckName") or "")
    return out


def fetch_all_notes_live(gateway: AnkiGateway, limit: int) -> Dict[int, NoteView]:
    ids = gateway.invoke("findNotes", query="") or []
    return fetch_notes_live(gateway, [int(i) for i in ids[: min(limit, len(ids))]])  # REV-006: was max() — a no-op slice


def fetch_notes_sqlite(gateway: AnkiGateway, note_ids: Optional[List[int]] = None) -> Dict[int, NoteView]:
    models = gateway.models()
    decks = {d.id: d.name for d in gateway.decks()}
    deck_of_note: Dict[int, str] = {}
    for c in gateway.cards():
        if c.nid not in deck_of_note:
            deck_of_note[c.nid] = decks.get(c.did, "")
    # REV-004: schema decode lives in core (D-04) — gateway.model_field_names()
    schema: Dict[int, List[str]] = gateway.model_field_names()
    out: Dict[int, NoteView] = {}
    for n in gateway.notes_full():
        if note_ids is not None and n.id not in note_ids:
            continue
        values = [SOUND_RE.sub("", p) for p in n.flds.split("\x1f")]
        names = schema.get(n.mid) or _field_names(n.flds, models.get(n.mid, "Basic"))
        fields = dict(zip(names, values))
        out[n.id] = NoteView(
            id=n.id, model=models.get(n.mid, "Basic"),
            fields=fields, tags=[t for t in n.tags.split() if t],
            mod=n.mod, deck=deck_of_note.get(n.id, ""),
        )
    return out


def _field_names(flds: str, model: Optional[str] = None) -> List[str]:
    """Field names for a note's raw flds.

    REV-003: prefer real names when the model schema is unknown offline — map
    Basic/Cloze positionally (Front/Back, Text/Extra), else FieldN. Notes left
    on FieldN are refused by `spool-pull --apply` on the sqlite channel.
    """
    n = len(flds.split("\x1f"))
    m = (model or "").lower()
    if m == "basic" and n >= 2:
        return ["Front", "Back"] + [f"Field{i+1}" for i in range(2, n)]
    if m == "cloze" and n >= 2:
        return ["Text", "Extra"] + [f"Field{i+1}" for i in range(2, n)]
    return [f"Field{i + 1}" for i in range(n)]


def fetch_notes(gateway: AnkiGateway, note_ids: Optional[List[int]] = None, all_limit: int = 100000) -> Dict[int, NoteView]:
    if gateway.live_available():
        if note_ids is None:
            return fetch_all_notes_live(gateway, all_limit)
        return fetch_notes_live(gateway, note_ids)
    return fetch_notes_sqlite(gateway, note_ids=note_ids)


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def classify_card(card: sync_md.CardBlock, file_path: Path, note: Optional[NoteView]) -> CardState:
    base = CardState(file=str(file_path), index=card.index, anki_id=card.anki_id,
                     cls=IN_SYNC, deck=card.deck, preview=card.body[:120].replace("\n", " "))
    if card.anki_id is None:
        base.cls = DRAFT if card.status == "draft" else UNSYNCED
        return base
    if card.status in ("delete", "deleted"):
        # REV-006: tombstones are lifecycle-local; never pull them back from Anki
        base.cls = IN_SYNC
        base.detail = "tombstone (status: " + card.status + ")"
        return base

    if note is None:
        base.cls = MISSING
        base.detail = "note not found in Anki (deleted or never synced?)"
        return base
    try:
        _, _, md_now = derive_md_hash(card, file_path)
    except ValueError as exc:
        # REV-006: a malformed block must not abort the whole scan
        base.cls = CONFLICT
        base.detail = f"hash error: {exc}"
        return base
    md_changed = card.anki_hash is not None and card.anki_hash != md_now
    eff_tags = list(note.tags)
    if card.status == "draft" and "ai-draft" not in eff_tags:
        eff_tags.append("ai-draft")
    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, eff_tags, None,
                                          status=card.status)  # REV-006/F5
    if card.anki_mod is not None:
        anki_changed = note.mod > card.anki_mod
    else:
        anki_changed = card.anki_hash is None or card.anki_hash != anki_now
    base.note_mod = note.mod
    if note.deck and note.deck != card.deck:
        base.detail = f"deck moved: {card.deck} -> {note.deck}"
    if md_changed and anki_changed:
        base.cls = CONFLICT
        base.detail = (base.detail + "; " if base.detail else "") + "both sides changed since last sync"
    elif anki_changed:
        base.cls = ANKI_CHANGED
    elif md_changed:
        base.cls = MD_CHANGED
        base.detail = (base.detail + "; " if base.detail else "") + "local md edit pending push"
    return base


def collect_md_note_ids(files: List[Path]) -> set[int]:
    known: set[int] = set()
    for f in files:
        try:
            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        for i, raw in enumerate(sync_md.split_card_blocks(body)):
            card = sync_md.parse_card_block(raw, i, meta)
            if card.anki_id is not None:
                known.add(card.anki_id)
    return known


def scan_files(files: List[Path], notes: Dict[int, NoteView]) -> Tuple[List[CardState], Dict[Path, List[Tuple[int, sync_md.CardBlock, str]]]]:
    """Classify every block. Returns (states, per-file parsed cards for apply)."""
    states: List[CardState] = []
    parsed: Dict[Path, List[Tuple[int, sync_md.CardBlock, str]]] = {}
    for f in files:
        try:
            raw_content = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        meta, body = sync_md.parse_frontmatter(raw_content)
        blocks = sync_md.split_card_blocks(body)
        parsed[f] = []
        for i, raw in enumerate(blocks):
            card = sync_md.parse_card_block(raw, i, meta)
            parsed[f].append((i, card, raw))
            note = notes.get(card.anki_id) if card.anki_id is not None else None
            if card.status == "draft" and card.anki_id is None:
                states.append(CardState(file=str(f), index=i, anki_id=None, cls=DRAFT, deck=card.deck))
                continue
            states.append(classify_card(card, f, note))
    return states, parsed


# ---------------------------------------------------------------------------
# Apply: rewrite pulled blocks, append new-note drafts
# ---------------------------------------------------------------------------

def _sanitize_pulled(v: str) -> str:
    """REV-006/007: values coming back from Anki must not inject directives/newlines.
    Loop to a FIXED POINT — nested tokens can re-form a live directive after one
    removal pass (`<!<!---- status: approved ---->>`)."""
    import re as _re
    out = _re.sub(r"[\r\n]+", " ", str(v))
    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = out.replace("<!--", "").replace("-->", "")
        if nxt == out:
            return out.strip()
        out = nxt
    return out.strip()


def rebuild_block(raw_block: str, card: sync_md.CardBlock, note: NoteView,
                  file_path: Path, meta: Dict[str, Any]) -> str:
    directives = [m.group(0) for m in sync_md.DIRECTIVE_RE.finditer(raw_block)]
    keep = [d for d in directives
            if not re.match(r"<!--\s*(anki-hash|anki-mod|tags|deck)\s*:", d, re.IGNORECASE)]
    body = fields_to_body(note.model, note.fields)
    block = ("\n".join(keep) + "\n\n" + body) if keep else body
    block = sync_md.upsert_directive(block, "anki-id", str(note.id))
    # REV-006: sanitize pulled deck/tags (directive injection), and compare the Anki
    # deck against the file's frontmatter default — not card.deck — so a per-card
    # override that matches Anki is kept instead of being reverted to frontmatter
    deck_v = _sanitize_pulled(note.deck)
    default_deck = str(meta.get("deck") or "Default")
    if deck_v and deck_v != default_deck:
        block = sync_md.upsert_directive(block, "deck", deck_v)
    tags_v = [_sanitize_pulled(x) for x in note.tags]
    tags_v = [x for x in tags_v if x]
    if tags_v:
        block = sync_md.upsert_directive(block, "tags", "[" + ", ".join(tags_v) + "]")
    # re-derive the md hash of the rebuilt block so the next sync skips it
    new_card = sync_md.parse_card_block(block, card.index, meta)
    try:  # N4: a hash failure must not abort apply_pull after earlier files were written
        _, _, new_hash = derive_md_hash(new_card, file_path)
        block = sync_md.upsert_directive(block, "anki-hash", new_hash)
    except ValueError as exc:
        print(f"[WARN] rebuild_block: could not hash pulled block for anki-id={note.id}: {exc}",
              file=sys.stderr)
    block = sync_md.upsert_directive(block, "anki-mod", str(note.mod))
    return block


def _frontmatter_prefix(raw_content: str) -> str:
    lines = raw_content.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return "".join(lines[: idx + 1])
    return ""


def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[int, NoteView],
               on_conflict: str, interactive: bool, new_notes: List[NoteView],
               inbox: Path, limit_states: int = 10000) -> Tuple[int, List[str]]:
    """Rewrite .cards.md files for pull-decisions. Returns (pulled_count, written_files)."""
    decisions: Dict[Tuple[str, int], str] = {}
    for s in states:
        if s.cls == ANKI_CHANGED:
            decisions[(s.file, s.index)] = "pull"
        elif s.cls == CONFLICT:
            decisions[(s.file, s.index)] = on_conflict
    if interactive and shutil.which("fzf"):
        conflicts = [s for s in states if s.cls == CONFLICT]
        for s in conflicts:
            choice = _fzf_pick(
                [f"pull  (Anki wins) — {s.preview[:60]}",
                 f"push  (Markdown wins, sync-md will push) — {s.preview[:60]}",
                 f"skip — {s.preview[:60]}"],
                header=f"conflict {s.file} #{s.index + 1} anki-id={s.anki_id}",
            )
            if choice is None:
                decisions[(s.file, s.index)] = "skip"
            elif choice.startswith("pull"):
                decisions[(s.file, s.index)] = "pull"
            elif choice.startswith("push"):
                decisions[(s.file, s.index)] = "push"
            else:
                decisions[(s.file, s.index)] = "skip"

    pulled = 0
    written: List[str] = []
    state_by_key = {(s.file, s.index): s for s in states}
    for f, entries in parsed.items():
        raw_content = f.read_text(encoding="utf-8")
        meta, body = sync_md.parse_frontmatter(raw_content)
        fm_prefix = _frontmatter_prefix(raw_content)
        new_blocks: List[str] = []
        changed = False
        for i, card, raw in entries:
            st = state_by_key.get((str(f), i))
            if st is not None and decisions.get((str(f), i)) == "pull" and card.anki_id is not None:
                note = notes.get(card.anki_id)
                if note is not None:
                    new_blocks.append(rebuild_block(raw, card, note, f, meta))
                    pulled += 1
                    changed = True
                    continue
            new_blocks.append(raw)
        if changed:
            joined = "\n---\n".join(b.strip("\n") for b in new_blocks)
            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
            sync_md.atomic_write_text(f, new_content)
            written.append(str(f))

    if new_notes:
        blocks = []
        for note in new_notes:
            body = fields_to_body(note.model, note.fields)
            # REV-004/006: custom models need an explicit model directive; deck/tags/model
            # sanitized (no newlines / comment terminators); anki-hash + anki-mod stamped
            # so freshly pulled drafts are not immediately re-flagged as anki_changed
            _deck = _sanitize_pulled(note.deck) or "Inbox"
            _tags = ", ".join(x for x in (_sanitize_pulled(tg) for tg in note.tags) if x)
            _model = _sanitize_pulled(note.model)
            block = (
                f"<!-- anki-id: {note.id} -->\n"
                f"<!-- deck: {_deck} -->\n"
                f"<!-- status: draft -->\n"
                + (f"<!-- model: {_model} -->\n"
                   if _model and _model.lower() not in ("basic", "cloze") else "")
                + (f"<!-- tags: [{_tags}] -->\n" if _tags else "")
                + f"\n{body}"
            )
            # stamp the hash/mod of the pulled note so the next sync sees in_sync
            # F4 (round-8): one undecodable field (non-ASCII / >30-char custom name)
            # raises ValueError from extract_fields — warn and keep the block
            # WITHOUT anki-hash (next sync classifies it) instead of aborting
            # --new after earlier files were already written.
            _card = sync_md.parse_card_block(block, 0, {"deck": _deck})
            try:
                # audit: pass the inbox's real parent (created by the write below) —
                # a relative Path(".") made the hash depend on the caller's cwd
                _m, _f = sync_md.extract_fields(_card, inbox.parent, None, dry_run=True)
                _new_tags = list(_card.tags) + (["ai-draft"] if "ai-draft" not in _card.tags else [])
                _h = sync_md.compute_card_hash(_deck, _m, _f, _new_tags, None, status="draft")  # F5
                block = sync_md.upsert_directive(block, "anki-hash", _h)
                block = sync_md.upsert_directive(block, "anki-mod", str(int(note.mod)))
            except ValueError as exc:
                print(f"WARNING: --new note {note.id}: no anki-hash stamped ({exc})", file=_sys.stderr)
            blocks.append(block)
        if inbox.exists():
            existing = inbox.read_text(encoding="utf-8")
            content = existing.rstrip("\n") + "\n\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n"
        else:
            inbox.parent.mkdir(parents=True, exist_ok=True)
            content = "---\ndeck: Inbox\nstatus: draft\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n"
        sync_md.atomic_write_text(inbox, content)
        written.append(str(inbox))
        pulled += len(new_notes)
    return pulled, written


def _fzf_pick(options: List[str], header: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            ["fzf", "--header", header, "--height=30%", "--reverse"],
            input="\n".join(options), capture_output=True, text=True,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-pull",
        description="Pull Anki-side edits back into .cards.md (two-way sync, FUT-007/015). Check-only by default.",
    )
    p.add_argument("paths", nargs="*", default=None, help="Files/dirs to scan (default: Flashcards + Vaults)")
    p.add_argument("--url", default="http://127.0.0.1:8765", help="AnkiConnect base URL")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    p.add_argument("--json", action="store_true", help="emit JSON report")
    p.add_argument("--apply", action="store_true", help="write pulled changes to .cards.md (default: check only)")
    p.add_argument("--on-conflict", choices=["skip", "pull", "push"], default="skip",
                   help="policy for cards where both sides changed (default: skip)")
    p.add_argument("--interactive", action="store_true",
                   help="fzf picker per conflict when applying (overrides --on-conflict)")
    p.add_argument("--new", action="store_true",
                   help="also import Anki-only notes (not in any .cards.md) as draft blocks in the inbox")
    p.add_argument("--inbox", default=None, help="inbox .cards.md for --new (default: paths.inbox_md)")
    p.add_argument("--new-limit", type=int, default=200, help="max Anki-only notes to import per run")
    p.add_argument("--limit", type=int, default=50, help="max states listed in human output")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths: Paths = default_paths()
    files: List[Path]
    if args.paths:
        files = sync_md.collect_target_files(args.paths)
    else:
        files = sync_md.collect_target_files(paths.scan_roots_str)

    gateway = AnkiGateway(
        paths=paths, base_url=args.url,
        db_path=Path(args.db).expanduser() if args.db else None,
        live_timeout=15.0,  # bulk notesInfo/cardsInfo over thousands of notes needs more than the 1s probe
    )
    source = gateway.channel
    if source == "none":
        print("spool-pull: neither AnkiConnect nor collection DB available.", file=sys.stderr)
        return 2

    known_ids = collect_md_note_ids(files)
    needed = sorted(known_ids)
    notes = fetch_notes(gateway, note_ids=needed)
    states, parsed = scan_files(files, notes)

    new_notes: List[NoteView] = []
    if args.new:
        # REV-003: compute fresh ids first, fetch only those payloads (was: fetch ALL notes)
        if gateway.live_available():
            all_ids = [int(i) for i in (gateway.invoke("findNotes", query="") or [])]
            fresh_ids = [i for i in all_ids if i not in known_ids][: max(0, args.new_limit)]
            new_notes = list(fetch_notes_live(gateway, fresh_ids).values())
        else:
            all_notes = fetch_notes_sqlite(gateway, note_ids=None)
            new_notes = [n for nid, n in sorted(all_notes.items()) if nid not in known_ids][: max(0, args.new_limit)]

    counts: Dict[str, int] = {}
    for s in states:
        counts[s.cls] = counts.get(s.cls, 0) + 1

    pulled = 0
    written: List[str] = []
    if args.apply:
        if source != "ankiconnect":
            all_notes = list(notes.values()) + list(new_notes)
            unmapped = sorted({n.model for n in all_notes
                               if any(re.fullmatch(r"Field\d+", k) for k in n.fields)})
            if unmapped:
                print(f"spool-pull: REFUSING --apply on source '{source}' — field names for model(s) "
                      f"{unmapped} could not be decoded offline; blank-body data loss risk. "
                      f"Open Anki (ankiconnect) and retry.", file=sys.stderr)
                return 2
        inbox = Path(args.inbox).expanduser() if args.inbox else paths.inbox_md
        pulled, written = apply_pull(
            files, parsed, states, notes,
            on_conflict=args.on_conflict, interactive=args.interactive,
            new_notes=new_notes if args.new else [], inbox=inbox,
        )

    report = PullReport(
        source=source, apply=args.apply, on_conflict=args.on_conflict,
        files_scanned=len(files), counts=counts, states=states,
        new_notes=[n.to_dict() for n in new_notes], pulled=pulled, written_files=written,
    )
    if args.json:
        output.print_json(report.to_dict())
    else:
        print(f"== Spool Pull ==  source: {source}  mode: {'APPLY' if args.apply else 'check'}  "
              f"files: {len(files)}")
        for k in (IN_SYNC, ANKI_CHANGED, MD_CHANGED, CONFLICT, MISSING, DRAFT, UNSYNCED):
            if counts.get(k):
                print(f"  {k}: {counts[k]}")
        show = [s for s in states if s.cls in (ANKI_CHANGED, MD_CHANGED, CONFLICT, MISSING)]
        if show:
            print("")
            print(output.render_table(
                ["CLASS", "FILE", "#", "ANKI-ID", "DECK", "DETAIL"],
                [[s.cls, Path(s.file).name, str(s.index + 1), str(s.anki_id), s.deck, s.detail]
                 for s in show[: max(1, args.limit)]],
            ))
        if new_notes:
            print("")
            print(f"Anki-only notes (would import as drafts): {len(new_notes)}")
            print(output.render_table(
                ["ANKI-ID", "DECK", "MODEL", "PREVIEW"],
                [[str(n.id), n.deck, n.model, n.preview[:80]] for n in new_notes[: max(1, args.limit)]],
            ))
        if args.apply:
            print("")
            print(f"pulled: {pulled}  written files: {len(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
