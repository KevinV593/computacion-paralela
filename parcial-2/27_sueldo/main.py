import csv
import threading
import time
import matplotlib.pyplot as plt

class MonitorPoolConexiones: 

    def __init__ (self):
        # Controla cuántos hilos pueden consultar al mismo tiempo.
        self.num_conexiones = 4
        self.disponibles = list(range(1, self.num_conexiones + 1))
        self.en_uso = set()
        # Condición que sincroniza recursos compartidos y hilos en espera.
        self.condicion = threading.Condition()

    def obtener_conexion(self, solicitud):
        # Entra a la sección crítica protegida por el monitor.
        with self.condicion:
            while len(self.disponibles) == 0:
                print(solicitud, "esta en espera de una conexion...")
                # Espera sin consumir CPU y libera el bloque temporalmente.
                self.condicion.wait()

            # Asigna una conexión al hilo solicitante.
            conexion = self.disponibles.pop(0)
            self.en_uso.add(conexion)
            print (
                solicitud, "- OBTIENE conexion:" ,  conexion,
                "| Disponibles:", len(self.disponibles)
            )

            return conexion 

    def  liberar_conexion(self, solicitud, conexion):
            # Devuelve la conexión de forma sincronizada.
            with  self.condicion:

                self.en_uso.remove(conexion)
                self.disponibles.append(conexion)
                print(
                    solicitud, 
                    "LIBERA conexion:" ,  conexion,
                    "| Disponibles:", len(self.disponibles)
                )
                # Despierta a un hilo que esperaba una conexión.
                self.condicion.notify()
                
    def mostrar_estado(self):
         # Verifica que todas las conexiones hayan sido liberadas.
         with self.condicion:
              print("\n============ ESTADO FINAL ============")
              print("conexiones disponibles:", self.disponibles)
              print("conexiones en uso:", len(self.en_uso))

              assert len(self.disponibles) == self.num_conexiones
              assert len(self.en_uso) == 0
              assert set(self.disponibles) == set(range(1, self.num_conexiones + 1))

def cargar_facturas():
    # Lee los 800 roles de pago desde el archivo CSV.
    with open("roles_pago.csv", "r", encoding="utf-8") as archivo:
        lector = csv.DictReader(archivo)
        facturas = list(lector)
    return facturas

facturas = cargar_facturas()
print("Facturas cargadas: ", len(facturas))

if len(facturas) != 800:
    raise ValueError("Se requieren exactamente 800 facturas.")

pagos_h1 = facturas[0:100] 
pagos_h2 = facturas[100:200]  
pagos_h3 = facturas[200:300]
pagos_h4 = facturas[300:400]
pagos_h5 = facturas[400:500]
pagos_h6 = facturas[500:600]
pagos_h7 = facturas[600:700]
pagos_h8 = facturas[700:800]

# Permite compartir solo cuatro conexiones entre ocho hilos.
monitor = MonitorPoolConexiones()

correctos = 0
incorrectos = 0

def consultar_pago(solicitud, pagos_asignados):
    global correctos, incorrectos

    # Procesa 100 roles asignados a este hilo.
    for pago in pagos_asignados:
        # Espera una conexión disponible antes de procesar.
        conexion = monitor.obtener_conexion(solicitud)
        try:
            print(
                solicitud, 
                  "- Consultando roles de pago:", 
                  pago["id_empleado"], 
                  "| Conexión: ", conexion
                  )
            sueldo_base = float(pago["sueldo_base"])
            bonificacion = float(pago["bonificacion"])
            descuento = float(pago["descuento"])
            total_registrado = float(pago["total_registrado"])
            
            total_calculado = round(sueldo_base + bonificacion - descuento, 2)

            # Protege las variables compartidas correctos e incorrectos.
            with monitor.condicion:
                if total_registrado == total_calculado:
                    estado = "Correcto"
                    correctos += 1
                else:
                    estado = "Incorrecto"
                    incorrectos += 1
            time.sleep(0.5)  # Simula el tiempo de procesamiento
            print(
                solicitud, 
                "- Consulta terminada para rol de pago:", 
                pago["id_empleado"],
                "| Total registrado:", total_registrado, 
                "| Total calculado:", total_calculado,
                "| Estado:", estado
            )

        finally:
            monitor.liberar_conexion(solicitud, conexion)

