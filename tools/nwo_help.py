"""Alternate catalog sequences dispatched by the original Help controls."""

from decode_snd import RATE
from nwo_catalog import ne_segment

FLAVOR_COUNT = 7
HELP_OFFSETS = {"flavors": (0xCC94, 5), "editor": (0xCD1C, 8),
                "transport": (0xCE12, 7), "credits": (0xCE84, 3)}


# Each spoken clip has a NUL-terminated command list, even when it has no actions.
# Time operands are in tenths of a second (10 ms timer, ten ticks per unit).
DEMO_OFFSETS = {"flavors": 0xCC9A, "editor": 0xCD24, "transport": 0xCE1A, "credits": 0xCE88}
OPERAND_COUNTS = (0, 1, 2, 1, 0, 2, 2)


def read_demo(data, offset, count):
    """Return one tuple of commands per clip; reject invalid/truncated data."""
    clips = []
    for _ in range(count):
        commands = []
        while offset < len(data):
            opcode = data[offset]
            offset += 1
            if not opcode:
                break
            if opcode >= len(OPERAND_COUNTS):
                raise ValueError(f"unknown Help demo opcode {opcode} at {offset - 1:04x}")
            width = OPERAND_COUNTS[opcode]
            operands = tuple(data[offset:offset + width])
            if len(operands) != width:
                raise ValueError("truncated Help demo operands")
            offset += width
            commands.append((opcode, *operands))
        else:
            raise ValueError("unterminated Help demo")
        clips.append(tuple(commands))
    return tuple(clips)


class SpokenHelp:
    def __init__(self, dll, alternate_count):
        data = ne_segment(dll, 3)
        self.data = data
        self.sequences = {}
        for name, (offset, length) in HELP_OFFSETS.items():
            values = data[offset:offset + length]
            if len(values) != length or any(not 1 <= v <= alternate_count for v in values):
                raise ValueError(f"invalid alternate Help sequence: {name}")
            self.sequences[name] = tuple(v - 1 for v in values)
        if 7 + FLAVOR_COUNT - 1 > alternate_count:
            raise ValueError("flavor speech falls outside the alternate catalog")

    def sequence(self, name, argument=0):
        base = self.sequences[name]
        if name == "editor":
            if not 0 <= argument < FLAVOR_COUNT:
                raise ValueError("invalid flavor index")
            # 5c32–5c37 patches the third one-based entry with flavor+7.
            return base[:2] + (argument + 6,) + base[3:]
        if name == "credits":
            if not 0 <= argument <= 5:
                raise ValueError("invalid memory slot count")
            return base[:2] if argument == 0 else base
        return base


    def demonstration(self, name, argument, entries):
        samples = self.sequence(name, argument)
        data = self.data
        if name == "credits" and 0 < argument < 5:
            # 5eef patches unused slot waits to the same deadline as the
            # dynamic Exit button, collapsing the tail in native order.
            data = bytearray(data)
            for index in range(5 - argument):
                data[0xCE90 + 5 * index] = 50 - 2 * argument
        clips = read_demo(data, DEMO_OFFSETS[name], len(samples))
        frames = 0
        timeline = []
        for sample, commands in zip(samples, clips):
            lane = []
            position = 0
            for opcode, *operands in commands:
                if opcode in (1, 3):
                    deadline = operands[0]
                    if deadline < position:
                        raise ValueError("Help demo deadlines must not go backward")
                    if opcode == 3:
                        lane.append({"at": position / 10, "action": "press", "until": deadline / 10})
                    position = deadline
                elif opcode == 2:
                    column, row = operands
                    if name == "credits":
                        column = min(column, 0 if row else argument + 1)
                    lane.append({"at": position / 10, "action": "point", "column": column, "row": row})
                elif opcode == 4:
                    lane.append({"at": position / 10, "action": "restore"})
                else:
                    flavor, value = operands
                    lane.append({"at": position / 10, "action": "value" if opcode == 5 else "range",
                                 "flavor": flavor, "value": value})
            # Some targets are beyond the clip's end in the continuous PCM.
            # The browser switches to the next clip there, rather than stretching it.
            duration = entries[sample].frames / RATE
            timeline.append({"start": frames / RATE, "duration": duration, "events": lane})
            frames += entries[sample].frames
        return timeline
