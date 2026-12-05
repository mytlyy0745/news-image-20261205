#!/usr/bin/env python3
"""news-image-20261205: write the 5 December 2026 world-news front page.

Deterministic, standard library only. Validates the bundled PNG
(1024x1024, <= 1 MiB) and copies it byte-identical to
$MAKEFUN_OUTPUT_DIR/entry.png, then reads it back and verifies the copy.
"""

import hashlib
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "entry.png")
MAX_BYTES = 1048576
MAX_DIM = 1024
MAX_CHUNKS = 4096

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
IEND_CRC = 0xAE426082

# Valid (color type, bit depth) pairs per the PNG spec.
VALID_IHDR_DEPTHS = {
    0: (1, 2, 4, 8, 16),      # greyscale
    2: (8, 16),               # truecolour
    3: (1, 2, 4, 8),          # indexed-colour
    4: (8, 16),               # greyscale with alpha
    6: (8, 16),               # truecolour with alpha
}


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def validate_png(data):
    """Walk the PNG chunk stream, checking every chunk CRC.

    Verifies the signature, the IHDR (dimensions, colour type and bit
    depth), every chunk's CRC, and that the stream ends with a proper
    12-byte IEND chunk (length 0, type IEND, CRC 0xAE426082). A PNG that
    fails any of these is rejected before anything is written.
    """
    if len(data) > MAX_BYTES:
        fail(f"entry.png is {len(data)} bytes, over the 1 MiB limit")
    if data[:8] != PNG_SIGNATURE:
        fail("entry.png is not a PNG (bad signature)")
    if len(data) < 33 or data[12:16] != b"IHDR":
        fail("entry.png has no IHDR chunk")
    width, height = struct.unpack(">II", data[16:24])
    if width > MAX_DIM or height > MAX_DIM:
        fail(f"entry.png is {width}x{height}, over the 1024x1024 limit")
    bit_depth, color_type = data[24], data[25]
    if color_type not in VALID_IHDR_DEPTHS or (
        bit_depth not in VALID_IHDR_DEPTHS[color_type]
    ):
        fail(
            f"entry.png has invalid IHDR color type {color_type} / "
            f"bit depth {bit_depth}"
        )
    pos = 8
    chunks = 0
    seen_iend = False
    while pos < len(data):
        if len(data) - pos < 12:
            fail("entry.png has a truncated chunk header")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        if pos + 12 + length > len(data):
            fail(f"entry.png chunk {ctype!r} overruns the file")
        stored_crc, = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        actual_crc = zlib.crc32(data[pos + 4:pos + 8 + length]) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            fail(
                f"entry.png chunk {ctype!r} has a bad CRC "
                f"(stored {stored_crc:#010x}, computed {actual_crc:#010x})"
            )
        chunks += 1
        if chunks > MAX_CHUNKS:
            fail(f"entry.png has more than {MAX_CHUNKS} chunks")
        pos += 12 + length
        if ctype == b"IEND":
            if length != 0 or stored_crc != IEND_CRC:
                fail("entry.png has a malformed IEND chunk")
            if pos != len(data):
                fail("entry.png has trailing data after IEND")
            seen_iend = True
            break
    if not seen_iend:
        fail("entry.png does not end with a proper IEND chunk")
    return width, height


def main():
    with open(SRC, "rb") as f:
        data = f.read()
    width, height = validate_png(data)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get(
        "OUTPUT_DIR", "/output"
    )
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "entry.png")
    with open(dst, "wb") as f:
        f.write(data)
    with open(dst, "rb") as f:
        back = f.read()
    if back != data:
        fail("read-back mismatch: output differs from entry.png")
    digest = hashlib.sha256(data).hexdigest()
    print(f"wrote {dst} ({len(data)} bytes, {width}x{height}, sha256 {digest})")


if __name__ == "__main__":
    main()
