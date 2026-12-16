import asyncio
from dataclasses import dataclass, field
import math
import time
import uuid

TERMINAL = {"COMPLETED", "CANCELLED", "FAILED", "TIMEOUT"}
TRANSITIONS = {
    "QUEUED": {"PREFILL", "CANCELLED", "FAILED", "TIMEOUT"},
    "PREFILL": {"DECODING", *TERMINAL},
    "DECODING": TERMINAL,
}


@dataclass(frozen=True)
class GenerationOptions:
    max_new_tokens: int = 16
    temperature: float = 0.0
    top_k: int = 20
    top_p: float = 0.9
    seed: int = 7
    stop: tuple[str, ...] = ()
    timeout_seconds: float = 30.0
    candidate_count: int = 5

    def validate(self):
        if (
            not 1 <= self.max_new_tokens <= 512
            or not math.isfinite(self.temperature)
            or not 0 <= self.temperature <= 2
            or not 0 < self.top_p <= 1
            or not 0 <= self.top_k <= 1000
            or not 1 <= self.candidate_count <= 20
            or not math.isfinite(self.timeout_seconds)
            or not 0 < self.timeout_seconds <= 300
            or len(self.stop) > 8
            or any(not s or len(s) > 128 for s in self.stop)
        ):
            raise ValueError("Invalid bounded generation options")


@dataclass
class EngineRequest:
    owner: str
    prompt: str
    input_ids: list[int]
    options: GenerationOptions
    identifier: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: str = "QUEUED"
    created: float = field(default_factory=time.monotonic)
    output_ids: list[int] = field(default_factory=list)
    transitions: list[dict] = field(default_factory=list)
    events: asyncio.Queue = field(default_factory=asyncio.Queue)
    cancel_requested: bool = False
    finish_reason: str | None = None
    error: str | None = None
    stream_text: str = ""
    emitted_text: str = ""
    generator: object = None
    decoder: object = None
    input_count: int = 0
    output_count: int = 0
    tokenization_s: float = 0.0

    def __post_init__(self):
        self.transitions.append({"state": "QUEUED", "elapsed_s": 0.0})
        self.input_count = len(self.input_ids)
        self.events = asyncio.Queue(maxsize=self.options.max_new_tokens + 4)

    @property
    def deadline(self):
        return self.created + self.options.timeout_seconds

    def transition(self, state):
        if state not in TRANSITIONS.get(self.state, set()):
            raise ValueError(f"Invalid request transition {self.state} -> {state}")
        self.state = state
        self.transitions.append({"state": state, "elapsed_s": time.monotonic() - self.created})

    def summary(self):
        return {
            "id": self.identifier,
            "state": self.state,
            "input_tokens": self.input_count,
            "output_tokens": self.output_count,
            "tokenization_s": self.tokenization_s,
            "finish_reason": self.finish_reason,
            "elapsed_s": self.transitions[-1]["elapsed_s"],
            "transitions": list(self.transitions),
            "error": self.error,
        }
