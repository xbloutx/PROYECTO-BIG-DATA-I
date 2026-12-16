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
