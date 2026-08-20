from __future__ import annotations

import os
from pathlib import Path

from .models import RepositoryFacts

IGNORED_DIRECTORIES = {
    ".git",
    ".idea",
    ".next",
    ".pytest_cache",
    ".tox",
    ".venv",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "target",
    "vendor",
}
TEXT_SUFFIXES = {
    ".c",
    ".conf",
    ".cpp",
    ".cs",
    ".css",
    ".env",
    ".go",
    ".h",
    ".html",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".kt",
    ".md",
    ".php",
    ".properties",
    ".py",
    ".rb",
    ".rs",
    ".sh",
    ".sql",
    ".tf",
    ".txt",
    ".toml",
    ".ts",
    ".tsx",
    ".xml",
    ".yaml",
    ".yml",
}
SPECIAL_TEXT_FILES = {
    "Dockerfile",
    "Gemfile",
    "Jenkinsfile",
    "Makefile",
    "Procfile",
    "docker-compose.yml",
    "docker-compose.yaml",
}
MAX_FILE_BYTES = 1_000_000


def scan_repository(root: Path) -> RepositoryFacts:
    root = root.resolve()
    facts = RepositoryFacts(root=root)
    for current, directories, filenames in os.walk(root):
        directories[:] = sorted(
            directory
            for directory in directories
            if directory not in IGNORED_DIRECTORIES and not directory.startswith(".millionready")
        )
        base = Path(current)
        for filename in sorted(filenames):
            path = base / filename
            if not _is_text_candidate(path):
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                content = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            facts.files.append(path)
            facts.text[path] = content

    _detect_stack(facts)
    return facts


def _is_text_candidate(path: Path) -> bool:
    return path.name in SPECIAL_TEXT_FILES or path.suffix.lower() in TEXT_SUFFIXES


def _detect_stack(facts: RepositoryFacts) -> None:
    names = {path.name for path in facts.files}
    suffixes = {path.suffix.lower() for path in facts.files}
    combined = "\n".join(facts.text.values()).lower()

    language_markers = {
        "Python": ".py",
        "TypeScript": ".ts",
        "JavaScript": ".js",
        "Go": ".go",
        "Rust": ".rs",
        "Java": ".java",
        "C#": ".cs",
    }
    for language, suffix in language_markers.items():
        if suffix in suffixes:
            facts.languages.add(language)

    framework_markers = {
        "FastAPI": "fastapi",
        "Django": "django",
        "Flask": "flask",
        "Express": "express",
        "Next.js": "next",
        "NestJS": "@nestjs/",
        "Spring": "spring-boot",
    }
    for framework, marker in framework_markers.items():
        if marker in combined:
            facts.frameworks.add(framework)

    if "Dockerfile" in names or "docker-compose.yml" in names or "docker-compose.yaml" in names:
        facts.infrastructure.add("Docker")
    if any(path.suffix == ".tf" for path in facts.files):
        facts.infrastructure.add("Terraform")
    if any("kind:" in content and "apiversion:" in content.lower() for content in facts.text.values()):
        facts.infrastructure.add("Kubernetes")
    if any(".github/workflows/" in facts.relative(path) for path in facts.files):
        facts.infrastructure.add("GitHub Actions")