# Cada hilo procesa un bloque de 100 roles de pago.
h1 = threading.Thread(target=consultar_pago, args=("Solicitud 1", pagos_h1))
h2 = threading.Thread(target=consultar_pago, args=("Solicitud 2", pagos_h2))
h3 = threading.Thread(target=consultar_pago, args=("Solicitud 3", pagos_h3))
h4 = threading.Thread(target=consultar_pago, args=("Solicitud 4", pagos_h4))
h5 = threading.Thread(target=consultar_pago, args=("Solicitud 5", pagos_h5))
h6 = threading.Thread(target=consultar_pago, args=("Solicitud 6", pagos_h6))
h7 = threading.Thread(target=consultar_pago, args=("Solicitud 7", pagos_h7))
h8 = threading.Thread(target=consultar_pago, args=("Solicitud 8", pagos_h8))

# Mide el tiempo de ejecución paralela.
inicio = time.perf_counter()

# Inicia los ocho hilos simultáneamente.
h1.start()
h2.start()
h3.start()
h4.start()
h5.start()
h6.start()
h7.start()
h8.start()

# Espera a que todos los hilos terminen.
h1.join()
h2.join()
h3.join()
h4.join()
h5.join()
h6.join()
h7.join()
h8.join()

fin = time.perf_counter()

print("Tiempo de ejecución:", fin - inicio, "segundos")

print("\n============ RESULTADOS ============")
print("Roles procesados:", correctos + incorrectos)
print("Roles correctos:", correctos)
print("Roles incorrectos:", incorrectos)

monitor.mostrar_estado()

# GRÁFICAS DE RESULTADOS
# Mediciones del informe (2, 4 y 8 conexiones). Actualizar la lista al repetir las pruebas.
conexiones = ['2 conexiones', '4 conexiones', '8 conexiones']
tiempos = [200.155634061, 100.07934610999973, 50.08587137099994]

plt.rcParams.update({'font.size': 12})
plt.figure(figsize=(7, 3.8))
barras = plt.bar(conexiones, tiempos, color=['#d99a36', '#3978ba', '#16834a'])

for barra in barras:
    altura = barra.get_height()
    plt.text(barra.get_x() + barra.get_width() / 2,
             altura + max(tiempos) * 0.015,
             f'{altura:.4f} s'.replace('.', ','), ha='center', fontsize=12)

plt.title('Comparación de tiempos de ejecución')
plt.xlabel('Cantidad de conexiones (8 hilos, 800 registros)')
plt.ylabel('Tiempo de ejecución (segundos)')
plt.grid(axis='y', linestyle='--', alpha=0.4)
plt.ylim(0, max(tiempos) * 1.20)
plt.tight_layout()
plt.savefig('rendimiento_conexiones.png', dpi=300, bbox_inches='tight')

# Los contadores corresponden a la ejecución actual del programa.
plt.figure(figsize=(7, 4.3))
barras = plt.bar(['Correctos', 'Incorrectos'], [correctos, incorrectos],
                 color=['#16834a', '#c0392b'])
for barra in barras:
    altura = barra.get_height()
    plt.text(barra.get_x() + barra.get_width() / 2,
             altura + max(correctos + incorrectos, 1) * 0.015,
             f'{altura:.0f}', ha='center', fontsize=12)

plt.title('Validación de roles de pago')
plt.xlabel('Estado de la validación')
plt.ylabel('Número de roles de pago')
plt.grid(axis='y', linestyle='--', alpha=0.4)
plt.ylim(0, max(correctos + incorrectos, 1) * 1.10)
plt.tight_layout()
plt.savefig('validacion_roles.png', dpi=300, bbox_inches='tight')

plt.show()