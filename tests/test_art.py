from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nwo_art import bitmap_file, bitmap_resources


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.dib = pack("<IiiHHIIiiII", 40, 2, 1, 1, 24, 0, 8, 0, 0, 0, 0)
        self.pixels = bytes([0, 0, 255, 0, 255, 0, 0, 0])
        self.img = bytearray(256)
        self.img[0:2] = b"MZ"
        self.img[64:66] = b"NE"
        pack_into("<I", self.img, 0x3c, 64)
        pack_into("<HH", self.img, 64 + 0x24, 48, 76)
        pack_into("<HHHI6HH", self.img, 112, 0, 0x8002, 1, 0, 160, 56, 0, 0x707, 0, 0, 0)
        self.img[160:208] = self.dib + self.pixels

    def test_wraps_original_pixels_and_removes_resource_padding(self):
        resource = bitmap_resources(self.img)[0x707]
        bmp = bitmap_file(resource)
        self.assertEqual(bmp[:2], b"BM")
        self.assertEqual(unpack_from("<I", bmp, 2)[0], 62)
        self.assertEqual(unpack_from("<I", bmp, 10)[0], 54)
        self.assertEqual(bmp[54:], self.pixels)

    def test_rejects_invalid_exe_and_bitmap(self):
        with self.assertRaises(ValueError):
            bitmap_resources(self.img[:170])
        with self.assertRaises(ValueError):
            bitmap_file(self.dib)
        incorrect = bytearray(self.dib + self.pixels)
        pack_into("<H", incorrect, 14, 8)
        with self.assertRaises(ValueError):
            bitmap_file(incorrect)
