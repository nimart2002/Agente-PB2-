"""Interfaz Streamlit del agente — chat + HITL (Aprobar/Rechazar) + debug.

No contiene lógica del grafo: solo llama a src/agent.py, igual que main.py.
"""

import uuid

import streamlit as st

from src.agent import aprobar_plan, procesar_turno

st.set_page_config(page_title="Agente TFM — LangGraph", page_icon="🧩", layout="centered")


def nueva_conversacion() -> None:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.mensajes = []
    st.session_state.pendiente = None


if "thread_id" not in st.session_state:
    nueva_conversacion()

with st.sidebar:
    st.header("Agente del TFM")
    st.caption(f"thread_id: `{st.session_state.thread_id}`")
    estado_hitl = "esperando tu aprobación" if st.session_state.pendiente else "listo para un pedido nuevo"
    st.caption(f"Estado: {estado_hitl}")
    if st.button("Nueva conversación", use_container_width=True):
        nueva_conversacion()
        st.rerun()

st.title("Agente de investigación — TFM")
st.caption("Multiagente con LangGraph: bibliografía (RAG) + investigación externa + HITL")

for mensaje in st.session_state.mensajes:
    with st.chat_message(mensaje["role"]):
        st.markdown(mensaje["content"])
        if mensaje.get("log"):
            with st.expander("Debug (log del grafo)"):
                for linea in mensaje["log"]:
                    st.text(linea)

if st.session_state.pendiente:
    pendiente = st.session_state.pendiente
    with st.chat_message("assistant"):
        st.markdown("**Respuesta propuesta — pendiente de tu aprobación:**")
        st.markdown(pendiente["respuesta"])
        st.markdown("**Plan:**")
        for punto in pendiente["plan"]:
            st.write(f"- {punto}")
        with st.expander("Debug (log del grafo)"):
            for linea in pendiente["log"]:
                st.text(linea)

        col_aprobar, col_rechazar = st.columns(2)
        aprobar = col_aprobar.button("✅ Aprobar", use_container_width=True)
        rechazar = col_rechazar.button("❌ Rechazar", use_container_width=True)

        if aprobar or rechazar:
            final = aprobar_plan(st.session_state.thread_id, aprobar)
            st.session_state.mensajes.append(
                {"role": "assistant", "content": final["resultado"], "log": final["log"]}
            )
            st.session_state.pendiente = None
            st.rerun()
else:
    if prompt := st.chat_input("Escribe tu pedido de investigación..."):
        st.session_state.mensajes.append({"role": "user", "content": prompt, "log": []})
        with st.spinner("El equipo de especialistas está trabajando..."):
            estado = procesar_turno(prompt, st.session_state.thread_id)
        st.session_state.pendiente = {
            "respuesta": estado["respuesta"],
            "plan": estado["plan"],
            "log": estado["log"],
        }
        st.rerun()