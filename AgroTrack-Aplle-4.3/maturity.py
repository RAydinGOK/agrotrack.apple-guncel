"""Apple maturity calculations with explicit units and scale metadata.

The Streif index is calculated as firmness / (TSS * starch index).
No universal harvest threshold is imposed: interpretation depends on the
measurement protocol, cultivar, season and starch scale.
"""
from __future__ import annotations
import math


def calculate_streif_index(firmness_kg_cm2: float, tss_brix: float, starch_index: float) -> float:
    """Return Streif index using firmness in kgf/cm², TSS in °Brix and starch score.

    The starch score must be the numeric result from one consistently used
    iodine/starch chart. Do not mix scales or reverse their direction.
    """
    values = (firmness_kg_cm2, tss_brix, starch_index)
    try:
        firmness, tss, starch = (float(v) for v in values)
    except (TypeError, ValueError) as exc:
        raise ValueError("Sertlik, SÇKM ve nişasta indeksi sayısal olmalıdır.") from exc
    if not all(math.isfinite(v) for v in (firmness, tss, starch)):
        raise ValueError("Streif hesabı için tüm değerler sonlu olmalıdır.")
    if firmness <= 0 or tss <= 0 or starch <= 0:
        raise ValueError("Streif hesabı için tüm değerler sıfırdan büyük olmalıdır.")
    return firmness / (tss * starch)


def firmness_to_kg_cm2(value: float, unit: str) -> float:
    """Convert penetrometer firmness from N or kgf/cm² to kgf/cm²."""
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Sertlik sayısal olmalıdır.") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError("Sertlik sıfırdan büyük ve sonlu olmalıdır.")
    if unit == "N":
        return number / 9.80665
    if unit == "kg/cm²":
        return number
    raise ValueError("Sertlik birimi N veya kg/cm² olmalıdır.")
