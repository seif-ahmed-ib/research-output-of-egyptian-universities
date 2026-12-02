"""Synthetic/demo output guard for M3-owned CSV writers (Handoff section 10).

Synthetic outputs may only be written under an isolated demo root. The guard
resolves aliases and symlinks before checking, rejects protected destinations
(real raw/interim/final/reports, and any extra protected paths such as custom
report paths or the shared manifest), and fails closed before any write.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Iterable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_ROOT = PROJECT_ROOT / "demo" / "member3"
PROTECTED_RELATIVE = ("data/raw", "data/interim", "data/final", "data/rejected", "reports")


class OutputGuardError(PermissionError):
    """A synthetic write was refused."""


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def guarded_output_path(
    target: str | Path,
    *,
    synthetic: bool,
    project_root: Path,
    demo_root: Path,
    protected_extra: Iterable[str | Path] = (),
) -> Path:
    """Return the resolved target if it is allowed for synthetic output; else raise."""
    if project_root is None or demo_root is None:
        raise OutputGuardError("Explicit project and demo roots are required")
    if synthetic is not True:
        raise OutputGuardError("synthetic output requires an explicit synthetic=True")

    root = Path(demo_root).resolve()
    protected = [(Path(project_root) / rel).resolve() for rel in PROTECTED_RELATIVE]
    extra = [(Path(project_root) / p).resolve() for p in protected_extra]
    protected += extra

    for location in protected:
        if _is_within(root, location) or _is_within(location, root):
            raise OutputGuardError(f"demo root overlaps protected location {location}")

    resolved = Path(target).resolve()
    if resolved == root or not _is_within(resolved, root):
        raise OutputGuardError(f"synthetic target escapes the demo root: {resolved}")
    for location in protected:
        if _is_within(resolved, location) or resolved == location:
            raise OutputGuardError(f"synthetic target is a protected destination: {resolved}")
    if resolved.exists() and not resolved.is_file():
        raise OutputGuardError(f"target is not a regular file: {resolved}")
    if any(parent.exists() and not parent.is_dir() for parent in resolved.parents):
        raise OutputGuardError(f"target has a non-directory parent: {resolved}")
    return resolved


def _staging_path(target: Path) -> Path:
    return target.with_name(target.name + ".staging")


def _guarded_write(target: Path, **context) -> tuple[Path, Path]:
    resolved = guarded_output_path(target, **context)
    staging = _staging_path(resolved)
    if staging.is_symlink() or staging.exists():
        raise OutputGuardError(f"staging path already exists: {staging}")
    return resolved, guarded_output_path(staging, **context)


@contextmanager
def _staged_text(target: Path, staging: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    handle = staging.open("x", encoding="utf-8", newline="")
    try:
        with handle:
            yield handle
        os.replace(staging, target)
    finally:
        staging.unlink(missing_ok=True)


def write_synthetic_csv(df, target, *, synthetic: bool, project_root: Path,
                        demo_root: Path, protected_extra: Iterable[str | Path] = ()) -> Path:
    """Stage and atomically publish a synthetic CSV after both paths pass the guard."""
    resolved, staging = _guarded_write(
        target, synthetic=synthetic, project_root=project_root,
        demo_root=demo_root, protected_extra=protected_extra,
    )
    with _staged_text(resolved, staging) as handle:
        df.to_csv(handle, index=False, lineterminator="\n")
    return resolved


@dataclass(frozen=True)
class SyntheticPaths:
    """Authoritative project paths used by both demo workflow entry points."""

    project_root: Path
    demo_root: Path
    config_path: Path
    manifest: Path
    protected: tuple[Path, ...]

    @classmethod
    def from_config(cls, project_root: Path, config_path: Path, demo_root: Path) -> SyntheticPaths:
        if project_root is None or config_path is None or demo_root is None:
            raise OutputGuardError("Explicit project root, project configuration and demo root are required")
        import yaml

        root = Path(project_root).resolve()
        if not root.is_dir():
            raise OutputGuardError("Project root must be an existing directory")
        try:
            config_file = (root / config_path).resolve()
            config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, yaml.YAMLError) as exc:
            raise OutputGuardError("Cannot read the authoritative project configuration") from exc
        paths = config.get("paths") if isinstance(config, dict) else None
        if not isinstance(paths, dict) or not {
            "raw", "interim", "final", "rejected", "reports", "manifest"
        } <= paths.keys():
            raise OutputGuardError("Project configuration is missing protected paths")
        if any(not isinstance(value, str) or not value.strip() for value in paths.values()):
            raise OutputGuardError("Configured paths must be non-blank strings")
        protected = tuple((root / value).resolve() for value in paths.values())
        return cls(root, (root / demo_root).resolve(), config_file, (root / paths["manifest"]).resolve(),
                   (*protected, config_file))

    def preflight(self, targets, *, read_only=()) -> dict[str, Path]:
        approved = {}
        read_only = tuple(Path(path).resolve() for path in read_only)
        for name, target in targets.items():
            approved[name] = _guarded_write(
                target, synthetic=True, project_root=self.project_root,
                demo_root=self.demo_root, protected_extra=self.protected,
            )[0]
        paths = list(approved.values())
        paths += [_staging_path(path) for path in paths]
        if any(_is_within(path, other) or _is_within(other, path)
               for path, other in combinations(paths, 2)):
            raise OutputGuardError("Synthetic destinations or staging paths overlap")
        if any(_is_within(path, source) or _is_within(source, path)
               for path in paths for source in read_only):
            raise OutputGuardError("A synthetic destination aliases a read-only input")
        return approved


def write_demo_outputs(targets: dict[str, Path], outputs: dict) -> None:
    """Publish files whose destinations were checked together by preflight."""
    for name, content in outputs.items():
        target = targets[name]
        if isinstance(content, str):
            with _staged_text(target, _staging_path(target)) as handle:
                handle.write(content)
        else:
            with _staged_text(target, _staging_path(target)) as handle:
                content.to_csv(handle, index=False, lineterminator="\n")
