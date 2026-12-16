"""Tests de las features de solvencia."""

import pandas as pd

from src.solvencia.features import (
    COLUMNAS_MODELO,
    construir_features,
)


def test_construye_las_features_esperadas():
    clientes = pd.DataFrame([{
        "id_cliente": "CLI-0000001",
        "edad": 40,
        "ccaa": "madrid",
        "tamano_hogar": 2,
        "situacion_laboral": "empleado",
        "antiguedad_laboral_anios": 12,
        "ingresos_mensuales_hogar_eur": 2000.0,
        "gastos_fijos_mensuales_eur": 1000.0,
        "deuda_total_eur": 12000.0,
        "patrimonio_eur": 50000.0,
        "en_fichero_morosidad": False,
    }])

    encargos = pd.DataFrame([{
        "id_cliente": "CLI-0000001",
        "fecha_encargo": "2026-01-01",
        "tipo_servicio": "contrato",
        "materia": "civil",
        "honorarios_eur": 1200.0,
        "numero_cuotas": 6,
        "cuota_mensual_eur": 200.0,
    }])

    features = construir_features(
        clientes,
        encargos,
    )

    assert list(features.columns) == COLUMNAS_MODELO
    assert len(features) == 1

    assert features.loc[
        0,
        "renta_disponible",
    ] == 1000.0

    assert features.loc[
        0,
        "ingresos_por_persona",
    ] == 1000.0

    assert features.loc[
        0,
        "ratio_gastos",
    ] == 0.5

    assert features.loc[
        0,
        "ratio_deuda",
    ] == 0.5

    assert features.loc[
        0,
        "ratio_cuota",
    ] == 0.1


def test_no_expone_variables_latentes():
    clientes = pd.DataFrame([{
        "id_cliente": "CLI-0000001",
        "edad": 40,
        "ccaa": "madrid",
        "tamano_hogar": 2,
        "situacion_laboral": "empleado",
        "antiguedad_laboral_anios": 12,
        "ingresos_mensuales_hogar_eur": 2000.0,
        "gastos_fijos_mensuales_eur": 1000.0,
        "deuda_total_eur": 12000.0,
        "patrimonio_eur": None,
        "en_fichero_morosidad": False,
        "estabilidad_financiera": 2.0,
        "fiabilidad_pago": 1.5,
    }])

    encargos = pd.DataFrame([{
        "id_cliente": "CLI-0000001",
        "fecha_encargo": "2026-01-01",
        "tipo_servicio": "contrato",
        "materia": "civil",
        "honorarios_eur": 1200.0,
        "numero_cuotas": 6,
        "cuota_mensual_eur": 200.0,
    }])

    features = construir_features(
        clientes,
        encargos,
    )

    assert "estabilidad_financiera" not in features
    assert "fiabilidad_pago" not in features

    assert features.loc[
        0,
        "patrimonio_desconocido",
    ] == 1