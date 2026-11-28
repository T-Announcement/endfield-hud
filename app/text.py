"""Small helpers for text returned by Windows tools/shared memory."""
from __future__ import annotations


def decode_windows_text(raw: bytes, fallback: str = "mbcs") -> str:
    """Decode Windows text that may be UTF-8 or the legacy ANSI code page.

    Modern ``netsh`` emits UTF-8 even when the console code page is CP936;
    MAHM/RTSS shared-memory strings are usually ANSI.  Try UTF-8 first so
    Chinese SSIDs/names do not turn into mojibake, then fall back to the
    caller's legacy code page.
    """
    if not raw:
        return ""
    raw = raw.split(b"\x00", 1)[0]
    if not raw:
        return ""
    for encoding in ("utf-8", fallback):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace")
