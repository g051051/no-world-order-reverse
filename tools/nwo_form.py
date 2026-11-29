"""Bounded Form score rules traced to the Windows catalog selector."""

from enum import IntEnum

FORM_LABELS = ("Creative", "Standard", "Conservative")


class Form(IntEnum):
    CREATIVE = 0
    STANDARD = 1
    CONSERVATIVE = 2


# The original compares a circular distance at slack 50, then shifts the
# 0–100 similarity score right by three before subtracting it.
PENALTIES = {
    5: (12, 5, 0, 0, 5),
    12: (12, 10, 6, 3, 1, 0, 0, 0, 1, 3, 6, 10),
}
FORM_COORDINATES = (9, 6, 4, 1, 11, 8, 6, 3, 1, 10, 8, 5,
                    3, 0, 10, 7, 5, 2, 0, 9, 7, 4, 2, 11)  # DS:cc38


def score_form(form, base, source, candidate, repeated_mix):
    score = base
    if form == Form.CREATIVE:
        distance = FORM_COORDINATES[candidate.form_index] - FORM_COORDINATES[source.form_index]
        score -= PENALTIES[12][distance % 12]
        score -= PENALTIES[5][(candidate.form_tag - source.form_tag) % 5]
        if candidate.mix == repeated_mix:
            score >>= 1
    elif form == Form.CONSERVATIVE and candidate.mix == repeated_mix:
        score *= 2
    return score


def recent_mix(tags, history, form):
    """First Mix tag to cross the repetition threshold, newest to oldest."""
    if form == Form.STANDARD:
        return None
    threshold = 3 if form == Form.CREATIVE else 2
    counts = {}
    for index in reversed(history[-4:]):
        key = tags[index].mix
        counts[key] = counts.get(key, 0) + 1
        if counts[key] == threshold:
            return key
    return None
