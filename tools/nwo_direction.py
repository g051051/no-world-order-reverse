"""Windows CD Direction cursor and its sampled range control."""

from enum import IntEnum


class Direction(IntEnum):
    VERY_FAST = 0
    FAST = 1
    FORWARD = 2
    HOLD = 3
    REVERSE = 4


DIRECTION_LABELS = ("Very Fast Forward", "Fast Forward", "Forward", "Hold", "Reverse")

DIRECTION_SLACK = (0, 25, 50, 75, 100)
RANGE_SEED = 1
RNG_MODULUS = 0x7FFFFFFF


def signed_word(value):
    return (value + 0x8000) % 0x10000 - 0x8000


def trunc_div(value, divisor):
    return (abs(value) // divisor) * (-1 if value < 0 else 1)


def draw_slot(size, center, slack, seed):
    """DLL helper 6dc6, for the five preset slack values."""
    if not slack:
        return center, seed

    def draw():
        nonlocal seed
        seed = (16807 * seed) % RNG_MODULUS
        return signed_word(seed)

    if slack == 100:
        spread = draw()
    else:
        values = [draw() for _ in range(4)]
        average = trunc_div(sum(0 if v == -32768 else v for v in values), 4)
        # At 25/50 the fixed-point scales are 128/256; at 75 the helper doubles.
        spread = signed_word((average * {25: 128, 50: 256, 75: 512}[slack]) >> 8)
    return (center + ((spread * size + 0x8000) >> 16)) % size, seed


def draw_direction(direction, slack, seed):
    return draw_slot(100, 20 * direction + 10, slack, seed)


def advance_value(value, cursor, fraction, first):
    """Return the next unwrapped cursor and fraction for a sampled Direction."""
    if value < 40:
        if value < 20:
            increment = ((19 - value) * 0x6200 + 0x2800) // 20
        else:
            increment = ((39 - value + 20) * 256) // 20
        steps, fraction = divmod(increment + fraction, 256)
        return cursor + steps - int(first), fraction
    if value < 60:
        return cursor + (0 if first else 1), fraction
    if value < 80:
        return cursor, fraction
    return cursor - 1, fraction


def advance_cursor(direction, cursor, fraction, first):
    return advance_value(20 * direction + 10, cursor, fraction, first)


def program_positions(length, direction):
    """One traversal; Hold supplies the first step for the player to loop."""
    cursor, fraction = advance_cursor(direction, 0, 0, first=True)
    if direction == Direction.REVERSE:
        cursor += length
    if direction == Direction.HOLD:
        return (cursor,)
    # A short script may end before the first Very Fast Forward selection.
    if cursor >= length:
        return ()
    positions = []
    while 0 <= cursor < length:
        positions.append(cursor)
        cursor, fraction = advance_cursor(direction, cursor, fraction, first=False)
    return tuple(positions)
