#!/usr/bin/env python3
"""The lab notebook in research/notes/: one file per entry, an index made from their headers.

  notes.py split [FILE]  move the "## " sections below the marker in research/NOTES.md (or FILE) into entries
  notes.py index         write research/notes/INDEX.md from the entries
  notes.py check         exit 1 if an entry's header is wrong, INDEX.md is stale, NOTES.md holds sections, or an
                         area summary has a dead link or is older than its area's newest entry

An entry is research/notes/YYYY-MM-DD-slug.md: a header, then the section as written, starting at its "## " line.
An area summary is research/notes/areas/AREA.md: what is true now in that area, each fact linked to its entries.
"""
import re
import sys
from pathlib import Path

RESEARCH = Path(__file__).resolve().parent.parent
NOTES_DIR = RESEARCH / "notes"
INDEX = NOTES_DIR / "INDEX.md"
NOTEBOOK = RESEARCH / "NOTES.md"
SUMMARIES = NOTES_DIR / "areas"
NO_SUMMARY = ("misc", "releases", "bugs")  # cut across every area: the index serves them
MARKER = "<!-- notes.py split: sections below this line become entries -->"

STATUSES = ("camera-tested", "emulator", "browser", "analysis", "record", "unstated")
NOT_CAMERA = re.compile(r"not (camera-tested|cam\w*)|nothing (on the camera|camera-tested)|"
                        r"camera (test|run) (pending|next)|camera-only|no camera (build|result)", re.I)
STATUS_RULES = (  # first match wins: an entry with any camera result is camera-tested
    ("camera-tested", r"camera-tested|camera tested|camera result|\bPASS\b|on the camera|; camera[;,)]|"
                      r"\(camera[;,)]|camera bisection|camera photos|camera, then"),
    ("emulator", r"emulator|om-emu"),
    ("browser", r"browser|vitest|dev server"),
    ("analysis", r"analysis|static|read only|read \d|research|feasibility|first look|design|"
                 r"what it would take|how .* did it"),
    ("record", r"releas|owner|decision|ON HOLD|wrap-up|prepared|\bv0\.\d+(\.\d+)?(-\w+)? \(|beta\d? \(|"
               r"test version|which films|tried and dropped"),
)
AREAS = {
    "grain": r"grain",
    "halation": r"halation|glow",
    "shading": r"shading|vignette|vigfix",
    "split-tone": r"split ton",
    "films": r"film sim|\bfilms?\b(?! rolls?)|film list|signature looks|colour-matched|\bCURVES\.BIN|"
             r"film iso|film wb|#86|#99|#125|card grain|card swap",
    "film-rolls": r"film rolls?|film mode",
    "tone-colour": r"curve|blacks|whites|highlight ?& ?shadow|tone balance|\brgb\b|r / g / b|\bmix\b|"
                   r"h / s / l|colou?r wheel|sliders|sharp|colour profile|hue|wb|white balance",
    "borders": r"border|frame ?lines?|framing lines",
    "crop": r"crop|aspect|magnify|#97|#105",
    "buttons-dials": r"button|delete|up key|fn lever|dial swap|lowest s/s|iso-a|dial label|#101|"
                     r"peaking|dial turn|dials step",
    "screen-info": r"screen info|shooting-screen|remaining movie|firmware version",
    "menus": r"picture mode|editor|extras|\bpage\b|menu|\brows?\b|stars|grid rows|film page|"
             r"info guides|dial click|framing lines",
    "debug-log": r"debug log",
    "code-space": r"space|section|\bgx\d|memory probe|code block",
    "start-up": r"start-up|switch-on|switching on|boot|early-load|at start",
    "video": r"video",
    "custom-modes": r"custom mode|per-mode|\bc5\b|camera memory|#116|#41\b",
    "looklab": r"looklab|control panel|photo code|spektrafilm|tour|calibration|preview",
    "performance": r"speed|faster|perf\b|cheaper|\bcost\b|gives its cpu",
    "bugs": r"#\d+|reboot|freeze|restarts|boot-loop|boot loop|bug|lost on|flash\b|wiped",
    "releases": r"^v0\.\d|\brelease|test \d+[:a-z ]|-dev test|beta\d*\b|\balpha\b|candidate|fixes2?\b|"
                r"combined test|r[345]:",
    "tooling": r"\btools?\b|emulator traces|hooks\.json|e-p7|porting|cakelesscoder",
    "stock-reuse": r"stock reuse|reuse stock|stock routine",
}
DATE = re.compile(r"(20\d\d-\d\d-\d\d)")
FENCE = re.compile(r"^(```|~~~)")


def sections(lines):
    pre, out, cur, fenced = [], [], None, False
    for line in lines:
        if FENCE.match(line):
            fenced = not fenced
        if line.startswith("## ") and not fenced:
            cur = [line]
            out.append(cur)
        elif cur is None:
            pre.append(line)
        else:
            cur.append(line)
    return pre, out


