import csv
import threading
import time

class MonitorPoolConexiones: 

    def __init__ (self):
        self.disponibles = [ 1, 2, 3, 4] # Recursos Disponibles
        self.en_uso = set() # Recursos En Uso
        self.condicion = threading.Condition() # Condición Para Sincronización

    def obtener_conexion(self, solicitud):
        with self.condicion: # Bloquea Acceso A Sección Crítica
            while len(self.disponibles) == 0:
                print(solicitud, "Esperando conexion...")
                self.condicion.wait() #espera hasta que haya un recurso disponible 

            conexion = self.disponibles.pop(0) # obtiene un recurso disponible 
            self.en_uso.add(conexion)
            print (
                solicitud, "- OBTIENE conexion:" ,  conexion,
                "| Disponibles:", len(self.disponibles)
            )

            return conexion 

    def  liberar_conexion(self, solicitud, conexion):
            with  self.condicion:

                self.en_uso.remove(conexion) #libera uno de los tres elementos, de manera ordenada 
                self.disponibles.append(conexion)
                print(
                    solicitud, 
                    "LIBERA conexion:" ,  conexion,
                    "| Disponibles:", len(self.disponibles)
                )
                self.condicion.notify() #notifica a un hilo que está esperando que hay un recurso disponible
                
    def mostrar_estado(self):
         with self.condicion:
              print("\n============ESTADOFINAL==============")
              print("conexiones disponibles:", self.disponibles)
              print("conexiones en uso:", len(self.en_uso))

              assert len(self.disponibles) == 3
              assert len(self.en_uso) == 0
              assert set(self.disponibles) == {1, 2, 3}

def cargar_facturas():
    with open("facturas.csv", "r", encoding="utf-8") as archivo:
        lector = csv.DictReader(archivo)
        facturas = list(lector)
    return facturas

facturas = cargar_facturas()
print("Facturas cargadas: ", len(facturas))

if len(facturas) != 600:
    raise ValueError("Se requieren exactamente 600 facturas.")

facturas_h1 = facturas[0:100]  # Primer hilo procesa las primeras 100 facturas
facturas_h2 = facturas[100:200]  
facturas_h3 = facturas[200:300]
facturas_h4 = facturas[300:400]
facturas_h5 = facturas[400:500]
facturas_h6 = facturas[500:600]

monitor = MonitorPoolConexiones()

def consultar_factura(solicitud, facturas_asignadas):
    for factura in facturas_asignadas:
        conexion = monitor.obtener_conexion(solicitud)
        try:
            print(
                solicitud, 
                  "- Consultando factura:", 
                  factura["id_factura"], 
                  "| Conexión: ", conexion
                  )
            subtotal = float(factura["subtotal"])
            iva = float(factura["iva"])
            total_registrado = float(factura["total_registrado"])
            
            total_calculado = round(subtotal + (subtotal * iva/100), 2)
            if total_registrado == total_calculado:
                estado = "Correcto"
            else:
                estado = "Incorrecto"
            time.sleep(2)  # Simula el tiempo de procesamiento
            print(
                solicitud, 
                "- Consulta terminada para factura:", 
                factura["id_factura"],
                "| Total registrado:", total_registrado, 
                "| Total calculado:", total_calculado,
                "| Estado:", estado
            )

        finally:
            monitor.liberar_conexion(solicitud, conexion)
h1 = threading.Thread(target=consultar_factura, args=("Solicitud 1", facturas_h1))
h2 = threading.Thread(target=consultar_factura, args=("Solicitud 2", facturas_h2))
h3 = threading.Thread(target=consultar_factura, args=("Solicitud 3", facturas_h3))
h4 = threading.Thread(target=consultar_factura, args=("Solicitud 4", facturas_h4))
h5 = threading.Thread(target=consultar_factura, args=("Solicitud 5", facturas_h5))
h6 = threading.Thread(target=consultar_factura, args=("Solicitud 6", facturas_h6))

h1.start()
h2.start()
h3.start()
h4.start()
h5.start()
h6.start()

h1.join()
h2.join()
h3.join()
h4.join()
h5.join()
h6.join()

monitor.mostrar_estado()