import csv
import threading
import time

# Lista que almacenará los registros del clima.
datos = []

# Lee el archivo CSV desde la carpeta actual.
with open("clima_5000.csv", "r", encoding="utf-8") as archivo:
    lector = csv.DictReader(archivo)
    for fila in lector:
        datos.append({
            "hora": int(fila["hora"]),
            "temperatura": float(fila["temperatura"]),
            "humedad": float(fila["humedad"]),
            "presion": float(fila["presion"]),
            "viento": float(fila["viento"])
        })
    print("Registros Totales: ", len(datos))
    
    if len(datos) < 24:
        raise ValueError("Al menos debe tener 24 registros: ")

    # Predicción y número máximo de hilos simultáneos.
    horas_futuras = 48
    semaforo = threading.Semaphore(2)
    
    # Evita que varios hilos escriban resultados al mismo tiempo.
    mutex = threading.Lock()
    resultados = {}

    def predecir (variable, horas):
        # Obtiene la hora futura y selecciona registros equivalentes.
        hora_objetivo = datos[-1]["hora"] + horas
        registros = []

        for fila in datos:
            if fila["hora"] % 24 == hora_objetivo % 24:
                registros.append(fila[variable])

        if not registros:
            raise ValueError(f"No se encontraron registros para la hora {hora_objetivo}.")

        # Usa el promedio como valor de predicción.
        promedio = sum(registros) / len(registros)
        return promedio

    # Hilo 1: calcula la temperatura.
    def hilo_temperatura():
        with semaforo:
            temperatura = predecir("temperatura", horas_futuras)
            time.sleep(2)
            with mutex:
                resultados["temperatura"] = round(temperatura, 2)
                print(f"H1: Predicción de temperatura para dentro de {horas_futuras} horas: {resultados['temperatura']} °C")

    # Hilo 2: calcula la humedad.
    def hilo_humedad():
        with semaforo:
            humedad = predecir("humedad", horas_futuras)
            time.sleep(2)
            with mutex:
                resultados["humedad"] = round(humedad, 2)
                print(f"H2: Predicción de humedad para dentro de {horas_futuras} horas: {resultados['humedad']} %")

    # Hilo 3: calcula la presión.
    def hilo_presion():
        with semaforo:
            presion = predecir("presion", horas_futuras)
            time.sleep(2)
            with mutex:
                resultados["presion"] = round(presion, 2)
                print(f"H3: Predicción de presión para dentro de {horas_futuras} horas: {resultados['presion']} hPa")

    # Hilo 4: calcula el viento.
    def hilo_viento():
        with semaforo:
            viento = predecir("viento", horas_futuras)
            time.sleep(2)
            with mutex:
                resultados["viento"] = round(viento, 2)
                print(f"H4: Predicción de viento para dentro de {horas_futuras} horas: {resultados['viento']} m/s")

    # Mide el tiempo desde la creación de los hilos.
    inicio = time.perf_counter()

    # Crea un hilo para cada variable climática.
    h1 = threading.Thread(target=hilo_temperatura)
    h2 = threading.Thread(target=hilo_humedad)
    h3 = threading.Thread(target=hilo_presion)
    h4 = threading.Thread(target=hilo_viento)

    # Inicia los cuatro hilos.
    h1.start()
    h2.start()
    h3.start()
    h4.start()

    # Espera a que todos los hilos terminen.
    h1.join()
    h2.join()
    h3.join()
    h4.join()

    # Muestra los resultados finales y el tiempo total.
    fin = time.perf_counter()
    print(f"\nPrediccion Climatica")
    print(f"Horas Futuras: {horas_futuras}")
    print("Temperatura: ", resultados["temperatura"], "°C")
    print("Humedad: ", resultados["humedad"], "%")
    print("Presion: ", resultados["presion"], "hPa")
    print("Viento: ", resultados["viento"], "m/s")

    print(f"Tiempo de ejecución: {round(fin - inicio, 2)} segundos")

#PREDECIR 21 HORAS despues de la Hora 48
#PREDECIR 72 HORAS despues del ultimo registro