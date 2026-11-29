#!/usr/bin/env python3
"""Build a deterministic, asset-free player ZIP from the checked-out source."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
# Exact allowlist. No directories, game files, evidence, screenshots,
# generated disassembly, Git internals, or bytecode can enter via globbing.
FILES = {
    "README.md": "docs/player.md",
    "Play.cmd": "Play.cmd",
    "play.py": "play.py",
}
for name in (
    "browse_samples", "decode_snd", "nwo_art", "nwo_catalog", "nwo_direction",
    "nwo_editor", "nwo_form", "nwo_help", "nwo_live", "nwo_mix",
    "nwo_preferences", "nwo_programs", "nwo_selector", "nwo_slack", "nwo_tempo",
    "nwo_transport", "program_audio", "reference_plans", "selector_settings",
    "trace_original_selector",
):
    FILES[f"tools/{name}.py"] = f"tools/{name}.py"
for name in ("app.js", "index.html", "live.js", "original.css", "original.js", "style.css", "video.js"):
    FILES[f"tools/sample_browser_ui/{name}"] = f"tools/sample_browser_ui/{name}"


def build(version, output, *, root=ROOT):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9]+(?:\.[a-z0-9]+)*)?", version):
        raise ValueError("version must look like 0.1.0 or 0.1.0-rc.1")
    top = f"no-world-order-player-{version}"
    entries = dict(FILES)
    # Maintainers can include a license once the project owner has chosen one.
    license_path = root / "LICENSE"
    if license_path.exists() or license_path.is_symlink():
        entries["LICENSE"] = "LICENSE"
    payload = {}
    for name, source in sorted(entries.items()):
        path = root / source
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"missing or symlinked release input: {source}")
        data = path.read_bytes()
        data.decode("utf-8")  # Only text source and documentation belong here.
        if b"\0" in data:
            raise ValueError(f"binary content in release input: {source}")
        payload[name] = data
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{top}.zip"
    with ZipFile(archive, "w") as zip_file:
        for name, data in payload.items():
            member = ZipInfo(f"{top}/{name}", date_time=(2020, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = (0o100755 if name == "play.py" else 0o100644) << 16
            zip_file.writestr(member, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(archive) as zip_file:
        if zip_file.namelist() != [f"{top}/{name}" for name in payload] or zip_file.testzip() is not None:
            raise RuntimeError("release ZIP failed verification")
    digest = sha256(archive.read_bytes()).hexdigest()
    checksum = archive.with_suffix(".zip.sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    return archive, checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        for path in build(args.version, args.output):
            print(path)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cannot package player: {exc}\n")


if __name__ == "__main__":
    main()
