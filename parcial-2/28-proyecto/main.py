"""Centro de impresión concurrente. 
python3 main.py."""

import csv
import threading
import time
from pathlib import Path


# 1. Cada fila se convierte en un pedido. Cada pedido tiene su propia señal.
def cargar_pedidos():
    pedidos = []
    ruta = Path(__file__).with_name("pedidos.csv")

    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        for fila in csv.DictReader(archivo):
            numero = int(fila["id"])
            hojas = int(fila["hojas"])
            tinta = int(fila["tinta_ml"])
            permiso = fila["requiere_aprobacion"].strip().lower()

            if hojas <= 0 or tinta <= 0 or permiso not in ("si", "sí", "no"):
                raise ValueError(f"Revisa los datos del pedido {numero}.")

            pedidos.append({
                "id": numero,
                "hojas": hojas,
                "tinta_ml": tinta,
                "requiere_aprobacion": permiso != "no",
                "aprobado": threading.Event(),
                "impreso": False
            })

    if len({p["id"] for p in pedidos}) != len(pedidos):
        raise ValueError("Hay números de pedido repetidos en el CSV.")
    return pedidos


# 2. El monitor protege la cola que comparten los cuatro trabajadores.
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


# 3. I3. Solo un trabajador puede modificar el inventario a la vez.
class Inventario:
    def __init__(self):
        self.papel = 500
        self.tinta = 100  # mililitros
        self.mutex = threading.Lock()

    def descontar(self, pedido):
        with self.mutex:
            if self.papel < pedido["hojas"] or self.tinta < pedido["tinta_ml"]:
                return False
            self.papel -= pedido["hojas"]
            self.tinta -= pedido["tinta_ml"]
            return True


# Así los mensajes de dos hilos no se mezclan en la misma línea.
def informar(mensaje):
    with bloqueo_consola:
        print(mensaje)


# 4. I1. El supervisor revisa los pedidos especiales uno por uno.
def supervisar(pedidos):
    for pedido in pedidos:
        if pedido["requiere_aprobacion"]:
            time.sleep(0.6)  # Simula la revisión.
            informar(f"Supervisor | Pedido {pedido['id']} aprobado")
            pedido["aprobado"].set()


def imprimir(nombre, pedido):
    informar(f"{nombre} | Imprimiendo pedido {pedido['id']}")
    time.sleep(0.25)  # Simula el uso de la impresora.
    pedido["impreso"] = True
    informar(f"{nombre} | Terminó pedido {pedido['id']}")


# 5. Los cuatro hilos ejecutan la misma función.
def atender_pedido(nombre):
    while True:
        pedido = monitor.tomar()
        if pedido is None:
            return

        numero = pedido["id"]
        if pedido["requiere_aprobacion"]:
            informar(f"{nombre} | Verifica aprobación del pedido {numero}")
            pedido["aprobado"].wait()  # I1. Todavía no ocupa impresora.

        informar(f"{nombre} | Solicita impresora para pedido {numero}")
        with impresoras:  # I2. Solo hay dos permisos.
            if not inventario.descontar(pedido):
                informar(f"{nombre} | Pedido {numero} sin materiales suficientes")
                continue

            # El mutex ya está libre. La impresora sigue reservada.
            imprimir(nombre, pedido)
        # Al salir del bloque se devuelve el permiso al semáforo.


def mostrar_estado(pedidos, tiempo_total):
    impresos = sum(1 for pedido in pedidos if pedido["impreso"])

    print("\n--- ESTADO FINAL ---")
    print(f"Pedidos impresos: {impresos} de {len(pedidos)}")
    print(f"Papel disponible: {inventario.papel} hojas")
    print(f"Tinta disponible: {inventario.tinta} ml")
    print(f"Tiempo total de ejecución: {tiempo_total:.3f} segundos")


# 6. Hilo principal. Aquí comienza la ejecución del programa.
if __name__ == "__main__":
    inicio = time.perf_counter()

    pedidos = cargar_pedidos()
    monitor = MonitorPedidos()
    inventario = Inventario()
    impresoras = threading.Semaphore(2)
    bloqueo_consola = threading.Lock()

    h1 = threading.Thread(target=atender_pedido, args=("H1",))
    h2 = threading.Thread(target=atender_pedido, args=("H2",))
    h3 = threading.Thread(target=atender_pedido, args=("H3",))
    h4 = threading.Thread(target=atender_pedido, args=("H4",))
    supervisor = threading.Thread(target=supervisar, args=(pedidos,))

    h1.start()
    h2.start()
    h3.start()
    h4.start()

    for pedido in pedidos:
        monitor.agregar(pedido)
    monitor.cerrar()  # Ya no llegarán pedidos. Los pendientes siguen en la cola.
    supervisor.start()

    # I4. Solo el hilo principal espera aquí. Los demás siguen trabajando.
    h1.join()
    h2.join()
    h3.join()
    h4.join()
    supervisor.join()

    tiempo_total = time.perf_counter() - inicio

    mostrar_estado(pedidos, tiempo_total)
