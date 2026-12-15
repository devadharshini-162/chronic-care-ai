import pytest

from app.domain.facts.units import UnitValidationError, normalize_observation


def test_equivalent_unit_aliases_preserve_original() -> None:
    res = normalize_observation("egfr", 54.0, "mL/min/1.73 m2")
    assert res.original_value == 54.0
    assert res.original_unit == "mL/min/1.73 m2"
    assert res.canonical_value == 54.0
    assert res.canonical_unit == "mL/min/1.73m2"


def test_hba1c_mmol_mol_to_percent() -> None:
    res = normalize_observation("hba1c", 53.0, "mmol/mol")
    assert res.original_value == 53.0
    assert res.original_unit == "mmol/mol"
    assert res.canonical_unit == "%"
    assert res.canonical_value == pytest.approx(7.00044, rel=1e-4)


def test_glucose_mmol_l_to_mg_dl() -> None:
    res = normalize_observation("fasting_glucose", 7.0, "mmol/L")
    assert res.canonical_unit == "mg/dL"
    assert res.canonical_value == pytest.approx(126.1274, rel=1e-4)


def test_creatinine_umol_l_to_mg_dl() -> None:
    res = normalize_observation("creatinine", 88.4, "umol/L")
    assert res.canonical_unit == "mg/dL"
    assert res.canonical_value == pytest.approx(1.0, rel=1e-4)


def test_sbp_kpa_to_mmhg() -> None:
    res = normalize_observation("sbp", 16.0, "kPa")
    assert res.canonical_unit == "mmHg"
    assert res.canonical_value == pytest.approx(120.00992, rel=1e-4)


def test_uacr_mg_mmol_to_mg_g() -> None:
    res = normalize_observation("uacr", 3.4, "mg/mmol")
    assert res.canonical_unit == "mg/g"
    assert res.canonical_value == pytest.approx(30.056, rel=1e-4)


def test_incompatible_or_unsupported_units_rejected() -> None:
    with pytest.raises(UnitValidationError):
        normalize_observation("egfr", 54.0, "mg/dL")

    with pytest.raises(UnitValidationError):
        normalize_observation("hba1c", 7.0, "units")

    with pytest.raises(UnitValidationError):
        normalize_observation("unknown_code", 1.0, "mg/dL")
