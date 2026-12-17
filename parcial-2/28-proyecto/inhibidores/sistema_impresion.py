"""
Centro de impresión concurrente: inhibidores del paralelismo.

Uso:
    python sistema_impresion.py                 # una ejecución (E3) con resumen
    python sistema_impresion.py --experimentos  # E1..E5 y barridos (mediana de 5)
"""

import argparse
import threading
import time
from collections import deque
from dataclasses import dataclass, field, replace

# Estados que se registran en la traza de cada hilo.
IMPRIMIENDO = "Imprimiendo"
ESPERA_IMPRESORA = "Espera impresora"      # I2: recursos limitados
ESPERA_APROBACION = "Espera aprobación"    # I1: dependencia
ESPERA_EXCLUSION = "Espera exclusión"      # I3: el Lock está ocupado
REGION_CRITICA = "Región crítica"          # I3: trabajo dentro del Lock
ESPERA_SECUENCIAL = "Espera secuencial"    # I4: cola vacía, registro secuencial

# Qué inhibidor corresponde a cada espera.
INHIBIDOR_DE_ESPERA = {
    ESPERA_APROBACION: "dependencia",
    ESPERA_IMPRESORA: "recursos",
    ESPERA_EXCLUSION: "exclusion",
    ESPERA_SECUENCIAL: "secuencial",
}

# Escenarios del experimento: (hilos, impresoras).
ESCENARIOS = {
    "E1": (1, 1),  # línea base: tiempo secuencial
    "E2": (4, 4),  # sin escasez de impresoras
    "E3": (4, 2),  # la mitad de impresoras
    "E4": (4, 1),  # una sola impresora
    "E5": (8, 2),  # el doble de hilos que E3
}


@dataclass
class Config:
    pedidos: int = 16
    hilos: int = 4
    impresoras: int = 2
    t_impresion: float = 0.20   # I2: impresión simulada (espera de E/S)
    t_region: float = 0.02      # I3: duración de la región crítica
    t_informe: float = 0.10     # I4: consolidación final
    t_aprobacion: float = 0.25  # I1: revisión del supervisor por pedido
    t_registro: float = 0.01    # I4: registro secuencial en el monitor
    pct_aprobacion: float = 0.25


@dataclass
class Pedido:
    id: int
    hojas: int = 10
    tinta_ml: int = 5
    requiere_aprobacion: bool = False
    aprobado: threading.Event = field(default_factory=threading.Event)


class MonitorPedidos:
    """Cola de pedidos protegida por un Condition (monitor)."""

    def __init__(self):
        self.cola = deque()
        self.cerrado = False
        self.condicion = threading.Condition()

    def agregar(self, pedido):
        with self.condicion:
            self.cola.append(pedido)
            # Despierta a un trabajador que esté esperando.
            self.condicion.notify()

    def tomar(self):
        with self.condicion:
            # while y no if: al despertar hay que volver a comprobar la condición.
            while not (self.cola or self.cerrado):
                # wait() libera el lock mientras el hilo duerme.
                self.condicion.wait()
            if self.cola:
                return self.cola.popleft()
            return None  # cola vacía y cerrada: no hay más trabajo

    def cerrar(self):
        with self.condicion:
            self.cerrado = True
            self.condicion.notify_all()


class Inventario:
    """Papel y tinta compartidos. La región crítica está protegida por un Lock."""

    def __init__(self, papel, tinta, t_region):
        self.papel = papel
        self.tinta = tinta
        self.t_region = t_region
        self.lock = threading.Lock()

    def descontar(self, pedido, traza, hilo):
        t0 = time.perf_counter()
        with self.lock:  # I3: solo un hilo a la vez
            traza.registrar(hilo, ESPERA_EXCLUSION, t0)
            inicio = time.perf_counter()
            papel = self.papel                    # leer
            time.sleep(self.t_region)             # duración de la región crítica
            self.papel = papel - pedido.hojas     # escribir
            self.tinta -= pedido.tinta_ml
            traza.registrar(hilo, REGION_CRITICA, inicio)


