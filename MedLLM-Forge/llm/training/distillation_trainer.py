"""Local paired-logit trainer with explicit token map and license gates."""

from pathlib import Path
from pydantic import BaseModel, Field


class DistillationConfig(BaseModel):
    teacher: str
    student: str
    output: str
    steps: int = Field(default=2, ge=1, le=10000)
    temperature: float = Field(default=2, gt=0, le=10)
    alpha: float = Field(default=0.5, ge=0, le=1)
    learning_rate: float = Field(default=1e-4, gt=0, le=0.01)
    licenses_approved: bool = False
    output_training_allowed: bool = False


def train_distillation(config, batches):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from llm.training.distillation import compatible_tokenizers, distillation_loss

    if not config.licenses_approved or not config.output_training_allowed:
        raise ValueError("License and output-use conditions require explicit review")
    target = Path(config.output)
    if target.exists():
        raise ValueError("Output directory already exists")
    root = Path("artifacts/distillation").resolve()
    if not target.resolve().is_relative_to(root):
        raise ValueError("Output must stay under artifacts/distillation")
    if not batches:
        raise ValueError("Verified batches required")
    teacher_tokenizer = AutoTokenizer.from_pretrained(
        config.teacher, local_files_only=True, trust_remote_code=False
    )
    student_tokenizer = AutoTokenizer.from_pretrained(
        config.student, local_files_only=True, trust_remote_code=False
    )
    if not compatible_tokenizers(teacher_tokenizer, student_tokenizer):
        raise ValueError("Tokenizer mapping incompatibility: use response distillation instead")
    teacher = AutoModelForCausalLM.from_pretrained(
        config.teacher, local_files_only=True, trust_remote_code=False, use_safetensors=True
    ).eval()
    student = AutoModelForCausalLM.from_pretrained(
        config.student, local_files_only=True, trust_remote_code=False, use_safetensors=True
    ).train()
    teacher.requires_grad_(False)
    optimizer = torch.optim.AdamW(student.parameters(), lr=config.learning_rate)
    history = []
    for step in range(config.steps):
        batch = batches[step % len(batches)]
        ids = batch["input_ids"]
        attention = batch.get("attention_mask")
        optimizer.zero_grad()
        with torch.no_grad():
            teacher_logits = teacher(input_ids=ids, attention_mask=attention).logits[:, :-1]
        student_logits = student(input_ids=ids, attention_mask=attention).logits[:, :-1]
        losses = distillation_loss(
            student_logits, teacher_logits, batch["labels"][:, 1:], config.temperature, config.alpha, True
        )
        losses["loss"].backward()
        optimizer.step()
        history.append({"step": step + 1, **{name: float(value.detach()) for name, value in losses.items()}})
    student.save_pretrained(target, safe_serialization=True)
    student_tokenizer.save_pretrained(target)
    return {
        "status": "VERIFIED",
        "mode": "local_logit_training",
        "history": history,
        "artifact": str(target),
        "quality_retention": None,
        "limitations": "Training loss is not held-out quality evaluation; registry promotion is separate",
    }
