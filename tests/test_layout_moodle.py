import io
import pandas as pd
import pytest

from infrastructure.excel import layout_moodle as layout


ALUMNOS_BASE = [
    {"nombre": "Ana", "apellidos": "Perez", "dni": "73407925", "grupo": "C11", "asistencia": 20, "tf": 18, "ef": 16},
    {"nombre": "Luis", "apellidos": "Gomez", "dni": "25735600", "grupo": "C21", "asistencia": 13, "tf": 10, "ef": 12},
]


class TestAplicarLayoutNotas:
    def test_detecta_tf_y_ef_cuando_existen(self, construir_notas_xlsx):
        contenido = construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=True)
        df = pd.read_excel(io.BytesIO(contenido))
        resultado, indicadores = layout.aplicar_layout_notas(df)

        assert indicadores == {"tiene_tf_av": True, "tiene_ef_av": True}
        assert set(resultado.columns) >= {"Nombre", "Apellidos", "DNI", "Grupo", "Asistencia AV", "TF (AV)", "EF (AV)"}
        assert len(resultado) == 2

    def test_detecta_ausencia_de_tf(self, construir_notas_xlsx):
        """Este es el bug original: un curso sin TF no debe romper ni
        desalinear columnas, y debe detectarse automáticamente."""
        contenido = construir_notas_xlsx(ALUMNOS_BASE, con_tf=False, con_ef=True)
        df = pd.read_excel(io.BytesIO(contenido))
        resultado, indicadores = layout.aplicar_layout_notas(df)

        assert indicadores == {"tiene_tf_av": False, "tiene_ef_av": True}
        assert "TF (AV)" not in resultado.columns
        assert "EF (AV)" in resultado.columns
        # Las columnas que sí deben estar siempre presentes:
        assert list(resultado["Asistencia AV"]) == [20, 13]

    def test_detecta_ausencia_de_ef(self, construir_notas_xlsx):
        contenido = construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=False)
        df = pd.read_excel(io.BytesIO(contenido))
        resultado, indicadores = layout.aplicar_layout_notas(df)

        assert indicadores == {"tiene_tf_av": True, "tiene_ef_av": False}
        assert "EF (AV)" not in resultado.columns

    def test_normaliza_dni_con_cero_a_la_izquierda(self, construir_notas_xlsx):
        alumnos = [{"nombre": "Beto", "apellidos": "Ruiz", "dni": "07144588", "asistencia": 20}]
        contenido = construir_notas_xlsx(alumnos, con_tf=False, con_ef=False)
        df = pd.read_excel(io.BytesIO(contenido))
        resultado, _ = layout.aplicar_layout_notas(df)

        # Moodle exporta el DNI como número, así que pandas lo lee sin el
        # cero (7144588). aplicar_layout_notas normaliza quitando CUALQUIER
        # cero a la izquierda de ambos lados para poder cruzar (no rellena
        # a 8 dígitos, porque un carnet de extranjería no tiene ese largo
        # fijo) — el cero se recupera después, en calculator.py, a partir
        # del archivo de la tutora (que sí lo guarda como texto).
        assert resultado["DNI"].tolist() == ["7144588"]

    def test_columna_obligatoria_faltante_da_error_claro(self, construir_notas_xlsx):
        contenido = construir_notas_xlsx(ALUMNOS_BASE, con_tf=False, con_ef=False)
        df = pd.read_excel(io.BytesIO(contenido))
        df = df.rename(columns={"Nombre de usuario": "Otra cosa"})

        with pytest.raises(layout.LayoutMoodleError, match="dni"):
            layout.aplicar_layout_notas(df)


class TestLeerChecks:
    def test_detecta_columnas_de_clase(self, construir_checks_csv):
        contenido = construir_checks_csv(ALUMNOS_BASE, num_clases=9)
        resultado = layout.leer_checks(contenido)

        columnas_clase = [c for c in resultado.columns if c != "DNI"]
        assert len(columnas_clase) == 9
        assert "DNI" in resultado.columns
        assert len(resultado) == 2

    def test_soporta_distinto_numero_de_clases(self, construir_checks_csv):
        contenido = construir_checks_csv(ALUMNOS_BASE, num_clases=8)
        resultado = layout.leer_checks(contenido)

        columnas_clase = [c for c in resultado.columns if c != "DNI"]
        assert len(columnas_clase) == 8

    def test_normaliza_dni_en_checks(self, construir_checks_csv):
        alumnos = [{"nombre": "Beto", "apellidos": "Ruiz", "dni": "07144588"}]
        contenido = construir_checks_csv(alumnos, num_clases=9)
        resultado = layout.leer_checks(contenido)

        assert resultado["DNI"].tolist() == ["7144588"]  # ver nota arriba sobre normalización


class TestOrdenYCelularEnElLayout:
    """El reporte debe mostrar: Nombre, Apellidos, DNI, CELULAR, Grupo,
    Asistencia AV, EF (AV) y luego TF (AV). El orden lo define el orden de
    config.COLUMNAS_NOTAS_MOODLE, no el del archivo de Moodle."""

    def test_el_celular_va_justo_despues_del_dni(self, construir_notas_xlsx):
        df = pd.read_excel(io.BytesIO(construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=True)))
        resultado, _ = layout.aplicar_layout_notas(df)
        columnas = list(resultado.columns)
        assert columnas[columnas.index("DNI") + 1] == "Celular"

    def test_orden_completo_con_ef_antes_que_tf(self, construir_notas_xlsx):
        df = pd.read_excel(io.BytesIO(construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=True)))
        resultado, _ = layout.aplicar_layout_notas(df)
        assert list(resultado.columns) == [
            "Nombre", "Apellidos", "DNI", "Celular", "Grupo", "Asistencia AV", "EF (AV)", "TF (AV)",
        ]

    def test_el_orden_no_depende_del_orden_del_archivo_de_moodle(self, construir_notas_xlsx):
        """En el export de Moodle la tarea final viene ANTES que el examen;
        en el reporte final el examen va primero."""
        df = pd.read_excel(io.BytesIO(construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=True)))
        columnas_moodle = list(df.columns)
        assert columnas_moodle.index("Tarea:Tarea Final (Real)") < columnas_moodle.index("Cuestionario:Examen Final (Real)")
        resultado, _ = layout.aplicar_layout_notas(df)
        assert list(resultado.columns).index("EF (AV)") < list(resultado.columns).index("TF (AV)")

    def test_el_celular_numerico_o_vacio_sale_como_texto_limpio(self, construir_notas_xlsx):
        alumnos = [
            {"nombre": "A", "apellidos": "A", "dni": "10000001", "asistencia": 1, "celular": 987654321},
            {"nombre": "B", "apellidos": "B", "dni": "10000002", "asistencia": 1, "celular": None},
            {"nombre": "C", "apellidos": "C", "dni": "10000003", "asistencia": 1, "celular": "912345678"},
        ]
        df = pd.read_excel(io.BytesIO(construir_notas_xlsx(alumnos, con_tf=False, con_ef=False)))
        resultado, _ = layout.aplicar_layout_notas(df)
        assert list(resultado["Celular"]) == ["987654321", "", "912345678"]

    def test_el_correo_sigue_descartandose(self, construir_notas_xlsx):
        df = pd.read_excel(io.BytesIO(construir_notas_xlsx(ALUMNOS_BASE, con_tf=True, con_ef=True)))
        resultado, _ = layout.aplicar_layout_notas(df)
        assert not any("orreo" in c or "irecci" in c for c in resultado.columns)
