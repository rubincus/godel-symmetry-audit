"""Run the pack's numerical modules directly without hardware tuning or data collection."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parents[1]/"experiments_v1_5"
EXPS = {p.stem[:3]: p.stem for p in (PACK/"experiments").glob("E*.py")}
FULL = ["E03", "E08", "E09", "E10", "E11"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="New directory for this run")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--mode", choices=["review", "pilot", "full"], default="review")
    p.add_argument("--only", nargs="+", choices=sorted(EXPS), default=sorted(EXPS))
    args = p.parse_args()
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    for code in args.only:
        mode = args.mode
        if mode == "review":
            mode = "full" if code in FULL else "pilot"
        out = dest/mode/EXPS[code]
        out.mkdir(parents=True)
        print(code, mode, flush=True)
        cmd = [sys.executable, "-u", "-m", "common.child", "--exp", EXPS[code],
               "--mode", mode, "--threads", str(args.workers), "--device", "cpu",
               "--outdir", str(out), "--seed", "20261213"]
        with (out/"log.txt").open("wb") as log:
            subprocess.run(cmd, cwd=PACK, stdout=log, stderr=subprocess.STDOUT, check=True)
        result = json.loads((out/"metrics.json").read_text(encoding="utf8"))
        if result["estado"] != "CIERRA":
            raise SystemExit(f"{code} {result['estado']}. See {out/'metrics.json'}")
        print(len(result["checks"]), "checks passed")


if __name__ == "__main__":
    main()
