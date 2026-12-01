import csv
import threading
import time

inventario = {}
mutex = threading.Lock()
with open("inventario.csv", "r", encoding="utf-8-sig") as archivo:
    lector = csv.DictReader(archivo)
    for fila in lector:
        id_producto = int(fila["id_producto"])
        inventario [id_producto] = {
           "nombre": fila["nombre"],
           "categoria": fila["categoria"] ,
           "precio": float(fila["precio"]),
           "cantidad": float(fila["cantidad"])
        }
print("Inventario cargado correctamente.")
for id_producto, producto in inventario.items():
    print(
        "ID: ", id_producto,
        "Nombre: ", producto["nombre"],
        "Categoria: ", producto["categoria"],
        "Precio: ", producto["precio"],
        "Cantidad: ", producto["cantidad"]
    )

    def realizar_pedido(operador, id_producto, cantidad):
        with mutex:
            if id_producto not in inventario:
                print(operador, "- PRODUCTO NO ENCONTRADO")
                return
            
            producto = inventario[id_producto]
            print("Operador:", operador)
            print("Producto:", producto["nombre"])
            print("Cantidad solicitada", cantidad)
            print("Stock antes: ", producto["cantidad"])

            time.sleep(1)
            if cantidad < 0:
                print("Cantidad solicitada es incorrecta.")
            elif producto ["cantidad"] >= cantidad:
                producto["cantidad"] -= cantidad
                print("VENTA APROBADA")
                print("UNIDADES VENDIDAS:", cantidad)
                print("STOCK RESTANTE: ", producto["cantidad"])
            else:
                print("VENTA RECHAZADA")
                print("STOCK INSUFICIENTE")
                print("STOCK RESTANTE", producto["cantidad"])

# INTERFAZ
import tkinter as tk
from tkinter import ttk, font as tkfont
import queue
import builtins

import sys

# 1. Adaptador de resultados y ejecución de hilos
# La función realizar_pedido() imprime, pero no devuelve un resultado.
# Capturamos sus mensajes por hilo sin modificar su cuerpo ni sys.stdout.
eventos = queue.Queue()
salida_hilo = threading.local()


def print(*args, **kwargs):
    builtins.print(*args, **kwargs)
    registro = getattr(salida_hilo, "mensajes", None)
    if registro is not None:
        registro.append(" ".join(str(arg) for arg in args))


def ejecutar_pedido(numero, id_producto, cantidad):
    salida_hilo.mensajes = []
    error = None
    try:
        realizar_pedido(f"Operador {numero}", id_producto, cantidad)
    except Exception as exc:
        error = str(exc)
    finally:
        mensajes = salida_hilo.mensajes
        del salida_hilo.mensajes
        eventos.put((numero, id_producto, cantidad, mensajes, error))


# 2. Diseño general de la interfaz
FONDO = "#edf1f6"
BLANCO = "#ffffff"
TEXTO = "#17243a"
GRIS = "#53647b"
AZUL = "#2459b8"
VERDE = "#16734a"
ROJO = "#b42335"
BORDE = "#d7dfeb"


