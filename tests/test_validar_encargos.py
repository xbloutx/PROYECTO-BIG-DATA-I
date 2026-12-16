"""Tests del validador de encargos."""

import re

import pandas as pd
import pytest

from src.calidad.validar_encargos import validar


@pytest.fixture
def contexto_encargos():
    """Crea un ejemplo pequeño que cumple el contrato."""

    # Preparamos una tabla válida y pequeña que sirve de base para todos los tests.
    # Incluye servicios distintos y un pago pendiente para cubrir casos principales.
    clientes = pd.DataFrame({
        "id_cliente": [
            "CLI-0000001",
            "CLI-0000002",
        ],
        "fecha_alta": pd.to_datetime([
            "2019-01-01",
            "2024-01-01",
        ]),
    })

    abogados = pd.DataFrame({
        "id_abogado": [
            "ABG-00001",
            "ABG-00002",
        ],
        "fecha_alta_despacho": pd.to_datetime([
            "2015-01-01",
            "2023-01-01",
        ]),
    })

    encargos = pd.DataFrame({
        "id_encargo": [
            "ENC-00000001",
            "ENC-00000002",
            "ENC-00000003",
        ],
        "id_cliente": [
            "CLI-0000001",
            "CLI-0000002",
            "CLI-0000002",
        ],
        "id_abogado": [
            "ABG-00001",
            "ABG-00002",
            "ABG-00002",
        ],
        "fecha_encargo": pd.to_datetime([
            "2024-01-15",
            "2025-03-10",
            "2026-10-01",
        ]),
        "tipo_servicio": [
            "litigio",
            "asesoria",
            "contrato",
        ],
        "materia": [
            "civil",
            "laboral",
            "mercantil",
        ],
        "cuantia_estimada_eur": [
            4000.0,
            None,
            None,
        ],
        "honorarios_eur": [
            1400.0,
            300.0,
            1200.0,
        ],
        "numero_cuotas": [
            3,
            1,
            3,
        ],
        "cuota_mensual_eur": [
            466.67,
            300.0,
            400.0,
        ],
        "fecha_fin_pago": pd.to_datetime([
            "2024-04-15",
            "2025-04-10",
            "2027-01-01",
        ]),
        "pago_completado": pd.Series(
            [
                True,
                False,
                pd.NA,
            ],
            dtype="boolean",
        ),
    })

    params = {
        "fecha_referencia": "2026-12-31",
        "tasa_objetivo_pago": 0.75,
    }

    return (
        encargos,
        clientes,
        abogados,
        params,
    )


def test_acepta_una_tabla_valida(
    contexto_encargos,
):
    encargos, clientes, abogados, params = (
        contexto_encargos
    )

    assert validar(
        encargos,
        clientes,
        abogados,
        params,
    ) is encargos


# Cada caso parte de la tabla válida y modifica solo una regla del contrato.
# Así sabemos qué comprobación concreta debe producir el ValueError.
CASOS_INVALIDOS = [
    pytest.param(
        lambda df: df.drop(
            columns=["materia"]
        ),
        "Columnas distintas",
        id="falta_columna",
    ),
    pytest.param(
        lambda df: df.assign(
            id_encargo=["ENC-00000001"] * 3
        ),
        "nulos o duplicados",
        id="id_duplicado",
    ),
    pytest.param(
        lambda df: df.assign(
            id_cliente=["CLI-9999999"] * 3
        ),
        "id_cliente que no existen",
        id="cliente_inexistente",
    ),
    pytest.param(
        lambda df: df.assign(
            numero_cuotas=[2, 1, 3]
        ),
        "numero_cuotas",
        id="cuotas_invalidas",
    ),
    pytest.param(
        lambda df: df.assign(
            cuota_mensual_eur=[
                100.0,
                300.0,
                400.0,
            ]
        ),
        "no coincide",
        id="cuota_incoherente",
    ),
    pytest.param(
        lambda df: df.assign(
            cuantia_estimada_eur=[
                None,
                None,
                None,
            ]
        ),
        "Falta cuantía",
        id="falta_cuantia_litigio",
    ),
    pytest.param(
        lambda df: df.assign(
            pago_completado=pd.Series(
                [True, False, True],
                dtype="boolean",
            )
        ),
        "pago pendiente",
        id="target_en_pago_pendiente",
    ),
]


@pytest.mark.parametrize(
    "romper, mensaje",
    CASOS_INVALIDOS,
)
def test_rechaza_tablas_invalidas(
    contexto_encargos,
    romper,
    mensaje,
):
    encargos, clientes, abogados, params = (
        contexto_encargos
    )

    tabla_invalida = romper(
        encargos.copy()
    )

    with pytest.raises(
        ValueError,
        match=re.escape(mensaje),
    ):
        validar(
            tabla_invalida,
            clientes,
            abogados,
            params,
        )