class Traza:
    """Guarda el estado de cada hilo con tiempos relativos al inicio."""

    def __init__(self, t0):
        self.t0 = t0
        self.segmentos = []  # (hilo, estado, inicio, fin) en segundos
        self._lock = threading.Lock()

    def registrar(self, hilo, estado, inicio):
        # El tramo termina en este instante.
        fin = time.perf_counter()
        with self._lock:
            self.segmentos.append((hilo, estado, inicio - self.t0, fin - self.t0))


class Contexto:
    """Recursos compartidos de una ejecución."""

    def __init__(self, cfg, t0):
        self.cfg = cfg
        self.monitor = MonitorPedidos()
        self.impresoras = threading.Semaphore(cfg.impresoras)  # I2: k permisos
        self.inventario = Inventario(papel=1000, tinta=1000, t_region=cfg.t_region)
        self.traza = Traza(t0)
        self.impresos = 0
        self._lock = threading.Lock()

    def pedido_impreso(self):
        with self._lock:
            self.impresos += 1


def atender(ctx, hilo):
    """Ciclo de un trabajador: toma pedidos hasta que el monitor se cierra."""
    cfg, traza = ctx.cfg, ctx.traza
    while True:
        t0 = time.perf_counter()
        pedido = ctx.monitor.tomar()
        traza.registrar(hilo, ESPERA_SECUENCIAL, t0)
        if pedido is None:
            return

        # I1: el pedido especial espera la aprobación del supervisor.
        if pedido.requiere_aprobacion:
            t0 = time.perf_counter()
            pedido.aprobado.wait()
            traza.registrar(hilo, ESPERA_APROBACION, t0)

        # I2: pedir una impresora. Primero la impresora, después el inventario:
        # siempre el mismo orden, así no hay interbloqueo (deadlock).
        t0 = time.perf_counter()
        with ctx.impresoras:
            traza.registrar(hilo, ESPERA_IMPRESORA, t0)

            # I3: región crítica del inventario.
            ctx.inventario.descontar(pedido, traza, hilo)

            # Imprimir: espera de E/S simulada con time.sleep.
            inicio = time.perf_counter()
            time.sleep(cfg.t_impresion)
            traza.registrar(hilo, IMPRIMIENDO, inicio)

        ctx.pedido_impreso()


def supervisor(ctx, pedidos):
    """Aprueba los pedidos especiales uno por uno."""
    for pedido in pedidos:
        if pedido.requiere_aprobacion:
            time.sleep(ctx.cfg.t_aprobacion)  # revisión manual
            pedido.aprobado.set()             # libera al trabajador en wait()


def crear_pedidos(cfg):
    pedidos = []
    for i in range(cfg.pedidos):
        # Reparte los pedidos especiales a lo largo de la lista.
        especial = int((i + 1) * cfg.pct_aprobacion) > int(i * cfg.pct_aprobacion)
        pedidos.append(Pedido(id=i + 1, requiere_aprobacion=especial))
    return pedidos


def resumen(cfg, tiempo, traza):
    esperas = {"dependencia": 0.0, "recursos": 0.0, "exclusion": 0.0, "secuencial": 0.0}
    impresion = 0.0
    for _, estado, inicio, fin in traza.segmentos:
        duracion = fin - inicio
        if estado == IMPRIMIENDO:
            impresion += duracion
        elif estado in INHIBIDOR_DE_ESPERA:
            esperas[INHIBIDOR_DE_ESPERA[estado]] += duracion

    return {
        "tiempo": tiempo,
        "esperas": esperas,
        # Promedio de hilos en espera durante toda la ejecución.
        "bloqueados": sum(esperas.values()) / tiempo,
        # Fracción del tiempo que las impresoras están imprimiendo.
        "utilizacion": impresion / (cfg.impresoras * tiempo),
        "segmentos": traza.segmentos,
        "cfg": cfg,
    }


