"""Train the organism morphology automaton.

python scripts/train_nca.py                    # full training (CPU)
python scripts/train_nca.py --iterations 300   # quick smoke run
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import torch

from app.environments.cellular_automata.rules import WEIGHTS_PATH
from app.environments.cellular_automata.training import TrainingConfig, train


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--iterations", type=int, default=TrainingConfig.iterations)
    parser.add_argument("--batch-size", type=int, default=TrainingConfig.batch_size)
    parser.add_argument("--out", type=Path, default=WEIGHTS_PATH)
    parser.add_argument("--resume", action="store_true", help="continue from existing weights")
    parser.add_argument("--threads", type=int, default=0, help="torch CPU threads (0 = default)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    if args.threads:
        torch.set_num_threads(args.threads)
    config = TrainingConfig(iterations=args.iterations, batch_size=args.batch_size)
    metrics = train(config, args.out, resume=args.resume)
    meta = {"config": asdict(config), "metrics": metrics, "torch": torch.__version__}
    args.out.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    logging.info("done: %s", json.dumps(metrics))


if __name__ == "__main__":
    main()
