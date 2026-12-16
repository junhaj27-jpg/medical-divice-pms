import hashlib
import json


def tokenizer_fingerprint(tokenizer):
    return hashlib.sha256(
        json.dumps(
            {"vocab": tokenizer.get_vocab(), "special": tokenizer.special_tokens_map},
            sort_keys=True,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()


def compatible_tokenizers(teacher, student):
    return tokenizer_fingerprint(teacher) == tokenizer_fingerprint(student)


def distillation_loss(
    student_logits, teacher_logits, labels, temperature=2.0, alpha=0.5, tokenizer_compatible=False
):
    import torch.nn.functional as F

    if not tokenizer_compatible:
        raise ValueError("Direct logits require identical tokenizer/vocabulary mapping")
    if student_logits.shape != teacher_logits.shape:
        raise ValueError("Logit dimensions differ")
    if temperature <= 0 or not 0 <= alpha <= 1:
        raise ValueError("Invalid temperature or alpha")
    mask = labels.ne(-100)
    if not mask.any():
        raise ValueError("No supervised tokens")
    log_student = F.log_softmax(student_logits / temperature, dim=-1)
    teacher = F.softmax(teacher_logits.detach() / temperature, dim=-1)
    kl = F.kl_div(log_student, teacher, reduction="none").sum(-1)[mask].mean() * temperature**2
    ce = F.cross_entropy(
        student_logits.reshape(-1, student_logits.shape[-1]), labels.reshape(-1), ignore_index=-100
    )
    return {"loss": alpha * kl + (1 - alpha) * ce, "kl": kl, "cross_entropy": ce}


def filter_teacher_responses(rows, min_quality=0.8):
    if not 0 <= min_quality <= 1:
        raise ValueError("Quality threshold invalid")
    accepted = []
    rejected = []
    for row in rows:
        if row.get("license_approved") is not True or row.get("output_training_allowed") is not True:
            rejected.append(
                {"id": row.get("id"), "reason": "License/output training permission not verified"}
            )
            continue
        if (
            row.get("quality") is None
            or row["quality"] < min_quality
            or row.get("ground_truth_verified") is not True
        ):
            rejected.append({"id": row.get("id"), "reason": "Quality gate failed"})
            continue
        accepted.append(row)
    return {"accepted": accepted, "rejected": rejected, "mode": "verified_response_filter"}
