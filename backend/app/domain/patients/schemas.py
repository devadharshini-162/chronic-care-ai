import math
import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ValidityStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    STALE = "STALE"
    CONFLICTING = "CONFLICTING"


def _require_non_blank(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("Value must not be blank")
    return stripped


def _require_tz_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Datetime must be timezone-aware")
    return dt


class PatientCreate(BaseModel):
    pseudonym_id: str = Field(..., min_length=1, max_length=64)

    @field_validator("pseudonym_id")
    @classmethod
    def validate_pseudonym_id(cls, v: str) -> str:
        return _require_non_blank(v)


class PatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pseudonym_id: str
    created_at: datetime


class AssessmentCreate(BaseModel):
    patient_id: uuid.UUID
    assessed_as_of: datetime

    @field_validator("assessed_as_of")
    @classmethod
    def validate_assessed_as_of(cls, v: datetime) -> datetime:
        return _require_tz_aware(v)


class AssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    assessed_as_of: datetime
    created_at: datetime


class ObservationCreate(BaseModel):
    patient_id: uuid.UUID
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    value: float
    unit: str = Field(..., min_length=1, max_length=32)
    observed_at: datetime
    recorded_at: datetime
    source: str = Field(..., min_length=1, max_length=128)
    provenance: str = Field(..., min_length=1, max_length=128)
    validity_status: ValidityStatus = ValidityStatus.VALID

    @field_validator("code", "name", "unit", "source", "provenance")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        return _require_non_blank(v)

    @field_validator("value")
    @classmethod
    def validate_finite_value(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Observation value must be finite")
        return v

    @field_validator("observed_at", "recorded_at")
    @classmethod
    def validate_datetimes(cls, v: datetime) -> datetime:
        return _require_tz_aware(v)


class ObservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    code: str
    name: str
    value: float
    unit: str
    observed_at: datetime
    recorded_at: datetime
    source: str
    provenance: str
    validity_status: ValidityStatus
