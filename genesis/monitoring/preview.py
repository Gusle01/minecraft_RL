import struct
import zlib


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def save_preview(path, observation):
    header = struct.pack(">IIBBBBB", 96, 96, 8, 2, 0, 0, 0)
    rgb = observation.rgb
    scanlines = b"".join(b"\0" + rgb[i:i+288] for i in range(0, len(rgb), 288))
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                          + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))
    temporary.replace(path)
