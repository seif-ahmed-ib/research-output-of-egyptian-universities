import hashlib
import pytest
import requests

from src.files import download_snapshot


def digest(data):
    return hashlib.sha256(data).hexdigest()


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.data[:5]
        yield b""
        yield self.data[5:]


def fake_request(monkeypatch, payload):
    def get(url, stream, timeout):
        assert stream is True
        assert timeout == (10, 120)
        return FakeResponse(payload)

    monkeypatch.setattr(requests, "get", get)


def test_download_creates_verified_snapshot(tmp_path, monkeypatch):
    payload = b"Project 23 test snapshot"
    target = tmp_path / "ror-test.zip"

    fake_request(monkeypatch, payload)

    result = download_snapshot(
        "https://example.com/test.zip",
        target,
        digest(payload),
    )

    assert result == target
    assert target.read_bytes() == payload


def test_existing_valid_snapshot_skips_download(tmp_path, monkeypatch):
    payload = b"Original snapshot"
    target = tmp_path / "ror-test.zip"
    target.write_bytes(payload)

    def fail_if_called(*args, **kwargs):
        pytest.fail("Network should not be called")

    monkeypatch.setattr(requests, "get", fail_if_called)

    result = download_snapshot(
        "https://example.com/test.zip",
        target,
        digest(payload),
    )

    assert result == target
    assert target.read_bytes() == payload


def test_existing_invalid_snapshot_is_preserved(tmp_path, monkeypatch):
    target = tmp_path / "ror-test.zip"
    target.write_bytes(b"Do not overwrite")

    def fail_if_called(*args, **kwargs):
        pytest.fail("Network should not be called")

    monkeypatch.setattr(requests, "get", fail_if_called)

    with pytest.raises(ValueError, match="already exists"):
        download_snapshot(
            "https://example.com/test.zip",
            target,
            digest(b"Different contents"),
        )

    assert target.read_bytes() == b"Do not overwrite"


def test_invalid_download_hash_creates_no_snapshot(
    tmp_path, monkeypatch
):
    target = tmp_path / "ror-test.zip"

    fake_request(monkeypatch, b"Wrong downloaded content")

    with pytest.raises(ValueError, match="SHA256 mismatch"):
        download_snapshot(
            "https://example.com/test.zip",
            target,
            digest(b"Expected content"),
        )

    assert not target.exists()
    assert list(tmp_path.iterdir()) == []
