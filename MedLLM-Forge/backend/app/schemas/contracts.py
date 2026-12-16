from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Message(Strict):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=16000)


class Generation(Strict):
    model: str = "Qwen/Qwen2.5-0.5B-Instruct"
    messages: list[Message] = Field(min_length=1, max_length=32)
    stream: bool = False
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, gt=0, le=1)
    top_k: int = Field(default=50, ge=0, le=1000)
    max_tokens: int = Field(default=128, ge=1, le=512)
    repetition_penalty: float = Field(default=1.05, gt=0, le=2)
    prompt_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    prompt_version: int | None = Field(default=None, ge=1)
    prompt_variables: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def paired_prompt(self):
        if bool(self.prompt_id) != bool(self.prompt_version) or (self.prompt_variables and not self.prompt_id):
            raise ValueError("Prompt ID and explicit version must be supplied together")
        return self


class ModelCreate(Strict):
    name: str = Field(min_length=1, max_length=128)
    repository: str
    revision: str = Field(default="main", pattern=r"^[a-zA-Z0-9._/-]{1,128}$")
    license: str = Field(min_length=1, max_length=128)

    @field_validator("repository")
    @classmethod
    def allowed(cls, value):
        if value not in {"Qwen/Qwen2.5-0.5B-Instruct"}:
            raise ValueError("Repository not approved; review license and add explicit allowlist entry")
        return value


class Completion(Strict):
    model: str = "Qwen/Qwen2.5-0.5B-Instruct"
    prompt: str = Field(min_length=1, max_length=16000)
    stream: bool = False
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float = Field(default=0.9, gt=0, le=1)
    top_k: int = Field(default=50, ge=0, le=1000)
    max_tokens: int = Field(default=128, ge=1, le=512)
    repetition_penalty: float = Field(default=1.05, gt=0, le=2)


class Batch(Strict):
    requests: list[Generation] = Field(min_length=1, max_length=8)


class ToolRequest(Strict):
    name: str = Field(max_length=64)
    arguments: dict


class Query(Strict):
    query: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=20)


class Issue(Strict):
    category: str
    description: str
    evidence: str
    source_page: int = Field(ge=1)


class Review(Strict):
    document_type: str
    summary: str
    issues: list[Issue] = []
    review_required: Literal[True] = True
    references: list[str] = []
    status: Literal["pending_review", "insufficient_evidence"] = "pending_review"


class TrainConfig(Strict):
    dataset_id: str
    method: Literal["full", "sft", "lora", "qlora", "dpo", "grpo"] = "lora"
    learning_rate: float = Field(default=2e-4, gt=0, le=0.01)
    batch_size: int = Field(default=1, ge=1, le=32)
    gradient_accumulation_steps: int = Field(default=4, ge=1, le=128)
    num_train_epochs: float = Field(default=1, gt=0, le=20)
    max_seq_length: int = Field(default=256, ge=32, le=4096)
    lora_rank: int = Field(default=8, ge=1, le=128)
    lora_alpha: int = Field(default=16, ge=1, le=256)
    lora_dropout: float = Field(default=0.05, ge=0, lt=1)
    warmup_ratio: float = Field(default=0.03, ge=0, le=0.5)
    weight_decay: float = Field(default=0.01, ge=0, le=1)
    random_seed: int = 42
    max_steps: int = Field(default=10, ge=1, le=100000)
    resume_from_checkpoint: str | None = None
