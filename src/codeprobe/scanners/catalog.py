"""Declarative scanner catalog with metadata for config-driven selection.

Replaces the hardcoded ``SCANNER_REGISTRY`` in ``runner.py`` with a richer
:class:`ScannerSpec` dataclass that carries language/IaC affinity, install
commands, and SARIF capability flags. The :func:`select_scanners` function
picks scanners based on a :class:`~codeprobe.detect.ProjectProfile`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from codeprobe.detect import ProjectProfile


@dataclass(frozen=True)
class ScannerSpec:
    """Metadata for a single scanner.

    Attributes:
        name: Short identifier (e.g. ``"ruff"``).
        module: Full module path (e.g. ``"codeprobe.scanners.ruff"``).
        languages: Languages this scanner applies to. Empty means all languages.
        iac_types: IaC types this scanner applies to. Empty means no IaC affinity.
        needs_src_dir: Whether the scanner accepts a ``src_dir`` parameter.
        sarif_native: Whether the tool outputs SARIF natively.
        install_cmd: How to install/invoke the tool (for availability checks).
        category: Scanner category (lint, typecheck, sast, secrets, deps, complexity, dead-code, graph, api).
        contracts: API contract types this scanner applies to (e.g. ``"openapi"``).
            Empty means no contract affinity.
        pre_commit_cmd: Command template for pre-commit hook (supports ``{staged_files}``, ``{src_dir}``).
        pre_commit_glob: Glob pattern to filter staged files for the pre-commit hook.
        pre_commit_stage_fixed: Whether lefthook should re-stage files fixed by the pre-commit command.
        pre_push_cmd: Command template for pre-push hook (supports ``{src_dir}``, ``{lockfile}``).
    """

    name: str
    module: str
    languages: frozenset[str]
    iac_types: frozenset[str]
    needs_src_dir: bool
    sarif_native: bool
    install_cmd: str
    category: str
    contracts: frozenset[str] = frozenset()
    pre_commit_cmd: str | None = None
    pre_commit_glob: str | None = None
    pre_commit_stage_fixed: bool = False
    pre_push_cmd: str | None = None


# ---- Catalog ----------------------------------------------------------------

SCANNER_CATALOG: dict[str, ScannerSpec] = {
    # Python
    "ruff": ScannerSpec(
        "ruff",
        "codeprobe.scanners.ruff",
        frozenset({"python"}),
        frozenset(),
        True,
        True,
        "uvx ruff",
        "lint",
        pre_commit_cmd="uvx ruff check --fix {staged_files}",
        pre_commit_glob="*.py",
        pre_commit_stage_fixed=True,
        pre_push_cmd="uvx ruff check {src_dir}",
    ),
    "ty": ScannerSpec(
        "ty",
        "codeprobe.scanners.ty",
        frozenset({"python"}),
        frozenset(),
        True,
        False,
        "uvx ty",
        "typecheck",
        pre_commit_cmd="uv run ty check {src_dir}",
        pre_push_cmd="uv run ty check {src_dir}",
    ),
    "bandit": ScannerSpec(
        "bandit",
        "codeprobe.scanners.bandit",
        frozenset({"python"}),
        frozenset(),
        True,
        True,
        "uv run bandit",
        "sast",
        pre_push_cmd="uv run bandit -c pyproject.toml -r {src_dir} --severity-level=high --confidence-level=high",
    ),
    "vulture": ScannerSpec(
        "vulture",
        "codeprobe.scanners.vulture",
        frozenset({"python"}),
        frozenset(),
        True,
        False,
        "uvx vulture",
        "dead-code",
    ),
    "radon": ScannerSpec(
        "radon",
        "codeprobe.scanners.radon",
        frozenset({"python"}),
        frozenset(),
        True,
        False,
        "uvx radon",
        "complexity",
    ),
    # Cross-language
    "semgrep": ScannerSpec(
        "semgrep",
        "codeprobe.scanners.semgrep",
        frozenset(),
        frozenset(),
        True,
        True,
        "semgrep",
        "sast",
        pre_push_cmd="semgrep scan --config auto --config p/owasp-top-ten --quiet {src_dir}",
    ),
    "betterleaks": ScannerSpec(
        "betterleaks",
        "codeprobe.scanners.betterleaks",
        frozenset(),
        frozenset(),
        False,
        True,
        "betterleaks",
        "secrets",
        pre_commit_cmd="betterleaks git --pre-commit --staged --no-banner",
        pre_push_cmd="betterleaks git --no-banner .",
    ),
    "osv": ScannerSpec(
        "osv",
        "codeprobe.scanners.osv",
        frozenset(),
        frozenset(),
        False,
        True,
        "osv-scanner",
        "deps",
        pre_push_cmd=(
            'osv-scanner scan --lockfile {lockfile} || echo "OSV-Scanner found vulnerabilities (informational)"'
        ),
    ),
    "gitnexus": ScannerSpec(
        "gitnexus", "codeprobe.scanners.gitnexus", frozenset(), frozenset(), False, False, "gitnexus", "graph"
    ),
    # TypeScript / JavaScript
    "biome": ScannerSpec(
        "biome",
        "codeprobe.scanners.biome",
        frozenset({"typescript"}),
        frozenset(),
        True,
        False,
        "npx @biomejs/biome",
        "lint",
        pre_commit_cmd="npx @biomejs/biome check --write {staged_files}",
        pre_commit_glob="*.{ts,tsx,js,jsx}",
        pre_commit_stage_fixed=True,
        pre_push_cmd="npx @biomejs/biome check {src_dir}",
    ),
    "tsc": ScannerSpec(
        "tsc",
        "codeprobe.scanners.tsc",
        frozenset({"typescript"}),
        frozenset(),
        False,
        False,
        "npx tsc",
        "typecheck",
        pre_push_cmd="npx tsc --noEmit",
    ),
    # IaC
    "checkov": ScannerSpec(
        "checkov",
        "codeprobe.scanners.checkov",
        frozenset(),
        frozenset({"terraform", "cloudformation", "docker", "kubernetes"}),
        False,
        True,
        "checkov",
        "sast",
    ),
    "docker_compose": ScannerSpec(
        "docker_compose",
        "codeprobe.scanners.docker_compose",
        frozenset(),
        frozenset({"docker"}),
        needs_src_dir=False,
        sarif_native=True,
        install_cmd="checkov",
        category="sast",
    ),
    "tflint": ScannerSpec(
        "tflint",
        "codeprobe.scanners.tflint",
        frozenset(),
        frozenset({"terraform"}),
        False,
        True,
        "tflint",
        "lint",
    ),
    "hadolint": ScannerSpec(
        "hadolint",
        "codeprobe.scanners.hadolint",
        frozenset(),
        frozenset({"docker"}),
        False,
        True,
        "hadolint",
        "lint",
        pre_commit_cmd="hadolint Dockerfile",
    ),
    "trivy": ScannerSpec(
        "trivy",
        "codeprobe.scanners.trivy",
        frozenset(),
        frozenset({"terraform", "docker", "kubernetes"}),
        False,
        True,
        "trivy",
        "sast",
        pre_push_cmd='trivy fs --severity HIGH,CRITICAL . || echo "Trivy found vulnerabilities (informational)"',
    ),
    # API contracts
    "openapi": ScannerSpec(
        "openapi",
        "codeprobe.scanners.openapi",
        frozenset(),
        frozenset(),
        needs_src_dir=False,
        sarif_native=True,
        install_cmd="npx @stoplight/spectral-cli",
        category="api",
        contracts=frozenset({"openapi", "swagger"}),
        pre_push_cmd="spectral lint --fail-severity error openapi.yaml 2>/dev/null || true",
    ),
    # Dependency scanners
    "grype": ScannerSpec("grype", "codeprobe.scanners.grype", frozenset(), frozenset(), False, True, "grype", "deps"),
    "pip_audit": ScannerSpec(
        "pip_audit",
        "codeprobe.scanners.pip_audit",
        frozenset({"python"}),
        frozenset(),
        False,
        False,
        "uvx pip-audit",
        "deps",
    ),
    "npm_audit": ScannerSpec(
        "npm_audit",
        "codeprobe.scanners.npm_audit",
        frozenset({"typescript"}),
        frozenset(),
        False,
        False,
        "npm",
        "deps",
    ),
    # Malware
    "clamav": ScannerSpec(
        "clamav", "codeprobe.scanners.clamav", frozenset(), frozenset(), False, False, "clamscan", "sast"
    ),
}


# ---- Selection logic ---------------------------------------------------------


def _validate_scanner_names(names: list[str]) -> None:
    """Raise KeyError if any name is not in the catalog."""
    unknown = set(names) - set(SCANNER_CATALOG)
    if unknown:
        msg = f"Unknown scanner(s): {sorted(unknown)}. Available: {sorted(SCANNER_CATALOG)}"
        raise KeyError(msg)


def _matches_profile(
    spec: ScannerSpec,
    profile_langs: set[str],
    profile_iac: set[str],
    profile_contracts: set[str],
) -> bool:
    """Check whether a scanner spec matches the given profile languages/IaC types/contracts."""
    # Contract-specific scanners (e.g. OpenAPI/spectral) match only when the
    # profile has a discovered contract of the right kind. They should not be
    # treated as cross-language even though ``languages`` is empty.
    if spec.contracts:
        return bool(spec.contracts & profile_contracts)
    # Cross-language scanners (empty languages) always match
    if not spec.languages:
        return True
    # Language-specific scanners match if any profile language overlaps
    if spec.languages & profile_langs:
        return True
    # IaC-specific scanners match if any profile IaC type overlaps
    return bool(spec.iac_types and (spec.iac_types & profile_iac))


def select_scanners(
    profile: ProjectProfile,
    *,
    disabled: list[str] | None = None,
    extra: list[str] | None = None,
    explicit: list[str] | None = None,
) -> list[ScannerSpec]:
    """Select scanners based on project profile and config overrides.

    If *explicit* is provided, return only those scanners (for ``--scanners``
    CLI flag). Otherwise: match catalog entries against *profile* languages
    and IaC types, subtract *disabled*, and add *extra*.

    Args:
        profile: Detected project profile.
        disabled: Scanner names to exclude.
        extra: Additional scanner names to include beyond auto-detection.
        explicit: If provided, return exactly these scanners (overrides all other logic).

    Returns:
        List of matching :class:`ScannerSpec` instances, ordered by catalog insertion order.

    Raises:
        KeyError: If any name in *explicit* or *extra* is not in the catalog.
    """
    if explicit is not None:
        _validate_scanner_names(explicit)
        return [SCANNER_CATALOG[name] for name in explicit if name in SCANNER_CATALOG]

    disabled_set = set(disabled) if disabled else set()
    profile_langs = set(profile.languages)
    profile_iac = set(profile.iac_types)
    profile_contracts = set(profile.contracts)

    selected = [
        spec
        for name, spec in SCANNER_CATALOG.items()
        if name not in disabled_set and _matches_profile(spec, profile_langs, profile_iac, profile_contracts)
    ]

    # Add extras
    if extra:
        _validate_scanner_names(extra)
        selected_names = {s.name for s in selected}
        selected.extend(
            SCANNER_CATALOG[name] for name in extra if name not in selected_names and name not in disabled_set
        )

    return selected
