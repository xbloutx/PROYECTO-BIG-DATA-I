"""Tests de las variables utilizadas por el modelo de solvencia."""

import pandas as pd

from src.solvencia.features import (
    COLUMNAS_MODELO,
    construir_features,
)


def test_construye_las_features_esperadas():
    """Comprueba que se calculan correctamente las variables derivadas."""

    # Creamos un cliente sencillo con valores fáciles de comprobar.
    # De esta manera podemos calcular manualmente los ratios esperados.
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

    # El encargo contiene las condiciones económicas conocidas
    # cuando se solicita la predicción de solvencia.
    encargos = pd.DataFrame([{
        "id_cliente": "CLI-0000001",
        "fecha_encargo": "2026-01-01",
        "tipo_servicio": "contrato",
        "materia": "civil",
        "honorarios_eur": 1200.0,
        "numero_cuotas": 6,
        "cuota_mensual_eur": 200.0,
    }])

    # Aplicamos la misma función que se utilizará posteriormente
    # durante el entrenamiento y la predicción.
    features = construir_features(
        clientes,
        encargos,
    )

    # Comprobamos que se devuelve exactamente el contrato de features
    # definido para el modelo y que no se ha perdido ninguna fila.
    assert list(features.columns) == COLUMNAS_MODELO
    assert len(features) == 1

    # Con 2000 euros de ingresos y 1000 euros de gastos,
    # la renta disponible debe ser exactamente de 1000 euros.
    assert features.loc[
        0,
        "renta_disponible",
    ] == 1000.0

    # El hogar tiene dos personas, por lo que corresponde
    # un ingreso mensual de 1000 euros por persona.
    assert features.loc[
        0,
        "ingresos_por_persona",
    ] == 1000.0

    # Los gastos representan la mitad de los ingresos.
    assert features.loc[
        0,
        "ratio_gastos",
    ] == 0.5

    # La deuda de 12000 euros equivale a la mitad
    # de los ingresos anuales del hogar.
    assert features.loc[
        0,
        "ratio_deuda",
    ] == 0.5

    # La cuota mensual representa un 10 % de los ingresos mensuales.
    assert features.loc[
        0,
        "ratio_cuota",
    ] == 0.1


def test_no_expone_variables_latentes():
    """Comprueba que las variables ocultas no llegan al modelo."""

    # Añadimos intencionadamente dos variables latentes al cliente.
    # Aunque estén presentes en la entrada, la función no debe
    # devolverlas porque el modelo no puede conocerlas.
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

    # Estas variables se utilizaron para generar los datos sintéticos,
    # pero incluirlas en el modelo provocaría una fuga de información.
    assert "estabilidad_financiera" not in features
    assert "fiabilidad_pago" not in features

    # También comprobamos que un patrimonio nulo se representa
    # mediante una variable indicadora antes de realizar la imputación.
    assert features.loc[
        0,
        "patrimonio_desconocido",
    ] == 1