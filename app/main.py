import sys
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd
import streamlit as st

from app.chatbot import generar_respuesta_chatbot
from app.citas import (
    ESPECIALIDADES_VALIDAS,
    cancelar_cita,
    confirmar_cita,
    listar_citas,
    registrar_cita,
)
from app.database import init_db
from app.notificaciones_email import enviar_notificacion_email
from app.notificaciones_whatsapp import enviar_notificacion_whatsapp

st.set_page_config(
    page_title="Asistente Médico y Gestión de Turnos",
    page_icon="🩺",
    layout="wide",
)

init_db()

if "mensajes_chat" not in st.session_state:
    st.session_state.mensajes_chat = [
        {
            "role": "assistant",
            "content": (
                "¡Hola! Soy el asistente virtual del centro médico. Puedo informarte sobre "
                "especialidades, horarios y servicios, o ayudarte a solicitar una cita. "
                "(Recuerda que no realizo diagnósticos médicos ni recomiendo tratamientos)."
            ),
        }
    ]

if "ultimo_aviso" not in st.session_state:
    st.session_state.ultimo_aviso = None


def _notificar_evento_cita(cita: Dict[str, Any], evento: str) -> List[str]:
    avisos: List[str] = []
    ok_mail, msg_mail = enviar_notificacion_email(cita, evento=evento)
    avisos.append(f"{'✅' if ok_mail else '⚠️'} Correo: {msg_mail}")

    if (cita.get("telefono") or "").strip():
        ok_wa, msg_wa = enviar_notificacion_whatsapp(cita, evento=evento)
        avisos.append(f"{'✅' if ok_wa else '⚠️'} WhatsApp: {msg_wa}")
    else:
        avisos.append("ℹ️ WhatsApp: no se indicó teléfono en la cita.")
    return avisos


def _render_asistente_y_registro() -> None:
    col_chat, col_form = st.columns([1.25, 1.0], gap="large")

    with col_chat:
        st.subheader("💬 Chatbot de Atención Médica")
        st.caption(
            "Consulta especialidades, horarios y servicios. "
            "No emite diagnósticos ni recetas médicas."
        )

        for msg in st.session_state.mensajes_chat:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        pregunta = st.chat_input("Escribe tu consulta (ej. ¿Qué horarios tiene Pediatría?)...")
        if pregunta:
            historial_previo = st.session_state.mensajes_chat.copy()
            st.session_state.mensajes_chat.append({"role": "user", "content": pregunta})
            with st.chat_message("user"):
                st.markdown(pregunta)

            with st.chat_message("assistant"):
                with st.spinner("Consultando al asistente..."):
                    respuesta = generar_respuesta_chatbot(
                        historial=historial_previo,
                        mensaje_usuario=pregunta,
                    )
                st.markdown(respuesta)

            st.session_state.mensajes_chat.append({"role": "assistant", "content": respuesta})

    with col_form:
        st.subheader("📅 Solicitar Cita Médica")
        st.caption("Completa los datos para registrar tu turno y enviar confirmación.")

        with st.form("form_registro_cita", clear_on_submit=True):
            paciente = st.text_input("Nombre completo del paciente *", placeholder="Ej. Carla Mendoza")
            correo = st.text_input("Correo electrónico *", placeholder="Ej. carla@ejemplo.com")
            telefono = st.text_input(
                "Teléfono / WhatsApp (opcional)",
                placeholder="Ej. 51987654321",
            )
            especialidad = st.selectbox("Especialidad *", options=ESPECIALIDADES_VALIDAS)

            col_f, col_h = st.columns(2)
            with col_f:
                fecha_valor = st.date_input("Fecha *", value=date.today())
            with col_h:
                hora_valor = st.time_input("Horario *", value=time(9, 0))

            submitted = st.form_submit_button("Registrar cita", type="primary", use_container_width=True)

        if submitted:
            fecha_str = fecha_valor.strftime("%Y-%m-%d")
            hora_str = hora_valor.strftime("%H:%M")

            ok, mensaje, cita_creada = registrar_cita(
                paciente=paciente,
                correo=correo,
                especialidad=especialidad,
                fecha=fecha_str,
                hora=hora_str,
                telefono=telefono,
            )

            if ok and cita_creada:
                avisos = _notificar_evento_cita(cita_creada, evento="registro")
                st.session_state.ultimo_aviso = ("success", mensaje, avisos)
                st.rerun()
            else:
                st.session_state.ultimo_aviso = ("error", mensaje, [])
                st.rerun()

        if st.session_state.ultimo_aviso:
            tipo, texto_principal, detalles = st.session_state.ultimo_aviso
            if tipo == "success":
                st.success(texto_principal)
                for item in detalles:
                    st.write(item)
            else:
                st.error(texto_principal)


