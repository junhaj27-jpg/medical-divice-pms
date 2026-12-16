"""BitsAndBytes load/export. AWQ/GPTQ require separately calibrated artifacts."""


def quantize(base, output, bits=4):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from pathlib import Path

    if bits not in (4, 8):
        raise ValueError("Only INT4/INT8 supported")
    if not torch.cuda.is_available():
        return {"status": "SKIPPED", "reason": "CUDA required for BitsAndBytes profile"}
    if Path(output).exists():
        raise ValueError("Output must not exist")
    config = BitsAndBytesConfig(load_in_4bit=bits == 4, load_in_8bit=bits == 8, bnb_4bit_quant_type="nf4")
    model = AutoModelForCausalLM.from_pretrained(
        base,
        quantization_config=config,
        device_map="auto",
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
    )
    model.save_pretrained(output, safe_serialization=True)
    AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False).save_pretrained(
        output
    )
    return {
        "status": "IMPLEMENTED",
        "artifact": str(output),
        "bits": bits,
        "note": "Run quality/latency evaluation before deployment",
    }
