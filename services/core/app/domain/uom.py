"""Unit-of-measure normalization and exact Decimal weight conversions (kg / lb / oz)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .money import D, Numberish, fmt_qty, fmt_unit_price, quantize

UOM_ALIASES: dict[str, str] = {
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "#": "lb",
    "kg": "kg",
    "kgs": "kg",
    "kilo": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "cs": "cs",
    "case": "cs",
    "cases": "cs",
    "ca": "cs",
    "ea": "ea",
    "each": "ea",
    "unit": "ea",
    "units": "ea",
    "pc": "ea",
    "pcs": "ea",
    "piece": "ea",
    "bag": "bag",
    "bg": "bag",
    "bags": "bag",
    "bx": "box",
    "box": "box",
    "boxes": "box",
    "dz": "dz",
    "doz": "dz",
    "dozen": "dz",
    "gal": "gal",
    "gallon": "gal",
    "gallons": "gal",
    "l": "l",
    "lt": "l",
    "liter": "l",
    "litre": "l",
    "hr": "hr",
    "hour": "hr",
    "hours": "hr",
    "hrs": "hr",
    "mo": "mo",
    "month": "mo",
}
# Units that may legitimately be invoiced against one another (weight <-> weight).
COMPATIBLE_GROUPS = ({"lb", "kg", "oz"},)

# Exact avoirdupois definitions: 1 lb = 0.45359237 kg, 1 oz = 1/16 lb.
_LB_IN_KG = Decimal("0.45359237")
_OZ_IN_KG = _LB_IN_KG / Decimal(16)
_WEIGHT_IN_KG: dict[str, Decimal] = {
    "kg": Decimal("1"),
    "lb": _LB_IN_KG,
    "oz": _OZ_IN_KG,
}


@dataclass(frozen=True)
class UomConversion:
    """Record of an invoice-line UoM normalisation to a PO or contract UoM."""

    from_uom: str
    to_uom: str
    original_qty: Decimal
    converted_qty: Decimal
    original_unit_price: Decimal
    converted_unit_price: Decimal

    @property
    def summary(self) -> str:
        return (
            f"converted {fmt_qty(self.original_qty)} {self.from_uom} → "
            f"{fmt_qty(self.converted_qty)} {self.to_uom} "
            f"({fmt_unit_price(self.original_unit_price)}/{self.from_uom} → "
            f"{fmt_unit_price(self.converted_unit_price)}/{self.to_uom})"
        )


def normalize_uom(uom: str | None) -> str | None:
    if not uom:
        return None
    u = uom.strip().lower().rstrip(".")
    return UOM_ALIASES.get(u, u)


def uom_compatible(a: str | None, b: str | None) -> bool:
    """Unknown UoM on either side is compatible; otherwise equal after normalization or same group."""
    na, nb = normalize_uom(a), normalize_uom(b)
    if na is None or nb is None or na == nb:
        return True
    return any(na in g and nb in g for g in COMPATIBLE_GROUPS)


def can_convert_uom(from_uom: str | None, to_uom: str | None) -> bool:
    """True when both UoMs are known weight units that can convert via the exact Decimal table."""
    nf, nt = normalize_uom(from_uom), normalize_uom(to_uom)
    return nf is not None and nt is not None and nf in _WEIGHT_IN_KG and nt in _WEIGHT_IN_KG


def _weight_pair(from_uom: str | None, to_uom: str | None) -> tuple[str, str]:
    nf, nt = normalize_uom(from_uom), normalize_uom(to_uom)
    if nf is None or nt is None or nf not in _WEIGHT_IN_KG or nt not in _WEIGHT_IN_KG:
        raise ValueError(f"cannot convert UoM {from_uom!r} -> {to_uom!r}")
    return nf, nt


def convert_qty(qty: Numberish, from_uom: str | None, to_uom: str | None) -> Decimal:
    """Convert `qty` from `from_uom` to `to_uom` using exact Decimal weight factors."""
    q = D(qty)
    nf, nt = _weight_pair(from_uom, to_uom)
    if nf == nt:
        return q
    return q * _WEIGHT_IN_KG[nf] / _WEIGHT_IN_KG[nt]


def convert_unit_price(unit_price: Numberish, from_uom: str | None, to_uom: str | None) -> Decimal:
    """Convert `unit_price` per `from_uom` to price per `to_uom` using exact Decimal weight factors."""
    p = D(unit_price)
    nf, nt = _weight_pair(from_uom, to_uom)
    if nf == nt:
        return p
    return p * _WEIGHT_IN_KG[nt] / _WEIGHT_IN_KG[nf]


def normalize_line_uom(
    qty: Numberish,
    unit_price: Numberish,
    from_uom: str | None,
    to_uom: str | None,
) -> tuple[Decimal, Decimal, UomConversion | None]:
    """Normalise `(qty, unit_price)` to `to_uom` with money.py rounding (2 dp qty, 4 dp unit price).
    Returns original values and `None` when UoMs match or cannot be converted."""
    q, p = D(qty), D(unit_price)
    nf, nt = normalize_uom(from_uom), normalize_uom(to_uom)
    if nf is None or nt is None or nf == nt or nf not in _WEIGHT_IN_KG or nt not in _WEIGHT_IN_KG:
        return q, p, None
    converted_qty = quantize(convert_qty(q, nf, nt), 2)
    converted_unit_price = quantize(convert_unit_price(p, nf, nt), 4)
    return (
        converted_qty,
        converted_unit_price,
        UomConversion(
            from_uom=nf,
            to_uom=nt,
            original_qty=q,
            converted_qty=converted_qty,
            original_unit_price=p,
            converted_unit_price=converted_unit_price,
        ),
    )
