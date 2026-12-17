"""Generate a print-ready 9x6-inner-corner checkerboard PNG (25 mm squares)."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

def _chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


def main() -> None:
    dpi = 300
    pixels_per_meter = round(dpi / 0.0254)
    square_px = round(0.025 * pixels_per_meter)
    width, height = square_px * 10, square_px * 7
    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        row = bytearray(width)
        square_row = y // square_px
        for column in range(10):
            if (square_row + column) % 2 == 0:
                start = column * square_px
                row[start : start + square_px] = b"\xff" * square_px
        scanlines.extend(row)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
        + _chunk(b"pHYs", struct.pack(">IIB", pixels_per_meter, pixels_per_meter, 1))
        + _chunk(b"IDAT", zlib.compress(scanlines, 9))
        + _chunk(b"IEND", b"")
    )
    output = Path(__file__).resolve().parent / "chessboard_9x6_25mm.png"
    output.write_bytes(png)
    print(f"Tablero guardado: {output}")
    print("Imprimir al 100 % / tamaño real; el tamaño nominal es 25 mm.")
    print("Mide varias casillas y usa el promedio real con --square-mm.")


if __name__ == "__main__":
    main()
