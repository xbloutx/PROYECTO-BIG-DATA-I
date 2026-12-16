"""Tests del generador de encargos."""

import pandas as pd
import pytest

from src.calidad.validar_encargos import (
    COLUMNAS,
    validar,
)
from src.ingesta.generar_abogados import (
    generar_abogados,
)
from src.ingesta.generar_clientes import (
    generar_clientes,
)
from src.ingesta.generar_encargos import (
    generar_encargos,
)


@pytest.fixture
def datos_encargos(parametros_reales):
    """Genera datos pequeños para los tests."""

    params = parametros_reales

    # Generamos una muestra menor que la real para que los tests sean rápidos.
    # Sigue teniendo suficientes casos para comprobar el comportamiento general.
    clientes, latentes = generar_clientes(
        400,
        params,
    )

    abogados, _ = generar_abogados(
        40,
        params,
    )

    return (
        params,
        clientes,
        latentes,
        abogados,
    )


def test_devuelve_las_columnas_del_contrato(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    assert list(encargos.columns) == COLUMNAS


def test_genera_al_menos_un_encargo_por_cliente(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    assert len(encargos) >= len(clientes)

    media = len(encargos) / len(clientes)

    assert 1.45 < media < 1.75


def test_identificadores_y_claves_foraneas(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    assert encargos["id_encargo"].str.fullmatch(
        r"ENC-\d{8}"
    ).all()

    assert encargos["id_encargo"].is_unique

    assert encargos["id_cliente"].isin(
        clientes["id_cliente"]
    ).all()

    assert encargos["id_abogado"].isin(
        abogados["id_abogado"]
    ).all()


def test_cuantia_solo_aparece_si_corresponde(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    necesita_cuantia = (
        (encargos["tipo_servicio"] == "litigio")
        & ~encargos["materia"].isin(
            {"penal", "familia"}
        )
    )

    assert encargos.loc[
        necesita_cuantia,
        "cuantia_estimada_eur",
    ].notna().all()

    assert encargos.loc[
        ~necesita_cuantia,
        "cuantia_estimada_eur",
    ].isna().all()


def test_pagos_futuros_no_tienen_target(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    fecha_referencia = pd.Timestamp(
        params["fecha_referencia"]
    )

    pendientes = (
        encargos["fecha_fin_pago"]
        > fecha_referencia
    )

    assert encargos.loc[
        pendientes,
        "pago_completado",
    ].isna().all()

    assert encargos.loc[
        ~pendientes,
        "pago_completado",
    ].notna().all()


def test_la_misma_semilla_da_el_mismo_resultado(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    # Ejecutamos el generador dos veces con los mismos datos y la misma semilla.
    # Si ambos DataFrames coinciden, la generación es reproducible.
    primera = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    segunda = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    pd.testing.assert_frame_equal(
        primera,
        segunda,
    )


def test_datos_generados_superan_validacion(
    datos_encargos,
):
    params, clientes, latentes, abogados = (
        datos_encargos
    )

    encargos = generar_encargos(
        clientes,
        latentes,
        abogados,
        params,
    )

    assert validar(
        encargos,
        clientes,
        abogados,
        params,
    ) is encargos