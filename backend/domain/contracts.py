"""Typed pen, optical spot and conservation bench evidence."""
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Code = Annotated[str, Field(min_length=2, max_length=54, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$")]
# Card / witness references are minted in bulk for the 300-position triplicate
# run and may carry the batch and position prefix, so allow a longer token.
Ref = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")]


class Era(StrEnum):
    VINTAGE = "vintage"
    MODERN = "modern"


class InkFamily(StrEnum):
    WATER_DYE = "water_dye"
    IRON_GALL = "iron_gall"
    UNKNOWN = "unknown"


class WashResult(StrEnum):
    CLEAR = "clear"
    REDO = "redo"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PenInput(Input):
    code: Code
    owner_lot: Code
    sac_era: Era
    ink_family: InkFamily


class ScanInput(Input):
    code: Code
    scan_ref: Code
    density: float = Field(ge=.05, le=3)
    tint_angle: float = Field(ge=0, le=360)
    spread_mm: float = Field(gt=0, le=50)
    edge_mm: float = Field(gt=0, le=150)


class SealInput(Input):
    bag_ref: Code
    closed: bool


class ClusterInput(Input):
    cluster_count: int = Field(ge=2, le=5)


class BatchInput(Input):
    code: Code
    bench: Code
    cluster_job: int = Field(gt=0)
    speckles: list[Code] = Field(min_length=1, max_length=10000)


class SpecimenInput(Input):
    card_ref: Ref
    residual_density: float = Field(ge=0, le=3)


class HandoffInput(Input):
    witness_ref: Ref
