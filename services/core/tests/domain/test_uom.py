from decimal import Decimal

import pytest

from app.domain.uom import (
    can_convert_uom,
    convert_qty,
    convert_unit_price,
    normalize_line_uom,
    normalize_uom,
    uom_compatible,
)


def test_exact_weight_table_conversions() -> None:
    assert convert_qty("1", "lb", "kg") == Decimal("0.45359237")
    assert convert_qty("1", "oz", "lb") == Decimal("0.0625")
    assert convert_qty("16", "oz", "lb") == Decimal("1")
    assert convert_qty("1", "oz", "kg") == Decimal("0.028349523125")
    assert convert_qty("100", "lb", "oz") == Decimal("1600")
    assert convert_qty("45.359237", "kg", "lb") == Decimal("100")


def test_price_conversion_is_inverse_of_qty() -> None:
    assert convert_unit_price("0.23", "oz", "lb") == Decimal("3.68")
    assert convert_unit_price("3.68", "lb", "oz") == Decimal("0.23")
    assert convert_unit_price("8.11", "kg", "lb") == Decimal("8.11") * Decimal("0.45359237")


def test_aliases_and_same_unit_noop() -> None:
    assert normalize_uom("Kilograms") == "kg"
    assert normalize_uom("ounces") == "oz"
    assert uom_compatible("kgs", "Lbs.")
    qty, price, conv = normalize_line_uom("100", "3.68", "LBS.", "lb")
    assert qty == Decimal("100") and price == Decimal("3.68") and conv is None


def test_incompatible_or_missing_units_do_not_convert() -> None:
    assert not can_convert_uom("cs", "ea")
    assert not can_convert_uom(None, "lb")
    assert not can_convert_uom("kg", None)
    with pytest.raises(ValueError):
        convert_qty("10", "cs", "ea")
    with pytest.raises(ValueError):
        convert_unit_price("10", "cs", "lb")
    qty, price, conv = normalize_line_uom("10", "5.00", "cs", "ea")
    assert qty == Decimal("10") and price == Decimal("5.00") and conv is None


def test_float_inputs_are_rejected() -> None:
    with pytest.raises(TypeError):
        convert_qty(45.36, "kg", "lb")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        convert_unit_price(8.11, "kg", "lb")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        normalize_line_uom(45.36, "8.11", "kg", "lb")  # type: ignore[arg-type]


def test_normalize_line_uom_rounding_follows_money_rules() -> None:
    qty, price, conv = normalize_line_uom("45.36", "8.11", "kg", "lb")
    assert qty == Decimal("100.00")
    assert price == Decimal("3.6786")
    assert conv is not None
    assert conv.from_uom == "kg" and conv.to_uom == "lb"
    assert conv.original_qty == Decimal("45.36") and conv.converted_qty == Decimal("100.00")
    assert conv.original_unit_price == Decimal("8.11") and conv.converted_unit_price == Decimal("3.6786")
    assert conv.summary == "converted 45.36 kg → 100 lb ($8.11/kg → $3.6786/lb)"
