import io
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from decode_snd import StereoDecoder
from nwo_catalog import ne_segment


class AudioTests(unittest.TestCase):
    def test_stereo_order_and_signed_samples(self):
        # Filter 0, shift 0. Each block stores 28 quadruples, emitted in two pairs.
        block = bytes([8] * 4 + [1, 255, 127, 128] * 28)
        samples = struct.unpack('<112h', StereoDecoder().decode(block))
        self.assertEqual(samples, (1, -1) * 28 + (127, -128) * 28)

    def test_predictor_history_crosses_block_boundary(self):
        decoder = StereoDecoder()
        decoder.decode(bytes([8] * 4 + [16] * 112))
        samples = struct.unpack('<112h', decoder.decode(bytes([0x18] * 4 + [0] * 112)))
        self.assertEqual(samples[:4], (15, 15, 14, 14))

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            StereoDecoder().decode(b'short')
        with self.assertRaises(ValueError):
            ne_segment(b'MZ', 3)

    def test_pipe_produces_complete_wav(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / 'test.snd'
            src.write_bytes(bytes([8] * 4 + [1, 255, 127, 128] * 28))
            wav = subprocess.check_output(
                [sys.executable, str(TOOLS / 'decode_snd.py'), str(src), '-', '--blocks', '1'])
        with wave.open(io.BytesIO(wav), 'rb') as audio:
            self.assertEqual((audio.getnchannels(), audio.getsampwidth(),
                              audio.getframerate(), audio.getnframes()), (2, 2, 37800, 56))
            self.assertEqual(audio.readframes(1), struct.pack('<hh', 1, -1))


if __name__ == '__main__':
    unittest.main()
