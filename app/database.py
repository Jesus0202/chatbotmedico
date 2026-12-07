import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def get_db_path() -> Path:
    raw_path = os.getenv("DB_PATH", "data/citas_medicas.db")
    path = Path(raw_path)
    if not path.is_absolute():
        path = BASE_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente TEXT NOT NULL,
                correo TEXT NOT NULL,
                telefono TEXT DEFAULT '',
                especialidad TEXT NOT NULL,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente',
                creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
            """
        )
        # Evita dos citas activas (pendiente o confirmada) en la misma especialidad, fecha y hora.
        # Si una cita se cancela, ese horario vuelve a quedar libre.
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_horario_activo_unico
            ON citas (especialidad, fecha, hora)
            WHERE estado IN ('pendiente', 'confirmada')
            """
        )
        conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Base de datos lista en: {get_db_path()}")