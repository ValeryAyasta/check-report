"""Tests de domain/evaluacion_final.py: la regla de aprobación y, sobre
todo, el MOTIVO por el que un alumno no aprueba. Reglas puras: sin Excel."""
import pytest

from domain.evaluacion_final import (
    EvaluadorDeAprobacion, FuenteNota, IndicadorEvaluado,
)


def _examen(nota: int, entregado: bool = True, fuente=FuenteNota.AULA_VIRTUAL) -> IndicadorEvaluado:
    return IndicadorEvaluado("examen final", nota, entregado, fuente, "resolvió")


def _trabajo(nota: int, entregado: bool = True, fuente=FuenteNota.AULA_VIRTUAL) -> IndicadorEvaluado:
    return IndicadorEvaluado("trabajo final", nota, entregado, fuente, "entregó")


@pytest.fixture
def evaluador() -> EvaluadorDeAprobacion:
    return EvaluadorDeAprobacion(minimo_clases=6, promedio_minimo=10.5)


class TestAprueba:
    def test_notas_altas_9_clases_aprueba_y_no_tiene_motivos(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=9, nota_asistencia=20,
                              indicadores=[_examen(18), _trabajo(18)])
        assert r.aprobo is True
        assert r.motivos == ()
        assert r.motivo_texto == ""
        assert r.promedio == pytest.approx((20 + 18 + 18) / 3)

    def test_promedio_justo_arriba_del_umbral_aprueba(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=6, nota_asistencia=13,
                              indicadores=[_examen(8), _trabajo(13)])
        assert r.aprobo is True
        assert r.promedio == pytest.approx(11.33, abs=0.01)

    def test_curso_sin_examen_ni_trabajo_solo_evalua_asistencia(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=9, nota_asistencia=20, indicadores=[])
        assert r.aprobo is True
        assert r.promedio == 20


class TestDesapruebaYExplicaPorQue:
    def test_no_llega_al_minimo_de_clases(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=5, nota_asistencia=10,
                              indicadores=[_examen(20), _trabajo(20)])
        assert r.aprobo is False
        assert len(r.motivos) == 1
        assert "5 clases" in r.motivos[0] and "mínimo" in r.motivos[0] and "6" in r.motivos[0]

    def test_una_sola_clase_usa_singular(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=1, nota_asistencia=2, indicadores=[])
        assert "1 clase " in r.motivos[0]

    def test_no_resolvio_el_examen_indica_la_fuente(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=9, nota_asistencia=20,
                              indicadores=[_examen(0, entregado=False), _trabajo(18)])
        assert r.aprobo is False
        assert "No resolvió el examen final en el aula virtual" in r.motivos[0]

    def test_no_entrego_el_trabajo_desde_el_drive_indica_drive(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=9, nota_asistencia=20,
                              indicadores=[_examen(18), _trabajo(0, entregado=False, fuente=FuenteNota.DRIVE)])
        assert r.aprobo is False
        assert "No entregó el trabajo final en el Drive" in r.motivos[0]

    def test_promedio_bajo_aunque_entrego_todo_explica_las_notas(self, evaluador):
        """Resolvió examen y trabajo, pero con 0.4 → ambos llegan como 0 al
        promediar y el promedio no alcanza."""
        r = evaluador.evaluar(clases_asistidas=6, nota_asistencia=13,
                              indicadores=[_examen(5), _trabajo(5)])
        assert r.aprobo is False
        assert len(r.motivos) == 1
        texto = r.motivos[0]
        assert "promedio 7.67" in texto
        assert "asistencia 13" in texto and "examen final 5" in texto and "trabajo final 5" in texto
        assert "10.5" in texto

    def test_acumula_todos_los_motivos_que_aplican(self, evaluador):
        r = evaluador.evaluar(clases_asistidas=4, nota_asistencia=8,
                              indicadores=[_examen(0, entregado=False), _trabajo(0, entregado=False)])
        assert r.aprobo is False
        assert len(r.motivos) == 4   # clases, examen, trabajo y promedio
        assert r.motivo_texto.count("; ") == 3

    def test_el_promedio_exacto_en_el_umbral_aprueba(self):
        evaluador = EvaluadorDeAprobacion(minimo_clases=6, promedio_minimo=10.5)
        r = evaluador.evaluar(clases_asistidas=6, nota_asistencia=13,
                              indicadores=[IndicadorEvaluado("examen final", 8, True, FuenteNota.AULA_VIRTUAL, "resolvió")])
        assert r.promedio == pytest.approx(10.5)
        assert r.aprobo is True


class TestConfiguracionInvalida:
    @pytest.mark.parametrize("minimo_clases,promedio_minimo", [(-1, 10.5), (6, -1), (6, 21)])
    def test_umbrales_absurdos_fallan_al_construir(self, minimo_clases, promedio_minimo):
        with pytest.raises(ValueError):
            EvaluadorDeAprobacion(minimo_clases=minimo_clases, promedio_minimo=promedio_minimo)
