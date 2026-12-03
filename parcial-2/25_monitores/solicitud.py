import threading
import time


class MonitorPoolConexiones: 
    def __init__ (self):
        self.disponibles = [ 1, 2, 3] #recursos disponibles
        self.en_uso = set() #recursos en  uso
        self.condicion = threading.Condition() #condición para sincronización
    def obtener_conexion(self, solicitud):
        with self.condicion: #bloquea el acceso a la sección crítica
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

monitor = MonitorPoolConexiones()

def consultar_factura(solicitud):
    conexion = monitor.obtener_conexion(solicitud) #SOLICITUD 1

    try:
        print(solicitud, "- Consultando factura ...", conexion)
        time.sleep(2)

        print(solicitud, "- Consultada terminada con exito.", conexion)

    finally: 
        monitor.liberar_conexion(solicitud, conexion  )

h1 = threading.Thread(target=consultar_factura, args=("Solicitud 1",))
h2 = threading.Thread(target=consultar_factura, args=("Solicitud 2",))
h3 = threading.Thread(target=consultar_factura, args=("Solicitud 3",))
h4 = threading.Thread(target=consultar_factura, args=("Solicitud 4",))
h5 = threading.Thread(target=consultar_factura, args=("Solicitud 5",))
h6 = threading.Thread(target=consultar_factura, args=("Solicitud 6",))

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