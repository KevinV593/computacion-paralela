import csv
import threading
import time
import sys
from pathlib import Path

inventario = {}
mutex = threading.Lock()
with open(Path(__file__).with_name('inventario.csv'), 'r', encoding='utf-8-sig') as archivo:
    lector = csv.DictReader(archivo)
    for fila in lector:
        id_producto = int(fila['id_producto'])
        inventario[id_producto] = {
            'nombre': fila['nombre'],
            'categoria': fila['categoria'],
            'precio': float(fila['precio']),
            'cantidad': float(fila['cantidad'])
        }
print('Inventario cargado correctamente.')
for id_producto, producto in inventario.items():
    print('ID: ', id_producto, 'Nombre: ', producto['nombre'],
          'Categoria: ', producto['categoria'], 'Precio: ', producto['precio'],
          'Cantidad: ', producto['cantidad'])


def realizar_pedido(operador, id_producto, cantidad, resultado=None):
    with mutex:
        if id_producto not in inventario:
            print(operador, "- PRODUCTO NO ENCONTRADO")
            if resultado is not None:
                resultado["estado"] = "Producto no encontrado"
            return

        producto = inventario[id_producto]
        print("Operador:", operador)
        print("Producto:", producto["nombre"])
        print("Cantidad solicitada", cantidad)
        print("Stock antes: ", producto["cantidad"])

        time.sleep(1)
        if cantidad < 0:
            print("Cantidad solicitada es incorrecta.")
            estado = "Cantidad incorrecta"
        elif producto ["cantidad"] >= cantidad:
            producto["cantidad"] -= cantidad
            print("VENTA APROBADA")
            estado = "Venta aprobada"
            print("UNIDADES VENDIDAS:", cantidad)
            print("STOCK RESTANTE: ", producto["cantidad"])
        else:
            print("VENTA RECHAZADA")
            estado = "Venta rechazada: stock insuficiente"
            print("STOCK INSUFICIENTE")
            print("STOCK RESTANTE", producto["cantidad"])

        # Registrar el resultado de este pedido dentro del mutex.
        if resultado is not None:
            resultado["estado"] = estado
            resultado["stock"] = producto["cantidad"]


# INTERFAZ GRÁFICA
import tkinter as tk
from tkinter import ttk


