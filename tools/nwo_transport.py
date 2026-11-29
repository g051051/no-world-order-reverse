"""Theme cursor changes used by the original blue transport buttons."""

from nwo_direction import Direction


def leave_theme(themes, position, step):
    """Find the first different theme in the requested direction."""
    current = themes[position]
    for distance in range(1, len(themes)):
        candidate = (position + distance * step) % len(themes)
        if themes[candidate] != current:
            return candidate, distance
    # A degenerate script has nowhere else to move.
    return position, 0


def theme_skip_cursor(themes, position, step, direction):
    """Emulate the cursor immediately after the DLL's skip helper."""
    target, distance = leave_theme(themes, position, step)
    if not distance:
        return None
    if step > 0:
        if direction <= Direction.FORWARD:
            target -= 1
        elif direction == Direction.REVERSE and distance == 1:
            target, _ = leave_theme(themes, target, 1)
    elif direction <= Direction.FORWARD:
        if distance == 1:
            target, _ = leave_theme(themes, target, -1)
    else:
        if direction == Direction.HOLD and distance == 1:
            target, _ = leave_theme(themes, target, -1)
        target += 1
    return target % len(themes)
