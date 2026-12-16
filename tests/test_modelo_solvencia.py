"""Tests del entrenamiento y predicción de solvencia."""

import json

import pandas as pd

from src.solvencia.entrenar import (
    entrenar_modelo,
)
from src.solvencia.predecir import (
    predecir_probabilidad,
)


def crear_datos_prueba():
    clientes = pd.DataFrame([
        {
            "id_cliente": "CLI-0000001",
            "edad": 40,
            "ccaa": "madrid",
            "tamano_hogar": 2,
            "situacion_laboral": "empleado",
            "antiguedad_laboral_anios": 12,
            "ingresos_mensuales_hogar_eur": 2800.0,
            "gastos_fijos_mensuales_eur": 1400.0,
            "deuda_total_eur": 5000.0,
            "patrimonio_eur": 80000.0,
            "en_fichero_morosidad": False,
        },
        {
            "id_cliente": "CLI-0000002",
            "edad": 35,
            "ccaa": "galicia",
            "tamano_hogar": 1,
            "situacion_laboral": "desempleado",
            "antiguedad_laboral_anios": 0,
            "ingresos_mensuales_hogar_eur": 900.0,
            "gastos_fijos_mensuales_eur": 750.0,
            "deuda_total_eur": 18000.0,
            "patrimonio_eur": None,
            "en_fichero_morosidad": True,
        },
    ])

    fechas = [
        "2020-01-01",
        "2021-01-01",
        "2022-01-01",
        "2023-01-01",
        "2025-02-01",
        "2025-06-01",
        "2026-01-01",
        "2026-06-01",
    ]

    finales = [
        "2020-04-01",
        "2021-04-01",
        "2022-04-01",
        "2023-04-01",
        "2025-05-01",
        "2025-09-01",
        "2026-04-01",
        "2026-09-01",
    ]

    encargos = pd.DataFrame({
        "id_cliente": [
            "CLI-0000001",
            "CLI-0000002",
            "CLI-0000001",
            "CLI-0000002",
            "CLI-0000001",
            "CLI-0000002",
            "CLI-0000001",
            "CLI-0000002",
        ],
        "fecha_encargo": fechas,
        "fecha_fin_pago": finales,
        "tipo_servicio": [
            "contrato",
            "litigio",
            "asesoria",
            "contrato",
            "litigio",
            "asesoria",
            "contrato",
            "litigio",
        ],
        "materia": [
            "civil",
            "laboral",
            "civil",
            "mercantil",
            "laboral",
            "familia",
            "civil",
            "laboral",
        ],
        "honorarios_eur": [
            600.0,
            1800.0,
            300.0,
            1200.0,
            1500.0,
            450.0,
            900.0,
            2100.0,
        ],
        "numero_cuotas": [
            3,
            6,
            1,
            6,
            6,
            3,
            3,
            6,
        ],
        "cuota_mensual_eur": [
            200.0,
            300.0,
            300.0,
            200.0,
            250.0,
            150.0,
            300.0,
            350.0,
        ],
        "pago_completado": [
            True,
            False,
            True,
            False,
            True,
            False,
            True,
            False,
        ],
    })

    return clientes, encargos


def test_entrenamiento_genera_artefactos(
    tmp_path,
):
    clientes, encargos = crear_datos_prueba()

    ruta_modelo = (
        tmp_path
        / "modelo.joblib"
    )

    ruta_metricas = (
        tmp_path
        / "metricas.json"
    )

    metricas = entrenar_modelo(
        clientes=clientes,
        encargos=encargos,
        ruta_modelo=ruta_modelo,
        ruta_metricas=ruta_metricas,
    )

    assert ruta_modelo.exists()
    assert ruta_metricas.exists()

    assert metricas["n_train"] == 4
    assert metricas["n_test"] == 4

    guardadas = json.loads(
        ruta_metricas.read_text(
            encoding="utf-8"
        )
    )

    assert guardadas["version_modelo"] == (
        "solvencia-base-v1"
    )


def test_prediccion_devuelve_probabilidad(
    tmp_path,
):
    clientes, encargos = crear_datos_prueba()

    ruta_modelo = (
        tmp_path
        / "modelo.joblib"
    )

    ruta_metricas = (
        tmp_path
        / "metricas.json"
    )

    entrenar_modelo(
        clientes=clientes,
        encargos=encargos,
        ruta_modelo=ruta_modelo,
        ruta_metricas=ruta_metricas,
    )

    cliente = (
        clientes.iloc[0]
        .to_dict()
    )

    encargo = {
        "id_cliente": cliente["id_cliente"],
        "fecha_encargo": "2026-10-01",
        "tipo_servicio": "contrato",
        "materia": "civil",
        "honorarios_eur": 1200.0,
        "numero_cuotas": 6,
    }

    probabilidad = predecir_probabilidad(
        cliente,
        encargo,
        ruta_modelo=ruta_modelo,
    )

    assert isinstance(
        probabilidad,
        float,
    )

    assert 0 <= probabilidad <= 1