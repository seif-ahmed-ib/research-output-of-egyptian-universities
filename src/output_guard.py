"""Synthetic/demo output guard for M3-owned CSV writers (Handoff section 10).

Synthetic outputs may only be written under an isolated demo root. The guard
resolves aliases and symlinks before checking, rejects protected destinations
(real raw/interim/final/reports, and any extra protected paths such as custom
report paths or the shared manifest), and fails closed before any write.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, Optional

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
    project_root: Path = PROJECT_ROOT,
    demo_root: Optional[Path] = None,
    protected_extra: Iterable[str | Path] = (),
) -> Path:
    """Return the resolved target if it is allowed for synthetic output; else raise."""
    if synthetic is not True:
        raise OutputGuardError("synthetic output requires an explicit synthetic=True")

    root = Path(demo_root or (Path(project_root) / "demo" / "member3")).resolve()
    protected = [(Path(project_root) / rel).resolve() for rel in PROTECTED_RELATIVE]
    extra = [Path(p).resolve() for p in protected_extra]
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
    if resolved.exists() and resolved.is_dir():
        raise OutputGuardError(f"target is a directory: {resolved}")
    return resolved


def write_synthetic_csv(df, target, *, synthetic: bool, project_root: Path = PROJECT_ROOT,
                        demo_root: Optional[Path] = None,
                        protected_extra: Iterable[str | Path] = ()) -> Path:
    """Stage and atomically publish a synthetic CSV after the guard passes."""
    resolved = guarded_output_path(
        target, synthetic=synthetic, project_root=project_root,
        demo_root=demo_root, protected_extra=protected_extra,
    )
    resolved.parent.mkdir(parents=True, exist_ok=True)
    staging = resolved.with_name(resolved.name + ".staging")
    df.to_csv(staging, index=False, encoding="utf-8", lineterminator="\n")
    os.replace(staging, resolved)
    return resolved
