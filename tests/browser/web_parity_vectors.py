"""Generate browser parity vectors from the Python player with owned media."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from browse_samples import Samples
from program_audio import ProgramAudio


def main(media, destination):
    reference = Samples(media, require_verified=True)
    rng = Random(7274)

    def case(program, direction=2, mixed=False, live=False):
        size = {"tempo": 7, "mood": 5, "mix": 5}
        width = lambda: rng.choice((0, 0, 25, 50, 75, 100))
        form = rng.randrange(3) if mixed else 1
        entries = {"direction": direction, "form": form}
        controls = {}
        for name in size:
            value = rng.randrange(size[name]) if mixed and rng.randrange(4) else None
            stem = "slack" if name == "tempo" else name + "-range"
            if value is not None:
                entries[name] = value
                entries[stem] = width()
            controls[name] = value
        ranges = {key: width() if mixed and live else 0 for key in ("program", "direction", "form")}
        for name, value in ranges.items():
            if value:
                entries[name + "-range"] = value
        params = dict(program=program, direction=direction, form=form, **controls)
        params.update(slack=entries.get("slack", 0), mood_slack=entries.get("mood-range", 0),
                      mix_slack=entries.get("mix-range", 0))
        path = str(program) + "".join(f"/{name}/{value}" for name, value in entries.items())
        return path, params, {name + "_slack": value for name, value in ranges.items()}

    plans, series, audio, help_cues = [], [], [], []
    for program in range(5):
        for direction in range(5):
            for mixed in (False, True):
                path, params, _ = case(program, direction, mixed)
                plan = reference.selector.plan(len(reference.directions[program][direction]), **params)
                plans.append([f"/plan/{path}.json", plan])

    for i in range(5):
        anchor = None
        steps = []
        for index in range(100):
            if index % 9 == 0:
                path, params, ranges = case(rng.randrange(5), rng.randrange(5), True, True)
            jump = rng.choice((-1, 1)) if index % 13 == 7 else 0
            step = reference.selector.live(**params, **ranges, anchor=anchor, jump=jump, continuous=True)
            anchor = step.pop("selectorState")
            steps.append([f"/live/{path}.json", jump, step])
        series.append(steps)

    checksum = lambda data: sha256(data).hexdigest()
    for source, indices in (("normal", [0, 31, 488, 932]), ("alternate", [0, 9, 25])):
        for ident in indices:
            audio.append([f"/audio/{source}/{ident}.wav", None, checksum(reference.audio(source, ident))])
    for slot in range(5):
        program = reference.program_audio(slot)
        for low, high in ((0, 43), (program.boundaries[1] - 45, program.boundaries[1] + 45),
                          (program.length - 4096, program.length - 1)):
            data = b"".join(program.iter_bytes(low, high, reference.audio))
            audio.append([f"/program/{slot}.wav", f"bytes={low}-{high}", checksum(data)])
    for name, size in (("flavors", 1), ("editor", 7), ("transport", 1), ("credits", 6)):
        for arg in range(size):
            help_cues.append([f"/help/{name}/{arg}.json",
                              reference.spoken_help.demonstration(name, arg, reference.tables["alternate"])])
        ids = reference.spoken_help.sequence(name, 0)
        program = ProgramAudio(ids, reference.tables["alternate"])
        data = b"".join(program.iter_bytes(0, 2047, lambda _, ident: reference.audio("alternate", ident)))
        audio.append([f"/help/{name}/0.wav", "bytes=0-2047", checksum(data)])
    destination.write_text(json.dumps(dict(catalog=json.loads(reference.catalog),
                                           plans=plans, series=series, audio=audio, help=help_cues)))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
