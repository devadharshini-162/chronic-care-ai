from dataclasses import dataclass
from typing import Callable

from fastapi import status

from app.core.exceptions import AppError


class UnitValidationError(AppError):
    """Raised when an observation unit is unsupported, ambiguous, or incompatible."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="AMBIGUOUS_OR_UNSUPPORTED_UNIT",
        )


@dataclass(frozen=True)
class NormalizedMeasurement:
    """Holds both original and canonicalized measurement values and units."""

    original_value: float
    original_unit: str
    canonical_value: float
    canonical_unit: str


def _identity(v: float) -> float:
    return v


def _scale(factor: float) -> Callable[[float], float]:
    return lambda v: v * factor


# Mapping: normalized_code -> (canonical_unit, {lowercase_unit_alias: converter_fn})
_UNIT_REGISTRY: dict[str, tuple[str, dict[str, Callable[[float], float]]]] = {
    "egfr": (
        "mL/min/1.73m2",
        {
            "ml/min/1.73m2": _identity,
            "ml/min/1.73 m2": _identity,
        },
    ),
    "uacr": (
        "mg/g",
        {
            "mg/g": _identity,
            "mg/mmol": _scale(8.84),
        },
    ),
    "hba1c": (
        "%",
        {
            "%": _identity,
            "mmol/mol": lambda v: 0.09148 * v + 2.152,
        },
    ),
    "fasting_glucose": (
        "mg/dL",
        {
            "mg/dl": _identity,
            "mmol/l": _scale(18.0182),
        },
    ),
    "glucose": (
        "mg/dL",
        {
            "mg/dl": _identity,
            "mmol/l": _scale(18.0182),
        },
    ),
    "sbp": (
        "mmHg",
        {
            "mmhg": _identity,
            "mm[hg]": _identity,
            "kpa": _scale(7.50062),
        },
    ),
    "dbp": (
        "mmHg",
        {
            "mmhg": _identity,
            "mm[hg]": _identity,
            "kpa": _scale(7.50062),
        },
    ),
    "potassium": (
        "mmol/L",
        {
            "mmol/l": _identity,
            "meq/l": _identity,
        },
    ),
    "creatinine": (
        "mg/dL",
        {
            "mg/dl": _identity,
            "umol/l": _scale(1.0 / 88.4),
            "µmol/l": _scale(1.0 / 88.4),
        },
    ),
    "bmi": (
        "kg/m2",
        {
            "kg/m2": _identity,
            "kg/m^2": _identity,
        },
    ),
    "age": (
        "years",
        {
            "years": _identity,
            "year": _identity,
            "yr": _identity,
            "y": _identity,
        },
    ),
}


def get_supported_units() -> dict[str, tuple[str, list[str]]]:
    """Return supported clinical codes, their canonical unit, and accepted aliases."""
    return {
        code: (canonical, list(aliases.keys()))
        for code, (canonical, aliases) in _UNIT_REGISTRY.items()
    }


def normalize_observation(code: str, value: float, unit: str) -> NormalizedMeasurement:
    """Validate and normalize an observation's value and unit into its canonical unit."""
    norm_code = code.strip().lower()
    if norm_code not in _UNIT_REGISTRY:
        raise UnitValidationError(f"Unsupported observation code '{code}'.")

    canonical_unit, aliases = _UNIT_REGISTRY[norm_code]
    norm_unit = unit.strip().lower()
    if norm_unit not in aliases:
        raise UnitValidationError(
            f"Unit '{unit}' is incompatible or ambiguous for observation '{code}'. "
            f"Expected one of: {', '.join(aliases.keys())}."
        )

    canonical_value = round(aliases[norm_unit](value), 6)
    return NormalizedMeasurement(
        original_value=value,
        original_unit=unit.strip(),
        canonical_value=canonical_value,
        canonical_unit=canonical_unit,
    )
