"""Every link in the guides leads somewhere a clone has.

The READMEs and the report send a reader to files by link. A link to a file that exists on
the author's machine and not in the repository (an ignored folder, a file never added) is
the easiest promise to break, so each link is checked against what git tracks or would
add, never against the disk alone. A link with an anchor must find its heading.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path("..").resolve()
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$", re.MULTILINE)


def _in_a_clone() -> set[str]:
    """Every file git tracks, or would add: what a clone holds after the next commit."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not inside the git repository")
    return set(listed.splitlines())


def _guides(files: set[str]) -> list[str]:
    """The pages written to guide a reader: every README, the report, the evaluation's pages."""
    return sorted(
        name
        for name in files
        if name.endswith(".md")
        and (
            name.rsplit("/", 1)[-1] == "README.md"
            or name.startswith(("docs/report/", "eval/final/"))
        )
        and "/runs/" not in name
        and "/rating/" not in name
    )


def _anchor_of(heading: str) -> str:
    """The anchor GitHub gives a heading: small letters, no punctuation, hyphens for spaces."""
    text = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def test_every_link_of_a_guide_is_in_the_repository() -> None:
    files = _in_a_clone()
    folders = {name.rsplit("/", 1)[0] for name in files if "/" in name}
    folders |= {
        folder[:cut] for folder in folders for cut in range(len(folder)) if folder[cut] == "/"
    }
    broken = []
    for guide in _guides(files):
        text = (ROOT / guide).read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path, _, anchor = target.partition("#")
            here = Path(guide).parent
            found = (here / path).as_posix() if path else guide
            found = Path(re.sub(r"/$", "", found)).as_posix()
            parts: list[str] = []
            for part in found.split("/"):
                if part == "..":
                    parts.pop()
                elif part != ".":
                    parts.append(part)
            found = "/".join(parts)
            if found not in files and found not in folders and found != "":
                broken.append(f"{guide}: {target} (no such file in the repository)")
                continue
            if anchor and found.endswith(".md"):
                page = (ROOT / found).read_text(encoding="utf-8")
                if anchor not in {_anchor_of(title) for title in HEADING.findall(page)}:
                    broken.append(f"{guide}: {target} (no such heading)")

    assert not broken, "\n".join(broken)


def test_the_guides_exist_where_the_readme_sends_a_reader() -> None:
    files = _in_a_clone()

    for guide in (
        "README.md",
        "backend/README.md",
        "backend/src/dawalink/agent/README.md",
        "backend/tests/README.md",
        "frontend/README.md",
        "docs/README.md",
        "docs/report/technical_report.md",
        "eval/README.md",
        "eval/final/README.md",
    ):
        assert guide in files, guide
