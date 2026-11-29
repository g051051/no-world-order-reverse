"""Expose scripted PCM as one seekable WAV without assembling it in memory."""

from bisect import bisect_right
from itertools import accumulate
import struct

from decode_snd import RATE

HEADER_BYTES = 44
FRAME_BYTES = 4  # two signed 16-bit channels


class ProgramAudio:
    def __init__(self, sample_ids, normal_entries):
        self.sample_ids = sample_ids
        self.boundaries = tuple(accumulate(
            (normal_entries[index].frames * FRAME_BYTES for index in sample_ids),
            initial=HEADER_BYTES,
        ))
        self.length = self.boundaries[-1]
        data_size = self.length - HEADER_BYTES
        self.header = struct.pack(
            '<4sI4s4sIHHIIHH4sI', b'RIFF', self.length - 8, b'WAVE', b'fmt ',
            16, 1, 2, RATE, RATE * FRAME_BYTES, FRAME_BYTES, 16, b'data', data_size,
        )

    def iter_bytes(self, start, end, sample_audio):
        """Yield the inclusive byte range, decoding only the samples it touches."""
        if start < HEADER_BYTES:
            yield self.header[start:end + 1]
            start = HEADER_BYTES
        if start > end:
            return
        step = bisect_right(self.boundaries, start) - 1
        while start <= end:
            offset, next_offset = self.boundaries[step:step + 2]
            limit = min(next_offset, end + 1)
            sample = sample_audio("normal", self.sample_ids[step])
            yield memoryview(sample)[HEADER_BYTES + start - offset:HEADER_BYTES + limit - offset]
            del sample
            start = limit
            step += 1
