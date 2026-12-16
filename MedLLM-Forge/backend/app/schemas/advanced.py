from typing import Literal
from pydantic import Field
from backend.app.schemas.contracts import Strict
from llm.optimization.memory_estimator import ModelShape
from llm.serving.router import RoutingRequest
from llm.serving.deployment import DeploymentLimits


class KVRequest(Strict):
    shape: ModelShape
    lengths: list[int] = Field(default_factory=lambda: [128, 256], max_length=256)
    block_size: int = 16
    capacity_blocks: int = 256
    precision: Literal["fp16", "bf16", "fp8"] = "fp16"


class RouteInput(Strict):
    request: RoutingRequest
    failed_ids: list[str] = Field(default_factory=list, max_length=100)


class LogInput(Strict):
    text: str = Field(min_length=1, max_length=64000)


class RewardInput(Strict):
    text: str = Field(max_length=16000)
    expected: dict
    evidence: dict[str, str] = Field(default_factory=dict)
    expected_tools: list[str] = Field(default_factory=list)
    actual_tools: list[str] = Field(default_factory=list)


class ExperimentInput(Strict):
    name: str = Field(min_length=1, max_length=256)
    hypothesis: str = Field(min_length=1, max_length=4000)
    configuration: dict
    result: dict = Field(default_factory=dict)
    limitations: str = Field(default="", max_length=4000)
    command: str = Field(min_length=1, max_length=2000)
    mode: Literal["user_input", "measured", "simulation", "estimated"] = "user_input"


class DeploymentInput(Strict):
    model_id: str
    candidate_version_id: str
    previous_version_id: str | None = None
    strategy: Literal["blue_green", "canary", "shadow", "ab"] = "canary"
    limits: DeploymentLimits = Field(default_factory=DeploymentLimits)


class DeploymentCheck(Strict):
    measurements: dict
    available_bytes: int = Field(ge=0)
    old_bytes: int = Field(ge=0)
    new_bytes: int = Field(ge=0)


class TransitionInput(Strict):
    event: Literal["observe", "promote", "breach", "rollback"]
    expected_generation: int = Field(ge=0)
    execute_production: bool = False
