from pydantic import BaseModel, Field


class SourceBox(BaseModel):
    page: int = Field(ge=1)
    text: str
    box: tuple[float, float, float, float] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class DocumentExtraction(BaseModel):
    status: str
    engine: str
    sources: list[SourceBox] = Field(default_factory=list)
    tables: list[dict] = Field(default_factory=list)
    reason: str | None = None
    expert_review_required: bool = True