class InterfazVentas:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("Inventario y ventas")
        ancho = min(1050, max(480, raiz.winfo_screenwidth() - 80))
        alto = min(760, max(420, raiz.winfo_screenheight() - 100))
        raiz.geometry(f"{ancho}x{alto}")
        raiz.minsize(440, 360)
        raiz.resizable(True, True)
        self.zoom = 1.0
        self.fuentes = {}
        self.columnas_catalogo = 5
        self.columnas_vendedores = 3
        self.columnas_indicadores = 4
        raiz.configure(bg=FONDO)

        self.stock_inicial = {i: p["cantidad"] for i, p in inventario.items()}
        self.stock = self.stock_inicial.copy()
        self.productos = {f"{i} - {p['nombre']}": i for i, p in inventario.items()}
        self.activos = set()
        self.aprobadas = 0
        self.rechazadas = 0
        self.paneles = {}
        self.indicadores = {}
        self.tarjetas = {}
        self.cerrando = False

        estilo = self.estilo = ttk.Style(raiz)
        estilo.theme_use("clam")
        estilo.configure("TCombobox", padding=3)
        estilo.configure("TEntry", padding=3)
        estilo.configure("TCombobox", font=self.fuente(10))
        estilo.configure("TEntry", font=self.fuente(10))
        estilo.configure("Treeview", rowheight=23, font=self.fuente(10))
        estilo.configure("Treeview.Heading", font=self.fuente(10, True))
        raiz.option_add("*TCombobox*Listbox.font", self.fuente(10))

        # Una única página con desplazamiento vertical.
        canvas = tk.Canvas(raiz, bg=FONDO, highlightthickness=0)
        barra = ttk.Scrollbar(raiz, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.pagina = tk.Frame(canvas, bg=FONDO, padx=12, pady=10)
        ventana = canvas.create_window((0, 0), window=self.pagina, anchor="nw")
        self.pagina.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        def ajustar_pagina(evento):
            canvas.itemconfigure(ventana, width=evento.width)
            self.redistribuir(evento.width)
        canvas.bind("<Configure>", ajustar_pagina)
        def rueda(evento):
            if isinstance(evento.widget, (ttk.Combobox, ttk.Treeview)):
                return
            paso = -1 if getattr(evento, "num", None) == 4 else 1 if getattr(evento, "num", None) == 5 else (-1 if evento.delta > 0 else 1)
            canvas.yview_scroll(paso, "units")
        raiz.bind_all("<MouseWheel>", rueda)
        raiz.bind_all("<Button-4>", rueda)
        raiz.bind_all("<Button-5>", rueda)

        cabecera = tk.Frame(self.pagina, bg=FONDO)
        cabecera.pack(fill="x")
        self.etiqueta(cabecera, "INVENTARIO Y VENTAS", 19, True, fondo=FONDO).pack(side="left")
        controles = tk.Frame(cabecera, bg=FONDO)
        controles.pack(side="right")
        self.zoom_texto = tk.StringVar(value="100%")
        for texto, comando in [("−", lambda: self.cambiar_zoom(-0.1)), ("100%", lambda: self.cambiar_zoom(1.0, absoluto=True)), ("+", lambda: self.cambiar_zoom(0.1))]:
            opciones_boton = {"textvariable": self.zoom_texto} if texto == "100%" else {"text": texto}
            tk.Button(controles, command=comando, font=self.fuente(10), padx=4, **opciones_boton).pack(side="left", padx=1)
        raiz.bind("<Control-plus>", lambda e: self.cambiar_zoom(0.1))
        raiz.bind("<Control-equal>", lambda e: self.cambiar_zoom(0.1))
        raiz.bind("<Control-minus>", lambda e: self.cambiar_zoom(-0.1))
        raiz.bind("<Control-0>", lambda e: self.cambiar_zoom(1.0, absoluto=True))
        self.crear_indicadores()
        self.crear_catalogo()
        self.crear_vendedores()
        self.crear_historial()
        self.actualizar_indicadores()
        raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        raiz.after(100, self.revisar_eventos)

    # Responsive: Zoom de texto y distribución adaptable
    def fuente(self, tam, negrita=False):
        clave = (tam, negrita)
        if clave not in self.fuentes:
            familia = tkfont.nametofont("TkDefaultFont").actual("family")
            self.fuentes[clave] = tkfont.Font(root=self.raiz, family=familia,
                size=max(7, round(tam * self.zoom)), weight="bold" if negrita else "normal")
        return self.fuentes[clave]

    def cambiar_zoom(self, cambio, absoluto=False):
        self.zoom = max(0.7, min(1.5, round(cambio if absoluto else self.zoom + cambio, 1)))
        for (tam, _), fuente in self.fuentes.items():
            fuente.configure(size=max(7, round(tam * self.zoom)))
        self.estilo.configure("Treeview", rowheight=max(18, round(23 * self.zoom)))
        self.zoom_texto.set(f"{self.zoom:.0%}")
        self.redistribuir(self.pagina.winfo_width() + 24)

    def redistribuir(self, ancho):
        if not hasattr(self, "fila_vendedores"):
            return
        util = ancho / self.zoom
        nc = 5 if util >= 900 else 4 if util >= 720 else 3 if util >= 540 else 2
        nv = 3 if util >= 760 else 2 if util >= 520 else 1
        ni = 4 if util >= 680 else 2
        if nc != self.columnas_catalogo:
            for col in range(5):
                self.catalogo.columnconfigure(col, weight=1 if col < nc else 0, uniform="catalogo" if col < nc else "")
            self.columnas_catalogo = nc
            self.filtrar_catalogo()
        if nv != self.columnas_vendedores:
            self.columnas_vendedores = nv
            for col in range(3):
                self.fila_vendedores.columnconfigure(col, weight=1 if col < nv else 0, uniform="vendedores" if col < nv else "")
            for pos, marco in enumerate(self.marcos_vendedores):
                marco.grid(row=pos // nv, column=pos % nv, sticky="nsew", padx=3, pady=3)
        if ni != self.columnas_indicadores:
            self.columnas_indicadores = ni
            for col in range(4):
                self.fila_indicadores.columnconfigure(col, weight=1 if col < ni else 0, uniform="indicadores" if col < ni else "")
            for pos, marco in enumerate(self.marcos_indicadores):
                marco.grid(row=pos // ni, column=pos % ni, sticky="nsew", padx=3, pady=2)

    def etiqueta(self, padre, texto="", tam=10, negrita=False, color=TEXTO, fondo=BLANCO, **kwargs):
        return tk.Label(padre, text=texto, bg=fondo, fg=color,
                        font=self.fuente(tam, negrita), **kwargs)

    def tarjeta(self, padre):
        return tk.Frame(padre, bg=BLANCO, padx=8, pady=6,
                        highlightbackground=BORDE, highlightthickness=1)

    def titulo_seccion(self, texto):
        self.etiqueta(self.pagina, texto, 15, True, fondo=FONDO).pack(anchor="w", pady=(10, 4))

    # 3. Indicadores y catálogo compartido
    def crear_indicadores(self):
        fila = tk.Frame(self.pagina, bg=FONDO)
        fila.pack(fill="x")
        self.fila_indicadores = fila
        self.marcos_indicadores = []
        datos = [("productos", "Productos totales", TEXTO),
                 ("stock", "Unidades disponibles", TEXTO),
                 ("aprobadas", "Ventas aprobadas", VERDE),
                 ("rechazadas", "Ventas rechazadas", ROJO)]
        for col, (clave, titulo, color) in enumerate(datos):
            fila.columnconfigure(col, weight=1, uniform="indicadores")
            marco = self.tarjeta(fila)
            marco.grid(row=0, column=col, sticky="nsew", padx=3)
            self.marcos_indicadores.append(marco)
            self.etiqueta(marco, titulo, 10, color=GRIS).pack(anchor="w")
            variable = tk.StringVar(value="0")
            self.indicadores[clave] = variable
            self.etiqueta(marco, tam=18, negrita=True, color=color, textvariable=variable).pack(anchor="w")

    def crear_catalogo(self):
        cabecera = tk.Frame(self.pagina, bg=FONDO)
        cabecera.pack(fill="x", pady=(10, 4))
        self.etiqueta(cabecera, "Catálogo de productos", 15, True, fondo=FONDO).pack(side="left")
        self.boton_catalogo = tk.Button(cabecera, text="Ocultar catálogo", font=self.fuente(9), command=self.alternar_catalogo)
        self.boton_catalogo.pack(side="right")
        self.contenedor_catalogo = tk.Frame(self.pagina, bg=FONDO)
        self.contenedor_catalogo.pack(fill="x")
        self.busqueda = tk.StringVar()
        fila = tk.Frame(self.contenedor_catalogo, bg=FONDO)
        fila.pack(fill="x", padx=3, pady=(0, 3))
        self.etiqueta(fila, "Buscar nombre, ID o categoría:", fondo=FONDO, color=GRIS).pack(side="left", padx=(0, 5))
        ttk.Entry(fila, textvariable=self.busqueda, font=self.fuente(10)).pack(side="left", fill="x", expand=True)
        self.catalogo = tk.Frame(self.contenedor_catalogo, bg=FONDO)
        self.catalogo.pack(fill="x")
        for col in range(5):
            self.catalogo.columnconfigure(col, weight=1, uniform="catalogo")
        for i, producto in inventario.items():
            marco = self.tarjeta(self.catalogo)
            self.etiqueta(marco, producto["nombre"], 11, True).pack(anchor="w")
            self.etiqueta(marco, f"ID {i} · {producto['categoria']}", 9, color=GRIS).pack(anchor="w")
            linea = tk.Frame(marco, bg=BLANCO)
            linea.pack(fill="x")
            self.etiqueta(linea, f"${producto['precio']:,.2f}", 10, True, color=AZUL).pack(side="left")
            etiqueta_stock = self.etiqueta(linea, tam=9, color=VERDE)
            etiqueta_stock.pack(side="right", padx=(4, 0))
            self.tarjetas[i] = (marco, etiqueta_stock)
        self.busqueda.trace_add("write", lambda *_: self.filtrar_catalogo())
        self.filtrar_catalogo()
        self.actualizar_catalogo()

    def alternar_catalogo(self):
        if self.contenedor_catalogo.winfo_manager():
            self.contenedor_catalogo.pack_forget()
            self.boton_catalogo.configure(text="Mostrar catálogo")
        else:
            self.contenedor_catalogo.pack(fill="x", before=self.titulo_vendedores)
            self.boton_catalogo.configure(text="Ocultar catálogo")

    def filtrar_catalogo(self):
        texto = self.busqueda.get().strip().casefold()
        for marco, _ in self.tarjetas.values():
            marco.grid_forget()
        visibles = [i for i, p in inventario.items() if texto in f"{i} {p['nombre']} {p['categoria']}".casefold()]
        n = self.columnas_catalogo
        for posicion, i in enumerate(visibles):
            self.tarjetas[i][0].grid(row=posicion // n, column=posicion % n,
                                     sticky="nsew", padx=3, pady=2)

    def actualizar_catalogo(self):
        for i, (_, etiqueta) in self.tarjetas.items():
            cantidad = self.stock[i]
            etiqueta.configure(text=f"Stock: {cantidad:g}" if cantidad > 0 else "AGOTADO (0)",
                               fg=VERDE if cantidad > 0 else ROJO)
        for numero in self.paneles:
            self.actualizar_importe(numero)

    def actualizar_indicadores(self):
        for clave, valor in [("productos", len(inventario)), ("stock", sum(self.stock.values())),
                             ("aprobadas", self.aprobadas), ("rechazadas", self.rechazadas)]:
            self.indicadores[clave].set(f"{valor:g}")

    # 4. Tres formularios; uno por vendedor
    def crear_vendedores(self):
        self.titulo_vendedores = self.etiqueta(self.pagina, "Registrar pedidos", 15, True, fondo=FONDO)
        self.titulo_vendedores.pack(anchor="w", pady=(10, 4))
        fila = tk.Frame(self.pagina, bg=FONDO)
        fila.pack(fill="x")
        self.fila_vendedores = fila
        self.marcos_vendedores = []
        opciones = list(self.productos)
        predeterminado = next((op for op, i in self.productos.items() if i == 2), opciones[0] if opciones else "")
        for numero in range(1, 4):
            fila.columnconfigure(numero - 1, weight=1, uniform="vendedores")
            marco = self.tarjeta(fila)
            marco.grid(row=0, column=numero-1, sticky="nsew", padx=3)
            self.marcos_vendedores.append(marco)
            self.etiqueta(marco, f"Vendedor {numero}", 15, True).pack(anchor="w")
            self.etiqueta(marco, "Vendedor", negrita=True).pack(anchor="w")
            vendedor = ttk.Entry(marco, font=self.fuente(10))
            vendedor.insert(0, f"Vendedor {numero}")
            vendedor.configure(state="readonly")
            vendedor.pack(fill="x", pady=(1, 3))
            self.etiqueta(marco, "Producto", negrita=True).pack(anchor="w")
            seleccion = tk.StringVar(value=predeterminado)
            combo = ttk.Combobox(marco, textvariable=seleccion, values=opciones, state="readonly", font=self.fuente(10), width=14)
            combo.pack(fill="x", pady=(1, 3))
            self.etiqueta(marco, "Cantidad solicitada", negrita=True).pack(anchor="w")
            cantidad = tk.StringVar(value="60")
            entrada = ttk.Entry(marco, textvariable=cantidad, font=self.fuente(10), width=14)
            entrada.pack(fill="x", pady=(1, 2))
            disponible = self.etiqueta(marco, color=GRIS)
            disponible.pack(anchor="w")
            self.etiqueta(marco, "Importe solicitado", color=GRIS).pack(anchor="w", pady=(3, 0))
            importe = self.etiqueta(marco, tam=15, negrita=True)
            importe.pack(anchor="w", pady=(0, 3))
            boton = tk.Button(marco, text="Procesar venta", bg=AZUL, fg=BLANCO,
                              activebackground="#17448f", activeforeground=BLANCO,
                              relief="flat", pady=4, font=self.fuente(10), cursor="hand2",
                              command=lambda n=numero: self.procesar_venta(n))
            boton.pack(fill="x")
            estado = self.etiqueta(marco, "Disponible para vender", color=GRIS, wraplength=180, justify="left")
            estado.pack(anchor="w", pady=(3, 0))
            self.paneles[numero] = dict(seleccion=seleccion, cantidad=cantidad,
                                       combo=combo, entrada=entrada, boton=boton,
                                       estado=estado, importe=importe, disponible=disponible)
            seleccion.trace_add("write", lambda *_, n=numero: self.actualizar_importe(n))
            cantidad.trace_add("write", lambda *_, n=numero: self.actualizar_importe(n))
            self.actualizar_importe(numero)
            if not opciones:
                boton.configure(state="disabled")
                estado.configure(text="No hay productos registrados", fg=ROJO)

    def actualizar_importe(self, numero):
        panel = self.paneles[numero]
        i = self.productos.get(panel["seleccion"].get())
        if i is None:
            panel["importe"].configure(text="$0.00")
            panel["disponible"].configure(text="Sin producto", fg=ROJO)
            return
        try:
            cantidad = int(panel["cantidad"].get())
            importe = inventario[i]["precio"] * max(0, cantidad)
            texto = f"${importe:,.2f}"
        except (ValueError, OverflowError):
            texto = "—"
        panel["importe"].configure(text=texto)
        stock = self.stock[i]
        panel["disponible"].configure(
            text=f"Stock disponible: {stock:g}" if stock > 0 else "Producto agotado (0)",
            fg=GRIS if stock > 0 else ROJO)

    # 5. Cada botón crea su propio hilo, sin bloquear la ventana
    def procesar_venta(self, numero):
        if numero in self.activos or self.cerrando:
            return
        panel = self.paneles[numero]
        try:
            cantidad = int(panel["cantidad"].get())
            if cantidad <= 0:
                raise ValueError
        except ValueError:
            panel["estado"].configure(text="Ingresa una cantidad entera mayor a cero.", fg=ROJO)
            return
        id_producto = self.productos.get(panel["seleccion"].get())
        if id_producto is None:
            panel["estado"].configure(text="Selecciona un producto válido.", fg=ROJO)
            return
        # NO se comprueba el stock aquí: lo decide realizar_pedido() con el mutex.
        self.activos.add(numero)
        panel["boton"].configure(state="disabled", text="Procesando...")
        panel["combo"].configure(state="disabled")
        panel["entrada"].configure(state="disabled")
        panel["estado"].configure(text="Pedido enviado / esperando o procesando", fg=AZUL)
        self.boton_reiniciar.configure(state="disabled")
        hilo = threading.Thread(target=ejecutar_pedido, args=(numero, id_producto, cantidad))
        hilo.start()

    # 6. Historial y actualización segura desde el hilo de Tkinter
    def crear_historial(self):
        self.titulo_seccion("Historial de ventas")
        marco = self.tarjeta(self.pagina)
        marco.pack(fill="x", padx=4)
        columnas = ("vendedor", "producto", "cantidad", "estado", "antes", "restante")
        self.historial = ttk.Treeview(marco, columns=columnas, show="headings", height=3)
        for clave, titulo, ancho in zip(columnas, ("Vendedor", "Producto", "Solicitado", "Estado", "Stock antes", "Stock restante"), (100, 130, 80, 205, 85, 95)):
            self.historial.heading(clave, text=titulo)
            self.historial.column(clave, width=ancho, minwidth=42, anchor="center")
        self.historial.tag_configure("aprobada", foreground=VERDE)
        self.historial.tag_configure("rechazada", foreground=ROJO)
        self.historial.tag_configure("error", foreground=ROJO)
        self.historial.pack(side="left", fill="both", expand=True)
        barra = ttk.Scrollbar(marco, orient="vertical", command=self.historial.yview)
        self.historial.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.boton_reiniciar = tk.Button(self.pagina, text="Restablecer inventario", command=self.reiniciar,
                                        bg=BLANCO, fg=TEXTO, relief="groove", padx=8, pady=3, font=self.fuente(10))
        self.boton_reiniciar.pack(anchor="e", pady=(12, 0), padx=4)

    @staticmethod
    def dato_mensaje(mensajes, prefijo):
        return next((m[len(prefijo):].strip() for m in mensajes if m.startswith(prefijo)), "—")

    def revisar_eventos(self):
        while True:
            try:
                numero, id_producto, cantidad, mensajes, error = eventos.get_nowait()
            except queue.Empty:
                break
            panel = self.paneles[numero]
            if error is not None:
                estado, color, tag = "Error: " + error, ROJO, "error"
            elif "VENTA APROBADA" in mensajes:
                self.aprobadas += 1
                self.stock[id_producto] -= cantidad
                estado, color, tag = "Aprobada", VERDE, "aprobada"
            elif "VENTA RECHAZADA" in mensajes:
                self.rechazadas += 1
                estado, color, tag = "Rechazada: stock insuficiente", ROJO, "rechazada"
                if self.dato_mensaje(mensajes, "STOCK RESTANTE").lstrip(": ") in ("0", "0.0"):
                    estado = "Rechazada: producto agotado"
            else:
                estado, color, tag = "Sin resultado reconocido", ROJO, "error"
            antes = self.dato_mensaje(mensajes, "Stock antes:")
            restante = self.dato_mensaje(mensajes, "STOCK RESTANTE").lstrip(": ")
            self.historial.insert("", 0, values=(f"Vendedor {numero}", inventario[id_producto]["nombre"],
                                                cantidad, estado, antes, restante), tags=(tag,))
            panel["estado"].configure(text=estado, fg=color)
            self.activos.discard(numero)
            if not self.cerrando:
                panel["boton"].configure(state="normal", text="Procesar venta")
                panel["combo"].configure(state="readonly")
                panel["entrada"].configure(state="normal")
            # El stock visual refleja cada venta aprobada una sola vez.
            # No vuelve a modificar el inventario real ni espera el mutex.
            self.actualizar_catalogo()
        self.actualizar_indicadores()
        if not self.activos:
            if self.cerrando:
                self.raiz.destroy()
                return
            self.boton_reiniciar.configure(state="normal")
        self.raiz.after(100, self.revisar_eventos)

    def reiniciar(self):
        if self.activos or self.cerrando:
            return
        with mutex:
            for i, cantidad in self.stock_inicial.items():
                inventario[i]["cantidad"] = cantidad
            self.stock = self.stock_inicial.copy()
        self.aprobadas = self.rechazadas = 0
        for item in self.historial.get_children():
            self.historial.delete(item)
        for panel in self.paneles.values():
            panel["estado"].configure(text="Disponible para vender" if self.productos else "No hay productos registrados", fg=GRIS if self.productos else ROJO)
        self.actualizar_catalogo()
        self.actualizar_indicadores()

    def cerrar(self):
        # No destruir la ventana mientras los pedidos están pendientes.
        self.cerrando = True
        for panel in self.paneles.values():
            panel["boton"].configure(state="disabled")
        self.boton_reiniciar.configure(state="disabled")
        if not self.activos:
            self.raiz.destroy()


# EJERCICIO ORIGINAL
if __name__ == "__main__" and "--consola" in sys.argv:
    #EJECICIO 
    h1 = threading.Thread(target=realizar_pedido, args=("Operador 1", 2, 50))
    h2 = threading.Thread(target=realizar_pedido, args=("Operador 2", 2, 50))
    h3 = threading.Thread(target=realizar_pedido, args=("Operador 3", 2, 50))

    h4 = threading.Thread(target=realizar_pedido, args=("Operador 4", 5, 20))
    h5 = threading.Thread(target=realizar_pedido, args=("Operador 5", 5, 10))
    h6 = threading.Thread(target=realizar_pedido, args=("Operador 6", 5, 30))

    h7 = threading.Thread(target=realizar_pedido, args=("Operador 7", 8, 15))
    h8 = threading.Thread(target=realizar_pedido, args=("Operador 8", 8, 15))
    h9 = threading.Thread(target=realizar_pedido, args=("Operador 9", 8, 15))

    h1.start()
    h2.start()
    h3.start()
    h4.start()
    h5.start()
    h6.start()
    h7.start()
    h8.start()
    h9.start()

    h1.join()
    h2.join()
    h3.join()
    h4.join()
    h5.join()
    h6.join()
    h7.join()
    h8.join()
    h9.join()

    print("INVENTARIO FINAL")
    for id_producto, producto in inventario.items():
        print(
            "ID: ", id_producto,
            "Nombre: ", producto["nombre"],
            "Cantidad restante: ", producto["cantidad"]
        )

    print("INVENTARIO FINAL")

# Inicio de la interfaz gráfica
elif __name__ == "__main__":
    raiz = tk.Tk()
    aplicacion = InterfazVentas(raiz)
    raiz.mainloop()
