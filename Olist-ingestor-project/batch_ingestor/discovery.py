from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from .config import SUPPORTED_EXTENSIONS


@dataclass(frozen=True)
class DiscoveryResult:
    """Ket qua quet thu muc dau vao bang pathlib."""

    matched_files: list[Path]
    ignored_files: list[Path]


def discover_files(
    input_dir: Path,
    extensions: Optional[Iterable[str]] = None,
    recursive: bool = False,
) -> DiscoveryResult:
    """Quet thu muc dau vao va phan loai file can xu ly voi file bo qua.

    Args:
        input_dir: Thu muc goc can quet.
        extensions: Tap cac duoi file hop le (mac dinh: {'.csv', '.json'}).
        recursive: Co quet de quy vao cac thu muc con hay khong.

    Raises:
        FileNotFoundError: Neu thu muc input_dir khong ton tai.
        NotADirectoryError: Neu input_dir khong phai la thu muc.
    """
    target = Path(input_dir)
    if not target.exists():
        raise FileNotFoundError(f"Thu muc dau vao khong ton tai: '{target}'")
    if not target.is_dir():
        raise NotADirectoryError(f"Duong dan khong phai la thu muc: '{target}'")

    allowed = {
        ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        for ext in (extensions if extensions is not None else SUPPORTED_EXTENSIONS)
    }

    candidates = target.rglob("*") if recursive else target.iterdir()
    matched: list[Path] = []
    ignored: list[Path] = []

    for entry in candidates:
        if not entry.is_file():
            continue
        if entry.suffix.lower() in allowed:
            matched.append(entry)
        else:
            ignored.append(entry)

    matched.sort()
    ignored.sort()
    return DiscoveryResult(matched_files=matched, ignored_files=ignored)
