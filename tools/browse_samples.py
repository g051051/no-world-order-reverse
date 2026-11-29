#!/usr/bin/env python3
"""Browse and play the Windows CD samples on this computer without extraction."""

import argparse
from functools import partial
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from threading import Lock
from urllib.parse import parse_qs
import webbrowser

from decode_snd import RATE, write_wav
from nwo_art import WINDOWS_CD_EXE, bitmap_file, bitmap_resources
from nwo_catalog import BLOCKS_PER_CHUNK, read_catalog
from nwo_direction import DIRECTION_LABELS, RANGE_SEED, RNG_MODULUS, Direction, draw_slot, program_positions
from nwo_editor import range_colors
from nwo_form import FORM_LABELS, Form
from nwo_help import SpokenHelp
from nwo_live import continue_live
from nwo_mix import MIX_LABELS, read_mix_ranges
from nwo_preferences import MOOD_LABELS, TEMPO_LABELS, Preferences, read_tags
from nwo_programs import read_programs
from nwo_slack import five_score, mood_score
from nwo_tempo import effective_tempo_slack, tempo_score
from nwo_transport import theme_skip_cursor
from program_audio import ProgramAudio
from reference_plans import PortablePlans, ReferencePlans, WINDOWS_CD_DLL

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "tools" / "sample_browser_ui"
STATIC_FILES = {
    "/": ("text/html; charset=utf-8", "index.html"),
    "/style.css": ("text/css; charset=utf-8", "style.css"),
    "/original.js": ("text/javascript; charset=utf-8", "original.js"),
    "/original.css": ("text/css; charset=utf-8", "original.css"),
    "/live.js": ("text/javascript; charset=utf-8", "live.js"),
    "/video.js": ("text/javascript; charset=utf-8", "video.js"),
    "/app.js": ("text/javascript; charset=utf-8", "app.js"),
}
PROGRAM_ROUTE = re.compile(
    r"/(live|plan|program)/([0-9])(?:/direction/([0-4]))?(?:/mix/([0-4]))?"
    r"(?:/tempo/([0-6]))?(?:/mood/([0-4]))?(?:/form/([0-2]))?(/weighted)?(?:/slack/(25|50|75|100))?"
    r"(?:/mood-range/(25|50|75|100))?(?:/mix-range/(25|50|75|100))?(?:/direction-range/(25|50|75|100))?"
    r"(?:/program-range/(25|50|75|100))?(?:/form-range/(25|50|75|100))?(/reference)?\.(json|wav)"
)
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; "
       "connect-src 'self'; media-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'")


def game_files(directory):
    """Find the three expected names, accepting case differences from CD copies."""
    wanted = {"NWO.DLL", "NWO.SND", "NWO.EXE"}
    files = {}
    if not directory.is_dir():
        raise ValueError(f"Game folder not found: {directory}. Pass --game-dir with the Windows CD files.")
    for path in directory.iterdir():
        name = path.name.upper()
        if name in wanted and path.is_file():
            if name in files:
                raise ValueError(f"More than one copy of {name} in {directory}. Keep only one.")
            files[name] = path
    missing = sorted({"NWO.DLL", "NWO.SND"} - files.keys())
    if missing:
        raise ValueError(f"Missing {', '.join(missing)} in {directory}. Pass --game-dir with the Windows CD files.")
    return files


def default_game_dir():
    sibling = ROOT / "game"
    if sibling.is_dir():
        return sibling
    staging = Path.home() / "nwo-staging" / "game"
    return staging if staging.is_dir() else sibling