def short_title(heading):
    """The heading without "## ", a leading date and the trailing "(date; status; branch)" note."""
    t = heading[3:].strip()
    t = re.sub(r"^20\d\d-\d\d-\d\d\s*(:|—|-)\s*", "", t)
    m = re.search(r"\s*\((?=[^()]*20\d\d-\d\d)[^()]*(\([^()]*\)[^()]*)*\)", t)
    if m and m.start() > 0:
        t = (t[:m.start()] + t[m.end():]).strip(" :;")
    t = re.sub(r"\s*\([^()]*\b(pkg|GUIDES|tree|om3/|out-)[^()]*\)", "", t)
    t = re.sub(r"\s+—\s+(pkg|built|out-|om3/).*", "", t)
    return t


def slugify(text, limit=45):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(s) > limit:
        s = s[:limit].rsplit("-", 1)[0]
    return s or "entry"


def classify(heading):
    said = NOT_CAMERA.sub("", heading)
    status = next((s for s, rx in STATUS_RULES if re.search(rx, said, re.I)), "unstated")
    areas = [a for a, rx in AREAS.items() if re.search(rx, short_title(heading), re.I)]
    branch = re.search(r"branch(?:es)? `?([\w./-]+[\w-])`?", heading)
    issues = sorted({int(n) for n in re.findall(r"#(\d+)", heading)})
    return status, areas, branch.group(1) if branch else None, issues


def header(fields):
    out = ["---"]
    for k, v in fields.items():
        if v is None or v == []:
            continue
        out.append(f"{k}: [{', '.join(map(str, v))}]" if isinstance(v, list) else f"{k}: {v}")
    return out + ["---", ""]


def read_header(path):
    text = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n\n", text, re.S)
    if not m:
        return None, text
    fields = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(": ")
        fields[k] = [x.strip() for x in v[1:-1].split(",") if x.strip()] if v.startswith("[") else v
    return fields, text[m.end():]


def split(path):
    lines = path.read_text().splitlines(keepends=True)
    cut = next((i + 1 for i, l in enumerate(lines) if l.strip() == MARKER), None)
    head, body = (lines, []) if cut is None else (lines[:cut], lines[cut:])
    if cut is None:  # a whole notebook: keep its preamble, take every section
        pre, secs = sections(lines)
        head = None
    else:
        pre, secs = sections(body)
        if "".join(pre).strip():
            sys.exit(f"{path}: text below the marker before the first '## ' heading")
    NOTES_DIR.mkdir(exist_ok=True)
    seq = max([int(f.get("seq", 0)) for f, _ in map(read_header, NOTES_DIR.glob("2*.md")) if f] + [0])
    date, made = "2026-11-04", []
    for sec in secs:
        heading = sec[0].rstrip("\n")
        m = DATE.search(heading)
        status, areas, branch, issues = classify(heading)
        seq += 1
        fields = {"date": m.group(1) if m else date, "dated": None if m else "inferred from the entry before",
                  "status": status, "areas": areas or ["misc"], "branch": branch, "issues": issues,
                  "seq": seq}
        date = fields["date"]
        name = f"{date}-{slugify(short_title(heading))}"
        out, n = NOTES_DIR / f"{name}.md", 2
        while out.exists() or out in made:
            out, n = NOTES_DIR / f"{name}-{n}.md", n + 1
        while sec and not sec[-1].strip():  # blank lines between sections belong to neither
            sec = sec[:-1]
        out.write_text("\n".join(header(fields)) + "\n" + "".join(sec).rstrip("\n") + "\n")
        made.append(out)
    if head is not None:
        path.write_text("".join(head))
    print(f"{len(made)} entries written to {NOTES_DIR.relative_to(RESEARCH.parent)}/")
    return made, pre


def entries():
    out = []
    for p in sorted(NOTES_DIR.glob("2*.md")):
        fields, body = read_header(p)
        heading = next((l for l in body.splitlines() if l.startswith("## ")), "## ?")
        out.append((p, fields, heading))
    return out


def render_index():
    es = entries()
    es.sort(key=lambda e: (e[1]["date"], int(e[1].get("seq", 10**6)), e[0].name), reverse=True)
    counts = {}
    for _, f, _ in es:
        for a in f["areas"]:
            counts[a] = counts.get(a, 0) + 1
    lines = ["# Lab notebook index", "",
             "Made by `python3 research/tools/notes.py index`: do not edit. One line per entry, newest first:",
             "`date status areas [title](file)`. Grep it: `grep ' grain' research/notes/INDEX.md`, or",
             "`grep -l 'TITLE' research/notes/*.md` for a section title quoted elsewhere. Statuses and areas:",
             "[`../README.md`](../README.md).", "",
             "Read an area's summary first: [`areas/AREA.md`](areas/), what is true now, linked to the entries.", "",
             "Areas: " + ", ".join(f"{a} ({n})" for a, n in sorted(counts.items())), ""]
    for p, f, heading in es:
        lines.append(f"- {f['date']} {f['status']} {','.join(f['areas'])} [{short_title(heading)}]({p.name})")
    return "\n".join(lines) + "\n"


