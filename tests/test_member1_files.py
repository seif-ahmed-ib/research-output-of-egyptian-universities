from src.files import sha256_file, verify_sha256


def test_sha256_known_content(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_bytes(b"abc")

    expected = (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    assert sha256_file(file) == expected
    assert file.read_bytes() == b"abc"


def test_verify_correct_file(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_bytes(b"Original Data")

    expected = sha256_file(file)

    assert verify_sha256(file, expected) is True


def test_detect_modified_file(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_bytes(b"Original Data")

    expected = sha256_file(file)

    file.write_bytes(b"Modified Data")

    assert verify_sha256(file, expected) is False
