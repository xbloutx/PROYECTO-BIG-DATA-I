"""Tests del generador sintético de la tabla `abogados` (contrato v1.0, sección 4.2)."""
import numpy as np
import pandas as pd
import pytest

from src.calidad.validar_abogados import COLUMNAS, ESPECIALIDADES_VALIDAS, validar
from src.ingesta.generar_abogados import FIN_ALTAS, INICIO_ALTAS, generar_abogados


@pytest.fixture
def parametros_abogados(parametros) -> dict:
    """Los parámetros reducidos de conftest más los propios de abogados."""
    return dict(parametros, desplazamiento_semilla_abogados=1,
                peso_especialidad={"civil": 50, "penal": 30, "laboral": 20})


def test_devuelve_las_columnas_del_contrato_en_orden(parametros_abogados):
    abogados, latentes = generar_abogados(10, parametros_abogados)
    assert list(abogados.columns) == COLUMNAS
    assert list(latentes.columns) == ["id_abogado", "habilidad"]


def test_los_identificadores_son_correlativos_y_con_formato(parametros_abogados):
    abogados, latentes = generar_abogados(3, parametros_abogados)
    assert list(abogados["id_abogado"]) == ["ABG-00001", "ABG-00002", "ABG-00003"]
    assert list(latentes["id_abogado"]) == list(abogados["id_abogado"])


def test_los_valores_caen_en_los_rangos_del_contrato(parametros_abogados):
    abogados, _ = generar_abogados(500, parametros_abogados)
    assert abogados["anios_experiencia"].between(0, 45).all()
    assert abogados["especialidad"].isin(set(parametros_abogados["peso_especialidad"])).all()
    assert abogados["especialidad"].isin(ESPECIALIDADES_VALIDAS).all()
    assert abogados["ccaa"].isin(set(parametros_abogados["peso_ccaa"])).all()


def test_el_alta_es_posterior_al_inicio_de_la_carrera(parametros_abogados):
    abogados, _ = generar_abogados(2000, parametros_abogados)
    ref = pd.Timestamp(parametros_abogados["fecha_referencia"])
    inicio_carrera = (ref - pd.to_timedelta(abogados["anios_experiencia"] * 365.25, unit="D")).dt.normalize()
    assert (abogados["fecha_alta_despacho"] >= inicio_carrera).all()
    assert abogados["fecha_alta_despacho"].min() >= INICIO_ALTAS


def test_solo_los_abogados_sin_experiencia_entran_despues_de_2025(parametros_abogados):
    abogados, _ = generar_abogados(2000, parametros_abogados)
    tardios = abogados["fecha_alta_despacho"] > FIN_ALTAS
    assert (abogados.loc[tardios, "anios_experiencia"] == 0).all()


def test_la_habilidad_tiene_la_estructura_del_contrato(parametros_abogados):
    abogados, latentes = generar_abogados(20000, parametros_abogados)
    corr = np.corrcoef(latentes["habilidad"], np.log1p(abogados["anios_experiencia"]))[0, 1]
    assert abs(latentes["habilidad"].mean()) < 0.05
    assert abs(latentes["habilidad"].std() - 1) < 0.05
    assert 0.35 < corr < 0.45


def test_la_misma_semilla_genera_los_mismos_datos(parametros_abogados):
    abogados_1, latentes_1 = generar_abogados(50, parametros_abogados)
    abogados_2, latentes_2 = generar_abogados(50, parametros_abogados)
    pd.testing.assert_frame_equal(abogados_1, abogados_2)
    pd.testing.assert_frame_equal(latentes_1, latentes_2)


def test_usa_una_semilla_distinta_a_la_de_clientes(parametros_abogados):
    sin_desplazamiento = dict(parametros_abogados, desplazamiento_semilla_abogados=0)
    assert not generar_abogados(50, parametros_abogados)[0].equals(generar_abogados(50, sin_desplazamiento)[0])


def test_los_datos_generados_cumplen_las_reglas_de_calidad(parametros_reales):
    abogados, _ = generar_abogados(300, parametros_reales)
    assert validar(abogados) is abogados
