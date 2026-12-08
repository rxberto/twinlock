"""Look for key material in what Twinlock writes.

Twinlock keeps metadata only. These checks search every output for any sign
of key shares, randoms, certificate bodies or public keys: as raw bytes, as
hex and as base64, and for any long opaque run that could hide one.
"""

import base64
import contextlib
import re

HEX_RUN = re.compile(r"[0-9a-fA-F]{32,}")
B64_RUN = re.compile(r"[A-Za-z0-9+/_-]{40,}={0,2}")
WINDOW = 16
_CLASSES = (str.isupper, str.islower, str.isdigit)


def opaque_runs(text: str) -> list[str]:
    """Long hex or base64 runs: nothing Twinlock writes should look like that."""
    # Random base64 mixes upper case, lower case and digits; paths and words do not.
    b64 = [r for r in B64_RUN.findall(text) if all(any(t(c) for c in r) for t in _CLASSES)]
    return [r for r in HEX_RUN.findall(text) + b64 if len(set(r)) >= 12]


def _random_looking(chunk: bytes) -> bool:
    printable = sum(32 <= b < 127 for b in chunk)
    return len(set(chunk)) >= 12 and printable < len(chunk) - 2


def windows(data: bytes, size: int = WINDOW) -> set[bytes]:
    """Every slice of `size` bytes that looks like key material, not text or padding."""
    return {
        data[i : i + size]
        for i in range(len(data) - size + 1)
        if _random_looking(data[i : i + size])
    }


def _decoded(output: str) -> list[bytes]:
    """Every byte string a hex or base64 run in the output could stand for."""
    found = []
    for run in re.findall(r"[0-9a-fA-F]{24,}", output):
        for shift in (0, 1):
            part = run[shift:]
            found.append(bytes.fromhex(part[: len(part) // 2 * 2]))
    for run in re.findall(r"[A-Za-z0-9+/_-]{16,}", output):
        for shift in range(4):
            part = run[shift:]
            part = part[: len(part) // 4 * 4]
            for decode in (base64.b64decode, base64.urlsafe_b64decode):
                with contextlib.suppress(ValueError):
                    found.append(decode(part))
    return found


def leaks(output: str, secret_source: bytes) -> list[bytes]:
    """Slices of `secret_source` that appear in the output, raw, as hex or as base64."""
    small = 12
    secrets, secrets_small = windows(secret_source), windows(secret_source, small)
    raw = output.encode("utf-8", "surrogateescape")
    found = windows(raw) & secrets
    for blob in _decoded(output):
        found |= {blob[i : i + small] for i in range(len(blob) - small + 1)} & secrets_small
    return sorted(found)
