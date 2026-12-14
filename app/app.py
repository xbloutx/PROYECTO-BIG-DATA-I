import os
from flask import Flask, render_template
from sqlalchemy import create_engine, text

app = Flask(__name__)

DB_URL = (
    f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
    f"@{os.environ.get('DB_HOST', 'db')}:{os.environ.get('DB_PORT', '5432')}/{os.environ['POSTGRES_DB']}"
)
engine = create_engine(DB_URL, pool_pre_ping=True)


@app.route("/")
def index():
    with engine.connect() as conn:
        tablas = conn.execute(text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_name"
        )).scalars().all()
    return render_template("index.html", tablas=tablas)


@app.route("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}