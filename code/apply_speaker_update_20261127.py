"""Carry the 27 November 2026 speeches_clean.tsv correction into the release data.

speaker_clean changed two cells (rep 1 -> 0; gov stays 1) for Kairat Abdrakhmanov,
Kazakhstan's foreign minister, at SC07857-01-004 (10 Jan 2017) and SC07932-01-009
(28 Apr 2017). See speaker_clean/data/qa/abdrakhmanov_status_20261127.csv.

In this release the flag appears in three derived columns:
  text/interventions.csv.gz             rep (speech row)
  appendix/delegation_attendance.csv.gz any_rep (country x sitting; Kazakhstan spoke once)
  member_attendance.csv.gz              visiting = (rep == 0) of the senior appearance
No estimation script reads any_rep or visiting, and gov is unchanged, so no meeting-,
member- or resolution-level estimate changes. The speech-level file appendix/speeches.csv.gz
(statements with gov=1 & rep=0 or rep=1 & gov=0) would gain these two statements only after
re-running the analysis2 Part 2 pipeline; it is left as released.

Run once from revised_manuscript2: python -B code/apply_speaker_update_20261127.py
The script verifies the source TSV, edits only the expected cells and is idempotent.
"""
import csv
import gzip
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TSV = ROOT.parents[3] / "speaker_clean/data/speeches_clean.tsv"
SPEECHES = {"SC07857-01-004", "SC07932-01-009"}
RECORDS = {"SC07857-01", "SC07932-01"}


def source_flags():
    found = {}
    csv.field_size_limit(10**9)
    with open(TSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            if row["speech_id"] in SPEECHES:
                found[row["speech_id"]] = (row["rep"], row["gov"])
                if len(found) == len(SPEECHES):
                    break
    assert found == {s: ("0", "1") for s in SPEECHES}, found
    return found


def patch(path, key_cols, target, before, after, select):
    """Edit one unquoted cell in records that start with a target record or speech ID.

    Records may contain quoted multi-line text after the target column, so each
    record is located by its line start and only the unquoted prefix up to the
    target column is split. The pandas reading of the whole file is compared
    before and after: exactly the expected cells change.
    """
    import pandas as pd
    raw = gzip.decompress(path.read_bytes()).decode("utf-8")
    header_line = raw[:raw.index("\n")]
    header = next(csv.reader([header_line]))
    col = header.index(target)
    selectors = header[:col + 1]
    changed, already, out, pos = [], [], [], 0
    starts = []
    for prefix in sorted(RECORDS | SPEECHES):
        i = raw.find("\n" + prefix + ",")
        while i >= 0:
            starts.append(i + 1)
            i = raw.find("\n" + prefix + ",", i + 1)
    for start in sorted(set(starts)):
        # Unquoted prefix through the target column.
        end, cells = start, []
        for _ in range(col + 1):
            nxt = raw.index(",", end)
            cells.append(raw[end:nxt])
            end = nxt + 1
        assert not any('"' in c or "\n" in c for c in cells), (path.name, cells)
        row = dict(zip(selectors, cells))
        if not select(row):
            continue
        key = tuple(row[k] for k in key_cols)
        if cells[col] == after:
            already.append(key)
            continue
        assert cells[col] == before, (path.name, key, cells[col])
        cell_start = end - 1 - len(cells[col])
        out.append(raw[pos:cell_start] + after)
        pos = end - 1
        changed.append(key)
    out.append(raw[pos:])
    assert len(changed) + len(already) == 2, (path.name, changed, already)
    if changed:
        new = "".join(out)
        old_df = pd.read_csv(io.StringIO(raw), dtype=str, keep_default_na=False)
        new_df = pd.read_csv(io.StringIO(new), dtype=str, keep_default_na=False)
        assert old_df.shape == new_df.shape and list(old_df.columns) == list(new_df.columns)
        diff = (old_df != new_df)
        assert diff.to_numpy().sum() == len(changed) and diff[target].sum() == len(changed), path.name
        path.write_bytes(gzip.compress(new.encode("utf-8"), mtime=0))
    print(path.relative_to(ROOT).as_posix(), target, f"{before}->{after}", "changed", changed, "already", already)


if __name__ == "__main__":
    source_flags()
    patch(DATA / "text/interventions.csv.gz", ["speech_id"], "rep", "1", "0",
          lambda r: r["speech_id"] in SPEECHES and r["gov"] == "1")
    patch(DATA / "appendix/delegation_attendance.csv.gz", ["record_id", "country"], "any_rep", "1", "0",
          lambda r: r["record_id"] in RECORDS and r["country"] == "705" and r["n_speeches"] == "1")
    patch(DATA / "member_attendance.csv.gz", ["record_id", "country"], "visiting", "0", "1",
          lambda r: r["record_id"] in RECORDS and r["country"] == "705" and r["gov"] == "1")
