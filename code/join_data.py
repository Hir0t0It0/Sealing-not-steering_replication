"""Reassemble data.zip from its parts (data.zip.001, data.zip.002, ...) and extract the data/ directory.

The data are split into parts under 24 MB so that each file can be uploaded through a web browser. Run from the
repository root:  python code/join_data.py
The script checks the SHA-256 checksum in data.zip.sha256 before extracting. Equivalent manual steps:
  macOS/Linux:  cat data.zip.0* > data.zip && unzip data.zip
  Windows:      copy /b data.zip.001+data.zip.002+... data.zip, then extract data.zip
  7-Zip:        open data.zip.001 directly.
"""
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parts = sorted(ROOT.glob("data.zip.[0-9][0-9][0-9]"))
assert parts, "no data.zip.NNN parts found next to code/"
expected = (ROOT / "data.zip.sha256").read_text(encoding="ascii").split()[0]
target = ROOT / "data.zip"
digest = hashlib.sha256()
with open(target, "wb") as out:
    for part in parts:
        chunk = part.read_bytes()
        digest.update(chunk)
        out.write(chunk)
assert digest.hexdigest() == expected, "checksum mismatch: a part is missing or incomplete"
with zipfile.ZipFile(target) as z:
    z.extractall(ROOT)
    n = len(z.namelist())
target.unlink()
print(f"joined {len(parts)} parts, checksum OK, extracted {n} files to {ROOT / 'data'}")
