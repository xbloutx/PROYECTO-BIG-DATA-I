"""Tests del generador sintético de la tabla `clientes` (contrato v1.0)."""
import numpy as np
import pandas as pd

from src.calidad.validar_clientes import COLUMNAS, LABORAL_VALIDAS, validar
from src.ingesta.generar_clientes import generar_clientes

COLUMNAS_LATENTES = ["id_cliente", "estabilidad_financiera", "fiabilidad_pago",
                     "ingresos_reales_mensuales_eur", "gastos_reales_mensuales_eur", "deuda_real_eur"]


def test_devuelve_las_columnas_del_contrato_en_orden(parametros):
    clientes, latentes = generar_clientes(10, parametros)
    assert list(clientes.columns) == COLUMNAS
    assert list(latentes.columns) == COLUMNAS_LATENTES


def test_genera_tantas_filas_como_se_piden(parametros):
    clientes, latentes = generar_clientes(23, parametros)
    assert len(clientes) == len(latentes) == 23


def test_los_identificadores_son_correlativos_y_con_formato(parametros):
    clientes, latentes = generar_clientes(3, parametros)
    assert list(clientes["id_cliente"]) == ["CLI-0000001", "CLI-0000002", "CLI-0000003"]
    assert list(latentes["id_cliente"]) == list(clientes["id_cliente"])


def test_las_columnas_tienen_los_tipos_esperados(parametros):
    clientes, _ = generar_clientes(10, parametros)
    assert pd.api.types.is_integer_dtype(clientes["edad"])
    assert pd.api.types.is_integer_dtype(clientes["tamano_hogar"])
    assert pd.api.types.is_integer_dtype(clientes["antiguedad_laboral_anios"])
    assert pd.api.types.is_float_dtype(clientes["ingresos_mensuales_hogar_eur"])
    assert pd.api.types.is_bool_dtype(clientes["en_fichero_morosidad"])
    assert pd.api.types.is_datetime64_any_dtype(clientes["fecha_alta"])


def test_los_valores_caen_en_los_rangos_del_contrato(parametros):
    clientes, _ = generar_clientes(200, parametros)
    assert clientes["edad"].between(18, 100).all()
    assert clientes["tamano_hogar"].isin(set(parametros["peso_tamano_hogar"])).all()
    assert clientes["ccaa"].isin(set(parametros["peso_ccaa"])).all()
    assert clientes["situacion_laboral"].isin(LABORAL_VALIDAS).all()
    assert (clientes["ingresos_mensuales_hogar_eur"] > 0).all()
    assert (clientes["gastos_fijos_mensuales_eur"] > 0).all()
    assert (clientes["deuda_total_eur"] >= 0).all()
    assert (clientes["patrimonio_eur"].dropna() > 0).all()


def test_las_fechas_de_alta_estan_en_la_ventana_del_contrato(parametros):
    fechas = generar_clientes(200, parametros)[0]["fecha_alta"]
    assert fechas.min() >= pd.Timestamp(parametros["fecha_inicio_datos"])
    assert fechas.max() <= pd.Timestamp(parametros["fecha_referencia"])


def test_solo_empleados_y_autonomos_tienen_antiguedad(parametros):
    clientes, _ = generar_clientes(400, parametros)
    inactivos = ~clientes["situacion_laboral"].isin(["empleado", "autonomo"])
    assert (clientes.loc[inactivos, "antiguedad_laboral_anios"] == 0).all()
    assert (clientes["antiguedad_laboral_anios"] <= clientes["edad"] - 18).all()


def test_sin_deuda_real_no_hay_deuda_declarada(parametros):
    clientes, latentes = generar_clientes(200, parametros)
    sin_deuda = latentes["deuda_real_eur"] == 0
    assert (clientes.loc[sin_deuda, "deuda_total_eur"] == 0).all()
    assert (clientes["deuda_total_eur"] <= latentes["deuda_real_eur"]).all()


def test_los_latentes_tienen_la_correlacion_del_contrato(parametros):
    _, latentes = generar_clientes(20000, parametros)
    corr = np.corrcoef(latentes["estabilidad_financiera"], latentes["fiabilidad_pago"])[0, 1]
    assert abs(latentes["estabilidad_financiera"].mean()) < 0.05
    assert abs(latentes["fiabilidad_pago"].std() - 1) < 0.05
    assert 0.25 < corr < 0.35


def test_la_misma_semilla_genera_los_mismos_datos(parametros):
    clientes_1, latentes_1 = generar_clientes(50, parametros)
    clientes_2, latentes_2 = generar_clientes(50, parametros)
    pd.testing.assert_frame_equal(clientes_1, clientes_2)
    pd.testing.assert_frame_equal(latentes_1, latentes_2)


def test_semillas_distintas_generan_datos_distintos(parametros):
    otra_semilla = dict(parametros, semilla=parametros["semilla"] + 1)
    primera = generar_clientes(50, parametros)[0]
    segunda = generar_clientes(50, otra_semilla)[0]
    assert not primera.equals(segunda)


def test_la_situacion_laboral_es_coherente_con_la_edad(parametros):
    clientes, _ = generar_clientes(400, parametros)
    menores_de_25 = clientes[clientes["edad"] < 25]["situacion_laboral"]
    desde_67 = clientes[clientes["edad"] >= 67]["situacion_laboral"]
    assert not menores_de_25.empty
    assert not desde_67.empty
    assert "jubilado" not in set(menores_de_25)
    assert set(desde_67) <= {"jubilado", "autonomo", "empleado"}


def test_los_datos_generados_cumplen_las_reglas_de_calidad(parametros_reales):
    clientes, _ = generar_clientes(300, parametros_reales)
    assert validar(clientes) is clientes
