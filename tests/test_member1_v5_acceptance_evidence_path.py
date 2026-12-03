"""Only the two approved Member 1 evidence destinations are writable."""
from pathlib import Path

import pytest

from scripts.member1.v5_targeted_acceptance import _check_evidence_destination


def _root(tmp_path):
    (tmp_path / "docs").mkdir()
    return tmp_path


@pytest.mark.parametrize("name", [
    "member1_v5_targeted_execution_evidence.md",
    "member1_v5_targeted_execution_evidence_merged_main.md",
])
def test_approved_new_evidence_filenames(tmp_path, name):
    root = _root(tmp_path)
    path = root / "docs" / name
    assert _check_evidence_destination(path, root=root) == path.resolve()
    assert not path.exists()


@pytest.mark.parametrize("path_tail", [
    "elsewhere.md",
    "../other.md",
    "../outside/something.md",
])
def test_unapproved_or_escaping_evidence_rejected(tmp_path, path_tail):
    root = _root(tmp_path)
    with pytest.raises(ValueError, match="approved Member 1"):
        _check_evidence_destination(root / "docs" / path_tail, root=root)


def test_original_evidence_bytes_never_overwritten(tmp_path):
    root = _root(tmp_path)
    path = root / "docs" / "member1_v5_targeted_execution_evidence.md"
    original = b"PREVIOUS ACCEPTED EVIDENCE DO NOT REPLACE\n"
    path.write_bytes(original)
    with pytest.raises(FileExistsError, match="already exists"):
        _check_evidence_destination(path, root=root)
    assert path.read_bytes() == original


def test_symlinked_evidence_rejected(tmp_path):
    root = _root(tmp_path)
    target = root / "outside.md"
    target.write_bytes(b"untouchable")
    link = root / "docs" / "member1_v5_targeted_execution_evidence_merged_main.md"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("OS does not allow creating file symlinks in this environment")
    with pytest.raises(FileExistsError, match="symlink"):
        _check_evidence_destination(link, root=root)
    assert target.read_bytes() == b"untouchable"
