from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from program_audio import HEADER_BYTES, ProgramAudio


class ProgramAudioTests(unittest.TestCase):
    def setUp(self):
        self.program = ProgramAudio((1, 0, 1), [SimpleNamespace(frames=2), SimpleNamespace(frames=1)])
        self.calls = []

    def sample(self, table, index):
        self.calls.append((table, index))
        return b'X' * HEADER_BYTES + (b'abcdefgh' if index == 0 else b'ijkl')

    def read(self, start, end):
        return b''.join(self.program.iter_bytes(start, end, self.sample))

    def test_program_contains_only_scripted_pcm_without_padding_or_inner_headers(self):
        with wave.open(BytesIO(self.read(0, self.program.length - 1)), 'rb') as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(),
                              wav.getnframes()), (2, 2, 37800, 4))
            self.assertEqual(wav.readframes(4), b'ijklabcdefghijkl')

    def test_header_only_range_decodes_nothing(self):
        self.assertEqual(self.read(0, 3), b'RIFF')
        self.assertEqual(self.calls, [])

    def test_unaligned_range_crosses_boundary_without_decoding_earlier_entry(self):
        self.assertEqual(self.read(HEADER_BYTES + 9, HEADER_BYTES + 13), b'fghij')
        self.assertEqual(self.calls, [('normal', 0), ('normal', 1)])
