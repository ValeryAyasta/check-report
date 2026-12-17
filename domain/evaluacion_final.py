"""Regla de aprobación de un alumno y EXPLICACIÓN de por qué no aprueba.

Reglas puras (sin openpyxl ni pandas). Los umbrales se inyectan por
constructor, así el dominio no depende del módulo global `config`.

Para aprobar se deben cumplir TODAS estas condiciones:
  1) asistir al menos a `minimo_clases` clases (según el Drive de la tutora);
  2) haber resuelto/entregado cada indicador que el curso tiene (examen
     final, trabajo final);
  3) que el promedio de la nota de asistencia y de esos indicadores sea
     mayor o igual a `promedio_minimo`.

DE DÓNDE sale la nota de cada indicador lo decide quien arma la lista
(ver infrastructure/excel/excel_writer.py); aquí solo se registra en
`IndicadorEvaluado.fuente` para poder decirlo en el motivo.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence


class FuenteNota(Enum):
    # El valor ya trae el artículo, para armar frases como
    # "No resolvió el examen final en el aula virtual".
    AULA_VIRTUAL = "el aula virtual"
    DRIVE = "el Drive"


@dataclass(frozen=True, slots=True)
class IndicadorEvaluado:
    """Un indicador que cuenta para aprobar (examen final, trabajo final)."""
    nombre: str          # "examen final", "trabajo final"
    nota: int            # 0-20; entra al promedio
    entregado: bool      # ¿hay una entrega/nota real? (aparte de la nota)
    fuente: FuenteNota   # de dónde salió la nota
    verbo: str           # "resolvió", "entregó": para el mensaje


@dataclass(frozen=True, slots=True)
class ResultadoAprobacion:
    aprobo: bool
    promedio: float
    motivos: tuple[str, ...]

    @property
    def motivo_texto(self) -> str:
        """Todos los motivos en una sola celda, separados por "; " y sin
        punto final por motivo. Vacío si aprobó."""
        return "; ".join(self.motivos)


class EvaluadorDeAprobacion:
    def __init__(self, *, minimo_clases: int, promedio_minimo: float) -> None:
        if minimo_clases < 0:
            raise ValueError("minimo_clases no puede ser negativo.")
        if not 0 <= promedio_minimo <= 20:
            raise ValueError("promedio_minimo debe estar entre 0 y 20.")
        self._minimo_clases = minimo_clases
        self._promedio_minimo = promedio_minimo

    def evaluar(
        self,
        *,
        clases_asistidas: int,
        nota_asistencia: int,
        indicadores: Sequence[IndicadorEvaluado] = (),
    ) -> ResultadoAprobacion:
        notas = [nota_asistencia, *(i.nota for i in indicadores)]
        promedio = sum(notas) / len(notas)

        motivos: list[str] = []
        if clases_asistidas < self._minimo_clases:
            plural = "clase" if clases_asistidas == 1 else "clases"
            motivos.append(
                f"Asistió a {clases_asistidas} {plural} según el Drive "
                f"(el mínimo para aprobar es {self._minimo_clases})"
            )
        for i in indicadores:
            if not i.entregado:
                motivos.append(f"No {i.verbo} el {i.nombre} en {i.fuente.value}")
        if promedio < self._promedio_minimo:
            detalle = ", ".join(
                [f"asistencia {nota_asistencia}", *(f"{i.nombre} {i.nota}" for i in indicadores)]
            )
            motivos.append(
                f"El promedio {promedio:.2f} ({detalle}) no llega al "
                f"mínimo requerido de {self._promedio_minimo:g}"
            )

        return ResultadoAprobacion(aprobo=not motivos, promedio=promedio, motivos=tuple(motivos))
