import threading
import time


class MonitorPoolConexiones: 
    def __init__ (self):
        # Lista de recursos compartidos disponibles.
        self.disponibles = [1, 2, 3]
        self.en_uso = set()  # Conexiones actualmente ocupadas.

        # Condition combina exclusión mutua y espera entre hilos.
        self.condicion = threading.Condition()

    def obtener_conexion(self, solicitud):
        # Esta sección crítica solo puede ser ejecutada por un hilo.
        with self.condicion:
            while len(self.disponibles) == 0:
                print(solicitud, "Esperando conexion...")
                # Libera el bloqueo mientras espera una conexión libre.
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
            # Sincroniza la devolución del recurso compartido.
            with  self.condicion:

                self.en_uso.remove(conexion)
                self.disponibles.append(conexion)
                print(
                    solicitud, 
                    "LIBERA conexion:" ,  conexion,
                    "| Disponibles:", len(self.disponibles)
                )
                # Despierta a un hilo que espera una conexión disponible.
                self.condicion.notify()
                
    def mostrar_estado(self):
         # Verifica el estado final de los recursos compartidos.
         with self.condicion:
              print("\n============ESTADOFINAL==============")
              print("conexiones disponibles:", self.disponibles)
              print("conexiones en uso:", len(self.en_uso))

              assert len(self.disponibles) == 3
              assert len(self.en_uso) == 0
              assert set(self.disponibles) == {1, 2, 3}

monitor = MonitorPoolConexiones()

def consultar_factura(solicitud):
    # Pide acceso a una conexión antes de iniciar la tarea.
    conexion = monitor.obtener_conexion(solicitud)

    try:
        print(solicitud, "- Consultando factura ...", conexion)
        time.sleep(2)

        print(solicitud, "- Consultada terminada con exito.", conexion)

    finally: 
        # Siempre libera la conexión, aunque ocurra un error.
        monitor.liberar_conexion(solicitud, conexion  )

# Cada hilo representa una solicitud independiente.
h1 = threading.Thread(target=consultar_factura, args=("Solicitud 1",))
h2 = threading.Thread(target=consultar_factura, args=("Solicitud 2",))
h3 = threading.Thread(target=consultar_factura, args=("Solicitud 3",))
h4 = threading.Thread(target=consultar_factura, args=("Solicitud 4",))
h5 = threading.Thread(target=consultar_factura, args=("Solicitud 5",))
h6 = threading.Thread(target=consultar_factura, args=("Solicitud 6",))

# Ejecución paralela: los seis hilos compiten por tres conexiones.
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