import re
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.database import get_connection, init_db

ESPECIALIDADES_VALIDAS = [
    "Medicina General",
    "Pediatría",
    "Cardiología",
    "Ginecología",
    "Dermatología",
    "Odontología",
]

ESTADOS_VALIDOS = ["pendiente", "confirmada", "cancelada"]


def _validar_correo(correo: str) -> bool:
    patron = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(patron, (correo or "").strip()))


def _validar_fecha(fecha: str) -> bool:
    try:
        datetime.strptime((fecha or "").strip(), "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _validar_hora(hora: str) -> bool:
    try:
        datetime.strptime((hora or "").strip(), "%H:%M")
        return True
    except ValueError:
        return False


def registrar_cita(
    paciente: str,
    correo: str,
    especialidad: str,
    fecha: str,
    hora: str,
    telefono: str = "",
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    init_db()

    paciente_limpio = " ".join((paciente or "").strip().split())
    correo_limpio = (correo or "").strip().lower()
    telefono_limpio = (telefono or "").strip()
    especialidad_limpia = (especialidad or "").strip()
    fecha_limpia = (fecha or "").strip()
    hora_limpia = (hora or "").strip()

    if len(paciente_limpio) < 2:
        return False, "El nombre del paciente debe tener al menos 2 caracteres.", None

    if not _validar_correo(correo_limpio):
        return False, "El correo electrónico no tiene un formato válido.", None

    if especialidad_limpia not in ESPECIALIDADES_VALIDAS:
        return (
            False,
            f"Especialidad no válida. Elige entre: {', '.join(ESPECIALIDADES_VALIDAS)}.",
            None,
        )

    if not _validar_fecha(fecha_limpia):
        return False, "La fecha debe tener el formato AAAA-MM-DD (ejemplo: 2026-12-15).", None

    if not _validar_hora(hora_limpia):
        return False, "El horario debe tener el formato HH:MM en 24 horas (ejemplo: 09:30).", None

    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO citas (paciente, correo, telefono, especialidad, fecha, hora, estado)
                VALUES (?, ?, ?, ?, ?, ?, 'pendiente')
                """,
                (
                    paciente_limpio,
                    correo_limpio,
                    telefono_limpio,
                    especialidad_limpia,
                    fecha_limpia,
                    hora_limpia,
                ),
            )
            conn.commit()
            cita_id = cursor.lastrowid
            cita = obtener_cita_por_id(cita_id)
            return True, f"Cita #{cita_id} registrada en estado pendiente.", cita
    except sqlite3.IntegrityError:
        return (
            False,
            f"Ya existe una cita activa para {especialidad_limpia} el {fecha_limpia} a las {hora_limpia}. Elige otro horario.",
            None,
        )


def obtener_cita_por_id(cita_id: int) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        fila = conn.execute("SELECT * FROM citas WHERE id = ?", (cita_id,)).fetchone()
        return dict(fila) if fila else None


def listar_citas(
    correo: Optional[str] = None,
    especialidad: Optional[str] = None,
    estado: Optional[str] = None,
    fecha: Optional[str] = None,
) -> List[Dict[str, Any]]:
    init_db()
    query = "SELECT * FROM citas WHERE 1=1"
    params: List[Any] = []

    if correo and correo.strip():
        query += " AND LOWER(correo) = ?"
        params.append(correo.strip().lower())

    if especialidad and especialidad.strip() and especialidad.strip() != "Todas":
        query += " AND especialidad = ?"
        params.append(especialidad.strip())

    if estado and estado.strip() and estado.strip() != "Todos":
        query += " AND estado = ?"
        params.append(estado.strip().lower())

    if fecha and fecha.strip():
        query += " AND fecha = ?"
        params.append(fecha.strip())

    query += " ORDER BY fecha ASC, hora ASC, id ASC"

    with get_connection() as conn:
        filas = conn.execute(query, params).fetchall()
        return [dict(fila) for fila in filas]


def actualizar_estado_cita(cita_id: int, nuevo_estado: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    init_db()
    estado_limpio = (nuevo_estado or "").strip().lower()
    if estado_limpio not in ESTADOS_VALIDOS:
        return False, f"Estado no válido. Usa: {', '.join(ESTADOS_VALIDOS)}.", None

    cita_actual = obtener_cita_por_id(cita_id)
    if not cita_actual:
        return False, f"No se encontró ninguna cita con el ID #{cita_id}.", None

    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE citas SET estado = ? WHERE id = ?",
                (estado_limpio, cita_id),
            )
            conn.commit()
        cita_actualizada = obtener_cita_por_id(cita_id)
        return True, f"Cita #{cita_id} actualizada a '{estado_limpio}'.", cita_actualizada
    except sqlite3.IntegrityError:
        return (
            False,
            f"No se puede reactivar la cita #{cita_id}: ya existe otra cita activa en ese horario.",
            cita_actual,
        )


def confirmar_cita(cita_id: int) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    return actualizar_estado_cita(cita_id, "confirmada")


def cancelar_cita(cita_id: int) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    return actualizar_estado_cita(cita_id, "cancelada")


if __name__ == "__main__":
    ok1, msg1, c1 = registrar_cita(
        paciente="Ana Torres",
        correo="ana.torres@ejemplo.com",
        especialidad="Medicina General",
        fecha="2026-12-15",
        hora="10:00",
        telefono="999888777",
    )
    print("Prueba 1:", ok1, "|", msg1)

    # Intento duplicado en el mismo horario y especialidad
    ok2, msg2, _ = registrar_cita(
        paciente="Luis Perez",
        correo="luis.perez@ejemplo.com",
        especialidad="Medicina General",
        fecha="2026-12-15",
        hora="10:00",
    )
    print("Prueba duplicado:", ok2, "|", msg2)

    if c1:
        ok3, msg3, _ = confirmar_cita(c1["id"])
        print("Confirmar:", ok3, "|", msg3)

    print("Total citas:", len(listar_citas()))