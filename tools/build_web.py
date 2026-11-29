#!/usr/bin/env python3
"""Stage a static, allowlisted browser player for preview or Pages."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "tools" / "sample_browser_ui"
SHARED = ("app.js", "live.js", "video.js", "original.js", "style.css", "original.css")
WEB = ("load-media.js", "media-worker.js", "media-service.js", "media-format.js",
       "selector.js", "help.js")
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
       "media-src 'self'; img-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'")


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    expected = set(SHARED + WEB + ("index.html", "LICENSE", ".nojekyll"))
    if any(p.name not in expected or p.is_symlink() or not p.is_file() for p in output.iterdir()):
        raise ValueError("Use an empty output folder or an existing static player build.")
    def read_source(path):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or symlinked web source: {path.name}")
        text = path.read_text(encoding="utf-8")
        if "\0" in text:
            raise ValueError(f"Binary data in web source: {path.name}")
        return text

    for source, names in ((UI, SHARED), (ROOT / "web", WEB), (ROOT, ("LICENSE",))):
        for name in names:
            (output / name).write_text(read_source(source / name), encoding="utf-8")
    html = read_source(UI / "index.html")
    for name in SHARED:
        html = html.replace(f'="/{name}"', f'="./{name}"')
    html = html.replace('  <script defer src="./live.js">', f'''
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <script defer src="./load-media.js"></script>
  <script defer src="./live.js">''')
    html = html.replace("<main>", """<main>
  <section id="media-setup" class="deck" aria-label="Choose your Windows CD files">
    <h1>No World Order</h1>
    <p>Choose <strong>NWO.DLL</strong> and <strong>NWO.SND</strong> from the Windows CD.
      Add <strong>NWO.EXE</strong> for the original interface. Your files stay on this device.</p>
    <label>Windows CD files <input type="file" id="local-files" multiple disabled></label>
    <p id="media-status" role="status">Preparing the browser player…</p>
    <noscript>JavaScript is required for browser playback.</noscript>
  </section>""")
    html = html.replace('<header id="browser-header">', '<header id="browser-header" hidden>')
    html = html.replace('id="browser-deck" class=', 'id="browser-deck" hidden class=')
    html = html.replace('id="browser-catalog" class=', 'id="browser-catalog" hidden class=')
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "web")
    args = parser.parse_args()
    print(build(args.output))
