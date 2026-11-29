"""Catalog-backed Tempo and Mood matching for the browser's fixed presets."""

from collections import defaultdict
from dataclasses import dataclass
from struct import unpack_from

from nwo_catalog import NORMAL_BASE, NORMAL_STRIDE, ne_segment
from nwo_form import FORM_COORDINATES, Form, recent_mix, score_form
from nwo_tempo import effective_tempo_slack, tempo_score
from nwo_slack import five_score, mood_score

TEMPO_LABELS = ("Fastest (132 bpm)", "Faster (126 bpm)", "Fast (120 bpm)",
                "Medium (110 bpm)", "Slow (100 bpm)", "Slower (92 bpm)",
                "Slowest (86 bpm)")
MOOD_LABELS = ("Bright", "Happy", "Thoughtful", "Sad", "Dark")


@dataclass(frozen=True)
class Tags:
    family: int
    tempo: int
    phrase_class: int
    mix: int
    moods: tuple[int, ...]
    marker: int
    form_index: int = 0  # lookup index at +0x16
    form_tag: int = 0  # unnamed five-valued field at +0x18

    def matches(self, tempo, mood, slack=0, mood_slack=0):
        return (tempo is None or tempo_score(self.tempo, tempo, slack) > 0) and (
            mood is None or mood_score(self.moods, mood, mood_slack) > 0)


def preference_weight(tag, tempo, mood, slack=0, mood_slack=0):
    """Tempo score plus half the Mood score (original relative weights)."""
    return ((tempo_score(tag.tempo, tempo, slack) if tempo is not None else 0)
            + (mood_score(tag.moods, mood, mood_slack) / 2 if mood is not None else 0))


def read_tags(dll, normal_count):
    data = ne_segment(dll, 3)
    entries = []
    for index in range(normal_count):
        at = NORMAL_BASE + NORMAL_STRIDE * index
        family, tempo, phrase_class, mix, form_index, form_tag, m1, m2, m3, marker = unpack_from(
            "<10h", data, at + 0x0e)
        moods = tuple(m for m in (m1, m2, m3) if m != -1)
        if not 0 <= tempo < len(TEMPO_LABELS) or not all(0 <= m < len(MOOD_LABELS) for m in moods):
            raise ValueError(f"invalid Tempo or Mood tag for normal sample {index}")
        if not 0 <= form_index < len(FORM_COORDINATES) or not 0 <= form_tag < 5:
            raise ValueError(f"invalid Form comparison tag for normal sample {index}")
        entries.append(Tags(family, tempo, phrase_class, mix, moods, marker, form_index, form_tag))
    return entries


class Preferences:
    def __init__(self, tags):
        self.tags = tags
        self.by_class = defaultdict(list)
        for index, item in enumerate(tags):
            self.by_class[item.phrase_class].append(index)

    def select(self, index, tempo, mood, mix, mix_matches, form=Form.STANDARD, history=(), weighted=False,
               slack=0, mood_slack=0, mix_slack=0):
        slack = effective_tempo_slack(tempo, slack)
        source = self.tags[index]
        if tempo is None and mood is None:
            return index if mix is None else mix_matches[index][mix]
        if source.matches(tempo, mood, slack, mood_slack):
            if mix is None or source.mix == mix:
                return index
            variant = mix_matches[index][mix]
            if self.tags[variant].matches(tempo, mood, slack, mood_slack):
                return variant
        # The browser uses a deliberately bounded search and deterministic ranking.
        repeated = recent_mix(self.tags, history, form)
        candidates = [i for i in self.by_class[source.phrase_class] if self.tags[i].matches(tempo, mood, slack, mood_slack)]
        if not candidates and weighted and tempo is not None and mood is not None:
            rated = [(preference_weight(self.tags[i], tempo, mood, slack, mood_slack), i)
                     for i in self.by_class[source.phrase_class]]
            best = max((weight for weight, _ in rated), default=0)
            candidates = [i for weight, i in rated if weight == best and weight > 0]
        if not candidates:
            return index

        def rank(i):
            tag = self.tags[i]
            return (-preference_weight(tag, tempo, mood, slack, mood_slack),
                    -(five_score(tag.mix, mix, mix_slack) if mix is not None else 0),
                    -score_form(form, 100, source, tag, repeated),
                    tag.marker != source.marker,
                    tag.tempo != source.tempo, tag.family != source.family,
                    tag.mix != source.mix, abs(i - index), i)

        return min(candidates, key=rank)
