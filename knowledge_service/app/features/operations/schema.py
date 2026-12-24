from typing import Literal
from pydantic import BaseModel, Field


class Pipeline(BaseModel):
    enabled: bool
    minutes: int = Field(ge=5, le=10080)
    mode: Literal["HYBRID", "FIXED"]


class Group(BaseModel):
    group_name: str = Field(min_length=1, max_length=80)
    members: list[str] = Field(max_length=500)


class Grant(BaseModel):
    doc_id: int
    subject_type: Literal["USER", "GROUP", "ROLE", "ORG_UNIT"]
    subject_value: str = Field(min_length=1, max_length=128)
    action: Literal["VIEW", "RETRIEVE", "DOWNLOAD", "ALL"]
    effect: Literal["ALLOW", "DENY"]
