"""Read the five producer scripts in the Windows CD's NWO.DLL."""

from dataclasses import dataclass
from struct import unpack_from

from nwo_catalog import ne_segment

# Slot order is shared by the Program menu and the playback pointer table.
PROGRAM_LABELS = 0x12D4
PROGRAM_BOUNDARIES = (0x8930, 0x8A68, 0x8BA0, 0x8E6A, 0x8F20, 0x9014)


@dataclass(frozen=True)
class Program:
    name: str
    samples: tuple[int, ...]


def read_programs(dll, normal_count):
    data = ne_segment(dll, 3)
    if len(data) < PROGRAM_BOUNDARIES[-1]:
        raise ValueError("truncated program tables")
    programs = []
    for slot, (start, end) in enumerate(zip(PROGRAM_BOUNDARIES, PROGRAM_BOUNDARIES[1:])):
        count, = unpack_from("<H", data, start)
        if not count or start + 2 + 2 * count != end:
            raise ValueError(f"invalid length for program slot {slot}")
        ids = unpack_from(f"<{count}H", data, start + 2)
        if any(not 0 <= i < normal_count for i in ids):
            raise ValueError(f"program slot {slot} refers to a missing sample")
        label, = unpack_from("<H", data, PROGRAM_LABELS + 2 * slot)
        label_end = data.find(b"\0", label, label + 40)
        if label_end <= label or not all(32 <= c < 127 for c in data[label:label_end]):
            raise ValueError(f"invalid label for program slot {slot}")
        programs.append(Program(data[label:label_end].decode("ascii"), ids))
    return programs