class Samples:
    def __init__(self, game_directory, reference=False, *, require_verified=False):
        files = game_files(game_directory)
        self.snd = files["NWO.SND"]
        dll = files["NWO.DLL"].read_bytes()
        verified_dll = sha256(dll).hexdigest() == WINDOWS_CD_DLL
        if require_verified and not verified_dll:
            raise ValueError("Unsupported NWO.DLL. Use the documented Windows CD build "
                             "and pair it with NWO.SND from the same disc.")
        self.art = {}
        self.art_warning = "NWO.EXE is missing; the sample and program player can still run."
        if exe := files.get("NWO.EXE"):
            self.art_warning = "NWO.EXE is not the supported Windows CD build; the original interface is disabled."
            try:
                image = exe.read_bytes()
                if sha256(image).hexdigest() == WINDOWS_CD_EXE:
                    self.art = bitmap_resources(image)
                    self.art_warning = ""
            except (OSError, ValueError):
                self.art_warning = "NWO.EXE could not be read; the original interface is disabled."
        self.reference = ReferencePlans(dll) if reference else None
        normal, alternate = read_catalog(dll, self.snd.stat().st_size)
        self.spoken_help = SpokenHelp(dll, len(alternate))
        programs = read_programs(dll, len(normal))
        self.mix_ranges = read_mix_ranges(dll, len(normal))
        self.preferences = Preferences(read_tags(dll, len(normal)))
        self.selector = (PortablePlans(dll, programs, self.preferences.tags)
                         if verified_dll else None)
        self.programs = [ProgramAudio(p.samples, normal) for p in programs]
        self.directions = [
            [program_positions(len(p.samples), direction) for direction in Direction]
            for p in programs
        ]
        self.tables = {"normal": normal, "alternate": alternate}
        self.catalog = json.dumps({
            table: [{"id": e.index, "frames": e.frames, "chunk": e.chunk}
                    for e in entries]
            for table, entries in self.tables.items()
        } | {
            "rate": RATE,
            "referenceSelector": self.reference is not None,
            "portableSelector": self.selector is not None,
            "editorRangeColors": range_colors(dll) if self.art else {},
            "originalArt": all(i in self.art for i in (0x6F9, 0x707, 0x715)),
            "mixLabels": MIX_LABELS,
            "directionLabels": DIRECTION_LABELS,
            "tempoLabels": TEMPO_LABELS,
            "moodLabels": MOOD_LABELS,
            "formLabels": FORM_LABELS,
            "programs": [
                {"name": program.name, "samples": program.samples} for program in programs
            ],
        }).encode()
        self._cached = (None, b"")
        self._lock = Lock()

    def program_plan(self, index, mix, direction, tempo, mood, form=Form.STANDARD, weighted=False, slack=0,
                     mood_slack=0, mix_slack=0):
        if self.selector is not None:
            count = len(self.directions[index][direction])
            return self.selector.plan(count, index, direction, form, tempo, mood, mix,
                                      slack, mood_slack, mix_slack)
        return self.approximate_plan(index, mix, direction, tempo, mood, form, weighted, slack, mood_slack, mix_slack)

    def approximate_plan(self, index, mix, direction, tempo, mood, form=Form.STANDARD, weighted=False, slack=0,
                         mood_slack=0, mix_slack=0):
        scripted = self.programs[index].sample_ids
        plan = []
        for pos in self.directions[index][direction]:
            plan.append(self.preferences.select(
                scripted[pos], tempo, mood, mix, self.mix_ranges[mix_slack], form, plan, weighted, slack,
                mood_slack, mix_slack))
        return tuple(plan)

    def reference_plan(self, index, mix, direction, tempo, mood, form, *, slack, mood_slack, mix_slack):
        count = len(self.directions[index][direction])
        return self.reference.plan(count, index, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack)

    def original_live_step(self, index, mix, direction, tempo, mood, form, state, *,
                            slack, mood_slack, mix_slack, selector=None, **ranges):
        query = parse_qs(state, strict_parsing=True, max_num_fields=3)
        if not query.keys() <= {"state", "jump", "continuous"} or any(len(values) != 1 for values in query.values()):
            raise ValueError("invalid selector cursor query")
        anchor = query.get("state", [None])[0]
        if anchor is not None and not re.fullmatch(r"[0-9a-f]{32}", anchor):
            raise ValueError("invalid selector cursor token")
        jump = int(query.get("jump", ["0"])[0])
        continuous = query.get("continuous", [None])[0]
        if continuous not in (None, "1"):
            raise ValueError("invalid continuous playback setting")
        selector = self.reference if selector is None else selector
        return selector.live(index, direction, form, tempo, mood, mix, slack, mood_slack, mix_slack,
                                   anchor=anchor, jump=jump, continuous=continuous == "1", **ranges)

    def program_audio(self, index, mix=None, direction=Direction.FORWARD, tempo=None, mood=None,
                      form=Form.STANDARD, weighted=False, slack=0,
                     mood_slack=0, mix_slack=0):
        if mix is None and direction == Direction.FORWARD and tempo is None and mood is None and form == Form.STANDARD:
            return self.programs[index]
        return ProgramAudio(self.program_plan(index, mix, direction, tempo, mood, form, weighted, slack, mood_slack, mix_slack),
                            self.tables["normal"])

    def live_step(self, index, mix, direction, tempo, mood, form, state, weighted=False, slack=0,
                     mood_slack=0, mix_slack=0, direction_slack=0, program_slack=0, form_slack=0):
        query = parse_qs(state, strict_parsing=True, max_num_fields=7)
        if not query.keys() <= {"at", "fraction", "history", "seed", "jump", "from", "cursor"} or any(len(v) != 1 for v in query.values()):
            raise ValueError("invalid live cursor query")
        at = int(query["at"][0]) if "at" in query else None
        fraction = int(query.get("fraction", ["0"])[0])
        history = tuple(map(int, query["history"][0].split(","))) if "history" in query else ()
        previous = int(query.get("from", [str(index)])[0])
        raw = int(query["cursor"][0]) if "cursor" in query else at
        if not 0 <= previous < len(self.programs) or not 0 <= fraction < 256:
            raise ValueError("invalid live cursor")
        source_length = len(self.programs[previous].sample_ids)
        if (at is None) != (raw is None) or (raw is not None and
                (not 0 <= raw <= 0xffffffff or raw % source_length != at)):
            raise ValueError("invalid live cursor")
        if len(history) > 4 or any(not 0 <= i < len(self.tables["normal"]) for i in history):
            raise ValueError("invalid live history")
        jump = int(query.get("jump", ["0"])[0])
        if jump not in (-1, 0, 1) or (jump and at is None):
            raise ValueError("invalid live jump")
        seed = int(query.get("seed", [str(RANGE_SEED)])[0])
        if not 1 <= seed < RNG_MODULUS:
            raise ValueError("invalid live seed")
        # Form precedes Program in the DLL's non-preview choice path.
        form, seed = draw_slot(len(FORM_LABELS), form, form_slack, seed)
        index, seed = draw_slot(len(self.programs), index, program_slack, seed)
        scripted = self.programs[index].sample_ids
        switching = raw is not None and previous != index
        if jump:
            themes = tuple(self.preferences.tags[i].family for i in scripted)
            raw = theme_skip_cursor(themes, raw % len(scripted), jump, direction)
            if raw is None:
                return None
        movement = continue_live(len(scripted), direction, direction_slack, raw, fraction, seed,
                                 wrap=bool(jump or direction_slack or program_slack or switching))
        if movement is None:
            return None
        position, raw, fraction, seed, effective_direction = movement
        state = {"cursor": raw, "program": index}
        if direction_slack or program_slack or form_slack or "seed" in query:
            state["seed"] = seed
        if form_slack:
            state["form"] = form
        if direction_slack:
            state["direction"] = effective_direction
        sample = self.preferences.select(scripted[position], tempo, mood, mix, self.mix_ranges[mix_slack],
                                         form, history, weighted, slack, mood_slack, mix_slack)
        return {"position": position, "fraction": fraction, "sample": sample, **state,
                "match": self.match_result(sample, tempo, mood, weighted, slack, mood_slack),
                "mixRange": self.in_mix_range(sample, mix, mix_slack)}

    def match_result(self, sample, tempo, mood, weighted, slack=0, mood_slack=0):
        tag = self.preferences.tags[sample]
        slack = effective_tempo_slack(tempo, slack)
        if tag.matches(tempo, mood):
            return "exact"
        if tag.matches(tempo, mood, slack, mood_slack):
            return "range"
        if weighted and tempo is not None and mood is not None:
            if tempo_score(tag.tempo, tempo, slack):
                return "tempo"
            if mood_score(tag.moods, mood, mood_slack):
                return "mood"
        return "scripted"

    def in_mix_range(self, sample, mix, slack):
        return bool(mix is not None and slack and self.preferences.tags[sample].mix != mix
                    and five_score(self.preferences.tags[sample].mix, mix, slack))

    def audio(self, table, index):
        entry = self.tables[table][index]
        with self._lock:
            if self._cached[0] == entry:
                return self._cached[1]
            with self.snd.open("rb") as src, BytesIO() as dest:
                write_wav(src, dest, entry.chunk * BLOCKS_PER_CHUNK, entry.frames)
                audio = dest.getvalue()
            self._cached = entry, audio
            return audio