def simular(cfg):
    t0 = time.perf_counter()
    ctx = Contexto(cfg, t0)
    pedidos = crear_pedidos(cfg)

    trabajadores = [
        threading.Thread(target=atender, args=(ctx, f"T{i + 1}"), name=f"T{i + 1}")
        for i in range(cfg.hilos)
    ]
    sup = threading.Thread(target=supervisor, args=(ctx, pedidos), name="Supervisor")

    for h in trabajadores:
        h.start()
    sup.start()

    # I4: el registro de pedidos es secuencial, lo hace el hilo principal.
    for pedido in pedidos:
        time.sleep(cfg.t_registro)
        ctx.monitor.agregar(pedido)
    ctx.monitor.cerrar()

    # I4: join() espera a todos antes de consolidar.
    for h in trabajadores:
        h.join()
    sup.join()

    time.sleep(cfg.t_informe)  # consolidación del informe
    tiempo = time.perf_counter() - t0

    # Verificación: todos los pedidos impresos y el inventario cuadra.
    assert ctx.impresos == cfg.pedidos, "faltan pedidos por imprimir"
    assert ctx.inventario.papel == 1000 - sum(p.hojas for p in pedidos)
    assert ctx.inventario.tinta == 1000 - sum(p.tinta_ml for p in pedidos)

    return resumen(cfg, tiempo, ctx.traza)


def mediana(cfg, repeticiones=5):
    """Ejecuta varias veces y devuelve la ejecución de tiempo mediano."""
    corridas = sorted((simular(cfg) for _ in range(repeticiones)), key=lambda r: r["tiempo"])
    return corridas[repeticiones // 2]


def experimentos():
    base = Config()
    resultados = {}
    for nombre, (hilos, impresoras) in ESCENARIOS.items():
        resultados[nombre] = mediana(replace(base, hilos=hilos, impresoras=impresoras))

    t_secuencial = resultados["E1"]["tiempo"]
    print(f"{'Esc.':<6}{'Hilos':>6}{'Impr.':>7}{'Tiempo':>9}{'Speedup':>9}{'Efic.':>8}{'Bloq.':>7}{'Util.':>7}")
    for nombre, r in resultados.items():
        cfg = r["cfg"]
        speedup = t_secuencial / r["tiempo"]
        eficiencia = speedup / cfg.hilos
        print(
            f"{nombre:<6}{cfg.hilos:>6}{cfg.impresoras:>7}{r['tiempo']:>8.2f}s"
            f"{speedup:>9.2f}{eficiencia:>8.0%}{r['bloqueados']:>7.1f}{r['utilizacion']:>7.0%}"
        )

    e2 = replace(base, hilos=4, impresoras=4)
    print("\nBarrido: duración de la región crítica (sobre E2)")
    for t in (0.02, 0.08, 0.15):
        r = mediana(replace(e2, t_region=t))
        print(f"  {t:.2f} s -> {r['tiempo']:.2f} s")

    print("\nBarrido: pedidos con aprobación (sobre E2)")
    for pct in (0.0, 0.25, 0.5):
        r = mediana(replace(e2, pct_aprobacion=pct))
        print(f"  {pct:.0%} -> {r['tiempo']:.2f} s")


def main():
    parser = argparse.ArgumentParser(description="Centro de impresión concurrente")
    parser.add_argument("--experimentos", action="store_true", help="ejecutar E1..E5 y barridos")
    args = parser.parse_args()

    if args.experimentos:
        experimentos()
        return

    r = simular(Config(hilos=4, impresoras=2))  # E3
    print(f"Tiempo total: {r['tiempo']:.2f} s")
    for nombre, valor in r["esperas"].items():
        print(f"  Espera por {nombre}: {valor:.2f} s·hilo")
    print(f"Trabajadores bloqueados (prom.): {r['bloqueados']:.2f}")
    print(f"Utilización de impresoras: {r['utilizacion']:.0%}")


if __name__ == "__main__":
    main()
