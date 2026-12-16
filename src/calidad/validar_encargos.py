"""Reglas de calidad de la tabla encargos."""

from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

from src.calidad.validar_abogados import (
    ESPECIALIDADES_VALIDAS,
)


COLUMNAS = [
    "id_encargo",
    "id_cliente",
    "id_abogado",
    "fecha_encargo",
    "tipo_servicio",
    "materia",
    "cuantia_estimada_eur",
    "honorarios_eur",
    "numero_cuotas",
    "cuota_mensual_eur",
    "fecha_fin_pago",
    "pago_completado",
]

SERVICIOS_VALIDOS = {
    "litigio",
    "asesoria",
    "contrato",
}

CUOTAS_VALIDAS = {
    1,
    3,
    6,
    12,
}


def calcular_cuota_esperada(
    honorarios: float,
    numero_cuotas: int,
) -> float:
    """Calcula la cuota con redondeo monetario."""

    cuota = (
        Decimal(str(honorarios))
        / Decimal(int(numero_cuotas))
    )

    return float(
        cuota.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


def validar(
    df: pd.DataFrame,
    clientes: pd.DataFrame,
    abogados: pd.DataFrame,
    params: dict,
) -> pd.DataFrame:
    """Comprueba que los encargos cumplen el contrato."""

    # Primero comprobamos que la tabla tiene exactamente las columnas del contrato.
    # Así detectamos campos que faltan o columnas extra antes de validar valores.
    if list(df.columns) != COLUMNAS:
        raise ValueError(
            f"Columnas distintas al contrato: "
            f"{list(df.columns)}"
        )

    if (
        df["id_encargo"].isna().any()
        or df["id_encargo"].duplicated().any()
    ):
        raise ValueError(
            "id_encargo tiene nulos o duplicados"
        )

    if not df["id_encargo"].str.fullmatch(
        r"ENC-\d{8}"
    ).all():
        raise ValueError(
            "id_encargo no sigue "
            "el formato ENC-NNNNNNNN"
        )

    # Estas son las dos únicas columnas que aceptan nulos.
    columnas_obligatorias = [
        columna
        for columna in COLUMNAS
        if columna
        not in {
            "cuantia_estimada_eur",
            "pago_completado",
        }
    ]

    if df[columnas_obligatorias].isna().any().any():
        raise ValueError(
            "Hay nulos en columnas obligatorias"
        )

    if not df["id_cliente"].isin(
        clientes["id_cliente"]
    ).all():
        raise ValueError(
            "Hay id_cliente que no existen"
        )

    if not df["id_abogado"].isin(
        abogados["id_abogado"]
    ).all():
        raise ValueError(
            "Hay id_abogado que no existen"
        )

    if not df["tipo_servicio"].isin(
        SERVICIOS_VALIDOS
    ).all():
        raise ValueError(
            "tipo_servicio contiene valores no válidos"
        )

    if not df["materia"].isin(
        ESPECIALIDADES_VALIDAS
    ).all():
        raise ValueError(
            "materia contiene valores no válidos"
        )

    if not df["numero_cuotas"].isin(
        CUOTAS_VALIDAS
    ).all():
        raise ValueError(
            "numero_cuotas contiene valores no válidos"
        )

    # Solo algunos litigios deben tener una cuantía asociada.
    necesita_cuantia = (
        (df["tipo_servicio"] == "litigio")
        & ~df["materia"].isin(
            {"penal", "familia"}
        )
    )

    if df.loc[
        necesita_cuantia,
        "cuantia_estimada_eur",
    ].isna().any():
        raise ValueError(
            "Falta cuantía en un litigio "
            "que debe tenerla"
        )

    if df.loc[
        ~necesita_cuantia,
        "cuantia_estimada_eur",
    ].notna().any():
        raise ValueError(
            "Hay cuantía en un encargo "
            "que no debe tenerla"
        )

    if (
        df["cuantia_estimada_eur"]
        .dropna()
        .lt(0)
        .any()
    ):
        raise ValueError(
            "Hay cuantías negativas"
        )

    es_asesoria = (
        df["tipo_servicio"] == "asesoria"
    )

    es_contrato = (
        df["tipo_servicio"] == "contrato"
    )

    es_litigio = (
        df["tipo_servicio"] == "litigio"
    )

    if not df.loc[
        es_asesoria,
        "honorarios_eur",
    ].between(150, 600).all():
        raise ValueError(
            "Honorarios de asesoría "
            "fuera de 150-600"
        )

    if not df.loc[
        es_contrato,
        "honorarios_eur",
    ].between(300, 1500).all():
        raise ValueError(
            "Honorarios de contrato "
            "fuera de 300-1500"
        )

    if not df.loc[
        es_litigio,
        "honorarios_eur",
    ].between(800, 15000).all():
        raise ValueError(
            "Honorarios de litigio "
            "fuera de 800-15000"
        )

    cuota_esperada = pd.Series(
        [
            calcular_cuota_esperada(
                honorarios,
                cuotas,
            )
            for honorarios, cuotas in zip(
                df["honorarios_eur"],
                df["numero_cuotas"],
            )
        ],
        index=df.index,
    )

    if not np.allclose(
        df["cuota_mensual_eur"],
        cuota_esperada,
        atol=0.001,
        rtol=0,
    ):
        raise ValueError(
            "cuota_mensual_eur no coincide "
            "con honorarios / cuotas"
        )

    # Añadimos las fechas de alta de clientes y abogados a cada encargo.
    # Así comprobamos que nadie reciba un encargo antes de estar dado de alta.
    comprobacion = df.merge(
        clientes[
            [
                "id_cliente",
                "fecha_alta",
            ]
        ],
        on="id_cliente",
        validate="many_to_one",
    )

    comprobacion = comprobacion.merge(
        abogados[
            [
                "id_abogado",
                "fecha_alta_despacho",
            ]
        ],
        on="id_abogado",
        validate="many_to_one",
    )

    columnas_fecha = [
        "fecha_encargo",
        "fecha_fin_pago",
        "fecha_alta",
        "fecha_alta_despacho",
    ]

    for columna in columnas_fecha:
        comprobacion[columna] = pd.to_datetime(
            comprobacion[columna]
        )

    if (
        comprobacion["fecha_encargo"]
        < comprobacion["fecha_alta"]
    ).any():
        raise ValueError(
            "Hay encargos anteriores "
            "al alta del cliente"
        )

    if (
        comprobacion["fecha_encargo"]
        < comprobacion["fecha_alta_despacho"]
    ).any():
        raise ValueError(
            "Hay encargos anteriores "
            "al alta del abogado"
        )

    fecha_referencia = pd.Timestamp(
        params["fecha_referencia"]
    )

    if (
        comprobacion["fecha_encargo"]
        > fecha_referencia
    ).any():
        raise ValueError(
            "Hay encargos posteriores "
            "a la fecha de referencia"
        )

    limite_litigio = (
        fecha_referencia
        - pd.Timedelta(days=60)
    )

    litigios = (
        comprobacion["tipo_servicio"]
        == "litigio"
    )

    if (
        comprobacion.loc[
            litigios,
            "fecha_encargo",
        ]
        > limite_litigio
    ).any():
        raise ValueError(
            "Hay litigios demasiado próximos "
            "a la fecha de referencia"
        )

    fecha_fin_esperada = pd.Series(
        [
            fecha
            + pd.DateOffset(
                months=int(cuotas)
            )
            for fecha, cuotas in zip(
                comprobacion["fecha_encargo"],
                comprobacion["numero_cuotas"],
            )
        ]
    )

    fecha_fin_real = (
        comprobacion["fecha_fin_pago"]
        .reset_index(drop=True)
    )

    if not (
        fecha_fin_real == fecha_fin_esperada
    ).all():
        raise ValueError(
            "fecha_fin_pago no coincide "
            "con fecha_encargo + cuotas"
        )

    # Separamos pagos abiertos y cerrados usando la fecha de referencia.
    # Los abiertos no tienen target y los cerrados sí deben tenerlo.
    pendientes = (
        comprobacion["fecha_fin_pago"]
        > fecha_referencia
    )

    if comprobacion.loc[
        pendientes,
        "pago_completado",
    ].notna().any():
        raise ValueError(
            "Un pago pendiente no puede tener target"
        )

    if comprobacion.loc[
        ~pendientes,
        "pago_completado",
    ].isna().any():
        raise ValueError(
            "Un pago cerrado debe tener target"
        )

    tipo_target = str(
        df["pago_completado"].dtype
    )

    if tipo_target not in {"bool", "boolean"}:
        raise ValueError(
            "pago_completado debe ser booleano"
        )

    cerrados = comprobacion.loc[
        ~pendientes,
        "pago_completado",
    ]

    # Con pocos datos la tasa puede variar demasiado.
    if len(cerrados) >= 100:
        tasa_pago = float(
            cerrados.astype(float).mean()
        )

        tasa_objetivo = params[
            "tasa_objetivo_pago"
        ]

        if abs(
            tasa_pago - tasa_objetivo
        ) > 0.05:
            raise ValueError(
                f"Tasa de pago {tasa_pago:.3f} "
                f"alejada del objetivo "
                f"{tasa_objetivo:.3f}"
            )

    print(
        "✔ encargos cumple el contrato de datos"
    )

    return df