"""Project type detection for multi-language scanner selection.

Auto-detects project languages, frameworks, IaC types, manifest files,
and source directories by inspecting repo contents. Used by the scanner
catalog to select which scanners to run.
"""

from __future__ import annotations

import json
from pathlib import Path  # noqa: TC003 -- used at runtime in function bodies

from loguru import logger
from pydantic import Field

from codeprobe.models.base import FrozenModel

# Extension to language mapping — superset of indexer._EXTENSION_TO_LANG
_EXTENSION_TO_LANG: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".rb": "ruby",
    ".tf": "terraform",
    ".hcl": "hcl",
}

# Manifest files we look for at repo root
_MANIFEST_FILES: list[str] = [
    "pyproject.toml",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "Gemfile",
    "requirements.txt",
    "setup.cfg",
    "setup.py",
]

# Framework markers in package.json dependencies
_NPM_FRAMEWORK_MARKERS: dict[str, list[str]] = {
    "react": ["react", "react-dom"],
    "next": ["next"],
    "vue": ["vue"],
    "angular": ["@angular/core"],
    "express": ["express"],
    "fastify": ["fastify"],
    "playwright": ["playwright", "@playwright/test"],
    "cypress": ["cypress"],
    "vitest": ["vitest"],
}

# Framework markers in pyproject.toml / Python dependencies
_PYTHON_FRAMEWORK_MARKERS: dict[str, list[str]] = {
    "fastapi": ["fastapi"],
    "django": ["django"],
    "flask": ["flask"],
    "pytest": ["pytest"],
    "strands": ["strands-agents"],
    "boto3": ["boto3"],
    "sqlalchemy": ["sqlalchemy"],
    "pydantic": ["pydantic"],
    "langchain": ["langchain"],
}

# IaC marker files and their types
_IAC_FILE_MARKERS: dict[str, str] = {
    "Dockerfile": "docker",
    "docker-compose.yml": "docker",
    "docker-compose.yaml": "docker",
    "cdk.json": "cdk",
    "template.yaml": "cloudformation",
    "template.yml": "cloudformation",
    "Chart.yaml": "helm",
    "Chart.yml": "helm",
}

# Well-known source directories
_SRC_DIR_CANDIDATES: list[str] = [
    "src",
    "lib",
    "app",
    "frontend/src",
    "backend/src",
    "packages",
    "cmd",
    "internal",
    "pkg",
]


class ProjectProfile(FrozenModel):
    """Detected project profile for scanner selection."""

    languages: list[str] = Field(default_factory=list, description="Detected programming languages.")
    frameworks: list[str] = Field(default_factory=list, description="Detected frameworks and libraries.")
    iac_types: list[str] = Field(default_factory=list, description="Detected IaC types (terraform, docker, cdk, etc.).")
    contracts: list[str] = Field(
        default_factory=list,
        description="Detected API contract types (openapi, swagger).",
    )
    manifest_files: list[str] = Field(default_factory=list, description="Found manifest/build files.")
    src_dirs: dict[str, str] = Field(
        default_factory=dict,
        description="Detected source directories mapped to language hint.",
    )


def detect_project(repo_path: Path) -> ProjectProfile:
    """Detect project type by inspecting repo contents.

    Walks the repo root for manifest files, detects languages from file
    extensions, parses manifests for framework dependencies, checks for
    IaC markers, and auto-detects source directories.

    Args:
        repo_path: Path to the repository root.

    Returns:
        ProjectProfile with detected languages, frameworks, IaC types, etc.
    """
    repo = repo_path.resolve()
    logger.debug("Detecting project profile for {}", repo)

    # 1. Find manifest files
    manifest_files = _detect_manifests(repo)

    # 2. Detect languages from file extensions
    languages = _detect_languages(repo)

    # 3. Detect frameworks from manifest deps
    frameworks = _detect_frameworks(repo, manifest_files)

    # 4. Detect IaC types
    iac_types = _detect_iac(repo, languages)

    # 5. Detect API contracts (OpenAPI / Swagger)
    contracts = _detect_openapi(repo)

    # 6. Auto-detect source directories
    src_dirs = _detect_src_dirs(repo)

    profile = ProjectProfile(
        languages=sorted(languages),
        frameworks=sorted(frameworks),
        iac_types=sorted(iac_types),
        contracts=contracts,
        manifest_files=sorted(manifest_files),
        src_dirs=src_dirs,
    )
    logger.debug("Detected profile: {}", profile)
    return profile


