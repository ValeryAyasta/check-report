"""
Tests de domain/calculo_asistencia.py: reglas de negocio PURAS, sin
openpyxl ni ningún archivo de por medio — a diferencia de los tests en
test_excel_writer.py, que sí necesitan construir un Excel completo
porque prueban la escritura final, estos son simples `assert` sobre
enteros y booleanos.
"""
import pytest

from domain.curso import ConfiguracionCurso
from domain.calculo_asistencia import (
    calcular_nota_asistencia,
    a_entero,
    fue_entregado,
)


class TestNotaDeAsistencia:
    @pytest.mark.parametrize("asistidas,esperado", [
        (0, 0), (1, 2), (5, 10), (6, 13), (9, 20),
    ])
    def test_tabla_de_9_clases(self, asistidas, esperado):
        curso = ConfiguracionCurso(curso_id=1, nombre="X", grupos_texto="1", num_clases=9)
        assert calcular_nota_asistencia(asistidas, curso) == esperado

    def test_curso_de_8_clases_usa_escala_proporcional(self):
        curso = ConfiguracionCurso(curso_id=1, nombre="X", grupos_texto="1", num_clases=8)
        assert calcular_nota_asistencia(8, curso) == 20  # asistió a todas
        assert calcular_nota_asistencia(0, curso) == 0
        assert calcular_nota_asistencia(4, curso) == 10  # la mitad


class TestAEntero:
    @pytest.mark.parametrize("crudo,esperado", [
        (18, 18), ("18", 18), ("18.0", 18), (18.4, 18),
        (None, 0), ("", 0), ("-", 0), ("no es un número", 0),
    ])
    def test_tolera_valores_crudos_de_celda(self, crudo, esperado):
        assert a_entero(crudo) == esperado


class TestFueEntregado:
    @pytest.mark.parametrize("crudo,esperado", [
        (18, True), ("18", True), (0, False), ("0", False),
        (None, False), ("", False), ("-", False),
    ])
    def test_detecta_entrega_real(self, crudo, esperado):
        assert fue_entregado(crudo) == esperado
