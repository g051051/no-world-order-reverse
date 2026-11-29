"""Portable implementation of the Windows CD's normal sample selector."""

from collections import Counter
from dataclasses import dataclass
from itertools import groupby
from struct import unpack_from

from nwo_catalog import ne_segment
from nwo_direction import advance_value, draw_direction, draw_slot, RNG_MODULUS
from nwo_form import Form, score_form
from nwo_preferences import read_tags
from nwo_programs import read_programs
from nwo_slack import FIVE_SCORES, five_score, mood_score
from nwo_tempo import effective_tempo_slack, tempo_score


def run_key(tag):
    return tag.family, tag.phrase_class, tag.marker


class SelectorCatalog:
    """Static inputs to 401e, including the original per-family count table."""

    def __init__(self, dll, programs=None, tags=None):
        self.programs = tuple(read_programs(dll, 933) if programs is None else programs)
        self.tags = tuple(read_tags(dll, 933) if tags is None else tags)
        data = ne_segment(dll, 3)
        self.counts = tuple(unpack_from("<20H", data, 0xCA58 + 40 * family)[::2]
                            for family in range(12))
        self.phrase_start = {}
        self.markers = {}
        self.bounds = [None] * len(self.tags)
        first = 0
        for key, group in groupby(self.tags, key=run_key):
            end = first + sum(1 for _ in group)
            self.phrase_start.setdefault(key[:2], first)
            self.markers.setdefault((key[0], key[2]), []).append(first)
            for index in range(first, end):
                self.bounds[index] = (first, end)
            first = end

    def marker(self, family, marker, start):
        return next(i for i in self.markers[family, marker] if i >= start)


@dataclass(frozen=True)
class Preview:
    origin: int
    origin_program: int | None
    cursor: int
    fraction: int
    program: int
    sample: int
    direction: int


