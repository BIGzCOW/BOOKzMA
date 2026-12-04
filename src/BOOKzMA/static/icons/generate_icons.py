#!/usr/bin/env python3
import struct
import zlib

def make_png(size, color=(76, 141, 255, 255)):
    width = height = size
    # PNG header
    png = b'\x89PNG\r\n\x1a\n'

    # IHDR chunk
    ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
    ihdr_crc = zlib.crc32(b'IHDR' + ihdr_data) & 0xffffffff
    ihdr = struct.pack('>I', 13) + b'IHDR' + ihdr_data + struct.pack('>I', ihdr_crc)

    # IDAT chunk - simple solid color
    raw_data = b''
    row = b'\x00' + bytes([color[0], color[1], color[2], color[3]]) * width
    raw_data = row * height
    compressed = zlib.compress(raw_data)
    idat_data = compressed
    idat_crc = zlib.crc32(b'IDAT' + idat_data) & 0xffffffff
    idat = struct.pack('>I', len(idat_data)) + b'IDAT' + idat_data + struct.pack('>I', idat_crc)

    # IEND chunk
    iend_crc = zlib.crc32(b'IEND') & 0xffffffff
    iend = struct.pack('>I', 0) + b'IEND' + struct.pack('>I', iend_crc)

    return png + ihdr + idat + iend

for size in [72, 96, 128, 144, 152, 192, 384, 512]:
    with open(f'icon-{size}.png', 'wb') as f:
        f.write(make_png(size))
print('Done generating icons')