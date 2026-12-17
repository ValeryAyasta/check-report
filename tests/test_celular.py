"""Tests de domain/celular.py: el celular llega de Excel con tipos muy
distintos (texto, entero, decimal, vacío) y en el reporte debe mostrarse
siempre como texto limpio, sin '.0' ni 'nan'."""
import math

import pytest

from domain.celular import Celular


class TestCelularDesdeCelda:
    @pytest.mark.parametrize("crudo,esperado", [
        ("987654321", "987654321"),         # texto
        (987654321, "987654321"),           # entero (Excel guardó un número)
        (987654321.0, "987654321"),         # decimal (pandas, si la columna tiene vacíos)
        ("987654321.0", "987654321"),
        ("  987 654 321 ", "987 654 321"),  # se respeta cómo lo escribieron, solo se recorta
        ("+51 987654321", "+51 987654321"),
    ])
    def test_normaliza_a_texto_sin_decoracion_de_excel(self, crudo, esperado):
        assert str(Celular.desde_celda(crudo)) == esperado

    @pytest.mark.parametrize("vacio", [None, "", "  ", "-", math.nan, float("nan")])
    def test_vacio_o_placeholder_da_texto_vacio_y_no_nan(self, vacio):
        celular = Celular.desde_celda(vacio)
        assert str(celular) == ""
        assert not celular

    def test_con_numero_es_verdadero(self):
        assert Celular.desde_celda("987654321")
