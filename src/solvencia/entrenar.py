"""Entrenamiento reproducible del modelo base de solvencia."""

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler,
)

from src.solvencia.datos import (
    cargar_clientes_y_encargos,
)
from src.solvencia.features import (
    COLUMNAS_CATEGORICAS,
    COLUMNAS_MODELO,
    COLUMNAS_NUMERICAS,
    construir_features,
)


RAIZ = Path(__file__).resolve().parents[2]

RUTA_MODELO = (
    RAIZ
    / "models"
    / "modelo_solvencia.joblib"
)

RUTA_METRICAS = (
    RAIZ
    / "models"
    / "metricas_solvencia.json"
)

FECHA_CORTE = pd.Timestamp("2025-01-01")
VERSION_MODELO = "solvencia-base-v1"


def crear_pipeline_base() -> Pipeline:
    """Crea el preprocesamiento y el modelo base."""

    transformador_numerico = Pipeline([
        (
            "imputacion",
            SimpleImputer(strategy="median"),
        ),
        (
            "escalado",
            StandardScaler(),
        ),
    ])

    transformador_categorico = Pipeline([
        (
            "imputacion",
            SimpleImputer(
                strategy="most_frequent"
            ),
        ),
        (
            "one_hot",
            OneHotEncoder(
                handle_unknown="ignore"
            ),
        ),
    ])

    preprocesado = ColumnTransformer([
        (
            "numericas",
            transformador_numerico,
            COLUMNAS_NUMERICAS,
        ),
        (
            "categoricas",
            transformador_categorico,
            COLUMNAS_CATEGORICAS,
        ),
    ])

    return Pipeline([
        (
            "preprocesado",
            preprocesado,
        ),
        (
            "modelo",
            LogisticRegression(
                max_iter=1000,
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ])


def separar_temporalmente(
    clientes: pd.DataFrame,
    encargos: pd.DataFrame,
):
    """Separa entrenamiento y prueba sin mezclar periodos."""

    encargos = encargos.reset_index(drop=True).copy()

    features = construir_features(
        clientes,
        encargos,
    )

    fecha_encargo = pd.to_datetime(
        encargos["fecha_encargo"]
    )

    fecha_fin_pago = pd.to_datetime(
        encargos["fecha_fin_pago"]
    )

    target = encargos[
        "pago_completado"
    ].astype("boolean")

    resueltos = target.notna()

    mascara_train = (
        resueltos
        & (fecha_encargo < FECHA_CORTE)
        & (fecha_fin_pago < FECHA_CORTE)
    )

    mascara_test = (
        resueltos
        & (fecha_encargo >= FECHA_CORTE)
    )

    if not mascara_train.any():
        raise ValueError(
            "No hay encargos para entrenamiento"
        )

    if not mascara_test.any():
        raise ValueError(
            "No hay encargos para evaluación"
        )

    X_train = features.loc[
        mascara_train,
        COLUMNAS_MODELO,
    ]

    X_test = features.loc[
        mascara_test,
        COLUMNAS_MODELO,
    ]

    y_train = (
        target.loc[mascara_train]
        .astype(int)
    )

    y_test = (
        target.loc[mascara_test]
        .astype(int)
    )

    if y_train.nunique() < 2:
        raise ValueError(
            "El entrenamiento necesita las dos clases"
        )

    return X_train, X_test, y_train, y_test


def calcular_metricas(
    y_real: pd.Series,
    predicciones,
    probabilidades,
) -> dict:
    """Calcula métricas básicas del modelo base."""

    roc_auc = None

    if y_real.nunique() == 2:
        roc_auc = float(
            roc_auc_score(
                y_real,
                probabilidades,
            )
        )

    return {
        "accuracy": float(
            accuracy_score(
                y_real,
                predicciones,
            )
        ),
        "precision": float(
            precision_score(
                y_real,
                predicciones,
                zero_division=0,
            )
        ),
        "recall": float(
            recall_score(
                y_real,
                predicciones,
                zero_division=0,
            )
        ),
        "f1": float(
            f1_score(
                y_real,
                predicciones,
                zero_division=0,
            )
        ),
        "roc_auc": roc_auc,
        "brier": float(
            brier_score_loss(
                y_real,
                probabilidades,
            )
        ),
    }


def entrenar_modelo(
    clientes: pd.DataFrame | None = None,
    encargos: pd.DataFrame | None = None,
    ruta_modelo: Path = RUTA_MODELO,
    ruta_metricas: Path = RUTA_METRICAS,
) -> dict:
    """Entrena el pipeline y guarda el modelo y sus métricas."""

    if clientes is None or encargos is None:
        clientes, encargos = (
            cargar_clientes_y_encargos()
        )

    X_train, X_test, y_train, y_test = (
        separar_temporalmente(
            clientes,
            encargos,
        )
    )

    pipeline = crear_pipeline_base()

    pipeline.fit(
        X_train,
        y_train,
    )

    predicciones = pipeline.predict(X_test)

    probabilidades = pipeline.predict_proba(
        X_test
    )[:, 1]

    metricas_modelo = calcular_metricas(
        y_test,
        predicciones,
        probabilidades,
    )

    metricas = {
        "version_modelo": VERSION_MODELO,
        "tipo_modelo": "regresion_logistica_base",
        "fecha_corte": FECHA_CORTE.date().isoformat(),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        **metricas_modelo,
    }

    artefacto = {
        "pipeline": pipeline,
        "version_modelo": VERSION_MODELO,
        "columnas_modelo": COLUMNAS_MODELO,
        "fecha_corte": FECHA_CORTE.date().isoformat(),
    }

    ruta_modelo = Path(ruta_modelo)
    ruta_metricas = Path(ruta_metricas)

    ruta_modelo.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    ruta_metricas.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        artefacto,
        ruta_modelo,
    )

    ruta_metricas.write_text(
        json.dumps(
            metricas,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    return metricas


def main() -> None:
    """Ejecuta el entrenamiento desde la terminal."""

    metricas = entrenar_modelo()

    print("Modelo de solvencia entrenado")
    print(
        json.dumps(
            metricas,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()