def requested_range(header, length):
    """Return an inclusive byte range, or raise ValueError if not satisfiable."""
    match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", header)
    if not match or not any(match.groups()) or length < 1:
        raise ValueError("invalid range")
    first, last = match.groups()
    if not first:
        start, end = max(0, length - int(last)), length - 1
    else:
        start, end = int(first), min(int(last), length-1) if last else length-1
    if not 0 <= start <= end < length:
        raise ValueError("range not satisfiable")
    return start, end


class SampleHandler(BaseHTTPRequestHandler):
    def __init__(self, samples, *args, **kwargs):
        self.samples = samples
        super().__init__(*args, **kwargs)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
        elif self.path in STATIC_FILES:
            kind, name = STATIC_FILES[self.path]
            self.respond((UI / name).read_bytes(), kind)
        elif art := re.fullmatch(r"/art/([0-9a-f]{3})\.bmp", self.path):
            resource = self.samples.art.get(int(art[1], 16))
            try:
                data = bitmap_file(resource) if resource is not None else None
            except ValueError:
                data = None
            if data is None:
                self.send_error(404)
                return
            self.respond(data, "image/bmp")
        elif help_match := re.fullmatch(r"/help/(flavors|editor|transport|credits)(?:/([0-6]))?\.(wav|json)", self.path):
            name, arg, suffix = help_match.groups()
            spoken_help = self.samples.spoken_help
            alternate = self.samples.tables["alternate"]
            try:
                if suffix == "json":
                    timeline = spoken_help.demonstration(name, int(arg or 0), alternate)
                    self.respond(json.dumps(timeline).encode(), "application/json")
                else:
                    ids = spoken_help.sequence(name, int(arg or 0))
                    self.respond_program(ProgramAudio(ids, alternate), table="alternate")
            except ValueError:
                self.send_error(422, "Invalid Help request")
        elif video := re.fullmatch(r"/video-choice/([0-4])/(25|50|75|100)/([0-9]{1,10})\.json",
                                    self.path):
            center, width, seed = map(int, video.groups())
            if not 1 <= seed < RNG_MODULUS:
                self.send_error(400, "Invalid Video seed")
                return
            choice, seed = draw_slot(5, center, width, seed)
            self.respond(json.dumps({"choice": choice, "seed": seed}).encode(), "application/json")
        elif self.path == "/catalog.json":
            self.respond(self.samples.catalog, "application/json")
        elif match := PROGRAM_ROUTE.fullmatch(self.path.partition("?")[0]):
            kind, index, direction, mix, tempo, mood, form, weighted, slack, mood_slack, mix_slack, direction_slack, program_slack, form_slack, reference, suffix = match.groups()
            exactness = {"slack": int(slack or 0), "mood_slack": int(mood_slack or 0),
                         "mix_slack": int(mix_slack or 0)}
            weighted = weighted is not None
            index = int(index)
            direction = Direction.FORWARD if direction is None else Direction(int(direction))
            form = Form.STANDARD if form is None else Form(int(form))
            mix, tempo, mood = (None if value is None else int(value) for value in (mix, tempo, mood))
            if index >= len(self.samples.programs) or (kind, suffix) not in {("plan", "json"), ("program", "wav"), ("live", "json")}:
                self.send_error(404)
                return
            if (direction_slack or program_slack or form_slack) and kind != "live":
                self.send_error(404)
                return
            if reference and (self.samples.reference is None or (kind != "live" and direction == Direction.HOLD)):
                self.send_error(404, "Reference selector unavailable for this mode")
                return
            engine = self.samples.reference if reference else self.samples.selector
            if kind == "live" and engine is not None:
                try:
                    result = self.samples.original_live_step(
                        index, mix, direction, tempo, mood, form, self.path.partition("?")[2],
                        selector=engine, **exactness, direction_slack=int(direction_slack or 0),
                        program_slack=int(program_slack or 0), form_slack=int(form_slack or 0),
                    )
                except ValueError:
                    self.send_error(400, "Invalid or expired playback cursor")
                    return
                except RuntimeError as exc:
                    self.log_error("Sample selector: %s", exc)
                    self.send_error(500, "Sample selector did not finish this step")
                    return
                self.respond(json.dumps(result).encode(), "application/json")
                return
            if reference:
                try:
                    sample_ids = self.samples.reference_plan(index, mix, direction, tempo, mood, form, **exactness)
                except (ValueError, RuntimeError) as exc:
                    self.log_error("Reference selector: %s", exc)
                    self.send_error(500, "Reference selector did not finish this plan")
                    return
                if kind == "plan":
                    self.respond(json.dumps({"samples": sample_ids, "reference": True}).encode(),
                                 "application/json")
                else:
                    program = ProgramAudio(sample_ids, self.samples.tables["normal"])
                    self.respond_program(program)
                return
            if kind == "live":
                try:
                    result = self.samples.live_step(index, mix, direction, tempo, mood, form,
                                                    self.path.partition("?")[2], weighted, **exactness,
                                                    direction_slack=int(direction_slack or 0),
                                                    program_slack=int(program_slack or 0),
                                                    form_slack=int(form_slack or 0))
                except ValueError:
                    self.send_error(400, "Invalid live playback cursor")
                    return
                self.respond(json.dumps(result).encode(), "application/json")
                return
            if kind == "plan":
                sample_ids = self.samples.program_plan(index, mix, direction, tempo, mood, form, weighted, **exactness)
                if engine is not None:
                    self.respond(json.dumps({"samples": sample_ids, "selectorMode": "portable"}).encode(),
                                 "application/json")
                    return
                results = [self.samples.match_result(i, tempo, mood, weighted, exactness["slack"],
                                                     exactness["mood_slack"]) for i in sample_ids]
                counts = {result: results.count(result) for result in ("range", "tempo", "mood", "scripted")}
                counts["mixRange"] = sum(self.samples.in_mix_range(i, mix, exactness["mix_slack"])
                                         for i in sample_ids)
                self.respond(json.dumps({"samples": sample_ids, "fallbacks": counts}).encode(),
                             "application/json")
                return
            program = self.samples.program_audio(index, mix, direction, tempo, mood, form, weighted, **exactness)
            self.respond_program(program)
        elif match := re.fullmatch(r"/audio/(normal|alternate)/([0-9]{1,3})\.wav", self.path):
            table, index = match[1], int(match[2])
            if index >= len(self.samples.tables[table]):
                self.send_error(404)
                return
            try:
                data = self.samples.audio(table, index)
            except (OSError, ValueError):
                self.send_error(500, "Unable to read sample data")
                return
            self.respond(data, "audio/wav", ranges=True)
        else:
            self.send_error(404)

    def respond_program(self, program, table="normal"):
        def get_sample(_table, index):
            return self.samples.audio(table, index)

        self.respond_chunks(program.length, "audio/wav",
                            partial(program.iter_bytes, sample_audio=get_sample),
                            ranges=True)

    def respond(self, data, kind, ranges=False):
        self.respond_chunks(len(data), kind,
                            lambda start, end: (memoryview(data)[start:end + 1],),
                            ranges=ranges)

    def respond_chunks(self, length, kind, chunks, ranges=False):
        start, end = 0, length - 1
        range_header = self.headers.get("Range") if ranges else None
        if range_header is not None:
            try:
                start, end = requested_range(range_header, length)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{length}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{length}")
        else:
            self.send_response(200)
        if ranges:
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command == "GET":
            try:
                for chunk in chunks(start, end):
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except (OSError, ValueError) as exc:
                # Headers have already been sent; terminate the truncated stream.
                self.log_error("Unable to stream audio: %s", exc)
                self.close_connection = True


