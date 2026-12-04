import io
import zipfile

from app.analysis import analyze, identify_file, safe_filename, shannon_entropy


def test_hash_entropy_and_supported_text_iocs():
    payload = b"Contact https://example.com/a and 192.0.2.1"
    file_type, archive = identify_file("sample.txt", payload, ())
    report = analyze(payload, "sample.txt", file_type, archive)
    assert report["sha256"] == "6e75aaceb86027e4a7567128be3279dd7372dc37b3a89863c2cdaefce8ce15ee"
    assert report["verdict"] == "not_assessed"
    assert report["sample_execution"] == "never_performed"
    assert "https://example.com/a" in report["iocs"]["urls"]
    assert "192.0.2.1" in report["iocs"]["ipv4"]
    assert shannon_entropy(b"") == 0


def test_archive_path_traversal_is_rejected():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("../outside.txt", "not extracted")
    try:
        identify_file("unsafe.zip", data.getvalue(), ())
    except ValueError as exc:
        assert "unsafe" in str(exc).lower()
    else:
        raise AssertionError("Unsafe archive path was accepted.")


def test_filename_path_components_are_rejected():
    for filename in ("../escape.txt", r"..\escape.txt", "/tmp/file.txt"):
        try:
            safe_filename(filename)
        except ValueError:
            continue
        raise AssertionError(f"Unsafe name accepted: {filename}")
