from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class CorrectionIn(BaseModel):
    segment_id: str = Field(description="location.segment_id copied from the scan result")
    start: int = Field(ge=0, description="location.start copied from the scan result")
    end: int = Field(gt=0, description="location.end copied from the scan result")
    original: str = Field(min_length=1, description="The exact original text at [start:end]")
    replacement: str = Field(description="Final text you decided on (choose upper/lower case yourself)")

    @model_validator(mode="after")
    def _range(self) -> "CorrectionIn":
        if self.end <= self.start:
            raise ValueError("end must be greater than start")
        return self
