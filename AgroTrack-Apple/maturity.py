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


def firmness_to_kg_cm2(value: float, unit: str, probe_area_cm2: float | None = None) -> float:
    """Convert force in N to kgf/cm² only when probe area is supplied.

    A Newton reading is force, not pressure. Conversion uses kgf = N / 9.80665
    and pressure = kgf / probe area (cm²).
    """
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Sertlik sayısal olmalıdır.") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError("Sertlik sıfırdan büyük ve sonlu olmalıdır.")
    if unit == "N":
        if probe_area_cm2 is None:
            raise ValueError("N birimini kgf/cm² değerine çevirmek için prob alanı (cm²) gereklidir.")
        try:
            area = float(probe_area_cm2)
        except (TypeError, ValueError) as exc:
            raise ValueError("Prob alanı sayısal olmalıdır.") from exc
        if not math.isfinite(area) or area <= 0:
            raise ValueError("Prob alanı sıfırdan büyük ve sonlu olmalıdır.")
        return (number / 9.80665) / area
    if unit == "kg/cm²":
        return number
    raise ValueError("Sertlik birimi N veya kg/cm² olmalıdır.")