def make_server(samples, port):
    return ThreadingHTTPServer(("127.0.0.1", port), partial(SampleHandler, samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, default=default_game_dir(),
                        help="folder containing NWO.DLL and NWO.SND; add NWO.EXE for the original interface")
    parser.add_argument("--check", action="store_true", help="check the local media and exit without starting a server")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--reference-selector", action="store_true",
                        help="enable optional isolated DLL selection for fixed and live playback (requires Unicorn)")
    parser.add_argument("--no-open", action="store_true", help="do not launch a browser")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be in 0..65535")
    try:
        samples = Samples(args.game_dir.expanduser(), args.reference_selector, require_verified=True)
        if samples.art_warning:
            print(f"Note: {samples.art_warning}", file=sys.stderr, flush=True)
        if args.check:
            print(f"Media check passed: {len(samples.tables['normal'])} normal samples, "
                  f"{len(samples.tables['alternate'])} alternate samples, {len(samples.programs)} programs. "
                  f"Original interface: {'available' if samples.art else 'unavailable'}.")
            return
        with make_server(samples, args.port) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"Sample browser: {url}\nPress Ctrl+C to stop.", flush=True)
            if not args.no_open:
                webbrowser.open(url, new=2)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cannot start sample browser: {exc}\n")


if __name__ == "__main__":
    main()
