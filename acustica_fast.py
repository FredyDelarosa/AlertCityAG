# acustica_fast.py
# Versión optimizada con vectorización NumPy
# Hasta 100x más rápido que la versión con bucles

import numpy as np
from config import ALPHA, UMBRAL_DB

class ModeloAcusticoFast:
    """
    Modelo de propagación de sonido VECTORIZADO
    Calcula cobertura y solapamiento de TODAS las torres de una vez
    """
    
    @staticmethod
    def calcular_cobertura_y_solapamiento(torres, ciudad, umbral_db=UMBRAL_DB):
        """
        Calcula cobertura y solapamiento de TODAS las torres de una vez
        Usando operaciones vectorizadas de NumPy
        
        Parámetros:
            torres: lista de diccionarios [{'x':, 'y':, 'potencia':}, ...]
            ciudad: objeto Ciudad con grid_prioridades y dimensiones
            umbral_db: decibelios mínimos para considerar zona cubierta
            
        Retorna:
            cobertura_porcentaje: float (0-100)
            area_interferencia: float (metros cuadrados)
            sonido_total_db: matriz 2D con dB en cada punto (para visualización)
        """
        if not torres:
            return 0.0, 0.0, None
        
        # Crear grid de puntos (una sola vez)
        x_vals = np.linspace(0, ciudad.largo, ciudad.resolucion)
        y_vals = np.linspace(0, ciudad.ancho, ciudad.resolucion)
        X, Y = np.meshgrid(x_vals, y_vals)
        
        # Obtener prioridades
        prioridades = ciudad.grid_prioridades
        
        # Extraer datos de torres en arrays (¡mucho más rápido!)
        n_torres = len(torres)
        torres_x = np.array([t['x'] for t in torres])
        torres_y = np.array([t['y'] for t in torres])
        torres_pot = np.array([t['potencia'] for t in torres])
        
        # Calcular distancias de CADA punto a CADA torre (vectorizado)
        # Resultado: matriz de [resolucion, resolucion, n_torres]
        dx = X[:, :, np.newaxis] - torres_x[np.newaxis, np.newaxis, :]
        dy = Y[:, :, np.newaxis] - torres_y[np.newaxis, np.newaxis, :]
        distancias = np.sqrt(dx**2 + dy**2)
        distancias = np.maximum(distancias, 0.1)  # Evitar división por cero
        
        # Calcular sonido de cada torre en cada punto
        atenuacion_geometrica = 20 * np.log10(distancias)
        atenuacion_atmosferica = ALPHA * distancias
        sonido_por_torre = torres_pot[np.newaxis, np.newaxis, :] - atenuacion_geometrica - atenuacion_atmosferica
        sonido_por_torre = np.maximum(sonido_por_torre, 0)
        
        # Suma energética (convertir a lineal, sumar, volver a dB)
        sonido_lineal = np.sum(10 ** (sonido_por_torre / 10), axis=2)
        sonido_total_db = 10 * np.log10(np.maximum(sonido_lineal, 1e-10))
        
        # Calcular cobertura ponderada
        cubiertas = sonido_total_db >= umbral_db
        suma_prioridades_cubiertas = np.sum(prioridades[cubiertas])
        suma_prioridades_total = np.sum(prioridades)
        
        if suma_prioridades_total == 0:
            cobertura = 0.0
        else:
            cobertura = (suma_prioridades_cubiertas / suma_prioridades_total) * 100.0
        
        # Calcular interferencia destructiva
        # Ocurre cuando el sonido total es menor que el máximo individual (por cancelación de fase)
        if n_torres >= 2:
            sonido_max_individual = np.max(sonido_por_torre, axis=2)
            interferencia = (sonido_total_db < sonido_max_individual - 3)
        else:
            interferencia = np.zeros_like(sonido_total_db, dtype=bool)
        
        # Calcular área de interferencia
        area_por_celda = (ciudad.largo / ciudad.resolucion) * (ciudad.ancho / ciudad.resolucion)
        area_interferencia = np.sum(interferencia) * area_por_celda
        
        return cobertura, area_interferencia, sonido_total_db
    
    @staticmethod
    def sonido_total_en_punto(x, y, torres):
        """
        Versión no vectorizada para un solo punto (mantenida por compatibilidad)
        """
        if not torres:
            return 0
        
        suma_lineal = 0
        for torre in torres:
            distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
            distancia = max(distancia, 0.1)
            atenuacion = 20 * np.log10(distancia) + ALPHA * distancia
            dB = torre['potencia'] - atenuacion
            dB = max(dB, 0)
            suma_lineal += 10 ** (dB / 10)
        
        if suma_lineal == 0:
            return 0
        
        return 10 * np.log10(suma_lineal)
    
    @staticmethod
    def hay_interferencia_destructiva(x, y, torres):
        """
        Versión no vectorizada para un solo punto (mantenida por compatibilidad)
        """
        if len(torres) < 2:
            return False
        
        aportes = []
        for torre in torres:
            distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
            distancia = max(distancia, 0.1)
            atenuacion = 20 * np.log10(distancia) + ALPHA * distancia
            dB = torre['potencia'] - atenuacion
            dB = max(dB, 0)
            aportes.append(dB)
        
        max_individual = max(aportes)
        
        # Suma energética
        suma_lineal = sum(10 ** (a / 10) for a in aportes)
        total = 10 * np.log10(suma_lineal) if suma_lineal > 0 else 0
        
        return total < max_individual - 3