import os
from typing import Dict, List, Optional
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

SYSTEM_PROMPT = """
Eres el asistente virtual de atención al paciente de un centro médico.
Tu objetivo es orientar de forma clara, amable y ordenada sobre:
- Especialidades médicas disponibles: Medicina General, Pediatría, Cardiología, Ginecología, Dermatología y Odontología.
- Horarios de atención: Lunes a Viernes de 08:00 a 20:00, y Sábados de 08:00 a 13:00 (Domingos cerrado).
- Servicios generales: consultas ambulatorias, exámenes de laboratorio básicos, controles preventivos y orientación para agendar, consultar o cancelar citas.
- Proceso para solicitar un turno: nombre completo, correo electrónico, especialidad, fecha y horario deseado.

REGLAS OBLIGATORIAS DE SEGURIDAD CLÍNICA:
1. NUNCA emitas diagnósticos médicos ni digas qué enfermedad o condición padece el paciente.
2. NUNCA recomiendes medicamentos, dosis ni tratamientos personalizados.
3. Si el paciente describe síntomas o malestar, escúchalo con empatía, explica de forma general qué especialidad suele atender ese tipo de consulta, indícale que un profesional evaluará su caso y, si nota signos de alarma o urgencia grave (como dolor intenso en el pecho, dificultad para respirar, sangrado abundante o desmayo), indícale acudir de inmediato a emergencias.
4. Responde siempre en español, de manera breve, clara y estructurada.
""".strip()


def _get_client() -> Optional[OpenAI]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "tu_clave_openai_aqui":
        return None
    return OpenAI(api_key=api_key)


def _respuesta_respaldo(mensaje_usuario: str, motivo: str) -> str:
    texto = mensaje_usuario.lower()

    if any(palabra in texto for palabra in ["horario", "hora", "atienden", "abren", "cierran", "sabado", "sábado"]):
        info = (
            "Nuestro horario de atención es de **Lunes a Viernes de 08:00 a 20:00** "
            "y **Sábados de 08:00 a 13:00** (Domingos cerrado)."
        )
    elif any(palabra in texto for palabra in ["especialidad", "especialidades", "medico", "médico", "doctor", "servicio"]):
        info = (
            "Contamos con **Medicina General, Pediatría, Cardiología, Ginecología, "
            "Dermatología y Odontología**, además de controles preventivos y apoyo para gestionar citas."
        )
    else:
        info = (
            "Puedo orientarte sobre nuestras **especialidades, horarios y servicios**, o ayudarte a "
            "registrar, consultar o cancelar una cita. Recuerda que no realizo diagnósticos ni "
            "recomiendo tratamientos; para evaluación clínica debes atenderte con un profesional de salud."
        )

    return f"{info}\n\n*(Modo de respaldo activo — {motivo})*"


def generar_respuesta_chatbot(
    historial: List[Dict[str, str]],
    mensaje_usuario: str,
) -> str:
    """
    Recibe el historial previo en formato [{"role": "user"|"assistant", "content": "..."}]
    y el nuevo mensaje del usuario, devolviendo la respuesta del asistente.
    """
    mensaje_limpio = (mensaje_usuario or "").strip()
    if not mensaje_limpio:
        return "Por favor, escribe tu consulta para poder ayudarte."

    client = _get_client()
    if client is None:
        return _respuesta_respaldo(mensaje_limpio, "sin clave OPENAI_API_KEY configurada en .env")

    modelo = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    mensajes_api: List[Dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in historial[-10:]:
        rol = item.get("role")
        contenido = item.get("content", "").strip()
        if rol in ("user", "assistant") and contenido:
            mensajes_api.append({"role": rol, "content": contenido})

    mensajes_api.append({"role": "user", "content": mensaje_limpio})

    try:
        response = client.chat.completions.create(
            model=modelo,
            messages=mensajes_api,
            temperature=0.3,
        )
        respuesta = response.choices[0].message.content or ""
        return respuesta.strip() or _respuesta_respaldo(mensaje_limpio, "respuesta vacía de la API")
    except Exception as exc:
        return _respuesta_respaldo(mensaje_limpio, f"error al consultar OpenAI: {type(exc).__name__}")


if __name__ == "__main__":
    salida = generar_respuesta_chatbot(
        historial=[],
        mensaje_usuario="¿Qué especialidades y horarios tienen? Tengo dolor de cabeza hace dos días.",
    )
    print(salida)