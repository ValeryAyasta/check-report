"""
Reglas de negocio PURAS sobre la nota de asistencia y conversión de celdas.
(La regla de APROBACIÓN y su explicación viven en domain/evaluacion_final.py.)

Estas funciones NO dependen de openpyxl, pandas, ni de ningún formato
de archivo concreto — reciben y devuelven tipos simples (int, bool,
float). Antes vivían mezcladas, en services/calculator.py, con el
código que lee y escribe celdas de Excel; eso obligaba a cualquier
test de "¿aprobó o no?" a construir un Workbook completo de por medio
para poder ejercitar la regla. Separadas acá, se testean con simples
`assert calcular_nota_asistencia(7, curso) == 16`.

La escritura en el Excel final (infrastructure/excel/excel_writer.py)
llama a estas funciones y solo se encarga de VOLCAR el resultado en
la celda correcta con el color correcto — no decide nada de negocio
por su cuenta.
"""
from __future__ import annotations

import config
from domain.curso import ConfiguracionCurso


def calcular_nota_asistencia(clases_asistidas: int, curso: ConfiguracionCurso) -> int:
    """Nota de asistencia (0-20) según cuántas clases asistió el alumno.

    Para cursos de 9 clases (el caso normal) se usa la tabla exacta que
    ya se usaba antes, para no cambiar la nota de cursos existentes.
    Para cualquier otro número de clases, se recalcula de forma
    proporcional.
    """
    if curso.num_clases == 9:
        return config.TABLA_NOTA_ASISTENCIA_9_CLASES.get(clases_asistidas, 0)
    nota = round((clases_asistidas / curso.num_clases) * config.NOTA_MAXIMA_ASISTENCIA)
    return max(0, min(config.NOTA_MAXIMA_ASISTENCIA, nota))


def a_entero(valor) -> int:
    """Convierte el valor crudo de una celda (str, float, None, "-"...)
    a un entero, tolerando basura: cualquier cosa no convertible da 0."""
    try:
        return round(float(str(valor).strip()))
    except (TypeError, ValueError):
        return 0


def fue_entregado(valor_crudo) -> bool:
    """True si el valor representa una entrega/nota real: no vacío, no
    un placeholder tipo '-', y distinto de cero."""
    if valor_crudo in (None, "", "-"):
        return False
    return a_entero(valor_crudo) != 0
