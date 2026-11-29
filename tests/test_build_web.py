from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_web import SHARED, WEB, build


class StaticBuildTests(unittest.TestCase):
    def test_static_site_is_allowlisted_and_subpath_safe(self):
        with TemporaryDirectory() as tmp:
            output = build(Path(tmp) / "project")
            self.assertEqual({p.name for p in output.iterdir()},
                             set(SHARED + WEB + ("index.html", "LICENSE", ".nojekyll")))
            html = (output / "index.html").read_text()
            for name in SHARED + ("load-media.js",):
                self.assertIn(f'="./{name}"', html)
                self.assertNotIn(f'="/{name}"', html)
            self.assertIn('id="local-files" multiple disabled', html)
            self.assertIn("form-action 'none'", html)

    def test_does_not_stage_existing_unexpected_files(self):
        with TemporaryDirectory() as tmp:
            media = Path(tmp) / "nwo.snd"
            media.write_bytes(b"test")
            with self.assertRaises(ValueError):
                build(Path(tmp))
            self.assertEqual(media.read_bytes(), b"test")
