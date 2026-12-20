#!/usr/bin/env python3
"""Fail when AGENTS.md, CLAUDE.md, a rules file or a skill names a repo path that does not exist."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = [ROOT / "AGENTS.md", ROOT / "CLAUDE.md", *sorted((ROOT / ".claude").glob("rules/*.md")),
        *sorted((ROOT / ".claude").glob("skills/*/SKILL.md"))]
TICKS = re.compile(r"`([^`\s]+)`")
ROOTS = ("firmware/", "card/", "webapp/", "docs/", "research/", "tools/", "releases/", "pages/", "devkit/",
         "debug-log/", ".claude/", ".github/")
# Named on purpose: retired, a build output or a download URL.
SKIP = {"research/NOTES.md", "webapp/dist", "releases/latest/download/DEBUG.TXT"}
PLACEHOLDER = re.compile(r"[*<>{}$~]|\bAREA\b|\bX\b|vX|BUILD|NAME|\.\.\.")


def candidates(text):
    for tok in TICKS.findall(text):
        tok = tok.rstrip(".,:;)")
        if tok.startswith(ROOTS) and tok not in SKIP and not PLACEHOLDER.search(tok):
            yield tok


def main():
    bad = []
    for doc in DOCS:
        if not doc.exists():
            continue
        for tok in sorted(set(candidates(doc.read_text()))):
            if not (ROOT / tok).exists():
                bad.append(f"{doc.relative_to(ROOT)}: {tok}")
    for line in bad:
        print(line)
    print("doc paths: ok" if not bad else f"doc paths: {len(bad)} missing")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
