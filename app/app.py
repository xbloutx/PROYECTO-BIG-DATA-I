import json
import os
from pathlib import Path

from flask import Flask, render_template, request
from sqlalchemy import create_engine, text

app = Flask(__name__)

DB_URL = (
    f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
    f"@{os.environ.get('DB_HOST', 'db')}:{os.environ.get('DB_PORT', '5432')}/{os.environ['POSTGRES_DB']}"
)
engine = create_engine(DB_URL, pool_pre_ping=True)
DEMO_DIR = Path(__file__).with_name("demo")


@app.route("/")
def index():
    with engine.connect() as conn:
        tablas = conn.execute(text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_name"
        )).scalars().all()
    return render_template("index.html", tablas=tablas)


@app.get("/clientes")
def clientes():
    with (DEMO_DIR / "cliente.json").open(encoding="utf-8") as archivo:
        ejemplo = json.load(archivo)

    id_ejemplo = ejemplo["cliente"]["id_cliente"]
    id_cliente = request.args.get("id_cliente", "").strip().upper()
    return render_template(
        "clientes.html",
        id_cliente=id_cliente,
        id_ejemplo=id_ejemplo,
        ficha=ejemplo if id_cliente == id_ejemplo else None,
    )


@app.route("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
