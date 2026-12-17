"""Centro de impresión. Ejecuta python -m streamlit run dashboard.py.

Dependencias: python -m pip install "streamlit>=1.52,<2" "pandas>=2.2,<4" "plotly>=6,<8"
Si hay un pedidos.csv junto al programa, sustituye los 16 pedidos incluidos.
"""

import csv
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path
from queue import Empty, SimpleQueue

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


RUTA = Path(__file__).with_name("pedidos.csv")
PEDIDOS_INCLUIDOS = """id,hojas,tinta_ml,requiere_aprobacion
1,10,2,no
2,15,3,no
3,20,4,no
4,50,10,si
5,5,1,no
6,30,6,no
7,15,3,no
8,40,8,si
9,10,2,no
10,20,4,no
11,25,5,no
12,35,7,si
13,10,2,no
14,15,3,no
15,25,5,no
16,55,11,si
"""


# 1. Cada pedido tiene su propia señal de aprobación.
def cargar_pedidos():
    pedidos = []
    fuente = RUTA.open(encoding="utf-8-sig", newline="") if RUTA.is_file() else StringIO(PEDIDOS_INCLUIDOS)
    with fuente as archivo:
        lector = csv.DictReader(archivo)
        columnas = {"id", "hojas", "tinta_ml", "requiere_aprobacion"}
        if not columnas.issubset(lector.fieldnames or []):
            raise ValueError("Faltan columnas en pedidos.csv.")
        for fila in lector:
            numero = int(fila["id"])
            hojas = int(fila["hojas"])
            tinta = int(fila["tinta_ml"])
            permiso = (fila["requiere_aprobacion"] or "").strip().lower()

            if hojas <= 0 or tinta <= 0 or permiso not in ("si", "sí", "no"):
                raise ValueError(f"Revisa los datos del pedido {numero}.")

            pedidos.append(
                {
                    "id": numero,
                    "hojas": hojas,
                    "tinta_ml": tinta,
                    "requiere_aprobacion": permiso != "no",
                    "aprobado": threading.Event(),
                    "impreso": False,
                }
            )

    if len({p["id"] for p in pedidos}) != len(pedidos):
        raise ValueError("Hay números de pedido repetidos en el CSV.")
    if not pedidos:
        raise ValueError("No hay pedidos para simular.")
    return pedidos


# 2. El monitor protege la cola que comparten los trabajadores.
class MonitorPedidos:
    def __init__(self):
        self.cola = []
        self.cerrado = False
        self.condicion = threading.Condition()

    def agregar(self, pedido):
        with self.condicion:
            self.cola.append(pedido)
            self.condicion.notify()  # Hay trabajo para un hilo.

    def tomar(self):
        with self.condicion:
            while not self.cola and not self.cerrado:
                self.condicion.wait()  # Suelta el bloqueo mientras espera.

            if self.cola:
                return self.cola.pop(0)  # Retira el primer pedido.
            return None  # Cola vacía y cerrada. El trabajador puede terminar.

    def cerrar(self):
        with self.condicion:
            self.cerrado = True
            self.condicion.notify_all()  # Todos deben comprobar si queda trabajo.


# 3. I3. El mutex protege la comprobación y el descuento de los materiales.
class Inventario:
    def __init__(self, papel, tinta):
        self.papel = papel
        self.tinta = tinta
        self.mutex = threading.Lock()

    def descontar(self, pedido, nombre, informar, pausa):
        with self.mutex:
            informar(nombre, "Inventario", pedido)
            if pausa:
                time.sleep(pausa)  # Demora opcional para mostrar la región crítica.
            if self.papel < pedido["hojas"] or self.tinta < pedido["tinta_ml"]:
                return False
            self.papel -= pedido["hojas"]
            self.tinta -= pedido["tinta_ml"]
            informar(nombre, "Descuento", pedido)
            return True


