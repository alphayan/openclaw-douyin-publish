"""Regression tests for OpenClaw skill package shape (see implementation plan)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_MD = ROOT / "SKILL.md"
README_MD = ROOT / "README.md"
PYPROJECT = ROOT / "pyproject.toml"


def _split_frontmatter(text: str) -> tuple[str, str]:
    assert text.startswith("---\n")
    _, rest = text.split("---\n", 1)
    frontmatter, body = rest.split("\n---\n", 1)
    return frontmatter, body


def test_skill_frontmatter_name_is_snake_case() -> None:
    frontmatter, _ = _split_frontmatter(SKILL_MD.read_text(encoding="utf-8"))
    assert "name: douyin_publisher_py" in frontmatter


def test_skill_description_is_single_line() -> None:
    frontmatter, _ = _split_frontmatter(SKILL_MD.read_text(encoding="utf-8"))
    match = re.search(r"^description:\s*(.+)$", frontmatter, re.MULTILINE)
    assert match is not None
    assert "\n" not in match.group(1)


def test_skill_body_has_required_sections() -> None:
    _, body = _split_frontmatter(SKILL_MD.read_text(encoding="utf-8"))
    for heading in [
        "## What This Skill Does",
        "## When To Use",
        "## Commands",
        "## Rules",
        "## Failure Handling",
        "## More Details",
    ]:
        assert heading in body


def test_readme_describes_skill_runtime_repo() -> None:
    readme = README_MD.read_text(encoding="utf-8")
    assert "OpenClaw" in readme
    assert "ClawHub" in readme
    assert "[`SKILL.md`](SKILL.md)" in readme


def test_pyproject_has_project_urls() -> None:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    urls = data["project"]["urls"]
    assert "Homepage" in urls
    assert "Repository" in urls
    assert "Issues" in urls


def test_package_version_matches_pyproject() -> None:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    package_ns: dict[str, str] = {}
    exec((ROOT / "src/douyin_publisher/__init__.py").read_text(encoding="utf-8"), package_ns)
    assert package_ns["__version__"] == data["project"]["version"]