def _render_panel_administrativo() -> None:
    st.subheader("📊 Panel Administrativo de Citas")

    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        filtro_esp = st.selectbox(
            "Filtrar por especialidad",
            options=["Todas"] + ESPECIALIDADES_VALIDAS,
        )
    with col_f2:
        filtro_estado = st.selectbox(
            "Filtrar por estado",
            options=["Todos", "pendiente", "confirmada", "cancelada"],
        )
    with col_f3:
        usar_filtro_fecha = st.checkbox("Filtrar por fecha específica", value=False)
        filtro_fecha = ""
        if usar_filtro_fecha:
            fecha_sel = st.date_input("Fecha a consultar", value=date.today())
            filtro_fecha = fecha_sel.strftime("%Y-%m-%d")

    todas_citas = listar_citas()
    total_citas = len(todas_citas)
    pendientes = sum(1 for c in todas_citas if c["estado"] == "pendiente")
    confirmadas = sum(1 for c in todas_citas if c["estado"] == "confirmada")
    canceladas = sum(1 for c in todas_citas if c["estado"] == "cancelada")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total de citas", total_citas)
    m2.metric("Pendientes", pendientes)
    m3.metric("Confirmadas", confirmadas)
    m4.metric("Canceladas", canceladas)

    citas_filtradas = listar_citas(
        especialidad=filtro_esp,
        estado=filtro_estado,
        fecha=filtro_fecha,
    )

    if citas_filtradas:
        df = pd.DataFrame(citas_filtradas)

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Citas por especialidad**")
            conteo_esp = df["especialidad"].value_counts()
            st.bar_chart(conteo_esp)

        with g2:
            st.markdown("**Citas por fecha**")
            conteo_fecha = df.groupby("fecha").size().sort_index()
            st.line_chart(conteo_fecha)

        st.markdown("**Listado de turnos registrados**")
        st.dataframe(
            df[["id", "paciente", "correo", "telefono", "especialidad", "fecha", "hora", "estado", "creado_en"]],
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("**Gestionar estado de una cita**")
        ids_disponibles = [c["id"] for c in citas_filtradas]
        col_id, col_b1, col_b2 = st.columns([1.2, 1, 1])
        with col_id:
            cita_sel_id = st.selectbox("Selecciona el ID de cita", options=ids_disponibles)
        with col_b1:
            if st.button("✅ Confirmar cita", use_container_width=True):
                ok_c, msg_c, cita_act = confirmar_cita(int(cita_sel_id))
                if ok_c and cita_act:
                    avisos = _notificar_evento_cita(cita_act, evento="confirmada")
                    st.success(msg_c)
                    for a in avisos:
                        st.write(a)
                    st.rerun()
                else:
                    st.error(msg_c)
        with col_b2:
            if st.button("❌ Cancelar cita", use_container_width=True):
                ok_x, msg_x, cita_can = cancelar_cita(int(cita_sel_id))
                if ok_x and cita_can:
                    avisos = _notificar_evento_cita(cita_can, evento="cancelada")
                    st.warning(msg_x)
                    for a in avisos:
                        st.write(a)
                    st.rerun()
                else:
                    st.error(msg_x)
    else:
        st.info("No hay citas registradas con los filtros seleccionados.")


def main() -> None:
    st.title("🩺 Sistema Inteligente de Atención Médica y Turnos")
    st.caption(f"Actualizado al {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    pestana_paciente, pestana_admin = st.tabs(
        ["💬 Asistente y Solicitud de Citas", "📊 Panel Administrativo"]
    )

    with pestana_paciente:
        _render_asistente_y_registro()

    with pestana_admin:
        _render_panel_administrativo()


if __name__ == "__main__":
    main()