class PortableSelector:
    """Stateful 39f4/401e selection; no OS, audio, or instruction emulation."""

    def __init__(self, catalog, settings, seed=1):
        if not 1 <= seed < RNG_MODULUS:
            raise ValueError("seed out of range")
        self.catalog = catalog
        self.programs, self.tags = catalog.programs, catalog.tags
        self.set_controls(settings)
        self.restore((seed, 0, 0, None, 0, 0, None, (), 0, False))

    def set_controls(self, settings):
        if any(width not in FIVE_SCORES for _, _, width in settings.records()):
            raise ValueError("unsupported range width")
        self.settings = settings

    def snapshot(self):
        return (self.seed, self.cursor, self.fraction, self.cursor_program, self.program,
                self.direction, self.preview, self.history, self.step, self.started)

    def restore(self, snapshot):
        (self.seed, self.cursor, self.fraction, self.cursor_program, self.program,
         self.direction, self.preview, self.history, self.step, self.started) = snapshot

    def draw(self, size, center=0, width=100):
        choice, self.seed = draw_slot(size, center, width, self.seed)
        return choice

    def advance(self, program, cursor, fraction, first=False):
        value, self.seed = draw_direction(self.settings.direction, self.settings.direction_slack, self.seed)
        cursor, fraction = advance_value(value, cursor, fraction, first)
        if cursor < 0:
            cursor += len(self.programs[program].samples)
        return cursor & 0xFFFFFFFF, fraction, value // 20

    def scripted(self, program, cursor):
        script = self.programs[program].samples
        return script[cursor % len(script)]

    def repeat_tags(self, form, history):
        if form == Form.STANDARD:
            return None, None, None
        threshold = 3 if form == Form.CREATIVE else 2
        found = [None, None, None]
        counters = [Counter() for _ in found]
        for sample in history:
            if sample < 0:
                # The skip sentinel addresses a zeroed pre-catalog record
                # in the stationary Win16 editor state.
                keys = (0, 0, 0)
            else:
                tag = self.tags[sample]
                keys = (tag.family, tag.phrase_class, tag.mix)
            for i, key in enumerate(keys):
                counters[i][key] += 1
                if counters[i][key] >= threshold and found[i] is None:
                    found[i] = key
        if form == Form.CONSERVATIVE and found[0] is None and self.history:
            old = self.history[0]
            found[0] = self.tags[old].family if old >= 0 else 0
        return tuple(found)

    def stage_one(self, index, form, repeated_family, repeated_phrase):
        # 4170: an identity-0 source considers only family 0; others
        # consider their own family first, cycle backward through 1–11,
        # then try the family-0 fallback.
        source = self.tags[index]
        counts = self.catalog.counts
        families = [(source.family + offset - 1) % 11 + 1
                    for offset in range(11, 0, -1)] + [0] if source.family else [0]
        winner, best, candidates = index, 0, {}
        settings = self.settings
        slack = effective_tempo_slack(settings.tempo, settings.tempo_slack)
        for family in families:
            phrase = source.phrase_class
            banned = repeated_phrase if form == Form.CREATIVE else None
            if phrase == banned or not counts[family][phrase]:
                phrase = self.draw(10, phrase)
                for _ in range(10):
                    if phrase != banned and counts[family][phrase]:
                        break
                    phrase = (phrase + 1) % 10
                else:
                    raise RuntimeError(f"no eligible phrase in family {family}")
            start = self.catalog.phrase_start[family, phrase]
            candidates[family] = start
            count = counts[family][phrase]
            marker = source.marker * count // counts[source.family][source.phrase_class]
            if (marker ^ source.marker) & 1 and count > 1:
                marker += 2 * self.draw(2) - 1
                if marker < 0:
                    marker = 1
                elif marker == count:
                    marker = count - 2
            item = self.catalog.marker(family, marker, start)
            tag = self.tags[item]
            score = 100 if self.draw(100) < tempo_score(tag.tempo, settings.tempo, slack) else 0
            if self.draw(100) < mood_score(tag.moods, settings.mood, settings.mood_slack):
                score += 50
            if form == Form.CONSERVATIVE and family == repeated_family:
                score *= 2
            if score > best or (score == best and family == source.family):
                winner, best = item, score
        return winner, candidates

    def stage_two(self, index, chosen, candidates, form, repeated_mix):
        # 43f9: carry the source's position within its Mix run into the
        # chosen run using integer scaling; ties keep the first row.
        tags = self.tags
        source = tags[index]
        picked = tags[chosen]
        a, b = self.catalog.bounds[index]
        source_offset, source_width = index - a, b - a
        lo, hi = self.catalog.bounds[chosen]
        best, winner = 0, chosen + (hi - lo) * source_offset // source_width

        def visit(start, width, parity=False):
            nonlocal best, winner
            lower, upper = self.catalog.bounds[start]
            pos = start + (upper - lower) * source_offset // source_width
            for offset in range(upper - lower):
                item = lower + (pos - lower + offset) % (upper - lower)
                tag = tags[item]
                score = score_form(form, five_score(tag.mix, self.settings.mix, width),
                                   source, tag, repeated_mix)
                if parity and ((tag.marker ^ source.marker) & 1) == 0:
                    score *= 3
                if score > best:
                    best, winner = score, item
            return upper

        width = self.settings.mix_slack
        end = visit(chosen, width)
        if not best:
            base = candidates[picked.family]
            visited = set()
            while True:
                probe = end
                if probe == len(tags):
                    probe = base
                while tags[probe].phrase_class == picked.phrase_class and tags[probe].family != picked.family:
                    probe += 1
                    if probe == len(tags):
                        probe = base
                if tags[probe].phrase_class != picked.phrase_class or tags[probe].family != picked.family:
                    probe = base
                if probe in visited:
                    raise RuntimeError("Mix fallback returned to a previously visited run")
                visited.add(probe)
                again = tags[probe].marker == picked.marker
                if again and best:
                    break
                end = visit(probe, 50 if again else width, parity=True)
                if again:
                    break
        return winner, best

    def choose(self, index, form=Form.STANDARD, history=()):
        family, phrase, mix = self.repeat_tags(form, history)
        chosen, candidates = self.stage_one(index, form, family, phrase)
        return self.stage_two(index, chosen, candidates, form, mix)

    def skip(self, step):
        if step not in (-1, 1) or self.cursor_program is None:
            raise ValueError("invalid theme skip")
        length = len(self.programs[self.cursor_program].samples)

        def leave_theme():
            current = self.tags[self.scripted(self.cursor_program, self.cursor)].family
            for distance in range(1, length + 1):
                self.cursor += step
                if self.cursor < 0:
                    self.cursor += length
                self.cursor &= 0xffffffff
                if self.tags[self.scripted(self.cursor_program, self.cursor)].family != current:
                    return distance
            raise ValueError("no other theme in program")

        self.preview = None
        if self.history:
            self.history = (-1, *self.history[1:])
        distance = leave_theme()
        direction = self.settings.direction
        if step > 0 and direction <= 2:
            self.cursor = (self.cursor - 1) % (1 << 32) if self.cursor else length - 1
        elif step > 0 and direction == 4 and distance == 1:
            leave_theme()
        elif step < 0:
            if direction != 4 and distance == 1:
                leave_theme()
            if direction >= 3:
                self.cursor = (self.cursor + 1) & 0xffffffff

    def next(self):
        s = self.settings
        form = self.draw(3, s.form, s.form_slack)
        preview = self.preview
        reusable = (preview is not None and self.cursor == preview.origin
                    and self.cursor_program == preview.origin_program
                    and five_score(preview.program, s.program, s.program_slack)
                    and five_score(preview.direction, s.direction, s.direction_slack))
        if reusable:
            self.cursor, self.fraction = preview.cursor, preview.fraction
            self.program = self.cursor_program = preview.program
            self.direction = preview.direction
            raw = preview.sample
        else:
            self.program = self.cursor_program = self.draw(5, s.program, s.program_slack)
            self.cursor, self.fraction, self.direction = self.advance(
                self.program, self.cursor, self.fraction, not self.started)
            self.started = True
            raw = self.scripted(self.program, self.cursor)

        next_program = self.draw(5, s.program, s.program_slack)
        next_cursor, next_fraction, next_direction = self.advance(next_program, self.cursor, self.fraction)
        next_raw = self.scripted(next_program, next_cursor)
        self.preview = Preview(self.cursor, self.cursor_program, next_cursor, next_fraction, next_program, next_raw, next_direction)
        next_sample, next_score = self.choose(next_raw)
        selected, score = self.choose(raw, form, (next_sample, raw, *self.history))
        self.history = (selected, *self.history[:2])

        row = {"step": self.step, "program": self.program, "direction": self.direction, "form": form,
               "cursor": self.cursor, "fraction": self.fraction, "scripted": self.scripted(self.program, self.cursor),
               "selected": selected, "preview": next_sample, "score": score,
               "previewScore": next_score, "seed": self.seed}
        self.step += 1
        return row
