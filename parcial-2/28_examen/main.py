import csv
import threading
import time

#TRES CONEXIONES
#600 PLANILLAS
#6 HILOS

class MonitorPoolConexiones: 

    def __init__ (self):
        self.num_conexiones = 3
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

def cargar_planillas():
    with open("consumo_electrico.csv", "r", encoding="utf-8") as archivo:
        lector = csv.DictReader(archivo)
        planillas = list(lector)
    return planillas

planillas = cargar_planillas()
print("Facturas cargadas: ", len(planillas))

if len(planillas) != 600:
    raise ValueError("Se requieren exactamente 600 facturas.")

planillas_h1 = planillas[0:100] 
planillas_h2 = planillas[100:200]  
planillas_h3 = planillas[200:300]
planillas_h4 = planillas[300:400]
planillas_h5 = planillas[400:500]
planillas_h6 = planillas[500:600]

# Permite compartir solo cuatro conexiones entre ocho hilos.
monitor = MonitorPoolConexiones()

correctos = 0
incorrectos = 0

def consultar_planillas(solicitud, planillas_asignadas):
    global correctos, incorrectos

    for planilla in planillas_asignadas:
        # Espera una conexión disponible antes de procesar.
        conexion = monitor.obtener_conexion(solicitud)
        try:
            print(
                solicitud, 
                  "- Consultando planillas:", 
                  #planilla["id_planilla"], 
                  "| Conexión: ", conexion
                  )
            consumo_kwh = float(planilla["consumo_kwh"])
            tarifa = float(planilla["tarifa"])
            total_registrado = float(planilla["total_registrado"])
            
            total_calculado = round(tarifa * consumo_kwh, 2)

            # Protege las variables compartidas correctos e incorrectos.
            with monitor.condicion:
                if total_registrado == total_calculado:
                    estado = "Correcto"
                    correctos += 1
                else:
                    estado = "Incorrecto"
                    incorrectos += 1
            time.sleep(0.1)  # Simula el tiempo de procesamiento
            print(
                solicitud, 
                "- Consulta terminada para planilla:", 
                #planillas["id_planilla"],
                "| Total registrado:", total_registrado, 
                "| Total calculado:", total_calculado,
                "| Estado:", estado
            )

        finally:
            monitor.liberar_conexion(solicitud, conexion)

# Cada hilo procesa un bloque de 100 roles de pago.
h1 = threading.Thread(target=consultar_planillas, args=("Solicitud 1", planillas_h1))
h2 = threading.Thread(target=consultar_planillas, args=("Solicitud 2", planillas_h2))
h3 = threading.Thread(target=consultar_planillas, args=("Solicitud 3", planillas_h3))
h4 = threading.Thread(target=consultar_planillas, args=("Solicitud 4", planillas_h4))
h5 = threading.Thread(target=consultar_planillas, args=("Solicitud 5", planillas_h5))
h6 = threading.Thread(target=consultar_planillas, args=("Solicitud 6", planillas_h6))

# Mide el tiempo de ejecución paralela.
inicio = time.perf_counter()

# Inicia los ocho hilos simultáneamente.
h1.start()
h2.start()
h3.start()
h4.start()
h5.start()
h6.start()


# Espera a que todos los hilos terminen.
h1.join()
h2.join()
h3.join()
h4.join()
h5.join()
h6.join()

fin = time.perf_counter()

print("Tiempo de ejecución:", fin - inicio, "segundos")

print("\n============ RESULTADOS ============")
print("Roles procesados:", correctos + incorrectos)
print("Roles correctos:", correctos)
print("Roles incorrectos:", incorrectos)

monitor.mostrar_estado()