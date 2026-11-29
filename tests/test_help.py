from pathlib import Path
from struct import pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_help import HELP_OFFSETS, SpokenHelp


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.dll = bytearray(0xD100)
        self.dll[:2] = b"MZ"
        pack_into("<I", self.dll, 0x3C, 0x40)
        self.dll[0x40:0x42] = b"NE"
        pack_into("<H", self.dll, 0x5C, 3)
        pack_into("<H", self.dll, 0x62, 0x40)
        pack_into("<HH", self.dll, 0x90, 0x100, 0xD000)
        for key, (offset, size) in HELP_OFFSETS.items():
            self.dll[0x100 + offset:0x100 + offset + size] = bytes(range(1, size + 1))

    def test_uses_one_based_ids_and_flavor_override(self):
        help_audio = SpokenHelp(self.dll, 26)
        self.assertEqual(help_audio.sequence("flavors"), (0, 1, 2, 3, 4))
        self.assertEqual(help_audio.sequence("editor", 6), (0, 1, 12, 3, 4, 5, 6, 7))
        self.assertEqual(help_audio.sequence("transport"), (0, 1, 2, 3, 4, 5, 6))
        self.assertEqual(help_audio.sequence("credits", 0), (0, 1))
        self.assertEqual(help_audio.sequence("credits", 1), (0, 1, 2))
        with self.assertRaises(ValueError):
            help_audio.sequence("editor", 7)

    def test_rejects_invalid_alternate_reference(self):
        self.dll[0x100 + HELP_OFFSETS["credits"][0]] = 0
        with self.assertRaisesRegex(ValueError, "credits"):
            SpokenHelp(self.dll, 26)

    def test_demo_clip_timestamps_and_restore(self):
        from types import SimpleNamespace
        from nwo_help import DEMO_OFFSETS
        from decode_snd import RATE

        # Empty queue slot, then wait, point, hold, set demo range, restore.
        script = bytes((0, 1, 10, 2, 1, 3, 3, 25, 6, 4, 75, 4, 0, 0, 0, 0))
        start = 0x100 + DEMO_OFFSETS["flavors"]
        self.dll[start:start + len(script)] = script
        entries = [SimpleNamespace(frames=2 * RATE), SimpleNamespace(frames=4 * RATE)]
        entries += [SimpleNamespace(frames=RATE)] * 24
        timeline = SpokenHelp(self.dll, 26).demonstration("flavors", 0, entries)
        self.assertEqual([clip["start"] for clip in timeline], [0, 2, 6, 7, 8])
        self.assertEqual(timeline[0]["events"], [])
        self.assertEqual(timeline[1]["events"], [
            {"at": 1, "action": "point", "column": 1, "row": 3},
            {"at": 1, "action": "press", "until": 2.5},
            {"at": 2.5, "action": "range", "flavor": 4, "value": 75},
            {"at": 2.5, "action": "restore"},
        ])

    def test_rejects_invalid_demo_without_affecting_audio(self):
        from nwo_help import DEMO_OFFSETS, read_demo

        for data, reason in [(b"\x02\x01", "truncated"), (b"\x04", "unterminated"), (b"\x07", "unknown")]:
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, reason):
                read_demo(data, 0, 1)
        self.dll[0x100 + DEMO_OFFSETS["flavors"]] = 7
        help_audio = SpokenHelp(self.dll, 26)
        self.assertEqual(help_audio.sequence("flavors"), (0, 1, 2, 3, 4))
        with self.assertRaisesRegex(ValueError, "unknown"):
            help_audio.demonstration("flavors", 0, [])

    def test_credits_remaps_unused_slots_and_uses_count_specific_deadlines(self):
        from types import SimpleNamespace
        from nwo_help import DEMO_OFFSETS
        from decode_snd import RATE

        encoded = [0, 0, 1, 30, 2, 0, 0]
        for column in range(1, 7):
            encoded.extend((1, 38 + 2 * column, 2, column, 0))
        encoded.extend((1, 60, 4, 0))
        offset = 0x100 + DEMO_OFFSETS["credits"]
        self.dll[offset:offset + len(encoded)] = bytes(encoded)
        clips = [SimpleNamespace(frames=10 * RATE)] * 26
        help_data = SpokenHelp(self.dll, 26)
        for count in range(1, 6):
            events = help_data.demonstration("credits", count, clips)[2]["events"]
            points = [(event["at"], event["column"]) for event in events if event["action"] == "point"]
            expected = [(3, 0)] + [(max(38 + 2 * col, 50 - 2 * count) / 10, min(col, count + 1))
                                      if col <= 5 else (5, count + 1)
                                      for col in range(1, 7)]
            self.assertEqual(points, expected)
