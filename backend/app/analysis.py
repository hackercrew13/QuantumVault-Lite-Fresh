import io
import hashlib
import ipaddress
import math
import re
import zipfile
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any


MAX_ARCHIVE_ENTRIES = 1000
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_ARCHIVE_RATIO = 100
MAX_TEXT_SCAN_BYTES = 2 * 1024 * 1024
URL_PATTERN = re.compile(rb"https?://[^\s\x00-\x20<>\"']{1,2048}", re.IGNORECASE)
IP_PATTERN = re.compile(rb"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
DOMAIN_PATTERN = re.compile(
    rb"(?<![A-Za-z0-9.-])(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}(?![A-Za-z0-9.-])"
)


def safe_filename(name: str) -> str:
    if not name or len(name) > 255 or "\x00" in name:
        raise ValueError("Invalid file name.")
    if "/" in name or "\\" in name or name in {".", ".."}:
        raise ValueError("File name must not contain path components.")
    return name


def archive_metadata(data: bytes, require_docx: bool = False) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ARCHIVE_ENTRIES:
                raise ValueError("Archive contains too many entries.")
            total_size = sum(entry.file_size for entry in entries)
            if total_size > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                raise ValueError("Archive expands beyond the analysis limit.")
            for entry in entries:
                path = PurePosixPath(entry.filename)
                windows_path = PureWindowsPath(entry.filename)
                if (
                    path.is_absolute()
                    or windows_path.is_absolute()
                    or windows_path.drive
                    or ".." in path.parts
                    or entry.flag_bits & 0x1
                ):
                    raise ValueError("Archive contains an unsafe or encrypted entry.")
                if entry.file_size > MAX_ARCHIVE_RATIO * max(entry.compress_size, 1):
                    raise ValueError("Archive contains a suspicious compression ratio.")
            names = {entry.filename for entry in entries}
            is_docx = "[Content_Types].xml" in names and "word/document.xml" in names
            if require_docx and not is_docx:
                raise ValueError("DOCX signature does not match the file contents.")
            return {
                "entries": len(entries),
                "uncompressed_bytes": total_size,
                "docx_container": is_docx,
            }
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid ZIP/DOCX archive.") from exc


def identify_file(
    filename: str, data: bytes, allowed_binary_extensions: tuple[str, ...]
) -> tuple[str, dict[str, Any]]:
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == ".pdf" and data.startswith(b"%PDF-"):
        return "PDF", {}
    if extension == ".txt":
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("TXT files must contain valid UTF-8 text.") from exc
        if b"\x00" in data:
            raise ValueError("TXT files must not contain binary NUL bytes.")
        return "TXT", {}
    if extension == ".docx":
        return "DOCX", archive_metadata(data, require_docx=True)
    if extension == ".zip":
        return "ZIP", archive_metadata(data)
    if extension in {".exe", ".dll"}:
        if not data.startswith(b"MZ"):
            raise ValueError("Executable file signature does not match.")
        return ("EXE" if extension == ".exe" else "DLL"), {}
    if extension in allowed_binary_extensions and data:
        return "BINARY", {}
    raise ValueError("Unsupported file type or file signature mismatch.")


def shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    frequencies = [0] * 256
    for byte in data:
        frequencies[byte] += 1
    length = len(data)
    return round(
        -sum((count / length) * math.log2(count / length) for count in frequencies if count),
        4,
    )


def extract_iocs(data: bytes, file_type: str) -> dict[str, list[str]]:
    if file_type != "TXT":
        return {"urls": [], "ipv4": [], "domains": []}
    sample = data[:MAX_TEXT_SCAN_BYTES]
    urls = sorted({match.decode("ascii", errors="ignore").rstrip(".,);]") for match in URL_PATTERN.findall(sample)})
    ipv4 = set()
    for match in IP_PATTERN.findall(sample):
        value = match.decode("ascii")
        try:
            ipaddress.IPv4Address(value)
        except ipaddress.AddressValueError:
            continue
        ipv4.add(value)
    domains = {
        match.decode("ascii", errors="ignore").lower()
        for match in DOMAIN_PATTERN.findall(sample)
    }
    domains -= {url.split("://", 1)[-1].split("/", 1)[0].lower() for url in urls}
    return {"urls": urls, "ipv4": sorted(ipv4), "domains": sorted(domains)}


def pe_metadata(data: bytes) -> dict[str, Any]:
    if not data.startswith(b"MZ") or len(data) < 0x40:
        return {"pe_header": "not_detected", "import_inspection": "unsupported"}
    offset = int.from_bytes(data[0x3C:0x40], "little")
    if offset + 24 > len(data) or data[offset : offset + 4] != b"PE\x00\x00":
        return {"pe_header": "not_detected", "import_inspection": "unsupported"}
    return {
        "pe_header": "detected",
        "machine": f"0x{int.from_bytes(data[offset + 4 : offset + 6], 'little'):04x}",
        "section_count": int.from_bytes(data[offset + 6 : offset + 8], "little"),
        "timestamp": int.from_bytes(data[offset + 8 : offset + 12], "little"),
        "import_inspection": "unsupported",
    }


def analyze(data: bytes, filename: str, file_type: str, archive: dict[str, Any]) -> dict[str, Any]:
    entropy = shannon_entropy(data)
    indicators: list[dict[str, str]] = []
    if entropy >= 7.2:
        indicators.append(
            {
                "code": "high_entropy",
                "detail": "High entropy can occur in compressed or encrypted content and is not a malware verdict.",
            }
        )
    if file_type in {"EXE", "DLL"}:
        indicators.append(
            {
                "code": "executable_format",
                "detail": "A Windows executable was identified; it was not run.",
            }
        )
    return {
        "file_name": filename,
        "file_type": file_type,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "entropy": entropy,
        "verdict": "not_assessed",
        "risk_indicators": indicators,
        "iocs": extract_iocs(data, file_type),
        "archive": archive,
        "pe_metadata": pe_metadata(data) if file_type in {"EXE", "DLL"} else None,
        "unsupported_analysis": [
            "PDF content extraction",
            "DOCX text and embedded-object analysis",
            "PE import-table parsing",
            "Dynamic analysis",
        ],
        "sample_execution": "never_performed",
    }
