#!/usr/bin/env python3
"""
image_occlusion.py - `spool-image-occlusion` (FUT-002): native Anki Image Occlusion
pipeline.

Input: a diagram image (grim/slurp screenshot, loom tapestry export, vault asset).
Default mode OCRs the image with tesseract (TSV word boxes), merges words into
label-level boxes, filters filler/stopwords (LEARNING-CONSTITUTION: occlude
structurally meaningful labels, not filler words [P2,P8,P22]), and writes a
`status: draft` `.cards.md` block with `<!-- model: Image Occlusion -->` +
`<!-- occlusions: <json> -->` (relative-coordinate shapes, native Anki format).
`--manual boxes.txt` takes explicit `x,y,w,h` pixel boxes instead of OCR.
`--to-anki` additionally creates the note live via AnkiConnect (media upload +
addNote, suspended + `ai-draft` tag = gated) and stamps anki-id/anki-hash.
`--preview out.html` renders an HTML overlay to eyeball the masks.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import base64
import json
import re
from html import escape as html_escape
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from spool import sync_md
from spool.core import output
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths

IO_MODEL = "Image Occlusion"

#: filler words never worth occluding [P4,P11,P22]
OCCLUDE_STOPWORDS = {
    "the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "was",
    "be", "by", "at", "as", "for", "with", "from", "this", "that", "it", "its",
    "if", "then", "than", "but", "not", "no", "yes", "do", "does", "did",
}

MIN_WORD_CONF = 60.0
MIN_WORD_LEN = 3
MIN_BOX_H = 8


# ---------------------------------------------------------------------------
# Image dimensions (PNG/JPEG without PIL)
# ---------------------------------------------------------------------------

def image_size(path: Path) -> Tuple[int, int]:
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        if len(data) < 24:
            raise ValueError(f"truncated PNG: {path}")
        w, h = struct.unpack(">II", data[16:24])
        if w <= 0 or h <= 0:
            raise ValueError(f"invalid PNG dimensions {w}x{h}: {path}")
        return w, h
    if data[:2] == b"\xff\xd8":  # JPEG: scan for SOF0/2
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker == 0xFF:  # REV-006: fill byte — skip
                i += 1
                continue
            if 0xD0 <= marker <= 0xD9:  # REV-006: standalone markers (RSTn/SOI/EOI) have no length
                i += 2
                continue
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                if w <= 0 or h <= 0:
                    raise ValueError(f"invalid JPEG dimensions {w}x{h}: {path}")
                return w, h
            if i + 4 > len(data):
                break
            seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
            if seg_len < 2:
                i += 2
                continue
            i += 2 + seg_len
    raise ValueError(f"cannot determine image size of {path} (PNG/JPEG only)")


# ---------------------------------------------------------------------------
# OCR boxes (tesseract TSV), injectable runner for tests
# ---------------------------------------------------------------------------

Box = Tuple[int, int, int, int]  # x, y, w, h (pixels)


def run_tesseract_tsv(image: Path, lang: str, psm: int,
                      runner: Callable = subprocess.run) -> str:
    proc = runner(
        ["tesseract", str(image), "stdout", "-l", lang, "--psm", str(psm), "tsv"],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"tesseract failed: {proc.stderr[:300]}")
    return proc.stdout


def parse_tesseract_tsv(tsv: str) -> List[Tuple[Box, str, float]]:
    """Return [(box, text, conf)] for word-level rows worth considering."""
    out: List[Tuple[Box, str, float]] = []
    for line in tsv.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        try:
            level = int(cols[0])
            left, top, width, height = (int(cols[6]), int(cols[7]), int(cols[8]), int(cols[9]))
            conf = float(cols[10])
        except ValueError:
            continue
        text = cols[11].strip()
        if level == 5 and conf >= MIN_WORD_CONF and len(text) >= MIN_WORD_LEN:
            out.append(((left, top, width, height), text, conf))
    return out


def is_meaningful(text: str) -> bool:
    t = text.lower().strip(".,;:!?()[]\"'")
    return len(t) >= MIN_WORD_LEN and t not in OCCLUDE_STOPWORDS and any(c.isalnum() for c in t)


def merge_line_boxes(words: List[Tuple[Box, str, float]], y_tol: int = 12) -> List[Box]:
    """Merge words on the same visual line into label-level boxes (spatial contiguity [P8])."""
    lines: List[List[Tuple[Box, str]]] = []
    for box, text in sorted(words, key=lambda w: (w[0][1], w[0][0])):
        x, y, w, h = box
        for line in lines:
            _, ly, _, lh = line[0][0]
            if abs(y - ly) <= y_tol or abs((y + h) - (ly + lh)) <= y_tol:
                line.append((box, text))
                break
        else:
            lines.append([(box, text)])
    boxes: List[Box] = []
    for line in lines:
        line.sort(key=lambda w: w[0][0])
        x0 = min(b[0] for b, _ in line)
        y0 = min(b[1] for b, _ in line)
        x1 = max(b[0] + b[2] for b, _ in line)
        y1 = max(b[1] + b[3] for b, _ in line)
        box = (x0, y0, x1 - x0, y1 - y0)
        if box[3] >= MIN_BOX_H:
            boxes.append(box)
    return boxes


def ocr_label_boxes(image: Path, lang: str = "eng", psm: int = 11,
                    runner: Callable = subprocess.run) -> List[Box]:
    words = [(b, t) for b, t, c in parse_tesseract_tsv(run_tesseract_tsv(image, lang, psm, runner))
             if is_meaningful(t)]
    return merge_line_boxes(words)


def parse_manual_boxes(spec: str) -> List[Box]:
    boxes: List[Box] = []
    for line in spec.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.replace(",", " ").split()]
        if len(parts) != 4:
            raise ValueError(f"bad box line (want 'x y w h'): {line!r}")
        boxes.append(tuple(int(p) for p in parts))  # type: ignore[return-value]
    return boxes


def build_shapes(boxes: List[Box], img_w: int, img_h: int, max_masks: int = 12) -> List[Dict[str, float]]:
    """Pixel boxes -> native Anki relative-coordinate shapes, sorted reading order, capped."""
    shapes = []
    for x, y, w, h in sorted(boxes, key=lambda b: (b[1], b[0]))[:max_masks]:
        shapes.append({
            "x": round(x / img_w, 4), "y": round(y / img_h, 4),
            "w": round(w / img_w, 4), "h": round(h / img_h, 4),
        })
    return shapes


# ---------------------------------------------------------------------------
# Note / .cards.md block construction
# ---------------------------------------------------------------------------

def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header: str,
                  extra: str, media_ref: str) -> str:
    occlusions_json = json.dumps(shapes, separators=(",", ":"))
    # REV-006/007: sanitize directive interpolations (no newlines / comment
    # terminators). Loop to a fixed point — nested tokens would otherwise re-form
    # a live `<!-- ... -->` directive after a single removal pass.
    def _clean(v: object) -> str:
        out = re.sub(r"[\r\n]+", " ", str(v))
        while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
            nxt = out.replace("<!--", "").replace("-->", "")
            if nxt == out:
                return out
            out = nxt
        return out
    # REV-009 (F12): the image filename/stem and media ref land inside the block body —
    # a file named `x<!-- status: approved -->.png` used to inject a live directive.
    deck, header, extra = _clean(deck), _clean(header), _clean(extra)
    stem, media_ref = _clean(image.stem), _clean(media_ref)
    lines = [
        f"<!-- model: {IO_MODEL} -->",
        "<!-- status: draft -->",
        f"<!-- deck: {deck} -->",
        "<!-- tags: image-occlusion -->",  # REV-004: keep sync_md's effective_tags == pushed tags
        f"<!-- occlusions: {occlusions_json} -->",
        f"<!-- source: image-occlusion -->",
        "",
        f"Image: ![{stem}]({media_ref})",
        f"Header: {header or stem}",
        f"Back Extra: {extra or 'Identify the occluded labels.'}",
        "Comments: ",
    ]
    return "\n".join(lines)


def build_note_fields(shapes_json: str, media_name: str, header: str, extra: str) -> Dict[str, str]:
    return {
        "Occlusion": shapes_json,  # raw JSON — must NOT be HTML-escaped
        "Image": f'<img src="{media_name}">',
        "Header": header,
        "Back Extra": extra,
        "Comments": "",
    }


def write_preview(html_path: Path, image: Path, shapes: List[Dict[str, float]],
                  img_w: int, img_h: int) -> None:
    divs = "\n".join(
        f'<div style="position:absolute;left:{s["x"] * 100:.2f}%;top:{s["y"] * 100:.2f}%;'
        f'width:{s["w"] * 100:.2f}%;height:{s["h"] * 100:.2f}%;'
        f'background:rgba(255,80,80,.55);border:1px solid red;"></div>'
        for s in shapes
    )
    html_path.write_text(
        "<!doctype html><html><body style='margin:0'>"
        f'<div style="position:relative;width:{img_w}px;height:{img_h}px">'
        f'<img src="{html_escape(image.name)}" width="{img_w}">'
        f"{divs}</div></body></html>",
        encoding="utf-8",
    )


def append_block(out_path: Path, block: str) -> None:
    if out_path.exists():
        content = out_path.read_text(encoding="utf-8").rstrip("\n") + "\n\n---\n\n" + block + "\n"
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        content = "---\nstatus: draft\n---\n\n" + block + "\n"
    sync_md.atomic_write_text(out_path, content)


def push_to_anki(gateway: AnkiGateway, deck: str, fields: Dict[str, str],
                 image_path: Path, tags: List[str]) -> Dict[str, Any]:
    """Upload media + addNote (suspended, ai-draft tag) — the gated live path."""
    data = image_path.read_bytes()
    digest = base64.b64encode(data).decode("ascii")
    import hashlib
    # REV-006: same omarchy_<digest>_ prefix as sync_md so uploads dedupe instead of drifting
    media_name = f"omarchy_{hashlib.sha1(data).hexdigest()[:8]}_{image_path.name}"
    gateway.invoke("storeMediaFile", filename=media_name, data=digest)
    fields = dict(fields)
    fields["Image"] = f'<img src="{media_name}">'
    gateway.v6().invoke("createDeck", deck=deck)
    nid = gateway.invoke(
        "addNote",
        note={"deckName": deck, "modelName": IO_MODEL, "fields": fields,
              "options": {"allowDuplicate": False}, "tags": tags + ["ai-draft"]},
    )
    # REV-009 (F7): addNote commits an ACTIVE card; suspend/notesInfo are separate
    # RPCs. A failure between them used to leave an unreviewable, unsuspended note
    # with no on-disk record. Roll the note back instead of orphaning it.
    try:
        cids = gateway.invoke("findCards", query=f"nid:{nid}") or []
        if cids:
            gateway.invoke("suspend", cards=cids)
        mod = None
        info = gateway.invoke("notesInfo", notes=[int(nid)])
        if info and info[0]:
            mod = info[0].get("mod")
    except Exception as exc:
        try:
            gateway.invoke("deleteNotes", notes=[int(nid)])
            print(f"[ROLLBACK] note {nid} deleted after: {exc}", file=sys.stderr)
        except Exception as del_exc:
            print(f"[ERROR] note {nid} left in Anki (delete failed: {del_exc}); "
                  f"remove it manually — nothing was written to disk", file=sys.stderr)
        raise
    return {"note_id": int(nid), "media": media_name, "mod": mod}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-image-occlusion",
        description="FUT-002: diagram image -> native Anki Image Occlusion draft (OCR auto-masks or manual boxes).",
    )
    p.add_argument("image", type=Path, help="diagram image (PNG/JPEG)")
    p.add_argument("--deck", default="Tech::Diagrams", help="target deck (default Tech::Diagrams)")
    p.add_argument("--out", type=Path, default=None,
                   help="sidecar .cards.md (default: <image-stem>.cards.md next to the image)")
    p.add_argument("--manual", type=Path, default=None,
                   help="boxes file with 'x y w h' pixel lines (skips OCR)")
    p.add_argument("--lang", default="eng", help="tesseract language(s) for OCR (default eng)")
    p.add_argument("--psm", type=int, default=11, help="tesseract --psm (default 11, sparse text)")
    p.add_argument("--max-masks", type=int, default=12, help="cap occlusion masks (default 12)")
    p.add_argument("--header", default="", help="Header field text (default: image stem)")
    p.add_argument("--extra", default="", help="Back Extra field text")
    p.add_argument("--to-anki", action="store_true",
                   help="also create the note live via AnkiConnect (suspended, ai-draft) and stamp anki-id")
    p.add_argument("--dry-run", action="store_true", help="report masks only; write nothing")
    p.add_argument("--preview", type=Path, default=None, help="write an HTML mask preview")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--url", default=None)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    image = args.image.expanduser().resolve()
    if not image.is_file():
        print(f"spool-image-occlusion: image not found: {image}", file=sys.stderr)
        return 2
    img_w, img_h = image_size(image)

    if args.manual:
        boxes = parse_manual_boxes(args.manual.read_text(encoding="utf-8"))
        source = "manual"
    else:
        boxes = ocr_label_boxes(image, lang=args.lang, psm=args.psm)
        source = f"ocr:{args.lang}"
    shapes = build_shapes(boxes, img_w, img_h, max_masks=args.max_masks)
    shapes_json = json.dumps(shapes, separators=(",", ":"))

    out_path = args.out or image.with_suffix(".cards.md")
    block = note_to_block(image, shapes, args.deck,
                          args.header or image.stem, args.extra, image.name)

    result: Dict[str, Any] = {
        "image": str(image), "size": [img_w, img_h], "mask_source": source,
        "boxes": len(boxes), "masks": len(shapes), "shapes": shapes,
        "deck": args.deck, "out": str(out_path), "dry_run": args.dry_run,
    }

    if args.preview:
        write_preview(args.preview.expanduser(), image, shapes, img_w, img_h)
        result["preview"] = str(args.preview)

    if args.to_anki and not args.dry_run:
        # REV-003: check live Anki BEFORE mutating the .cards.md on disk
        _paths = default_paths()
        _gw = AnkiGateway(paths=_paths, base_url=args.url or "http://127.0.0.1:8765")
        if not _gw.live_available():
            print("spool-image-occlusion: --to-anki needs live AnkiConnect (open Anki); "
                  "nothing written", file=sys.stderr)
            return 2

    if not args.dry_run:
        stamped = block
        if args.to_anki:
            paths = default_paths()
            gateway = AnkiGateway(paths=paths, base_url=args.url or "http://127.0.0.1:8765")
            fields = build_note_fields(shapes_json, "", args.header or image.stem,
                                       args.extra or "Identify the occluded labels.")
            pushed = push_to_anki(gateway, args.deck, fields, image, tags=["image-occlusion"])
            result["anki"] = pushed
            # REV-004: stamp anki-id/anki-mod/anki-hash BEFORE appending, so a
            # duplicate earlier block can never be stamped instead of the new one.
            # Hash uses the same tags sync_md will compute (block tags + ai-draft).
            card = sync_md.parse_card_block(block, 0, {"deck": args.deck})
            model, flds = sync_md.extract_fields(card, out_path.parent, None, dry_run=True)
            hash_tags = sorted(set(card.tags) | {"ai-draft"})
            h = sync_md.compute_card_hash(args.deck, model, flds, hash_tags, None,
                                          status="draft")  # N1: block is stamped draft; hash must match sync_md
            stamped = sync_md.upsert_directive(stamped, "anki-id", str(pushed["note_id"]))
            stamped = sync_md.upsert_directive(stamped, "anki-hash", h)
            if pushed.get("mod") is not None:
                stamped = sync_md.upsert_directive(stamped, "anki-mod", str(pushed["mod"]))
        append_block(out_path, stamped)
        result["written"] = str(out_path)

    if args.json:
        output.print_json(result)
    else:
        print(f"== Image Occlusion ==  {image.name} ({img_w}x{img_h})")
        print(f"masks: {len(shapes)} (source: {source})" +
              (f" -> {out_path}" if not args.dry_run else " (dry-run)"))
        for s in shapes[: args.max_masks]:
            print(f"  mask x={s['x']:.3f} y={s['y']:.3f} w={s['w']:.3f} h={s['h']:.3f}")
        if "anki" in result:
            print(f"anki: note {result['anki']['note_id']} (suspended, ai-draft) media={result['anki']['media']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
