"""Cut the waits out of a screen recording: keep the frames where the screen changes, hold each change for a moment, drop the
long stretches where nothing moves (the model thinking). Then speed the result to a target length if asked.

    uv run --no-sync python scripts/cut_idle.py in.webm out.mp4 [--hold 1.2] [--target 45]
"""
import argparse

import av
import numpy as np


def frames(path, fps, start=0.0, end=0.0, height=0):
    """The recording between `start` and `end` seconds (0: to the end), resampled to `fps`, as RGB arrays."""
    src = av.open(path)
    last = None
    for frame in src.decode(src.streams.video[0]):
        t = float(frame.time or 0)
        if t < start or (end and t > end):
            continue
        if last is not None and t - last < 0.9 / fps:
            continue
        last = t
        yield frame.to_ndarray(format="rgb24")[: height or None]
    src.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--hold", type=float, default=1.2, help="seconds kept after the last change")
    ap.add_argument("--target", type=float, default=0, help="final length in seconds (0: keep the cut length)")
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float, default=0)
    ap.add_argument("--height", type=int, default=0, help="keep only the top rows (the recorder pads short pages with grey)")
    a = ap.parse_args()

    keep, prev, still = [], None, 0.0  # pass 1: which frames move
    for img in frames(a.src, a.fps, a.start, a.end, a.height):
        small = img[::8, ::8].astype(np.int16)
        changed = prev is None or np.abs(small - prev).mean() > 0.4
        prev = small
        still = 0.0 if changed else still + 1.0 / a.fps
        keep.append(still <= a.hold)
    kept = [i for i, k in enumerate(keep) if k]
    stride = max(1.0, len(kept) / (a.target * a.fps)) if a.target else 1.0
    chosen = {kept[int(j * stride)] for j in range(int(len(kept) / stride))}

    out, vs, n = av.open(a.dst, "w"), None, 0  # pass 2: write the chosen frames
    for i, img in enumerate(frames(a.src, a.fps, a.start, a.end, a.height)):
        if i not in chosen:
            continue
        if vs is None:
            h, w = img.shape[:2]
            vs = out.add_stream("libx264", rate=a.fps)
            vs.width, vs.height, vs.pix_fmt = w - w % 2, h - h % 2, "yuv420p"
            vs.options = {"crf": "23", "preset": "medium"}
        for pkt in vs.encode(av.VideoFrame.from_ndarray(np.ascontiguousarray(img[: vs.height, : vs.width]), format="rgb24")):
            out.mux(pkt)
        n += 1
    for pkt in vs.encode():
        out.mux(pkt)
    out.close()
    print(f"{len(keep)} frames, {len(kept)} moving, wrote {n} ({n / a.fps:.1f} s, x{stride:.2f})")


if __name__ == "__main__":
    main()