# 4. Cada ejecución tiene su propio inventario, monitor, semáforo y señales.
def ejecutar(
    inicio, pedidos, salida, trabajadores, impresoras, papel, tinta,
    t_impresion, t_aprobacion, t_inventario,
):
    monitor = MonitorPedidos()
    inventario = Inventario(papel, tinta)
    semaforo = threading.Semaphore(impresoras)
    bloqueo_eventos = threading.Lock()

    # Registrar el tiempo y encolar juntos mantiene el orden de los eventos.
    def informar(hilo, estado, pedido=None):
        numero = pedido["id"] if pedido is not None else None
        with bloqueo_eventos:
            salida.put((time.perf_counter() - inicio, hilo, estado, numero))

    # 5. I1. Cada aprobación activa únicamente el Event de ese pedido.
    def supervisar():
        for pedido in pedidos:
            if pedido["requiere_aprobacion"]:
                informar("Supervisor", "Revisión", pedido)
                time.sleep(t_aprobacion)
                informar("Supervisor", "Aprobado", pedido)
                pedido["aprobado"].set()
        informar("Supervisor", "Fin")

    def imprimir(nombre, pedido):
        informar(nombre, "Impresión", pedido)
        time.sleep(t_impresion)
        pedido["impreso"] = True
        informar(nombre, "Impreso", pedido)

    # 6. Cada trabajador vuelve al monitor cuando termina su pedido.
    def atender_pedido(nombre):
        while True:
            informar(nombre, "Cola")
            pedido = monitor.tomar()
            if pedido is None:
                informar(nombre, "Fin")
                return

            if pedido["requiere_aprobacion"]:
                informar(nombre, "Espera de aprobación", pedido)
                pedido["aprobado"].wait()

            # I2. El semáforo reserva una impresora hasta salir del bloque.
            informar(nombre, "Espera de impresora", pedido)
            with semaforo:
                informar(nombre, "Espera de mutex", pedido)
                if not inventario.descontar(pedido, nombre, informar, t_inventario):
                    informar(nombre, "Sin materiales", pedido)
                    continue
                # El mutex ya se liberó. La impresora sigue reservada.
                imprimir(nombre, pedido)

    # 7. Con cuatro trabajadores, el bucle crea H1, H2, H3 y H4.
    hilos = []
    for i in range(trabajadores):
        nombre = f"H{i + 1}"
        hilo = threading.Thread(target=atender_pedido, args=(nombre,), name=nombre)
        hilos.append(hilo)
        hilo.start()

    for pedido in pedidos:
        monitor.agregar(pedido)
    monitor.cerrar()

    supervisor = threading.Thread(target=supervisar, name="Supervisor")
    supervisor.start()

    # I4. El hilo que coordina espera a los trabajadores y al supervisor.
    informar("Principal", "Inicio de join")
    for hilo in hilos:
        hilo.join()
    supervisor.join()
    tiempo_total = time.perf_counter() - inicio
    salida.put((tiempo_total, "Principal", "Fin", None))
    return {
        "tiempo_total": tiempo_total,
        "impresos": sum(p["impreso"] for p in pedidos),
        "total": len(pedidos),
        "papel": inventario.papel,
        "tinta": inventario.tinta,
    }


COLORES = {
    "Impresión": "#2DD4BF",
    "Espera de impresora": "#FFAC52",
    "Espera de aprobación": "#FFD66C",
    "Espera de mutex": "#FF718E",
    "Inventario": "#AA91FF",
    "Revisión": "#6DAAFF",
}


def segundos(valor):
    return f"{valor:.3f} s".replace(".", ",")


