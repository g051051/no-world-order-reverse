"""Read the two playback tables in the verified Windows NWO DLL layout."""

from dataclasses import dataclass
import struct

BLOCK_BYTES = 116
FRAMES_PER_BLOCK = 56
BLOCKS_PER_CHUNK = 18
CHUNK_BYTES = BLOCK_BYTES * BLOCKS_PER_CHUNK
CHUNK_FRAMES = FRAMES_PER_BLOCK * BLOCKS_PER_CHUNK
NORMAL_BASE, NORMAL_STRIDE = 0x148e, 32


def ne_segment(data, number):
    def u16(at):
        return struct.unpack_from('<H', data, at)[0]

    if len(data) < 64 or data[:2] != b'MZ':
        raise ValueError("not an MZ image")
    header = struct.unpack_from('<I', data, 0x3c)[0]
    if header + 0x34 > len(data) or data[header:header+2] != b'NE':
        raise ValueError("not a Win16 NE image")
    if not 1 <= number <= u16(header+0x1c):
        raise ValueError("segment index outside NE segment table")
    record = header + u16(header+0x22) + 8*(number-1)
    if record + 8 > len(data):
        raise ValueError("truncated segment table")
    offset = u16(record) << u16(header+0x32)
    size = u16(record+2) or 65536
    if not offset or offset + size > len(data):
        raise ValueError("segment not present in file")
    return data[offset:offset+size]


@dataclass(frozen=True)
class Entry:
    table: str
    index: int
    chunk: int
    frames: int

    @property
    def end_chunk(self):
        return self.chunk + (self.frames + CHUNK_FRAMES - 1) // CHUNK_FRAMES


def read_catalog(dll, snd_size):
    data = ne_segment(dll, 3)
    start, next_table, stride = NORMAL_BASE, 0x8930, NORMAL_STRIDE
    if len(data) < next_table or snd_size <= 0 or snd_size % CHUNK_BYTES:
        raise ValueError("DLL/audio size does not match the supported CD layout")
    count = (next_table - start) // stride
    if struct.unpack_from('<H', data, start)[0] != count - 1:
        raise ValueError("unexpected normal-table leading word")
    normal = [Entry("normal", i, *struct.unpack_from('<II', data, start + i*stride + 6))
              for i in range(count)]
    length_base, offset_base = 0x1010, 0x1078
    alt_count = (offset_base - length_base) // 4
    alternate = [Entry("alternate", i, struct.unpack_from('<I', data, offset_base + i*4)[0],
                       struct.unpack_from('<I', data, length_base + i*4)[0])
                 for i in range(alt_count)]
    end = 0
    for entry in sorted(normal + alternate, key=lambda x: x.chunk):
        if entry.frames < 1 or entry.chunk != end:
            raise ValueError(f"catalog has a gap, overlap, or empty entry at {entry}")
        end = entry.end_chunk
    if end * CHUNK_BYTES != snd_size:
        raise ValueError("catalog does not cover this sound file")
    return normal, alternate
