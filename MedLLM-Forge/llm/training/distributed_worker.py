import json
import os
import sys
from pathlib import Path
from llm.training.train import train


def main():
    import torch

    spec = json.loads(Path(sys.argv[1]).read_text())
    local_rank = int(os.environ.get("LOCAL_RANK", 0))
    torch.cuda.set_device(local_rank)
    config = spec["training"]
    config["distributed_strategy"] = spec["strategy"]
    # One shared output directory is required by HF distributed checkpointing.
    result = train(config, spec["dataset"], spec["job_id"])
    if int(os.environ.get("RANK", 0)) == 0:
        (Path(sys.argv[1]).parent / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
