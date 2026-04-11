import numpy as np
from config import ALPHA

class ModeloAcustico:
    @staticmethod
    def calcular_distancia(x1, y1, x2, y2):
        return np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    @staticmethod
    def sonido_recibido(punto_x, punto_y, torre):
        distancia = ModeloAcustico.calcular_distancia(
            punto_x, punto_y, torre['x'], torre['y']
        )
        
        if distancia < 0.1:
            distancia = 0.1
        
        atenuacion_geometrica = 20 * np.log10(distancia)
        
        atenuacion_atmosferica = ALPHA * distancia
        
        dB_recibido = torre['potencia'] - atenuacion_geometrica - atenuacion_atmosferica
        
        return max(dB_recibido, 0)
    
    @staticmethod
    def sonido_total_en_punto(punto_x, punto_y, torres):
        if not torres:
            return 0
        
        suma_lineal = 0
        for torre in torres:
            dB = ModeloAcustico.sonido_recibido(punto_x, punto_y, torre)
            suma_lineal += 10 ** (dB / 10)
        
        if suma_lineal == 0:
            return 0
        
        return 10 * np.log10(suma_lineal)
    
    @staticmethod
    def hay_interferencia_destructiva(punto_x, punto_y, torres):
        if len(torres) < 2:
            return False
        
        aportes = []
        for torre in torres:
            dB = ModeloAcustico.sonido_recibido(punto_x, punto_y, torre)
            aportes.append(dB)
        
        max_individual = max(aportes)
        total = ModeloAcustico.sonido_total_en_punto(punto_x, punto_y, torres)
        
        return total < max_individual - 3