import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, Tuple
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"


def _construir_mensaje(cita: Dict[str, Any], evento: str) -> Tuple[str, str]:
    cita_id = cita.get("id", "-")
    paciente = cita.get("paciente", "Paciente")
    especialidad = cita.get("especialidad", "-")
    fecha = cita.get("fecha", "-")
    hora = cita.get("hora", "-")
    estado = cita.get("estado", evento).upper()

    evento_limpio = (evento or "registro").lower()
    if evento_limpio == "confirmada":
        asunto = f"Cita Médica Confirmada #{cita_id} - {especialidad}"
        encabezado = "Tu cita médica ha sido CONFIRMADA."
    elif evento_limpio == "cancelada":
        asunto = f"Cita Médica Cancelada #{cita_id} - {especialidad}"
        encabezado = "Tu cita médica ha sido CANCELADA."
    else:
        asunto = f"Registro de Cita Médica #{cita_id} - {especialidad}"
        encabezado = "Hemos registrado tu solicitud de cita médica."

    cuerpo = (
        f"Hola {paciente},\n\n"
        f"{encabezado}\n\n"
        f"Detalles del turno:\n"
        f"- Código de cita: #{cita_id}\n"
        f"- Especialidad: {especialidad}\n"
        f"- Fecha: {fecha}\n"
        f"- Hora: {hora}\n"
        f"- Estado actual: {estado}\n\n"
        f"Recuerda llegar 10 minutos antes de tu hora programada.\n"
        f"Atentamente,\n"
        f"Centro Médico - Atención al Paciente"
    )
    return asunto, cuerpo


def _registrar_en_log(destinatario: str, asunto: str, cuerpo: str, estado_envio: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / "notificaciones_email.log"
    marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bloque = (
        f"========================================\n"
        f"Fecha/Hora : {marca_tiempo}\n"
        f"Modo/Estado: {estado_envio}\n"
        f"Para       : {destinatario}\n"
        f"Asunto     : {asunto}\n"
        f"----------------------------------------\n"
        f"{cuerpo}\n"
        f"========================================\n\n"
    )
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(bloque)


def enviar_notificacion_email(cita: Dict[str, Any], evento: str = "registro") -> Tuple[bool, str]:
    destinatario = (cita.get("correo") or "").strip()
    if not destinatario:
        return False, "La cita no tiene un correo electrónico registrado."

    asunto, cuerpo = _construir_mensaje(cita, evento)
    modo = os.getenv("EMAIL_MODE", "simulado").strip().lower()

    if modo != "smtp":
        _registrar_en_log(destinatario, asunto, cuerpo, "SIMULADO (guardado en logs/notificaciones_email.log)")
        return True, f"Correo simulado registrado en logs/notificaciones_email.log para {destinatario}."

    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    remitente = (os.getenv("EMAIL_FROM", "").strip() or user)

    if not host or not user or not password or password == "tu_contrasena_de_aplicacion":
        _registrar_en_log(destinatario, asunto, cuerpo, "RESPALDO SIMULADO (faltan credenciales SMTP en .env)")
        return False, "Credenciales SMTP incompletas en .env; se guardó en logs/notificaciones_email.log."

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = remitente
    msg["To"] = destinatario
    msg.set_content(cuerpo)

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        _registrar_en_log(destinatario, asunto, cuerpo, "ENVIADO SMTP")
        return True, f"Correo enviado por SMTP a {destinatario}."
    except Exception as exc:
        _registrar_en_log(destinatario, asunto, cuerpo, f"ERROR SMTP ({type(exc).__name__})")
        return False, f"Error al enviar correo SMTP: {exc}"


if __name__ == "__main__":
    cita_prueba = {
        "id": 1,
        "paciente": "Ana Torres",
        "correo": "ana.torres@ejemplo.com",
        "especialidad": "Medicina General",
        "fecha": "2026-12-15",
        "hora": "10:00",
        "estado": "confirmada",
    }
    ok, mensaje = enviar_notificacion_email(cita_prueba, evento="confirmada")
    print("Resultado:", ok, "|", mensaje)