def detect_and_print(repo_path: Path) -> str:
    """Detect project profile and return as formatted JSON string.

    Args:
        repo_path: Path to the repository root.

    Returns:
        JSON string of the ProjectProfile.
    """
    profile = detect_project(repo_path)
    return profile.model_dump_json(indent=2)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _detect_manifests(repo: Path) -> list[str]:
    """Find manifest/build files at the repo root."""
    return [name for name in _MANIFEST_FILES if (repo / name).exists()]


def _detect_languages(repo: Path) -> set[str]:
    """Detect languages by scanning file extensions in the repo.

    Walks the repo (skipping common non-source directories) and groups
    files by language. Only returns languages with at least one file.
    """
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", ".tox", "dist", "build", ".codeprobe"}
    lang_counts: dict[str, int] = {}

    for p in repo.rglob("*"):
        if not p.is_file():
            continue
        if any(part in skip_dirs for part in p.parts):
            continue
        ext = p.suffix.lower()
        lang = _EXTENSION_TO_LANG.get(ext)
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    return set(lang_counts)


def _detect_frameworks(repo: Path, manifest_files: list[str]) -> set[str]:
    """Detect frameworks by parsing manifest dependencies."""
    detected: set[str] = set()

    # Check package.json
    if "package.json" in manifest_files:
        detected |= _detect_npm_frameworks(repo / "package.json")

    # Check pyproject.toml
    if "pyproject.toml" in manifest_files:
        detected |= _detect_python_frameworks(repo / "pyproject.toml")

    # Fallback: check requirements.txt for Python frameworks
    if "requirements.txt" in manifest_files:
        detected |= _detect_python_frameworks_from_requirements(repo / "requirements.txt")

    return detected


def _detect_npm_frameworks(package_json: Path) -> set[str]:
    """Parse package.json and check dependencies for known frameworks."""
    detected: set[str] = set()
    try:
        data = json.loads(package_json.read_text())
    except (json.JSONDecodeError, OSError) as e:
        logger.debug("Failed to parse {}: {}", package_json, e)
        return detected

    all_deps: set[str] = set()
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        deps = data.get(key, {})
        if isinstance(deps, dict):
            all_deps.update(deps)

    for framework, markers in _NPM_FRAMEWORK_MARKERS.items():
        if any(marker in all_deps for marker in markers):
            detected.add(framework)

    return detected


def _collect_pyproject_dep_strings(data: dict) -> list[str]:
    """Extract all dependency specifier strings from parsed pyproject.toml data."""
    dep_strings: list[str] = []

    # PEP 621 dependencies
    project = data.get("project", {})
    deps = project.get("dependencies", [])
    if isinstance(deps, list):
        dep_strings.extend(deps)

    # Optional dependencies
    optional_deps = project.get("optional-dependencies", {})
    if isinstance(optional_deps, dict):
        for group in optional_deps.values():
            if isinstance(group, list):
                dep_strings.extend(group)

    # dependency-groups (PEP 735)
    dep_groups = data.get("dependency-groups", {})
    if isinstance(dep_groups, dict):
        for group in dep_groups.values():
            if isinstance(group, list):
                dep_strings.extend(str(item) for item in group if isinstance(item, str))

    return dep_strings


def _detect_python_frameworks(pyproject_path: Path) -> set[str]:
    """Parse pyproject.toml and check dependencies for known frameworks."""
    import tomllib

    detected: set[str] = set()
    try:
        data = tomllib.loads(pyproject_path.read_text())
    except (ValueError, OSError) as e:
        logger.debug("Failed to parse {}: {}", pyproject_path, e)
        return detected

    dep_strings = _collect_pyproject_dep_strings(data)
    dep_names = {_normalize_dep_name(d) for d in dep_strings}

    for framework, markers in _PYTHON_FRAMEWORK_MARKERS.items():
        if any(marker in dep_names for marker in markers):
            detected.add(framework)

    return detected


def _detect_python_frameworks_from_requirements(req_path: Path) -> set[str]:
    """Parse requirements.txt for known Python frameworks."""
    detected: set[str] = set()
    try:
        lines = req_path.read_text().splitlines()
    except OSError:
        return detected

    dep_names = {_normalize_dep_name(line.strip()) for line in lines if line.strip() and not line.startswith("#")}

    for framework, markers in _PYTHON_FRAMEWORK_MARKERS.items():
        if any(marker in dep_names for marker in markers):
            detected.add(framework)

    return detected