class InterfazVentas:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title('Inventario y ventas')
        raiz.geometry('900x520')
        raiz.minsize(650, 450)
        self.hilos = {}
        self.paneles = {}
        self.cerrando = False
        self.stock_inicial = {i: p['cantidad'] for i, p in inventario.items()}
        self.productos = {f"{i} - {p['nombre']}": i for i, p in inventario.items()}
        self.ultima_vista = None

        contenido = ttk.Frame(raiz, padding=12)
        contenido.pack(fill='both', expand=True)
        ttk.Label(contenido, text='INVENTARIO Y VENTAS',
                  font=('TkDefaultFont', 16, 'bold')).pack(anchor='w')
        self.resumen = ttk.Label(contenido)
        self.resumen.pack(anchor='w', pady=5)

        busqueda = ttk.Frame(contenido)
        busqueda.pack(fill='x', pady=4)
        ttk.Label(busqueda, text='Buscar producto:').pack(side='left')
        self.filtro = tk.StringVar()
        ttk.Entry(busqueda, textvariable=self.filtro).pack(
            side='left', fill='x', expand=True, padx=6)
        marco = ttk.Frame(contenido)
        marco.pack(fill='both', expand=True)
        columnas = ('id', 'nombre', 'categoria', 'precio', 'cantidad')
        self.catalogo = ttk.Treeview(marco, columns=columnas, show='headings', height=8)
        for clave, titulo, ancho in zip(
            columnas, ('ID', 'Producto', 'Categoría', 'Precio', 'Stock'),
            (45, 170, 140, 90, 90)
        ):
            self.catalogo.heading(clave, text=titulo)
            self.catalogo.column(clave, width=ancho, anchor='center')
        barra = ttk.Scrollbar(marco, orient='vertical', command=self.catalogo.yview)
        self.catalogo.configure(yscrollcommand=barra.set)
        barra.pack(side='right', fill='y')
        self.catalogo.pack(side='left', fill='both', expand=True)
        self.filtro.trace_add('write', lambda *_: self.actualizar_catalogo())

        vendedores = ttk.Frame(contenido)
        vendedores.pack(fill='x', pady=10)
        opciones = list(self.productos)
        inicial = next((op for op in opciones if self.productos[op] == 1),
                       opciones[0] if opciones else '')
        for numero in range(1, 4):
            vendedores.columnconfigure(numero - 1, weight=1)
            panel = ttk.LabelFrame(vendedores, text=f'Vendedor {numero}', padding=8)
            panel.grid(row=0, column=numero - 1, sticky='nsew', padx=3)
            ttk.Label(panel, text='Producto').pack(anchor='w')
            seleccion = ttk.Combobox(panel, values=opciones, state='readonly', width=18)
            seleccion.set(inicial)
            seleccion.pack(fill='x')
            ttk.Label(panel, text='Cantidad solicitada').pack(anchor='w')
            cantidad = ttk.Entry(panel, width=12)
            cantidad.insert(0, '20')
            cantidad.pack(fill='x')
            boton = ttk.Button(panel, text='Procesar venta',
                               command=lambda n=numero: self.procesar_venta(n))
            boton.pack(fill='x', pady=5)
            estado = ttk.Label(panel, text='Disponible', wraplength=190)
            estado.pack(anchor='w')
            self.paneles[numero] = (seleccion,
                cantidad, 
                boton, 
                estado
            )
            if not opciones:
                boton.configure(state='disabled')

        self.reiniciar_boton = ttk.Button(contenido, text='Restablecer inventario',
                                         command=self.reiniciar)
        self.reiniciar_boton.pack(anchor='e')
        raiz.protocol('WM_DELETE_WINDOW', self.cerrar)
        self.revisar_hilos()

    def procesar_venta(self, numero):
        if self.cerrando or numero in self.hilos:
            return
        seleccion, entrada, boton, estado = self.paneles[numero]
        try:
            cantidad = int(entrada.get())
            if cantidad <= 0:
                raise ValueError
            id_producto = self.productos[seleccion.get()]
        except (ValueError, KeyError):
            estado.configure(text='Selecciona un producto y una cantidad positiva.', foreground='#b42335')
            return

        # La función original es el target directo de cada hilo.
        resultado = {}
        hilo = threading.Thread(
            target=realizar_pedido,
            args=(f'Operador {numero}', id_producto, cantidad, resultado)
        )
        self.hilos[numero] = (hilo, resultado)
        boton.configure(state='disabled')
        seleccion.configure(state='disabled')
        entrada.configure(state='disabled')
        estado.configure(text='Pedido en ejecución o esperando el mutex...', foreground='#2459b8')
        self.reiniciar_boton.configure(state='disabled')
        hilo.start()

    def actualizar_catalogo(self):
        # No bloquear Tkinter mientras realizar_pedido mantiene el mutex.
        if not mutex.acquire(blocking=False):
            return
        try:
            filas = [(i, p['nombre'], p['categoria'], p['precio'], p['cantidad'])
                     for i, p in inventario.items()]
        finally:
            mutex.release()
        filtro = self.filtro.get().strip().casefold()
        vista = (filas, filtro)
        if vista == self.ultima_vista:
            return
        self.ultima_vista = vista
        for item in self.catalogo.get_children():
            self.catalogo.delete(item)
        for i, nombre, categoria, precio, cantidad in filas:
            if filtro in f'{i} {nombre} {categoria}'.casefold():
                self.catalogo.insert('', 'end', values=(
                    i, nombre, categoria, f'${precio:.2f}', f'{cantidad:g}'))
        total = sum(fila[4] for fila in filas)
        self.resumen.configure(text=f'Productos: {len(filas)} | Stock total: {total:g}')

    def revisar_hilos(self):
        for numero, (hilo, resultado) in list(self.hilos.items()):
            if not hilo.is_alive():
                del self.hilos[numero]
                seleccion, entrada, boton, estado = self.paneles[numero]
                mensaje = resultado.get('estado', 'Error al procesar pedido')
                if 'stock' in resultado:
                    mensaje += f"\nStock restante: {resultado['stock']:g}"
                color = '#16734a' if resultado.get('estado') == 'Venta aprobada' else '#b42335'
                estado.configure(text=mensaje, foreground=color)
                if not self.cerrando:
                    seleccion.configure(state='readonly')
                    entrada.configure(state='normal')
                    boton.configure(state='normal')
        if self.cerrando and not self.hilos:
            self.raiz.destroy()
            return
        self.actualizar_catalogo()
        if not self.cerrando and not self.hilos:
            self.reiniciar_boton.configure(state='normal')
        self.raiz.after(200, self.revisar_hilos)

    def reiniciar(self):
        if self.hilos or self.cerrando:
            return
        with mutex:
            for i, cantidad in self.stock_inicial.items():
                inventario[i]['cantidad'] = cantidad
        for _, _, _, estado in self.paneles.values():
            estado.configure(text='Disponible', foreground='')
        self.actualizar_catalogo()

    def cerrar(self):
        self.cerrando = True
        self.reiniciar_boton.configure(state='disabled')
        for _, _, boton, _ in self.paneles.values():
            boton.configure(state='disabled')


# EJERCICIO ORIGINAL
if __name__ == '__main__' and '--consola' in sys.argv:
    pedidos = [(2, 50), (2, 50), (2, 50), (5, 20), (5, 10), (5, 30),
               (8, 15), (8, 15), (8, 15)]
    hilos = [threading.Thread(target=realizar_pedido,
                              args=(f'Operador {n}', i, cantidad))
             for n, (i, cantidad) in enumerate(pedidos, 1)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    print('INVENTARIO FINAL')
    for i, producto in inventario.items():
        print('ID: ', i, 'Nombre: ', producto['nombre'],
              'Cantidad restante: ', producto['cantidad'])
elif __name__ == '__main__':
    raiz = tk.Tk()
    aplicacion = InterfazVentas(raiz)
    raiz.mainloop()