def panel(config, pedidos, eventos, tiempo, resultado=None):
    total = len(pedidos)
    en_vivo = resultado is None
    if en_vivo:
        estados = {}
        hojas, tinta = config["papel"], config["tinta"]
        impresos = rechazados = 0
        for _, hilo, estado, numero in eventos:
            estados[hilo] = (estado, numero)
            if estado == "Descuento":
                hojas -= pedidos[numero]["hojas"]
                tinta -= pedidos[numero]["tinta_ml"]
            elif estado == "Impreso":
                impresos += 1
            elif estado == "Sin materiales":
                rechazados += 1
    else:
        hojas, tinta = resultado["papel"], resultado["tinta"]
        impresos = resultado["impresos"]
        rechazados = total - impresos

    a, b, c, d = st.columns(4)
    a.metric("Tiempo transcurrido" if en_vivo else "Tiempo total de ejecución",
             segundos(tiempo), border=True)
    b.metric("Pedidos impresos", f"{impresos} / {total}", border=True)
    c.metric("Papel disponible", f"{hojas} hojas", border=True)
    d.metric("Tinta disponible", f"{tinta} ml", border=True)
    if en_vivo:
        st.progress((impresos + rechazados) / total)
        usados = sum(
            estado in ("Espera de mutex", "Inventario", "Descuento", "Impresión")
            for estado, _ in estados.values()
        )
        st.caption(f"En ejecución · {usados} de {config['impresoras']} impresoras en uso"
                   f" · {total - impresos - rechazados} pendientes · {rechazados} sin materiales")
        filas = []
        for nombre in [f"H{i + 1}" for i in range(config["trabajadores"])] + ["Supervisor"]:
            estado, numero = estados.get(nombre, ("Preparando", None))
            filas.append({"Hilo": nombre, "Actividad": estado,
                          "Pedido": str(numero) if numero is not None else "—"})
        st.table(pd.DataFrame(filas).set_index("Hilo"))
    else:
        st.caption("El tiempo total incluye la carga de pedidos y termina en el último join(). "
                   "No incluye el dibujo de las gráficas.")


def simular(config, cantidad, espacio):
    # Streamlit dibuja la interfaz y el coordinador ejecuta la simulación.
    cola = SimpleQueue()
    eventos = []
    inicio = time.perf_counter()
    lote = cargar_pedidos()[:cantidad]
    pedidos = {
        p["id"]: {k: v for k, v in p.items() if k not in ("aprobado", "impreso")}
        for p in lote
    }
    with ThreadPoolExecutor(max_workers=1) as ejecutor:
        tarea = ejecutor.submit(ejecutar, inicio, lote, cola, **config)
        while not tarea.done():
            try:
                while True:
                    eventos.append(cola.get_nowait())
            except Empty:
                pass
            with espacio.container():
                panel(config, pedidos, eventos, time.perf_counter() - inicio)
            time.sleep(0.1)
        resultado = tarea.result()
    while not cola.empty():
        eventos.append(cola.get())
    return config, pedidos, eventos, resultado


def calcular_tramos(eventos):
    # Cada estado dura hasta el próximo suceso del mismo hilo.
    anterior = {}
    tramos = []
    for t, hilo, estado, numero in eventos:
        if hilo in anterior:
            inicio, fase, pedido = anterior[hilo]
            tramos.append((hilo, fase, pedido, inicio, t - inicio))
        anterior[hilo] = t, estado, numero
    return tramos


