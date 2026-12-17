"""
Dashboard del centro de impresión concurrente (Streamlit).

Ejecutar desde esta carpeta:
    streamlit run dashboard.py
"""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.patches import Patch

from sistema_impresion import ESCENARIOS, simular

# Mismos colores que en la presentación: cian activo, naranja espera, rojo bloqueado.
COLORES = {
    "Imprimiendo": "#0891b2",
    "Espera impresora": "#f59e0b",
    "Espera aprobación": "#a855f7",
    "Espera exclusión": "#f87171",
    "Región crítica": "#991b1b",
    "Espera secuencial": "#94a3b8",
}

OPCIONES = ["Personalizado", *ESCENARIOS]

st.set_page_config(page_title="Inhibidores del paralelismo", layout="wide")
st.title("Centro de impresión concurrente")
st.caption("Inhibidores del paralelismo · Computación Paralela")

with st.sidebar:
    st.header("Configuración")
    escenario = st.selectbox("Escenario", OPCIONES, index=OPCIONES.index("E3"))
    hilos_base, impresoras_base = ESCENARIOS.get(escenario, (4, 2))

    pedidos = st.number_input("Pedidos", min_value=1, max_value=200, value=16)
    hilos = st.number_input(
        "Trabajadores (hilos)", min_value=1, max_value=32,
        value=hilos_base, key=f"hilos_{escenario}",
    )
    impresoras = st.number_input(
        "Impresoras", min_value=1, max_value=16,
        value=impresoras_base, key=f"impresoras_{escenario}",
    )
    t_region = st.number_input(
        "Región crítica (s)", min_value=0.0, max_value=1.0, value=0.02, step=0.01,
    )
    pct_aprobacion = st.slider("Pedidos con aprobación (%)", 0, 100, 25, 5)
    ejecutar = st.button("▶ Ejecutar simulación", type="primary", use_container_width=True)

if ejecutar:
    with st.spinner("Simulando..."):
        st.session_state["resultado"] = simular(
            hilos=int(hilos),
            impresoras=int(impresoras),
            pedidos=int(pedidos),
            t_region=float(t_region),
            pct_aprobacion=pct_aprobacion / 100,
            verbose=False,
        )
        st.session_state["config"] = (int(pedidos), int(hilos), int(impresoras))

resultado = st.session_state.get("resultado")

if resultado is None:
    st.info("Elige un escenario y pulsa **Ejecutar simulación**.")
else:
    num_pedidos, num_hilos, num_impresoras = st.session_state["config"]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Pedidos", num_pedidos)
    c2.metric("Trabajadores", num_hilos)
    c3.metric("Impresoras", num_impresoras)
    c4.metric("Tiempo total", f"{resultado['tiempo']:.2f} s")
    c5.metric("Bloqueados (prom.)", f"{resultado['bloqueados']:.1f}")

    st.subheader("Trabajadores activos y bloqueados")
    fig, ax = plt.subplots(figsize=(11, 0.6 * num_hilos + 1.5))
    for hilo, estado, inicio, fin in resultado["segmentos"]:
        y = int(hilo[1:]) - 1
        ax.broken_barh(
            [(inicio, fin - inicio)], (y - 0.4, 0.8),
            facecolors=COLORES.get(estado, "#cbd5e1"),
        )
    ax.set_yticks(range(num_hilos))
    ax.set_yticklabels([f"T{i + 1}" for i in range(num_hilos)])
    ax.invert_yaxis()
    ax.set_xlabel("Tiempo (s)")
    ax.set_xlim(0, resultado["tiempo"])
    ax.legend(
        handles=[Patch(color=c, label=e) for e, c in COLORES.items()],
        loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False,
    )
    st.pyplot(fig)
    plt.close(fig)

    st.subheader("Espera por inhibidor (s·hilo)")
    esperas = pd.Series(resultado["esperas"], name="segundos·hilo")
    st.bar_chart(esperas)

    st.caption(
        f"Utilización de impresoras: {resultado['utilizacion']:.0%}. "
        "Impresión simulada con time.sleep(); una sola ejecución."
    )
