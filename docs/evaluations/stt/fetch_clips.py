"""Fetch the LinTO Tunisian test clips without downloading whole parquet files (FLEURS is one 300 MB row group: download it whole): only the first row group is read, over HTTP ranges.

    uv run python -I docs/evaluations/stt/fetch_clips.py data/cache/asr 30
Writes <dir>/<set>.parquet with columns audio {bytes} and transcription, which bench_route.py reads.
"""
import os
import sys

import pyarrow as pa
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

out, N = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30
SETS = {
    "linto_TunSwitchCS": "datasets/linagora/linto-dataset-audio-ar-tn/data/TunSwitchCS/test/test-00000-of-00001.parquet",
    "linto_TunSwitchTO": "datasets/linagora/linto-dataset-audio-ar-tn/data/TunSwitchTO/test/test-00000-of-00001.parquet",
}
TEXT_COLS = ("transcription", "transcript", "text", "sentence", "raw_transcription")
fs = HfFileSystem()
os.makedirs(out, exist_ok=True)
for name, path in SETS.items():
    dest = os.path.join(out, name + ".parquet")
    if os.path.exists(dest):
        continue
    with fs.open(path, "rb", block_size=4 * 1024 * 1024) as f:
        pf = pq.ParquetFile(f)
        col = next(c for c in TEXT_COLS if c in pf.schema_arrow.names)
        rows, g = [], 0
        while len(rows) < N and g < pf.num_row_groups:
            t = pf.read_row_group(g, columns=["audio", col])
            rows += [{"audio": {"bytes": a["bytes"]}, "transcription": x} for a, x in zip(t.column("audio").to_pylist(), t.column(col).to_pylist())]
            g += 1
    pq.write_table(pa.Table.from_pylist(rows[:N]), dest)
    print(name, len(rows[:N]), "clips", flush=True)