def cronologia(tramos, config, duracion):
    fig = go.Figure()
    nombres = [f"H{i + 1}" for i in range(config["trabajadores"])] + ["Supervisor"]
    for fase, color in COLORES.items():
        datos = [r for r in tramos if r[1] == fase]
        if not datos:
            continue
        fig.add_trace(
            go.Bar(
                name=fase,
                orientation="h",
                marker_color=color,
                width=0.58,
                y=[r[0] for r in datos],
                x=[r[4] for r in datos],
                base=[r[3] for r in datos],
                text=[f"#{r[2]}" if r[4] > duracion * 0.057 else "" for r in datos],
                textposition="inside",
                insidetextanchor="middle",
                textangle=0,
                textfont={"size": 13, "color": "#09182c"},
                customdata=[[r[2], r[3], r[4] * 1000] for r in datos],
                hovertemplate="<b>%{y} · Pedido %{customdata[0]}</b><br>"
                + fase
                + "<br>Inicio %{customdata[1]:.3f} s<br>Duración %{customdata[2]:.2f} ms<extra></extra>",
            )
        )
    fig.update_layout(
        barmode="overlay",
        height=135 + 43 * len(nombres),
        template="none",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Arial", "size": 13},
        margin={"l": 1, "r": 15, "t": 8, "b": 8},
        legend={
            "orientation": "h",
            "y": -0.19,
            "x": 0,
            "font_size": 12,
            "itemclick": False,
            "itemdoubleclick": False,
        },
        yaxis={
            "categoryorder": "array",
            "categoryarray": nombres,
            "autorange": "reversed",
            "showgrid": False,
            "tickfont_size": 14,
            "automargin": True,
        },
        xaxis={
            "range": [0, max(0.01, duracion) * 1.015],
            "ticksuffix": " s",
            "gridcolor": "rgba(128,128,128,0.25)",
            "zeroline": False,
            "nticks": 10,
            "automargin": True,
        },
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def esperas(tramos):
    categorias = [
        ("I1", "Espera de aprobación", "Event"),
        ("I2", "Espera de impresora", "Semaphore"),
        ("I3", "Espera de mutex", "Lock"),
    ]
    st.subheader("Espera acumulada de los trabajadores")
    for columna, (clave, fase, metodo) in zip(st.columns(3), categorias):
        ms = 1000 * sum(r[4] for r in tramos if r[1] == fase)
        columna.metric(f"{clave} · {fase}", f"{ms:.2f} ms".replace(".", ","))
        columna.caption(metodo)
    cierre = sum(r[4] for r in tramos if r[1] == "Inicio de join")
    st.markdown(f"**I4 · Sincronización final** — El coordinador esperó "
                f"**{segundos(cierre)}** en `join()` mientras terminaban los demás hilos.")
    st.caption("Las esperas de varios hilos pueden coincidir. Sumarlas puede dar más "
               "que el tiempo total de ejecución. La espera en join() también ocurre dentro del total.")


def tabla_pedidos(pedidos, eventos, tramos):
    filas = []
    for n, p in pedidos.items():
        sucesos = [(h, e) for _, h, e, num in eventos if num == n]
        trabajador = next(h for h, e in sucesos if h.startswith("H"))
        impreso = any(e == "Impreso" for h, e in sucesos)
        espera = sum(d for h, e, num, t, d in tramos if num == n and e.startswith("Espera"))
        filas.append(
            {
                "Pedido": n,
                "Hilo": trabajador,
                "Hojas": p["hojas"],
                "Tinta (ml)": p["tinta_ml"],
                "Aprobación": "Sí" if p["requiere_aprobacion"] else "No",
                "Espera (ms)": round(1000 * espera, 2),
                "Estado": "Impreso" if impreso else "Sin materiales",
            }
        )
    tabla = pd.DataFrame(filas)
    filtro = st.radio(
        "Filtrar pedidos",
        ["Todos", "Con aprobación", "Sin materiales"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if filtro == "Con aprobación":
        tabla = tabla[tabla["Aprobación"] == "Sí"]
    if filtro == "Sin materiales":
        tabla = tabla[tabla["Estado"] == filtro]
    if tabla.empty:
        st.info("Ningún pedido coincide con el filtro.")
    else:
        st.dataframe(tabla, hide_index=True, width="stretch")


def registro(eventos, pedidos):
    elegido = st.selectbox(
        "Seguir un pedido",
        ["Todos"] + list(pedidos),
        format_func=lambda n: "Todos" if n == "Todos" else f"Pedido {n}",
    )
    filas = [
        {
            "Tiempo (s)": round(t, 5),
            "Hilo": h,
            "Acción": e,
            "Pedido": str(n) if n is not None else "—",
        }
        for t, h, e, n in eventos
        if elegido == "Todos" or n == elegido
    ]
    tabla = pd.DataFrame(filas)
    st.dataframe(tabla, hide_index=True, width="stretch")
    st.download_button(
        "Descargar registro CSV",
        tabla.to_csv(index=False).encode("utf-8-sig"),
        "registro_impresion.csv",
        "text/csv",
        icon=":material/download:",
    )


def interfaz():
    st.set_page_config(page_title="Centro de impresión", page_icon="🖨️", layout="wide")
    st.caption("Computación paralela / Inhibidores del paralelismo")
    st.title("Centro de impresión")

    # Esta vista previa solo define el límite del selector.
    try:
        disponibles = len(cargar_pedidos())
    except (OSError, TypeError, ValueError) as error:
        st.error(f"Revisa pedidos.csv. {error}")
        st.stop()

    with st.sidebar:
        st.markdown("### :material/tune: Configuración")
        with st.form("parametros", border=False):
            cantidad = st.number_input("Cantidad de pedidos", 1, disponibles, min(disponibles, 16))
            hilos = st.slider("Trabajadores", 1, 8, 4)
            impresoras = st.slider("Impresoras", 1, 4, 2)
            with st.expander("Tiempos e inventario"):
                impresion = st.slider("Impresión por pedido (s)", 0.1, 1.0, 0.25, 0.05)
                aprobacion = st.slider("Revisión por pedido (s)", 0.0, 2.0, 0.6, 0.05)
                region = st.slider("Tiempo dentro del mutex (s)", 0.0, 0.5, 0.0, 0.01)
                papel = st.number_input("Papel inicial (hojas)", 0, 100000, 500)
                tinta = st.number_input("Tinta inicial (ml)", 0, 100000, 100)
            iniciar = st.form_submit_button(
                "Ejecutar simulación", type="primary", width="stretch", icon=":material/play_arrow:"
            )
        fuente = "pedidos.csv" if RUTA.is_file() else "Datos incluidos"
        st.caption(f"{fuente} · {disponibles} pedidos disponibles")
        st.caption("Cambia los parámetros y pulsa Ejecutar simulación. "
                   "Cada impresora añade un permiso al semáforo.")

    config = {
        "trabajadores": hilos, "impresoras": impresoras,
        "papel": papel, "tinta": tinta, "t_impresion": impresion,
        "t_aprobacion": aprobacion, "t_inventario": region,
    }
    # Los filtros y las pestañas conservan la medición de la última ejecución.
    espacio = st.empty()
    if iniciar or "ultima" not in st.session_state:
        try:
            st.session_state.ultima = simular(config, cantidad, espacio)
        except (OSError, TypeError, ValueError) as error:
            st.error(f"Revisa pedidos.csv. {error}")
            st.stop()

    config, pedidos, eventos, resultado = st.session_state.ultima
    total = resultado["tiempo_total"]
    with espacio.container():
        panel(config, pedidos, eventos, total, resultado)
    st.caption(f"Trabajadores: {config['trabajadores']} · Impresoras: {config['impresoras']} "
               f"· Supervisor: 1 · Pedidos: {len(pedidos)}")
    if resultado["impresos"] < resultado["total"]:
        st.warning("Faltaron materiales. Revisa los pedidos omitidos en la pestaña Pedidos.")
    tramos = calcular_tramos(eventos)
    actividad, detalle, log = st.tabs(["Actividad de los hilos", "Pedidos", "Registro de eventos"])
    with actividad:
        st.subheader("Cronología de la impresión")
        st.caption("Cada número identifica un pedido. Pasa el cursor por un tramo para ver su duración.")
        cronologia(tramos, config, total)
        esperas(tramos)
    with detalle:
        tabla_pedidos(pedidos, eventos, tramos)
    with log:
        registro(eventos, pedidos)


if __name__ == "__main__":
    interfaz()