def check():
    bad = []
    for p, f, heading in entries():
        if f is None:
            bad.append(f"{p.name}: no header")
            continue
        if not re.fullmatch(r"20\d\d-\d\d-\d\d-[a-z0-9-]+\.md", p.name) or not p.name.startswith(f.get("date", "?")):
            bad.append(f"{p.name}: name must be DATE-slug.md with the header's date")
        if f.get("status") not in STATUSES:
            bad.append(f"{p.name}: status must be one of {', '.join(STATUSES)}")
        unknown = [a for a in f.get("areas", []) if a not in AREAS and a != "misc"]
        if not f.get("areas") or unknown:
            bad.append(f"{p.name}: areas missing or unknown {unknown} (known: {', '.join(AREAS)}, misc)")
        if heading == "## ?":
            bad.append(f"{p.name}: no '## ' heading")
    if INDEX.exists() and INDEX.read_text() != render_index():
        bad.append("INDEX.md is stale: run python3 research/tools/notes.py index")
    if NOTEBOOK.exists():
        text = NOTEBOOK.read_text()
        above, _, below = text.partition(MARKER)
        if sections(above.splitlines(True))[1]:
            bad.append("NOTES.md is retired: move its '## ' sections below the marker line, then run "
                       "python3 research/tools/notes.py split")
        elif sections(below.splitlines(True))[1]:
            bad.append("NOTES.md has sections below the marker: run python3 research/tools/notes.py split")
    bad += check_summaries()
    bad += check_stock_index()
    print("\n".join(bad) or "notes: ok")
    return 1 if bad else 0


STOCK_INDEX = SUMMARIES / "stock-reuse.md"
STOCK_ADDR = re.compile(r"0x6[0-2][0-9a-f]{6}\b", re.I)
OUR_CODE = (0x60F49800, 0x60F99800)  # section 6 extension: our code, not stock


def check_stock_index():
    """An entry newer than the stock-reuse index must list each stock address it names there, or say 'stock-index: none'."""
    if not STOCK_INDEX.exists():
        return []
    fields, body = read_header(STOCK_INDEX)
    through, listed = (fields or {}).get("through", ""), body.lower()
    bad = []
    for p, f, _ in entries():
        if f.get("date", "") <= through or f.get("stock-index") == "none":
            continue
        text = read_header(p)[1]
        missing = sorted({a.lower() for a in STOCK_ADDR.findall(text)
                          if not OUR_CODE[0] <= int(a, 16) < OUR_CODE[1]} - set(re.findall(STOCK_ADDR, listed)))
        if missing:
            bad.append(f"{p.name}: names stock addresses not in areas/stock-reuse.md ({', '.join(missing[:6])}"
                       f"{', ...' if len(missing) > 6 else ''}): add the ones we call or hook there and set its "
                       f"'through:' to this entry's date, or add 'stock-index: none' to the entry's header")
    return bad


def check_summaries():
    bad, newest = [], {}
    for p, f, _ in entries():
        for a in (f or {}).get("areas", []):
            newest[a] = max(newest.get(a, ""), f["date"])
    for area in AREAS:
        path = SUMMARIES / f"{area}.md"
        if area in NO_SUMMARY:
            continue
        if not path.exists():
            continue
        fields, body = read_header(path)
        through = (fields or {}).get("through", "")
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", through):
            bad.append(f"areas/{area}.md: the header needs 'through: YYYY-MM-DD'")
        elif newest.get(area, "") > through:
            bad.append(f"areas/{area}.md is through {through}, but {area} has entries up to {newest[area]}: "
                       f"fold them in, then set 'through: {newest[area]}'")
        for link in sorted(set(re.findall(r"\]\(\.\./([^)#]+)\)", body))):
            if not (NOTES_DIR / link).exists():
                bad.append(f"areas/{area}.md: dead link ../{link}")
    for path in SUMMARIES.glob("*.md") if SUMMARIES.exists() else []:
        if path.stem not in AREAS:
            bad.append(f"areas/{path.name}: not an area in notes.py AREAS")
    return bad


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "split":
        split(Path(sys.argv[2]) if len(sys.argv) > 2 else NOTEBOOK)
        INDEX.write_text(render_index())
    elif cmd == "index":
        INDEX.write_text(render_index())
    elif cmd == "check":
        sys.exit(check())
    else:
        sys.exit(__doc__)
