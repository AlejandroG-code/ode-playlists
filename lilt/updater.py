"""Git-based auto-update checker, fast-forward updater, and changelog reader for Ode."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True, frozen=True)
class ChangelogEntry:
    short_hash: str
    date: str
    subject: str


@dataclass(slots=True, frozen=True)
class UpdateInfo:
    available: bool
    behind_count: int = 0
    current_branch: str = ""
    pending_commits: tuple[ChangelogEntry, ...] = field(default_factory=tuple)
    recent_changelog: tuple[ChangelogEntry, ...] = field(default_factory=tuple)
    error: str = ""


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _run_git(args: list[str], cwd: Path, timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _parse_log_lines(raw: str) -> tuple[ChangelogEntry, ...]:
    entries: list[ChangelogEntry] = []
    for line in (raw or "").splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3:
            entries.append(ChangelogEntry(short_hash=parts[0].strip(), date=parts[1].strip(), subject=parts[2].strip()))
    return tuple(entries)


def check_for_updates(repo_dir: Path | None = None) -> UpdateInfo:
    """Fetch remote refs and check if upstream has new commits + read recent changelog."""
    root = repo_dir or _repo_root()
    if not (root / ".git").exists():
        return UpdateInfo(available=False, error="No es un repositorio Git.")

    try:
        branch_proc = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], root, timeout=5.0)
        branch = branch_proc.stdout.strip() if branch_proc.returncode == 0 else ""

        recent_proc = _run_git(
            ["log", "-n", "20", "--pretty=format:%h|%ad|%s", "--date=short"],
            root,
            timeout=5.0,
        )
        recent = _parse_log_lines(recent_proc.stdout) if recent_proc.returncode == 0 else ()

        fetch_proc = _run_git(["fetch", "--quiet"], root, timeout=12.0)
        if fetch_proc.returncode != 0:
            return UpdateInfo(
                available=False,
                current_branch=branch,
                recent_changelog=recent,
                error="Sin conexión al remoto (mostrando changelog local).",
            )

        pending_proc = _run_git(
            ["log", "--pretty=format:%h|%ad|%s", "--date=short", "HEAD..@{u}"],
            root,
            timeout=5.0,
        )
        if pending_proc.returncode != 0:
            return UpdateInfo(available=False, current_branch=branch, recent_changelog=recent)

        pending = _parse_log_lines(pending_proc.stdout)
        return UpdateInfo(
            available=len(pending) > 0,
            behind_count=len(pending),
            current_branch=branch,
            pending_commits=pending,
            recent_changelog=recent,
        )
    except Exception as exc:
        return UpdateInfo(available=False, error=str(exc))


def apply_update(repo_dir: Path | None = None) -> tuple[bool, str]:
    """Pull upstream changes safely using --ff-only."""
    root = repo_dir or _repo_root()
    try:
        proc = _run_git(["pull", "--ff-only"], root, timeout=20.0)
        if proc.returncode == 0:
            return True, proc.stdout.strip() or "Actualizado correctamente."
        return False, proc.stderr.strip() or proc.stdout.strip() or "No se pudo actualizar (hay cambios locales)."
    except Exception as exc:
        return False, str(exc)


def restart_app() -> None:
    """Replace current process with a fresh launch of Ode."""
    os.execv(sys.executable, [sys.executable, "-m", "lilt", *sys.argv[1:]])
