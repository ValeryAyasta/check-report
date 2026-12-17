"""Número de celular de un alumno, tal como llega del Excel de Moodle."""
from __future__ import annotations

import math


class Celular:
    """Texto limpio de un celular para mostrarlo en el reporte.

    Excel/pandas entregan este dato con tipos distintos según la columna:
    texto ("987654321"), entero (987654321), decimal (987654321.0, cuando
    la columna tiene celdas vacías) o vacío (nan). Mostrarlo tal cual
    produciría "987654321.0" o "nan" en el reporte.

    Es solo para MOSTRAR: no valida el formato ni se usa para cruzar
    alumnos (la llave de cruce es el DNI).
    """

    _PLACEHOLDERS = {"", "-", "nan", "none"}

    def __init__(self, texto: str) -> None:
        self._texto = texto

    @classmethod
    def desde_celda(cls, valor) -> "Celular":
        if valor is None or (isinstance(valor, float) and math.isnan(valor)):
            return cls("")
        texto = str(valor).strip()
        if texto.lower() in cls._PLACEHOLDERS:
            return cls("")
        if texto.endswith(".0"):
            texto = texto[:-2]
        return cls(texto)

    def __str__(self) -> str:
        return self._texto

    def __bool__(self) -> bool:
        return bool(self._texto)
