"""Skill-definition validation tests.

Independent gate over the six ``SKILL.md`` frontmatter contracts that W1D
normalized. Fixtures in ``tests/skills/fixtures/`` act as the authoritative
specification — if a skill drifts away from the contract, the test fails and
the fix is to update the skill, not the fixture.

The harness is deliberately pure-stdlib + pyyaml: no ``fastmcp``, ``cyclopts``,
or ``codeprobe`` imports. It inspects Markdown + YAML only, which keeps it fast
and deterministic.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

FIXTURES_DIR = Path(__file__).parent / "fixtures"
REPO_ROOT = Path(__file__).parent.parent.parent


def _load_fixture(path: Path) -> dict:
    """Parse a fixture YAML file into a dict.

    Args:
        path: Absolute path to a fixture YAML file.

    Returns:
        The parsed fixture config.
    """
    return yaml.safe_load(path.read_text())


def _parse_skill(skill_path: Path) -> tuple[dict, str]:
    """Parse YAML frontmatter and body from a ``SKILL.md`` file.

    Args:
        skill_path: Absolute path to a ``SKILL.md`` file.

    Returns:
        A tuple of ``(frontmatter_dict, body_text)``.
    """
    text = skill_path.read_text()
    if not text.startswith("---"):
        pytest.fail(f"{skill_path} missing frontmatter fence")
    end = text.find("\n---", 3)
    if end == -1:
        pytest.fail(f"{skill_path} malformed frontmatter fence")
    fm_raw = text[3:end].strip()
    body = text[end + 4 :]
    try:
        fm = yaml.safe_load(fm_raw)
    except yaml.YAMLError as e:
        pytest.fail(f"{skill_path} invalid YAML frontmatter: {e}")
    return fm or {}, body


def _all_fixtures() -> list[Path]:
    """Return all fixture YAML paths sorted by stem for stable IDs."""
    return sorted(FIXTURES_DIR.glob("*.yaml"))


@pytest.mark.parametrize("fixture_path", _all_fixtures(), ids=lambda p: p.stem)
def test_skill_frontmatter(fixture_path: Path) -> None:
    """Validate frontmatter contract: name regex, imperative verb, required phrases, body sections.

    Args:
        fixture_path: Path to the fixture YAML describing the skill contract.
    """
    cfg = _load_fixture(fixture_path)
    skill_path = REPO_ROOT / cfg["skill_path"]
    assert skill_path.exists(), f"skill file missing: {skill_path}"
    fm, body = _parse_skill(skill_path)

    # (1) name regex
    name = fm.get("name", "")
    assert re.match(cfg["name_regex"], name), f"name {name!r} does not match {cfg['name_regex']!r}"

    # (2) description imperative-verb prefix
    desc = fm.get("description", "")
    first_word = desc.split()[0] if desc else ""
    # Strip quotes/punctuation
    first_word = first_word.strip("\"'` ").rstrip(",.:")
    assert first_word in cfg["imperative_verbs"], (
        f"description first word {first_word!r} not in {cfg['imperative_verbs']!r}"
    )

    # (3) required phrases (case-insensitive)
    desc_lower = desc.lower()
    for phrase in cfg.get("required_phrases", []):
        assert phrase.lower() in desc_lower, f"description missing required phrase: {phrase!r}"

    # (4) required body sections
    for heading in cfg.get("required_body_sections", []):
        # Match markdown heading: ##, ###, etc.
        pattern = rf"^#{{1,6}}\s+{re.escape(heading)}\b"
        assert re.search(pattern, body, re.MULTILINE), f"body missing section: ## {heading}"


@pytest.mark.parametrize("fixture_path", _all_fixtures(), ids=lambda p: p.stem)
def test_skill_triggers(fixture_path: Path) -> None:
    """Sanity-check positive triggers have semantic overlap with the description.

    This is a heuristic, not a perfect classifier — it catches obvious drift
    such as a description that no longer mentions the skill's domain.

    Args:
        fixture_path: Path to the fixture YAML describing the skill contract.
    """
    cfg = _load_fixture(fixture_path)
    skill_path = REPO_ROOT / cfg["skill_path"]
    fm, _ = _parse_skill(skill_path)
    desc = fm.get("description", "").lower()

    # Positive: at least one noun from the trigger should appear in the description
    for prompt in cfg.get("positive_triggers", []):
        tokens = [t for t in re.findall(r"[a-z]+", prompt.lower()) if len(t) > 3]
        overlap = any(t in desc for t in tokens)
        assert overlap, (
            f"positive trigger {prompt!r} has no token overlap with description of {fm.get('name')}"
        )


@pytest.mark.parametrize("fixture_path", _all_fixtures(), ids=lambda p: p.stem)
def test_skill_do_not_use_clause(fixture_path: Path) -> None:
    """Assert every skill description carries a ``DO NOT use`` clause per W1D.

    Args:
        fixture_path: Path to the fixture YAML describing the skill contract.
    """
    cfg = _load_fixture(fixture_path)
    skill_path = REPO_ROOT / cfg["skill_path"]
    fm, _ = _parse_skill(skill_path)
    desc = fm.get("description", "").lower()
    assert "do not use" in desc, f"{fm.get('name')} missing 'DO NOT use' clause"
