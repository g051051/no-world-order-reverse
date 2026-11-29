from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from package_player import FILES, ROOT, build


class PlayerPackageTests(unittest.TestCase):
    def test_release_is_allowlisted_and_repeatable(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            first, checksum = build("0.1.0-rc.1", base / "first")
            second, _ = build("0.1.0-rc.1", base / "second")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertTrue(checksum.read_text().strip().endswith(first.name))
            with ZipFile(first) as archive:
                files = dict(FILES)
                if (ROOT / "LICENSE").exists():
                    files["LICENSE"] = "LICENSE"
                self.assertEqual({p.split("/", 1)[1] for p in archive.namelist()}, set(files))
                self.assertEqual(archive.read(f"{first.stem}/README.md"), (ROOT / "docs/player.md").read_bytes())

    def test_cannot_use_paths_as_release_versions(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build("../release", Path(tmp))
