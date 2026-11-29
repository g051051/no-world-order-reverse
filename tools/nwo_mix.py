"""The Windows selector's range scoring over the starting catalog run."""

from itertools import groupby
from struct import unpack_from

from nwo_catalog import NORMAL_BASE, NORMAL_STRIDE, ne_segment
from nwo_slack import FIVE_SCORES, five_score

MIX_LABELS = ("Karaoke", "Thick", "Natural", "Spacious", "Sparse")


def mix_matches(rows, slack=0):
    """Return a replacement by [sample][mix], retaining the source on no match."""
    result = []
    for _, group in groupby(rows, key=lambda row: row[0]):
        run = [mix for _, mix in group]
        start = len(result)
        for position in range(len(run)):
            # The DLL starts at the source and walks forward, wrapping once.
            choices = [len(result)] * len(MIX_LABELS)
            scores = [0] * len(MIX_LABELS)
            for delta in range(len(run)):
                candidate = (position + delta) % len(run)
                mix = run[candidate]
                for target, previous in enumerate(scores):
                    score = five_score(mix, target, slack)
                    if score > previous:
                        choices[target] = start + candidate
                        scores[target] = score
            result.append(tuple(choices))
    return result


def strict_mix_matches(rows):
    return mix_matches(rows)


def read_mix_rows(dll, normal_count):
    data = ne_segment(dll, 3)
    rows = []
    for index in range(normal_count):
        at = NORMAL_BASE + NORMAL_STRIDE * index
        fields = unpack_from('<10h', data, at + 0x0e)
        mix = fields[3]  # +0x14 from the catalog row; +0x12 from the selector's pointer
        if not 0 <= mix < len(MIX_LABELS):
            raise ValueError(f"invalid Mix value in normal sample {index}")
        rows.append(((fields[0], fields[2], fields[9]), mix))
    return rows


def read_mix_matches(dll, normal_count):
    return strict_mix_matches(read_mix_rows(dll, normal_count))


def read_mix_ranges(dll, normal_count):
    rows = read_mix_rows(dll, normal_count)
    return {slack: mix_matches(rows, slack) for slack in FIVE_SCORES}
