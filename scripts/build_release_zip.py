"""Build the release ZIP the Marketplace installs (hacs.json zip_release).

The Marketplace extracts the archive straight into custom_components/<domain>/,
so the integration's files go at the ZIP root (manifest.json at the top,
brand/ as a subfolder), plus the LICENSE, whose notices must travel with the
code. Caches are left out. The version in manifest.json must match the release
tag, or the release would install the wrong version.

    python3 scripts/build_release_zip.py <tag> <output.zip>
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(tag: str, output: str) -> None:
    hacs = json.loads((ROOT / "hacs.json").read_text())
    (integration,) = (ROOT / "custom_components").iterdir()
    expected = tag.rsplit("-v", 1)[-1]
    version = json.loads((integration / "manifest.json").read_text())["version"]
    if version != expected:
        raise SystemExit(f"manifest.json version {version} != tag version {expected}")
    if Path(output).name != hacs.get("filename"):
        raise SystemExit(f"{output} is not hacs.json filename {hacs.get('filename')}")

    files = sorted(
        p
        for p in integration.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    )
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(integration).as_posix())
        archive.write(ROOT / "LICENSE", "LICENSE")
    print(
        f"{output}: {len(files)} files from {integration.name}/ and the LICENSE, "
        f"version {version}"
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
