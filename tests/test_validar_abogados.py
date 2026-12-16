"""Tests de las reglas de calidad de la tabla `abogados`."""
import re

import pandas as pd
import pytest

from src.calidad.validar_abogados import validar


@pytest.fixture
def abogados_validos() -> pd.DataFrame:
    """Cuatro abogados que cumplen todas las reglas del contrato, con fechas en los bordes."""
    return pd.DataFrame({
        "id_abogado": ["ABG-00001", "ABG-00002", "ABG-00003", "ABG-00004"],
        "anios_experiencia": [0, 3, 20, 45],
        "especialidad": ["civil", "penal", "familia", "administrativo"],
        "ccaa": ["madrid", "galicia", "ceuta", "cataluna"],
        "fecha_alta_despacho": pd.to_datetime(["2026-12-31", "2024-01-01", "2010-01-01", "2015-06-30"]),
    })


CASOS_QUE_INCUMPLEN_EL_CONTRATO = [
    pytest.param(lambda df: df.drop(columns=["ccaa"]), "Columnas distintas al contrato", id="falta_una_columna"),
    pytest.param(lambda df: df[df.columns[::-1]], "Columnas distintas al contrato", id="columnas_en_otro_orden"),
    pytest.param(lambda df: df.assign(id_abogado=["ABG-00001"] * 4), "id_abogado tiene nulos o duplicados",
                 id="id_duplicado"),
    pytest.param(lambda df: df.assign(id_abogado=["ABG-1", "ABG-2", "ABG-3", "ABG-4"]),
                 "no sigue el formato ABG-NNNNN", id="id_con_otro_formato"),
    pytest.param(lambda df: df.assign(especialidad=[None, "penal", "familia", "civil"]),
                 "Hay nulos en la tabla abogados", id="nulo"),
    pytest.param(lambda df: df.assign(anios_experiencia=[0, 3, 20, 46]), "anios_experiencia fuera de 0-45",
                 id="experiencia_fuera_de_rango"),
    pytest.param(lambda df: df.assign(especialidad=["civil", "penal", "familia", "fiscal"]),
                 "especialidad no válida", id="especialidad_desconocida"),
    pytest.param(lambda df: df.assign(ccaa=["madrid", "galicia", "ceuta", "lisboa"]), "CCAA no válidas",
                 id="ccaa_desconocida"),
    pytest.param(lambda df: df.assign(fecha_alta_despacho=pd.to_datetime(["2009-12-31"] * 4)),
                 "fecha_alta_despacho fuera de", id="alta_antes_de_2010"),
    pytest.param(lambda df: df.assign(fecha_alta_despacho=pd.to_datetime(["2027-01-01"] * 4)),
                 "fecha_alta_despacho fuera de", id="alta_despues_de_la_referencia"),
    pytest.param(lambda df: df.assign(anios_experiencia=[0, 1, 20, 45]),
                 "anteriores al inicio de la carrera", id="alta_antes_de_empezar_la_carrera"),
]


def test_acepta_y_devuelve_la_tabla_que_cumple_el_contrato(abogados_validos):
    assert validar(abogados_validos) is abogados_validos


@pytest.mark.parametrize("romper_contrato, mensaje", CASOS_QUE_INCUMPLEN_EL_CONTRATO)
def test_rechaza_las_tablas_que_incumplen_el_contrato(abogados_validos, romper_contrato, mensaje):
    with pytest.raises(ValueError, match=re.escape(mensaje)):
        validar(romper_contrato(abogados_validos))
