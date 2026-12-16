"""Tests de las reglas de calidad de la tabla `clientes`."""
import re

import pandas as pd
import pytest

from src.calidad.validar_clientes import validar

CASOS_QUE_INCUMPLEN_EL_CONTRATO = [
    pytest.param(
        lambda df: df.drop(columns=["edad"]),
        "Columnas distintas al contrato",
        id="falta_una_columna",
    ),
    pytest.param(
        lambda df: df[df.columns[::-1]],
        "Columnas distintas al contrato",
        id="columnas_en_otro_orden",
    ),
    pytest.param(
        lambda df: df.assign(id_cliente=["CLI-0000001"] * 4),
        "id_cliente tiene nulos o duplicados",
        id="id_cliente_duplicado",
    ),
    pytest.param(
        lambda df: df.assign(id_cliente=[None, "CLI-0000002", "CLI-0000003", "CLI-0000004"]),
        "id_cliente tiene nulos o duplicados",
        id="id_cliente_nulo",
    ),
    pytest.param(
        lambda df: df.assign(id_cliente=["CLI-000001", "CLI-000002", "CLI-000003", "CLI-000004"]),
        "no sigue el formato CLI-NNNNNNN",
        id="id_cliente_con_otro_formato",
    ),
    pytest.param(
        lambda df: df.assign(ccaa=[None, "galicia", "ceuta", "cataluna"]),
        "Hay nulos en columnas obligatorias",
        id="nulo_en_columna_obligatoria",
    ),
    pytest.param(
        lambda df: df.assign(patrimonio_eur=[None, 50000.0, 120000.0, 300000.0]),
        "de nulos en patrimonio_eur",
        id="demasiados_nulos_en_patrimonio",
    ),
    pytest.param(
        lambda df: df.assign(edad=[17, 34, 67, 100]),
        "edad fuera de 18-100",
        id="edad_fuera_de_rango",
    ),
    pytest.param(
        lambda df: df.assign(tamano_hogar=[1, 2, 4, 7]),
        "tamano_hogar fuera de 1-6",
        id="tamano_hogar_fuera_de_rango",
    ),
    pytest.param(
        lambda df: df.assign(ccaa=["madrid", "galicia", "ceuta", "lisboa"]),
        "CCAA no válidas",
        id="ccaa_desconocida",
    ),
    pytest.param(
        lambda df: df.assign(situacion_laboral=["becario", "empleado", "jubilado", "autonomo"]),
        "situacion_laboral no válida",
        id="situacion_laboral_desconocida",
    ),
    pytest.param(
        lambda df: df.assign(deuda_total_eur=[-1.0, 15000.0, 0.0, 90000.0]),
        "Hay importes negativos",
        id="importe_negativo",
    ),
    pytest.param(
        lambda df: df.assign(fecha_alta=pd.to_datetime(["2027-01-01"] * 4)),
        "fecha_alta fuera de la ventana",
        id="fecha_alta_despues_de_la_referencia",
    ),
    pytest.param(
        lambda df: df.assign(fecha_alta=pd.to_datetime(["2018-12-31"] * 4)),
        "fecha_alta fuera de la ventana",
        id="fecha_alta_antes_del_inicio",
    ),
    pytest.param(
        lambda df: df.assign(antiguedad_laboral_anios=[1, 16, 0, 30]),
        "antiguedad_laboral_anios fuera de",
        id="antiguedad_mayor_que_edad_menos_18",
    ),
    pytest.param(
        lambda df: df.assign(antiguedad_laboral_anios=[0, -1, 0, 30]),
        "antiguedad_laboral_anios fuera de",
        id="antiguedad_negativa",
    ),
    pytest.param(
        lambda df: df.assign(en_fichero_morosidad=[0, 1, 0, 0]),
        "en_fichero_morosidad no es booleana",
        id="morosidad_no_booleana",
    ),
]


def test_acepta_y_devuelve_la_tabla_que_cumple_el_contrato(clientes_validos):
    assert validar(clientes_validos) is clientes_validos


@pytest.mark.parametrize("romper_contrato, mensaje", CASOS_QUE_INCUMPLEN_EL_CONTRATO)
def test_rechaza_las_tablas_que_incumplen_el_contrato(clientes_validos, romper_contrato, mensaje):
    with pytest.raises(ValueError, match=re.escape(mensaje)):
        validar(romper_contrato(clientes_validos))
