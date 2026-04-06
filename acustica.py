# acustica.py
# Modelo de propagación de sonido

import numpy as np
from config import ALPHA

class ModeloAcustico:
    """
    Modelo de propagación de sonido
    FASE 1: Solo atenuación por distancia
    FASE 2: Incluirá obstáculos y topografía
    """
    
    @staticmethod
    def calcular_distancia(x1, y1, x2, y2):
        """Calcula distancia euclidiana entre dos puntos"""
        return np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    @staticmethod
    def sonido_recibido(punto_x, punto_y, torre):
        """
        Calcula los decibelios que llegan desde una torre a un punto
        
        Fórmula: dB_recibido = dB_emitido - 20*log10(distancia) - alpha*distancia
        
        punto_x, punto_y: coordenadas del punto a evaluar
        torre: diccionario con 'x', 'y', 'potencia'
        """
        distancia = ModeloAcustico.calcular_distancia(
            punto_x, punto_y, torre['x'], torre['y']
        )
        
        # Evitar división por cero en distancia = 0
        if distancia < 0.1:
            distancia = 0.1
        
        # Atenuación geométrica (esparcimiento esférico)
        atenuacion_geometrica = 20 * np.log10(distancia)
        
        # Atenuación atmosférica
        atenuacion_atmosferica = ALPHA * distancia
        
        dB_recibido = torre['potencia'] - atenuacion_geometrica - atenuacion_atmosferica
        
        return max(dB_recibido, 0)  # No puede ser negativo
    
    @staticmethod
    def sonido_total_en_punto(punto_x, punto_y, torres):
        """
        Calcula el sonido total en un punto considerando todas las torres
        Suma energética (suma de potencias en escala lineal)
        """
        if not torres:
            return 0
        
        # Suma energética: convertir a lineal, sumar, convertir a dB
        suma_lineal = 0
        for torre in torres:
            dB = ModeloAcustico.sonido_recibido(punto_x, punto_y, torre)
            suma_lineal += 10 ** (dB / 10)
        
        if suma_lineal == 0:
            return 0
        
        return 10 * np.log10(suma_lineal)
    
    @staticmethod
    def hay_interferencia_destructiva(punto_x, punto_y, torres):
        """
        Detecta si hay interferencia destructiva en un punto
        Ocurre cuando el sonido total es significativamente menor
        que el máximo individual
        """
        if len(torres) < 2:
            return False
        
        aportes = []
        for torre in torres:
            dB = ModeloAcustico.sonido_recibido(punto_x, punto_y, torre)
            aportes.append(dB)
        
        max_individual = max(aportes)
        total = ModeloAcustico.sonido_total_en_punto(punto_x, punto_y, torres)
        
        # Si el total es más de 3 dB menor que el máximo, hay cancelación
        return total < max_individual - 3