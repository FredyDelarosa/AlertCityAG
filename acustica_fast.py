import numpy as np
from config import ALPHA, UMBRAL_DB

class ModeloAcusticoFast:
    @staticmethod
    def calcular_cobertura_y_solapamiento(torres, ciudad, umbral_db=UMBRAL_DB):
        if not torres:
            return 0.0, 0.0, None
        
        x_vals = np.linspace(0, ciudad.largo, ciudad.resolucion)
        y_vals = np.linspace(0, ciudad.ancho, ciudad.resolucion)
        X, Y = np.meshgrid(x_vals, y_vals, indexing='ij')
        
        prioridades = ciudad.grid_prioridades
        
        n_torres = len(torres)
        torres_x = np.array([t['x'] for t in torres])
        torres_y = np.array([t['y'] for t in torres])
        torres_pot = np.array([t['potencia'] for t in torres])
        
        dx = X[:, :, np.newaxis] - torres_x[np.newaxis, np.newaxis, :]
        dy = Y[:, :, np.newaxis] - torres_y[np.newaxis, np.newaxis, :]
        distancias = np.sqrt(dx**2 + dy**2)
        distancias = np.maximum(distancias, 0.1)
        
        atenuacion_geometrica = 20 * np.log10(distancias)
        atenuacion_atmosferica = ALPHA * distancias
        sonido_por_torre = torres_pot[np.newaxis, np.newaxis, :] - atenuacion_geometrica - atenuacion_atmosferica
        sonido_por_torre = np.maximum(sonido_por_torre, 0)
        
        sonido_lineal = np.sum(10 ** (sonido_por_torre / 10), axis=2)
        sonido_total_db = 10 * np.log10(np.maximum(sonido_lineal, 1e-10))
        
        cubiertas = sonido_total_db >= umbral_db
        suma_prioridades_cubiertas = np.sum(prioridades[cubiertas])
        suma_prioridades_total = np.sum(prioridades)
        
        if suma_prioridades_total == 0:
            cobertura = 0.0
        else:
            cobertura = (suma_prioridades_cubiertas / suma_prioridades_total) * 100.0
        if n_torres >= 2:
            sonido_max_individual = np.max(sonido_por_torre, axis=2)
            interferencia = (sonido_total_db < sonido_max_individual - 3)
        else:
            interferencia = np.zeros_like(sonido_total_db, dtype=bool)
        
        area_por_celda = (ciudad.largo / ciudad.resolucion) * (ciudad.ancho / ciudad.resolucion)
        area_interferencia = np.sum(interferencia) * area_por_celda
        
        return cobertura, area_interferencia, sonido_total_db
    
    @staticmethod
    def sonido_total_en_punto(x, y, torres, ciudad=None):
        if not torres:
            return 0
    
        suma_lineal = 0
        for torre in torres:
            distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
            distancia = max(distancia, 0.1)
        
            atenuacion = 20 * np.log10(distancia) + ALPHA * distancia
        
            atenuacion_obstaculos = 0.0
            if ciudad is not None and hasattr(ciudad, 'atenuacion_por_obstaculos'):
                atenuacion_obstaculos = ciudad.atenuacion_por_obstaculos(
                    torre['x'], torre['y'], x, y
                )
            dB = torre['potencia'] - atenuacion - atenuacion_obstaculos
            dB = max(dB, 0)
            suma_lineal += 10 ** (dB / 10)
    
        if suma_lineal == 0:
            return 0
    
        return 10 * np.log10(suma_lineal)   
    

    @staticmethod
    def sonido_total_en_punto_con_obstaculos(x, y, torres, ciudad):
        if not torres or ciudad is None:
            return ModeloAcusticoFast.sonido_total_en_punto(x, y, torres)
    
        suma_lineal = 0
        for torre in torres:
            distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
            distancia = max(distancia, 0.1)
        
            atenuacion = 20 * np.log10(distancia) + ALPHA * distancia
        
            atenuacion_obstaculos = ciudad.atenuacion_por_obstaculos(
                torre['x'], torre['y'], x, y
            )
        
            dB = torre['potencia'] - atenuacion - atenuacion_obstaculos
            dB = max(dB, 0)
            suma_lineal += 10 ** (dB / 10)
    
        if suma_lineal == 0:
            return 0
        return 10 * np.log10(suma_lineal)
    
    @staticmethod
    def hay_interferencia_destructiva(x, y, torres, ciudad=None):
        if len(torres) < 2:
            return False
    
        aportes = []
        for torre in torres:
            distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
            distancia = max(distancia, 0.1)
        
            atenuacion = 20 * np.log10(distancia) + ALPHA * distancia
        
            atenuacion_obstaculos = 0.0
            if ciudad is not None and hasattr(ciudad, 'atenuacion_por_obstaculos'):
                atenuacion_obstaculos = ciudad.atenuacion_por_obstaculos(
                    torre['x'], torre['y'], x, y
                )
        
            dB = torre['potencia'] - atenuacion - atenuacion_obstaculos
            aportes.append(max(dB, 0))
    
        max_individual = max(aportes)
    
        suma_lineal = sum(10 ** (a / 10) for a in aportes)
        total = 10 * np.log10(suma_lineal) if suma_lineal > 0 else 0
    
        return total < max_individual - 3