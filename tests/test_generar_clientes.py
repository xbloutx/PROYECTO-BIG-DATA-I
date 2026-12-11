"""Tests del generador sintético de la tabla `clientes`."""
import pandas as pd

from src.calidad.validar_clientes import COLUMNAS, LABORAL_VALIDAS, validar
from src.ingesta.generar_clientes import generar_clientes

# fecha_alta se calcula a partir de date.today(), así que no es estable entre días.
COLUMNAS_ESTABLES = [c for c in COLUMNAS if c != "fecha_alta"]


def test_devuelve_las_columnas_del_contrato_en_orden(parametros):
    assert list(generar_clientes(10, parametros).columns) == COLUMNAS


def test_genera_tantas_filas_como_se_piden(parametros):
    assert len(generar_clientes(23, parametros)) == 23


def test_los_identificadores_son_correlativos_y_con_formato(parametros):
    ids = generar_clientes(3, parametros)["id_cliente"]
    assert list(ids) == ["CLI-000001", "CLI-000002", "CLI-000003"]


def test_las_columnas_tienen_los_tipos_esperados(parametros):
    df = generar_clientes(10, parametros)
    assert pd.api.types.is_integer_dtype(df["edad"])
    assert pd.api.types.is_integer_dtype(df["tamano_hogar"])
    assert pd.api.types.is_float_dtype(df["ingresos_mensuales_hogar_eur"])
    assert pd.api.types.is_datetime64_any_dtype(df["fecha_alta"])


def test_los_valores_caen_en_los_rangos_del_contrato(parametros):
    df = generar_clientes(200, parametros)
    assert df["edad"].between(18, 100).all()
    assert df["tamano_hogar"].isin(set(parametros["peso_tamano_hogar"])).all()
    assert df["ccaa"].isin(set(parametros["peso_ccaa"])).all()
    assert df["situacion_laboral"].isin(LABORAL_VALIDAS).all()
    assert (df["ingresos_mensuales_hogar_eur"] > 0).all()
    assert (df["gastos_fijos_mensuales_eur"] > 0).all()
    assert (df["deuda_total_eur"] >= 0).all()
    assert (df["patrimonio_eur"].dropna() > 0).all()


def test_las_fechas_de_alta_estan_en_los_ultimos_tres_anyos(parametros):
    fechas = generar_clientes(200, parametros)["fecha_alta"]
    hoy = pd.Timestamp.today().normalize()
    assert fechas.max() <= hoy
    assert fechas.min() >= hoy - pd.Timedelta(days=3 * 365)


def test_la_misma_semilla_genera_los_mismos_datos(parametros):
    primera = generar_clientes(50, parametros)
    segunda = generar_clientes(50, parametros)
    pd.testing.assert_frame_equal(primera[COLUMNAS_ESTABLES], segunda[COLUMNAS_ESTABLES])


def test_semillas_distintas_generan_datos_distintos(parametros):
    otra_semilla = dict(parametros, semilla=parametros["semilla"] + 1)
    primera = generar_clientes(50, parametros)[COLUMNAS_ESTABLES]
    segunda = generar_clientes(50, otra_semilla)[COLUMNAS_ESTABLES]
    assert not primera.equals(segunda)


def test_la_situacion_laboral_es_coherente_con_la_edad(parametros):
    df = generar_clientes(400, parametros)
    menores_de_25 = df[df["edad"] < 25]["situacion_laboral"]
    desde_67 = df[df["edad"] >= 67]["situacion_laboral"]
    assert not menores_de_25.empty
    assert not desde_67.empty
    assert "jubilado" not in set(menores_de_25)
    assert set(desde_67) <= {"jubilado", "autonomo", "empleado"}


def test_los_datos_generados_cumplen_las_reglas_de_calidad(parametros_reales):
    df = generar_clientes(300, parametros_reales)
    assert validar(df) is df
