"""Download the open datasets the 12B is tuned on (ADR 0002, SPEC « Derja data »). Commercially usable licences only.

    uv run python -I distill/fetch.py        # into data/cache/distill/raw/ (gitignored)
"""
from __future__ import annotations

from pathlib import Path

from huggingface_hub import hf_hub_download

RAW = Path(__file__).resolve().parents[1] / "data" / "cache" / "distill" / "raw"
PARQUET = "refs/convert/parquet"
# name: (repo, file, revision, licence)
SOURCES = {
    "tn_qa": ("Syrinesmati/tunisian-question-response-dataset", "default/train/0000.parquet", PARQUET, "CC-BY-4.0"),
    "tn_msa": ("tunis-ai/tunisian-msa-parallel-corpus-evaluated", "default/train/0000.parquet", PARQUET, "CC-BY-4.0"),
    "aya": ("CohereLabs/aya_dataset", "default/train/0000.parquet", PARQUET, "Apache-2.0"),
}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (repo, file, rev, lic) in SOURCES.items():
        p = hf_hub_download(repo, file, repo_type="dataset", revision=rev, local_dir=RAW / name)
        print(name, lic, p)


if __name__ == "__main__":
    main()
