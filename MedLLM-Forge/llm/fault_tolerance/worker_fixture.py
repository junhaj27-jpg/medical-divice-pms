"""Disposable subprocess owned by the fault lab; never runs arbitrary commands."""

import argparse
import json
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lightweight", action="store_true")
    args = parser.parse_args()
    if not args.lightweight:
        import torch
        from llm.inference_engine.model_runner import ModelRunner
        from llm.custom_model.generation import generate

        torch.set_num_threads(1)
        runner = ModelRunner.load()
        tokens = list(generate(runner.model, torch.tensor([[1, 5, 6]]), max_new_tokens=2))
        if not tokens:
            raise RuntimeError("Synthetic model worker failed to generate")
    print(
        json.dumps(
            {
                "status": "READY",
                "mode": "protocol_fixture" if args.lightweight else "actual_tiny_model_worker",
            }
        ),
        flush=True,
    )
    for line in sys.stdin:
        if line.strip() == "STOP":
            return
        if line.strip() == "PING":
            print(json.dumps({"status": "HEALTHY"}), flush=True)


if __name__ == "__main__":
    main()
