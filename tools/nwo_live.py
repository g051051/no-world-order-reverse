"""Stateless next-step selection for the browser's live playback."""

from nwo_direction import Direction, advance_cursor, advance_value, draw_direction


def next_cursor(length, direction, cursor=None, fraction=0):
    first = cursor is None
    position, fraction = advance_cursor(direction, 0 if first else cursor, fraction, first)
    if first and direction == Direction.REVERSE:
        position += length
    if not 0 <= position < length:
        return None
    return position, fraction


def ranged_cursor(length, direction, slack, cursor, fraction, seed):
    """When slack is enabled, use the DLL's wraparound traversal."""
    value, seed = draw_direction(direction, slack, seed)
    position, fraction = advance_value(value, 0 if cursor is None else cursor, fraction, cursor is None)
    return position % length, fraction, seed, value // 20


def continue_live(length, direction, slack, raw, fraction, seed, *, wrap):
    """Carry the original cursor through a step, with selectable end handling."""
    first = raw is None
    value, seed = draw_direction(direction, slack, seed)
    cursor, fraction = advance_value(value, 0 if first else raw, fraction, first)
    if not wrap and not (first and direction == Direction.REVERSE):
        # Keep the fixed-preset browser convention of stopping at the current lap's end.
        base = 0 if first else raw - raw % length
        if not base <= cursor < base + length:
            return None
    if cursor < 0:
        cursor += length  # the original corrects a reverse underflow at cursor zero
    return cursor % length, cursor, fraction, seed, value // 20
