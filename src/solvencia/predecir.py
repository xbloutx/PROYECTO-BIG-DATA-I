"""Predicción de la probabilidad de pago de un encargo."""

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import joblib
import pandas as pd

from src.solvencia.features import (
    construir_features,
)


RAIZ = Path(__file__).resolve().parents[2]

RUTA_MODELO = (
    RAIZ
    / "models"
    / "modelo_solvencia.joblib"
)


def calcular_cuota(
    honorarios: float,
    numero_cuotas: int,
) -> float:
    """Calcula la cuota con redondeo monetario."""

    cuota = (
        Decimal(str(honorarios))
        / Decimal(numero_cuotas)
    )

    return float(
        cuota.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


def validar_encargo(encargo: dict) -> None:
    """Comprueba los campos recibidos por la predicción."""

    campos = {
        "id_cliente",
        "fecha_encargo",
        "tipo_servicio",
        "materia",
        "honorarios_eur",
        "numero_cuotas",
    }

    faltantes = sorted(
        campos - set(encargo)
    )

    if faltantes:
        raise ValueError(
            f"Faltan campos del encargo: {faltantes}"
        )

    if encargo["numero_cuotas"] not in {
        1,
        3,
        6,
        12,
    }:
        raise ValueError(
            "numero_cuotas debe ser 1, 3, 6 o 12"
        )

    if encargo["honorarios_eur"] <= 0:
        raise ValueError(
            "honorarios_eur debe ser mayor que cero"
        )


def cargar_artefacto(
    ruta_modelo: Path = RUTA_MODELO,
) -> dict:
    """Carga el pipeline guardado durante el entrenamiento."""

    ruta_modelo = Path(ruta_modelo)

    if not ruta_modelo.exists():
        raise FileNotFoundError(
            "No existe el modelo. Ejecuta primero "
            "python -m src.solvencia.entrenar"
        )

    artefacto = joblib.load(ruta_modelo)

    if "pipeline" not in artefacto:
        raise ValueError(
            "El artefacto no contiene un pipeline válido"
        )

    return artefacto


def predecir_probabilidad(
    cliente: dict,
    encargo: dict,
    ruta_modelo: Path = RUTA_MODELO,
) -> float:
    """Devuelve la probabilidad de completar el pago."""

    validar_encargo(encargo)

    if cliente.get("id_cliente") != encargo["id_cliente"]:
        raise ValueError(
            "El cliente no coincide con el encargo"
        )

    encargo_modelo = encargo.copy()

    encargo_modelo["cuota_mensual_eur"] = (
        calcular_cuota(
            encargo["honorarios_eur"],
            encargo["numero_cuotas"],
        )
    )

    clientes = pd.DataFrame([
        cliente,
    ])

    encargos = pd.DataFrame([
        encargo_modelo,
    ])

    features = construir_features(
        clientes,
        encargos,
    )

    artefacto = cargar_artefacto(
        ruta_modelo
    )

    probabilidad = artefacto[
        "pipeline"
    ].predict_proba(features)[0, 1]

    return float(probabilidad)