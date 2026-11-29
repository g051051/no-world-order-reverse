"""Verified score table for the DLL's five-slot Mood and Mix controls."""

FIVE_SCORES = {
    0: (100, 0, 0, 0, 0),
    25: (100, 2, 0, 0, 2),
    50: (100, 41, 2, 2, 41),
    75: (100, 82, 54, 54, 82),
    100: (100, 100, 100, 100, 100),
}


def five_score(tag, target, slack=0):
    return FIVE_SCORES[slack][(tag - target) % 5]


def mood_score(tags, target, slack=0):
    return max((five_score(tag, target, slack) for tag in tags), default=0)
