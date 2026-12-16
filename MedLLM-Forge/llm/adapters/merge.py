"""Explicit offline adapter merge entry point; never modifies base weights."""

import argparse
from pathlib import Path


def merge(base, adapter, output):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel

    target = Path(output)
    if target.exists():
        raise ValueError("Output must be a new directory")
    model = AutoModelForCausalLM.from_pretrained(
        base, local_files_only=True, use_safetensors=True, trust_remote_code=False
    )
    merged = PeftModel.from_pretrained(model, adapter, local_files_only=True).merge_and_unload()
    merged.save_pretrained(target, safe_serialization=True)
    AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False).save_pretrained(
        target
    )
    return str(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(merge(args.base, args.adapter, args.output))
