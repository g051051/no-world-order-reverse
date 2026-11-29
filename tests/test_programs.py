from pathlib import Path
from struct import pack_into
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from nwo_programs import PROGRAM_BOUNDARIES, PROGRAM_LABELS, read_programs


class ProgramTests(unittest.TestCase):
    def setUp(self):
        # A synthetic NE with data in segment 3, at file offset 0x100.
        self.dll = bytearray(0x9200)
        self.dll[:2] = b'MZ'
        pack_into('<I', self.dll, 0x3C, 0x40)
        self.dll[0x40:0x42] = b'NE'
        pack_into('<H', self.dll, 0x5C, 3)
        pack_into('<H', self.dll, 0x62, 0x40)
        pack_into('<HH', self.dll, 0x90, 0x100, 0x9100)
        self.data = memoryview(self.dll)[0x100:]
        for i, (start, end) in enumerate(zip(PROGRAM_BOUNDARIES, PROGRAM_BOUNDARIES[1:])):
            count = (end - start)//2 - 1
            pack_into('<H', self.data, start, count)
            pack_into('<4H', self.data, start+2, 9, 2, 2, i+1)
            label = 0x200 + 8*i
            pack_into('<H', self.data, PROGRAM_LABELS+2*i, label)
            self.data[label:label+6] = f'Test {i}'.encode()

    def test_labels_and_sequences_read_in_slot_order_including_duplicates(self):
        programs = read_programs(self.dll, 10)
        self.assertEqual([p.name for p in programs], [f'Test {i}' for i in range(5)])
        self.assertEqual([len(p.samples) for p in programs], [155, 155, 356, 90, 121])
        for i, program in enumerate(programs):
            self.assertEqual(program.samples[:4], (9, 2, 2, i+1))
            self.assertEqual(program.samples[-1], 0)

    def test_rejects_bad_count(self):
        pack_into('<H', self.data, PROGRAM_BOUNDARIES[0], 1)
        with self.assertRaisesRegex(ValueError, 'invalid length'):
            read_programs(self.dll, 10)

    def test_rejects_bad_reference(self):
        pack_into('<H', self.data, PROGRAM_BOUNDARIES[0]+2, 10)
        with self.assertRaisesRegex(ValueError, 'missing sample'):
            read_programs(self.dll, 10)

    def test_rejects_bad_label(self):
        pack_into('<H', self.data, PROGRAM_LABELS, 0xFFFF)
        with self.assertRaisesRegex(ValueError, 'invalid label'):
            read_programs(self.dll, 10)