def _normalize_dep_name(dep: str) -> str:
    """Normalize a dependency specifier to just the package name.

    Examples:
        "fastapi>=0.100" -> "fastapi"
        "boto3[crt]" -> "boto3"
        "strands-agents" -> "strands-agents"
    """
    # Strip extras like [crt]
    name = dep.split("[", maxsplit=1)[0]
    # Strip version specifiers
    for sep in (">=", "<=", "==", "!=", "~=", ">", "<", ";"):
        name = name.split(sep, maxsplit=1)[0]
    return name.strip().lower()


def _detect_iac(repo: Path, languages: set[str]) -> set[str]:
    """Detect Infrastructure as Code types."""
    detected: set[str] = set()

    # Check file markers
    for filename, iac_type in _IAC_FILE_MARKERS.items():
        if (repo / filename).exists():
            # Special case: template.yaml needs AWSTemplateFormatVersion to be CloudFormation
            if iac_type == "cloudformation":
                if _is_cloudformation(repo / filename):
                    detected.add(iac_type)
            else:
                detected.add(iac_type)

    # .tf files -> terraform
    if "terraform" in languages or any(repo.glob("*.tf")):
        detected.add("terraform")

    # Check for Kubernetes manifests (YAML with apiVersion)
    for yaml_file in list(repo.glob("*.yaml"))[:20] + list(repo.glob("*.yml"))[:20]:
        if yaml_file.name in _IAC_FILE_MARKERS:
            continue
        if _is_kubernetes_manifest(yaml_file):
            detected.add("kubernetes")
            break

    return detected


def _is_cloudformation(template_path: Path) -> bool:
    """Check if a YAML file is a CloudFormation template."""
    try:
        content = template_path.read_text(errors="ignore")[:2000]
    except OSError:
        return False
    else:
        return "AWSTemplateFormatVersion" in content


def _is_kubernetes_manifest(yaml_path: Path) -> bool:
    """Check if a YAML file looks like a Kubernetes manifest."""
    try:
        content = yaml_path.read_text(errors="ignore")[:1000]
    except OSError:
        return False
    else:
        return "apiVersion:" in content and "kind:" in content


def _detect_openapi(repo_path: Path) -> list[str]:
    """Detect API contract types by scanning repo root, ``docs/``, ``api/``.

    Args:
        repo_path: Root of the repository.

    Returns:
        Sorted list of detected contract types (``"openapi"`` and/or ``"swagger"``).
    """
    found: set[str] = set()
    for d in (repo_path, repo_path / "docs", repo_path / "api"):
        if not d.is_dir():
            continue
        for ext in ("*.yaml", "*.yml", "*.json"):
            for p in d.glob(ext):
                kind = _openapi_kind(p)
                if kind:
                    found.add(kind)
    return sorted(found)


def _openapi_kind(path: Path) -> str | None:
    """Return ``"openapi"`` for v3, ``"swagger"`` for v2, ``None`` otherwise.

    Args:
        path: File to inspect.
    """
    try:
        with path.open(encoding="utf-8", errors="ignore") as f:
            chunk = f.read(2048)
    except OSError:
        return None
    if '"openapi":' in chunk or any(line.strip().startswith("openapi:") for line in chunk.splitlines()):
        return "openapi"
    if '"swagger":' in chunk or any(line.strip().startswith("swagger:") for line in chunk.splitlines()):
        return "swagger"
    return None


def _detect_src_dirs(repo: Path) -> dict[str, str]:
    """Auto-detect source directories and map to language hints."""
    found: dict[str, str] = {}

    for candidate in _SRC_DIR_CANDIDATES:
        candidate_path = repo / candidate
        if candidate_path.is_dir():
            # Infer language hint from directory contents
            hint = _infer_language_from_dir(candidate_path)
            found[candidate] = hint

    return found


def _infer_language_from_dir(dir_path: Path) -> str:
    """Infer the primary language of a directory by sampling file extensions."""
    lang_counts: dict[str, int] = {}
    sample_limit = 50
    count = 0

    for p in dir_path.rglob("*"):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        lang = _EXTENSION_TO_LANG.get(ext)
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
        count += 1
        if count >= sample_limit:
            break

    if not lang_counts:
        return "unknown"

    return max(lang_counts, key=lambda k: lang_counts[k])
