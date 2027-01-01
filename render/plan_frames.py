"""Which frames are still missing, split evenly. plan_frames.py matrix | plan_frames.py missing DIR..."""
import json
import sys
from pathlib import Path

NEED = {"neuro": range(180), "land": range(0, 300, 4)}
SHARDS = {"neuro": 12, "land": 8}


def missing(dirs): return {s: [f for f in r if not any((Path(d) / s / f"{f:04d}.png").exists() for d in dirs)] for s, r in NEED.items()}


if __name__ == "__main__":
    if sys.argv[1] == "matrix":
        m = missing(["render/cache"]); out = []
        ask = Path("render/cache/request-frames").read_text().split()
        for s, fr in m.items():
            if s not in ask: continue
            for k in range(SHARDS[s]):
                if fr[k::SHARDS[s]]: out.append({"scene": s, "part": k, "frames": " ".join(map(str, fr[k::SHARDS[s]]))})
        print("matrix=" + json.dumps({"include": out}))
    else: print("\n".join(f"{s} {' '.join(map(str, f))}" for s, f in missing(sys.argv[2:]).items() if f))
