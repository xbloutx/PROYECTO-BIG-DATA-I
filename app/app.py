import json
import os
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from flask import Flask, render_template, request
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

app = Flask(__name__)

DB_URL = (
    f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
    f"@{os.environ.get('DB_HOST', 'db')}:{os.environ.get('DB_PORT', '5432')}/{os.environ['POSTGRES_DB']}"
)
engine = create_engine(DB_URL, pool_pre_ping=True)
DEMO_DIR = Path(__file__).with_name("demo")
SOLVENCIA_EJEMPLO = {
    "1": (0.32, "no_solvente"),
    "3": (0.57, "riesgo"),
    "6": (0.78, "solvente"),
    "12": (0.86, "solvente"),
}


def ficha_ejemplo():
    with (DEMO_DIR / "cliente.json").open(encoding="utf-8") as archivo:
        return json.load(archivo)


@app.route("/")
def index():
    try:
        with engine.connect() as conn:
            tablas = conn.execute(text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )).scalars().all()
    except OperationalError:
        app.logger.warning("PostgreSQL no está disponible para listar las tablas del inicio.")
        tablas = None
    return render_template("index.html", tablas=tablas)


@app.get("/clientes")
def clientes():
    ejemplo = ficha_ejemplo()
    id_ejemplo = ejemplo["cliente"]["id_cliente"]
    id_cliente = request.args.get("id_cliente", "").strip().upper()
    return render_template(
        "clientes.html",
        id_cliente=id_cliente,
        id_ejemplo=id_ejemplo,
        ficha=ejemplo if id_cliente == id_ejemplo else None,
    )


@app.route("/solvencia", methods=["GET", "POST"])
def solvencia():
    ficha = ficha_ejemplo()
    id_cliente = ficha["cliente"]["id_cliente"]
    honorarios = Decimal(str(ficha["encargos"][0]["honorarios_eur"]))
    numero_cuotas = request.form.get("numero_cuotas", "") if request.method == "POST" else "6"
    resultado = None
    error = None

    if request.method == "POST":
        if numero_cuotas not in SOLVENCIA_EJEMPLO:
            error = "Selecciona 1, 3, 6 o 12 cuotas."
        else:
            probabilidad, categoria = SOLVENCIA_EJEMPLO[numero_cuotas]
            cuota = (honorarios / int(numero_cuotas)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            resultado = {
                "id_cliente": id_cliente,
                "probabilidad_pago_completo": probabilidad,
                "categoria": categoria,
                "cuota_mensual_eur": cuota,
                "version_modelo": "demo-solvencia-v1",
            }

    return render_template(
        "solvencia.html",
        id_cliente=id_cliente,
        honorarios=honorarios,
        opciones=SOLVENCIA_EJEMPLO,
        numero_cuotas=numero_cuotas,
        resultado=resultado,
        error=error,
    ), 400 if error else 200


@app.route("/casos", methods=["GET", "POST"])
def casos():
    with (DEMO_DIR / "prediccion_caso.json").open(encoding="utf-8") as archivo:
        ejemplo = json.load(archivo)

    id_ejemplo = ejemplo["id_encargo"]
    datos = request.form if request.method == "POST" else request.args
    id_encargo = datos.get("id_encargo", id_ejemplo if request.method == "GET" else "").strip().upper()
    resultado = None
    error = None
    if request.method == "POST":
        if not id_encargo:
            error = "Introduce el identificador de un encargo."
        elif id_encargo != id_ejemplo:
            error = "No hay un caso de ejemplo para ese encargo."
        else:
            resultado = ejemplo

    return render_template(
        "casos.html", id_ejemplo=id_ejemplo, id_encargo=id_encargo, resultado=resultado, error=error,
    ), 400 if error else 200


@app.route("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
