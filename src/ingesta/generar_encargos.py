"""Generador sintético de la tabla encargos.

Uso:
    python -m src.ingesta.generar_encargos
    python -m src.ingesta.generar_encargos --db
"""

import argparse
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.calidad.validar_encargos import validar
from src.ingesta.generar_clientes import _elegir, cargar_en_postgres


RAIZ = Path(__file__).resolve().parents[2]
PARAMS = Path(__file__).with_name("parametros.yaml")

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


def redondear_euros(valor: float) -> float:
    """Redondea un importe a dos decimales."""

    return float(
        Decimal(str(valor)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


def calcular_cuota(honorarios: float, numero_cuotas: int) -> float:
    """Divide los honorarios usando un redondeo monetario."""

    cuota = Decimal(str(honorarios)) / Decimal(numero_cuotas)

    return float(
        cuota.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


def elegir_abogado(
    rng: np.random.Generator,
    abogados: pd.DataFrame,
    fecha_encargo: pd.Timestamp,
    materia: str,
    ccaa_cliente: str,
    params: dict,
) -> str:
    """Elige un abogado disponible para la fecha del encargo."""

    disponibles = abogados[
        abogados["fecha_alta_despacho"] <= fecha_encargo
    ]

    if disponibles.empty:
        raise ValueError(
            f"No hay abogados disponibles en {fecha_encargo.date()}"
        )

    exigir_especialidad = (
        rng.random() < params["prob_especialidad_encargo"]
    )

    exigir_ccaa = (
        rng.random() < params["prob_misma_ccaa_encargo"]
    )

    candidatos = disponibles

    if exigir_especialidad:
        candidatos = candidatos[
            candidatos["especialidad"] == materia
        ]

    if exigir_ccaa:
        candidatos = candidatos[
            candidatos["ccaa"] == ccaa_cliente
        ]

    # Si no queda ninguno, primero quitamos la condición de CCAA.
    if candidatos.empty and exigir_ccaa:
        candidatos = disponibles

        if exigir_especialidad:
            candidatos = candidatos[
                candidatos["especialidad"] == materia
            ]

    # Si sigue sin haber candidatos, aceptamos cualquier disponible.
    if candidatos.empty:
        candidatos = disponibles

    posicion = int(rng.integers(0, len(candidatos)))

    return str(
        candidatos.iloc[posicion]["id_abogado"]
    )


def elegir_numero_cuotas(
    rng: np.random.Generator,
    honorarios: float,
    ingresos_mensuales: float,
) -> int:
    """Da más peso a los plazos largos cuando el encargo es caro."""

    ratio = honorarios / max(float(ingresos_mensuales), 1.0)

    opciones = np.array([1, 3, 6, 12])

    if ratio <= 0.25:
        pesos = [0.65, 0.25, 0.08, 0.02]
    elif ratio <= 0.50:
        pesos = [0.35, 0.40, 0.20, 0.05]
    elif ratio <= 1.00:
        pesos = [0.15, 0.30, 0.35, 0.20]
    else:
        pesos = [0.05, 0.15, 0.35, 0.45]

    return int(
        rng.choice(opciones, p=pesos)
    )


def crear_encargo(
    rng: np.random.Generator,
    cliente: pd.Series,
    abogados: pd.DataFrame,
    params: dict,
) -> dict:
    """Genera los datos observables de un encargo."""

    fecha_referencia = pd.Timestamp(
        params["fecha_referencia"]
    )

    # Reservamos 60 días antes de la fecha de referencia para los litigios.
    # Así evitamos crear casos que todavía no tendrían tiempo de desarrollarse.
    limite_litigio = (
        fecha_referencia - pd.Timedelta("60 days")
    )

    fecha_alta_cliente = pd.Timestamp(
        cliente["fecha_alta"]
    )

    # Trabajamos con una copia de los pesos del YAML para poder ajustarlos.
    # De esta forma no modificamos la configuración general para otros clientes.
    pesos_servicio = dict(
        params["peso_tipo_servicio"]
    )

    # Los clientes muy recientes no pueden tener un litigio.
    if fecha_alta_cliente > limite_litigio:
        pesos_servicio["litigio"] = 0

    tipo_servicio = str(
        _elegir(rng, pesos_servicio, 1)[0]
    )

    if tipo_servicio == "litigio":
        fecha_maxima = limite_litigio
    else:
        fecha_maxima = fecha_referencia

    dias_disponibles = (
        fecha_maxima - fecha_alta_cliente
    ).days

    dias_aleatorios = int(
        rng.integers(0, dias_disponibles + 1)
    )

    fecha_encargo = (
        fecha_alta_cliente
        + pd.to_timedelta(
            dias_aleatorios,
            unit="D",
        )
    )

    materia = str(
        _elegir(
            rng,
            params["peso_materia"],
            1,
        )[0]
    )

    cuantia = np.nan

    # Penal y familia no tienen cuantía estimada.
    if (
        tipo_servicio == "litigio"
        and materia not in {"penal", "familia"}
    ):
        mediana = params["mediana_cuantia_eur"][materia]

        cuantia = rng.lognormal(
            np.log(mediana),
            params["sigma_log_cuantia"],
        )

        cuantia = redondear_euros(cuantia)

    if tipo_servicio == "asesoria":
        honorarios = rng.uniform(150, 600)

    elif tipo_servicio == "contrato":
        honorarios = rng.uniform(300, 1500)

    else:
        base = params[
            "base_honorarios_litigio_eur"
        ][materia]

        if np.isnan(cuantia):
            parte_variable = 0
        else:
            parte_variable = 0.05 * cuantia

        honorarios = np.clip(
            base + parte_variable,
            800,
            15000,
        )

    honorarios = redondear_euros(honorarios)

    numero_cuotas = elegir_numero_cuotas(
        rng,
        honorarios,
        cliente["ingresos_mensuales_hogar_eur"],
    )

    cuota_mensual = calcular_cuota(
        honorarios,
        numero_cuotas,
    )

    fecha_fin_pago = (
        fecha_encargo
        + pd.DateOffset(months=numero_cuotas)
    )

    id_abogado = elegir_abogado(
        rng=rng,
        abogados=abogados,
        fecha_encargo=fecha_encargo,
        materia=materia,
        ccaa_cliente=str(cliente["ccaa"]),
        params=params,
    )

    return {
        "id_cliente": cliente["id_cliente"],
        "id_abogado": id_abogado,
        "fecha_encargo": fecha_encargo,
        "tipo_servicio": tipo_servicio,
        "materia": materia,
        "cuantia_estimada_eur": cuantia,
        "honorarios_eur": honorarios,
        "numero_cuotas": numero_cuotas,
        "cuota_mensual_eur": cuota_mensual,
        "fecha_fin_pago": fecha_fin_pago,
    }


def generar_encargos(
    clientes: pd.DataFrame,
    latentes_clientes: pd.DataFrame,
    abogados: pd.DataFrame,
    params: dict,
) -> pd.DataFrame:
    """Genera todos los encargos y su variable objetivo."""

    semilla = (
        params["semilla"]
        + params["desplazamiento_semilla_encargos"]
    )

    rng = np.random.default_rng(semilla)

    abogados = abogados.copy()

    abogados["fecha_alta_despacho"] = pd.to_datetime(
        abogados["fecha_alta_despacho"]
    )

    filas = []

    clientes_ordenados = clientes.sort_values(
        "id_cliente"
    )

    for _, cliente in clientes_ordenados.iterrows():

        # Garantizamos un encargo por cliente y añadimos una cantidad aleatoria.
        # Poisson permite que la mayoría tenga pocos encargos y algunos tengan más.
        cantidad = (
            1
            + int(
                rng.poisson(
                    params["media_encargos_adicionales"]
                )
            )
        )

        for _ in range(cantidad):
            fila = crear_encargo(
                rng=rng,
                cliente=cliente,
                abogados=abogados,
                params=params,
            )

            filas.append(fila)

    encargos = pd.DataFrame(filas)

    # Así los encargos de cada cliente quedan ordenados por fecha.
    encargos = encargos.sort_values(
        ["id_cliente", "fecha_encargo"],
        ignore_index=True,
    )

    encargos.insert(
        0,
        "id_encargo",
        [
            f"ENC-{numero:08d}"
            for numero in range(1, len(encargos) + 1)
        ],
    )

    # Unimos los encargos con los datos latentes únicamente para crear el target.
    # Estas variables se eliminan después y no estarán disponibles para el modelo.
    datos_target = encargos.merge(
        latentes_clientes,
        on="id_cliente",
        how="left",
        validate="many_to_one",
    )

    columnas_latentes = [
        "estabilidad_financiera",
        "fiabilidad_pago",
        "ingresos_reales_mensuales_eur",
        "gastos_reales_mensuales_eur",
        "deuda_real_eur",
    ]

    if datos_target[columnas_latentes].isna().any().any():
        raise ValueError(
            "Faltan datos latentes para algún cliente"
        )

    # El margen real resta gastos y una parte de la deuda a los ingresos reales.
    # Lo usamos solo en la simulación para que el pago dependa de la solvencia.
    margen_real = (
        datos_target["ingresos_reales_mensuales_eur"]
        - datos_target["gastos_reales_mensuales_eur"]
        - 0.02 * datos_target["deuda_real_eur"]
    )

    ratio_real = np.clip(
        margen_real
        / datos_target["cuota_mensual_eur"],
        0.05,
        20,
    )

    # Construimos una puntuación con solvencia, fiabilidad y capacidad de pago.
    # El ruido evita que perfiles parecidos tengan siempre el mismo resultado.
    z = (
        params["intercepto_pago"]
        + datos_target["fiabilidad_pago"]
        + 0.6
        * datos_target["estabilidad_financiera"]
        + 0.8 * np.log(ratio_real)
        + rng.normal(
            0,
            params["ruido_pago"],
            len(datos_target),
        )
    )

    probabilidad_pago = 1 / (
        1 + np.exp(-z)
    )

    resultado_pago = (
        rng.random(len(encargos))
        < probabilidad_pago
    )

    # Usamos el tipo boolean de pandas porque acepta nulos.
    encargos["pago_completado"] = pd.Series(
        resultado_pago,
        dtype="boolean",
    )

    fecha_referencia = pd.Timestamp(
        params["fecha_referencia"]
    )

    # Si el pago aún no ha terminado, dejamos el target como desconocido.
    pagos_pendientes = (
        encargos["fecha_fin_pago"]
        > fecha_referencia
    )

    encargos.loc[
        pagos_pendientes,
        "pago_completado",
    ] = pd.NA

    return encargos[COLUMNAS]


def main() -> None:
    """Ejecuta la generación completa."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--db",
        action="store_true",
        help="cargar también en PostgreSQL",
    )

    args = parser.parse_args()

    params = yaml.safe_load(
        PARAMS.read_text()
    )

    carpeta_raw = RAIZ / "data" / "raw"

    clientes = pd.read_parquet(
        carpeta_raw / "clientes.parquet"
    )

    latentes_clientes = pd.read_parquet(
        carpeta_raw / "latentes_clientes.parquet"
    )

    abogados = pd.read_parquet(
        carpeta_raw / "abogados.parquet"
    )

    encargos = generar_encargos(
        clientes=clientes,
        latentes_clientes=latentes_clientes,
        abogados=abogados,
        params=params,
    )

    validar(
        encargos,
        clientes,
        abogados,
        params,
    )

    encargos.to_parquet(
        carpeta_raw / "encargos.parquet",
        index=False,
    )

    print(
        f"{len(encargos)} encargos "
        "-> data/raw/encargos.parquet"
    )

    if args.db:
        cargar_en_postgres(
            encargos,
            "encargos",
        )

        print(
            "Cargado en PostgreSQL "
            "(tabla encargos)"
        )


if __name__ == "__main__":
    main()