"""Control records shared by the portable and reference selectors."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    program: int = 2
    direction: int = 2
    form: int = 1
    tempo: int = 3
    mood: int = 2
    mix: int = 2
    direction_slack: int = 0
    tempo_slack: int = 100
    mood_slack: int = 100
    mix_slack: int = 0
    program_slack: int = 0
    form_slack: int = 0

    def records(self):
        values = ((5, self.program, self.program_slack), (5, self.direction, self.direction_slack),
                  (3, self.form, self.form_slack), (7, self.tempo, self.tempo_slack),
                  (5, self.mood, self.mood_slack), (5, self.mix, self.mix_slack))
        for size, current, slack in values:
            if not 0 <= current < size or not 0 <= slack <= 100:
                raise ValueError("settings outside the original control range")
        return values
