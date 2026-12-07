import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Tuple
import requests
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"


def _construir_mensaje_wa(cita: Dict[str, Any], evento: str) -> str:
    cita_id = cita.get("id", "-")
    paciente = cita.get("paciente", "Paciente")
    especialidad = cita.get("especialidad", "-")
    fecha = cita.get("fecha", "-")
    hora = cita.get("hora", "-")
    estado = cita.get("estado", evento).upper()

    evento_limpio = (evento or "registro").lower()
    if evento_limpio == "confirmada":
        titulo = "*Cita Médica Confirmada*"
    elif evento_limpio == "cancelada":
        titulo = "*Cita Médica Cancelada*"
    else:
        titulo = "*Registro de Cita Médica*"

    return (
        f"{titulo}\n"
        f"Hola {paciente}, estos son los datos de tu turno:\n"
        f"• Código: #{cita_id}\n"
        f"• Especialidad: {especialidad}\n"
        f"• Fecha: {fecha}\n"
        f"• Hora: {hora}\n"
        f"• Estado: {estado}\n"
        f"Centro Médico - Atención al Paciente"
    )


def _registrar_en_log_wa(telefono: str, mensaje: str, estado_envio: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / "notificaciones_whatsapp.log"
    marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bloque = (
        f"========================================\n"
        f"Fecha/Hora : {marca_tiempo}\n"
        f"Modo/Estado: {estado_envio}\n"
        f"Teléfono   : {telefono}\n"
        f"----------------------------------------\n"
        f"{mensaje}\n"
        f"========================================\n\n"
    )
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(bloque)


def enviar_notificacion_whatsapp(cita: Dict[str, Any], evento: str = "registro") -> Tuple[bool, str]:
    telefono = (cita.get("telefono") or "").strip()
    if not telefono:
        return False, "No se envió WhatsApp porque la cita no tiene número de teléfono."

    mensaje = _construir_mensaje_wa(cita, evento)
    modo = os.getenv("WHATSAPP_MODE", "simulado").strip().lower()

    if modo == "simulado":
        _registrar_en_log_wa(telefono, mensaje, "SIMULADO (guardado en logs/notificaciones_whatsapp.log)")
        return True, f"WhatsApp simulado registrado en logs/notificaciones_whatsapp.log para {telefono}."

    url = os.getenv("WHATSAPP_API_URL", "").strip()
    token = os.getenv("WHATSAPP_TOKEN", "").strip()
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()

    if modo == "webhook":
        if not url:
            _registrar_en_log_wa(telefono, mensaje, "RESPALDO SIMULADO (falta WHATSAPP_API_URL)")
            return False, "Falta WHATSAPP_API_URL en .env; se guardó en logs/notificaciones_whatsapp.log."
        try:
            payload = {
                "telefono": telefono,
                "evento": evento,
                "mensaje": mensaje,
                "cita": cita,
            }
            resp = requests.post(url, json=payload, timeout=15)
            resp.raise_for_status()
            _registrar_en_log_wa(telefono, mensaje, f"ENVIADO WEBHOOK (HTTP {resp.status_code})")
            return True, f"Notificación WhatsApp enviada por webhook a {telefono}."
        except Exception as exc:
            _registrar_en_log_wa(telefono, mensaje, f"ERROR WEBHOOK ({type(exc).__name__})")
            return False, f"Error al enviar WhatsApp por webhook: {exc}"

    if modo == "cloud_api":
        if not url or not token or not phone_number_id:
            _registrar_en_log_wa(telefono, mensaje, "RESPALDO SIMULADO (faltan datos Cloud API)")
            return False, "Faltan variables de WhatsApp Cloud API en .env; se guardó en log."
        endpoint = f"{url.rstrip('/')}/{phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": telefono,
            "type": "text",
            "text": {"body": mensaje},
        }
        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=15)
            resp.raise_for_status()
            _registrar_en_log_wa(telefono, mensaje, f"ENVIADO CLOUD API (HTTP {resp.status_code})")
            return True, f"Notificación WhatsApp enviada por Cloud API a {telefono}."
        except Exception as exc:
            _registrar_en_log_wa(telefono, mensaje, f"ERROR CLOUD API ({type(exc).__name__})")
            return False, f"Error al enviar WhatsApp por Cloud API: {exc}"

    _registrar_en_log_wa(telefono, mensaje, f"RESPALDO SIMULADO (modo '{modo}' no reconocido)")
    return False, f"Modo de WhatsApp '{modo}' no reconocido; se guardó en log."


if __name__ == "__main__":
    cita_prueba = {
        "id": 1,
        "paciente": "Ana Torres",
        "correo": "ana.torres@ejemplo.com",
        "telefono": "51999888777",
        "especialidad": "Medicina General",
        "fecha": "2026-12-15",
        "hora": "10:00",
        "estado": "confirmada",
    }
    ok, mensaje = enviar_notificacion_whatsapp(cita_prueba, evento="confirmada")
    print("Resultado:", ok, "|", mensaje)