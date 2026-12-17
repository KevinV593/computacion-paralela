"""
Centro de impresión concurrente: inhibidores del paralelismo.

Uso:
    python sistema_impresion.py          # escenario E3, con un print por evento
    python sistema_impresion.py --todos  # E1 a E5, solo el resumen
"""

import sys
import threading
import time
from collections import deque

# Escenarios: nombre -> (trabajadores, impresoras)
ESCENARIOS = {
    "E1": (1, 1),  # línea base, secuencial
    "E2": (4, 4),  # hay impresora para cada trabajador
    "E3": (4, 2),  # hay la mitad de impresoras
    "E4": (4, 1),  # una sola impresora
    "E5": (8, 2),  # el doble de trabajadores que E3
}


class Centro:
    def __init__(self, impresoras, especiales, t_region, verbose):
        self.cola = deque()
        self.cerrada = False
        self.cond = threading.Condition()           # monitor de la cola
        self.impresoras = threading.Semaphore(impresoras)
        self.total_impresoras = impresoras
        self.ocupadas = 0
        self.inventario = threading.Lock()          # protege el papel
        self.papel = 1000
        self.t_region = t_region
        self.aprobacion = {p: threading.Event() for p in especiales}
        self.datos = threading.Lock()               # protege los contadores
        self.hechos = 0
        self.verbose = verbose
        self.lock_print = threading.Lock()
        self.t0 = time.perf_counter()
        self.segmentos = []                         # (quien, estado, inicio, fin)

    def log(self, quien, texto):
        if self.verbose:
            with self.lock_print:
                t = time.perf_counter() - self.t0
                print(f"{t:6.2f}s  {quien:<10} {texto}")

    def tramo(self, quien, estado, inicio):
        fin = time.perf_counter()
        self.segmentos.append((quien, estado, inicio - self.t0, fin - self.t0))

    # Monitor de la cola de pedidos
    def agregar(self, pedido):
        with self.cond:
            self.cola.append(pedido)
            self.cond.notify()

    def cerrar(self):
        with self.cond:
            self.cerrada = True
            self.cond.notify_all()

    def tomar(self):
        with self.cond:
            while not self.cola and not self.cerrada:
                self.cond.wait()
            return self.cola.popleft() if self.cola else None

    # Trabajador: toma pedidos hasta que la cola se cierra
    def trabajador(self, nombre):
        while True:
            t = time.perf_counter()
            pedido = self.tomar()
            self.tramo(nombre, "Espera secuencial", t)
            if pedido is None:
                self.log(nombre, "ya no hay pedidos, termina")
                return
            self.log(nombre, f"toma el pedido {pedido}")

            # Dependencia: un pedido especial espera la aprobación.
            if pedido in self.aprobacion:
                t = time.perf_counter()
                self.log(nombre, f"pedido {pedido} espera aprobación")
                self.aprobacion[pedido].wait()
                self.tramo(nombre, "Espera aprobación", t)

            # Recursos limitados: pedir una impresora.
            t = time.perf_counter()
            self.log(nombre, "pide una impresora")
            with self.impresoras:
                self.tramo(nombre, "Espera impresora", t)
                with self.datos:
                    self.ocupadas += 1
                    libres = self.total_impresoras - self.ocupadas
                self.log(nombre, f"tiene impresora (libres: {libres})")

                # Exclusión mutua: descontar el papel de a uno.
                t = time.perf_counter()
                with self.inventario:
                    self.tramo(nombre, "Espera exclusión", t)
                    inicio = time.perf_counter()
                    papel = self.papel
                    time.sleep(self.t_region)
                    self.papel = papel - 10
                    self.tramo(nombre, "Región crítica", inicio)
                    self.log(nombre, f"descuenta 10 hojas, quedan {self.papel}")

                # Imprimir (espera simulada de entrada/salida).
                inicio = time.perf_counter()
                self.log(nombre, f"imprime el pedido {pedido}")
                time.sleep(0.20)
                self.tramo(nombre, "Imprimiendo", inicio)
                with self.datos:
                    self.ocupadas -= 1

            with self.datos:
                self.hechos += 1
            self.log(nombre, f"pedido {pedido} terminado")

    # Supervisor: aprueba los pedidos especiales uno por uno
    def supervisor(self):
        for pedido in self.aprobacion:
            time.sleep(0.25)
            self.log("Supervisor", f"aprueba el pedido {pedido}")
            self.aprobacion[pedido].set()


def simular(hilos=4, impresoras=2, pedidos=16, t_region=0.02,
            pct_aprobacion=0.25, verbose=True):
    # Pedido especial si cae en la fracción pct_aprobacion (repartidos).
    especiales = [
        p for p in range(1, pedidos + 1)
        if int(p * pct_aprobacion) > int((p - 1) * pct_aprobacion)
    ]
    centro = Centro(impresoras, especiales, t_region, verbose)

    trabajadores = [
        threading.Thread(target=centro.trabajador, args=(f"T{i + 1}",))
        for i in range(hilos)
    ]
    supervisor = threading.Thread(target=centro.supervisor)

    for t in trabajadores:
        t.start()
    supervisor.start()

    # El hilo principal registra los pedidos uno a uno.
    for p in range(1, pedidos + 1):
        time.sleep(0.01)
        centro.log("Principal", f"registra el pedido {p}")
        centro.agregar(p)
    centro.cerrar()

    for t in trabajadores:
        t.join()
    supervisor.join()

    time.sleep(0.10)
    centro.log("Principal", "informe final listo")
    tiempo = time.perf_counter() - centro.t0

    assert centro.hechos == pedidos, "faltan pedidos por imprimir"
    assert centro.papel == 1000 - 10 * pedidos, "el inventario no cuadra"

    # Tiempo de espera por estado y uso de impresoras, para el resumen.
    esperas = {}
    imprimiendo = 0.0
    for _, estado, inicio, fin in centro.segmentos:
        if estado.startswith("Espera"):
            esperas[estado] = esperas.get(estado, 0.0) + (fin - inicio)
        elif estado == "Imprimiendo":
            imprimiendo += fin - inicio

    return {
        "tiempo": tiempo,
        "esperas": esperas,
        "bloqueados": sum(esperas.values()) / tiempo,
        "utilizacion": imprimiendo / (impresoras * tiempo),
        "segmentos": centro.segmentos,
    }


def principal():
    if "--todos" in sys.argv:
        tiempo_secuencial = None
        for nombre, (hilos, impresoras) in ESCENARIOS.items():
            r = simular(hilos=hilos, impresoras=impresoras, verbose=False)
            if tiempo_secuencial is None:
                tiempo_secuencial = r["tiempo"]  # E1 es la base
            speedup = tiempo_secuencial / r["tiempo"]
            print(
                f"{nombre}: {hilos} trabajadores, {impresoras} impresoras -> "
                f"{r['tiempo']:.2f} s, speedup {speedup:.2f}, eficiencia {speedup / hilos:.0%}"
            )
    else:
        r = simular(hilos=4, impresoras=2)  # E3
        print(f"\nTiempo total: {r['tiempo']:.2f} s")
        for estado, valor in r["esperas"].items():
            print(f"  {estado}: {valor:.2f} s·hilo")
        print(f"Trabajadores bloqueados (prom.): {r['bloqueados']:.2f}")
        print(f"Utilización de impresoras: {r['utilizacion']:.0%}")


if __name__ == "__main__":
    principal()
