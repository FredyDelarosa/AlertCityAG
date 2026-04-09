# individuo.py
# Representación y operaciones de individuos

import random
import copy
import numpy as np
from config import (
    LARGO_CIUDAD, ANCHO_CIUDAD, POTENCIA_MIN, POTENCIA_MAX,
    COSTO_BASE_TORRE, COSTO_POR_DB
)

class Individuo:
    """
    Representa una configuración de torres (un individuo del AG)
    Cada individuo tiene un número variable de torres
    TODAS las coordenadas son RELATIVAS (0 a largo, 0 a ancho)
    """
    
    def __init__(self, torres=None):
        self.torres = torres if torres is not None else []
        self.fitness = None
        self.cobertura = None
        self.cobertura_simple = None
        self.solapamiento = None
        self.costo = None
    
    @staticmethod
    def crear_aleatorio(min_torres, max_torres, ciudad=None, distancia_minima=100):
        """
        Crea un individuo con número aleatorio de torres
        Las torres SOLO se colocan en zonas con calles (prioridad > 0)
        Las coordenadas son RELATIVAS (0 a ciudad.largo, 0 a ciudad.ancho)
        """
        # Favorecer más torres
        r = random.random() ** 0.7
        n_torres = int(min_torres + (max_torres - min_torres) * r)
        n_torres = max(min_torres, min(max_torres, n_torres))
        
        torres = []
        
        if ciudad and hasattr(ciudad, 'grid_prioridades'):
            if hasattr(ciudad, 'obtener_posiciones_torres_validas'):
                valid_positions = ciudad.obtener_posiciones_torres_validas(usar_zona_interes=False)
            else:
                valid_positions = []

            # Buscar celdas con prioridad > 0 (en coordenadas RELATIVAS)
            if not valid_positions:
                resolucion = ciudad.resolucion
                for i in range(resolucion):
                    for j in range(resolucion):
                        if ciudad.grid_prioridades[i, j] > 0:
                            # Centro de celda para una muestra espacial más estable
                            x = ((i + 0.5) / resolucion) * ciudad.largo
                            y = ((j + 0.5) / resolucion) * ciudad.ancho
                            valid_positions.append((x, y))
            
            if valid_positions:
                intentos = 0
                max_intentos = n_torres * 20
                
                while len(torres) < n_torres and intentos < max_intentos:
                    intentos += 1
                    x, y = random.choice(valid_positions)
                    
                    # Verificar distancia mínima
                    valida = True
                    for t in torres:
                        distancia = np.sqrt((t['x'] - x)**2 + (t['y'] - y)**2)
                        if distancia < distancia_minima:
                            valida = False
                            break
                    
                    if valida:
                        torre = {
                            'x': x,
                            'y': y,
                            'potencia': random.uniform(POTENCIA_MIN, POTENCIA_MAX)
                        }
                        torres.append(torre)
                
                # Llenar restantes conservando la restricción de prioridad > 0
                while len(torres) < n_torres:
                    x, y = random.choice(valid_positions)
                    torre = {
                        'x': x,
                        'y': y,
                        'potencia': random.uniform(POTENCIA_MIN, POTENCIA_MAX)
                    }
                    torres.append(torre)
                
                return Individuo(torres)
        
        # Fallback: coordenadas aleatorias
        for _ in range(n_torres):
            torre = {
                'x': random.uniform(0, LARGO_CIUDAD),
                'y': random.uniform(0, ANCHO_CIUDAD),
                'potencia': random.uniform(POTENCIA_MIN, POTENCIA_MAX)
            }
            torres.append(torre)
        
        return Individuo(torres)
    
    @staticmethod
    def copiar(individuo):
        copia = Individuo(copy.deepcopy(individuo.torres))
        copia.fitness = individuo.fitness
        copia.cobertura = individuo.cobertura
        copia.cobertura_simple = individuo.cobertura_simple
        copia.solapamiento = individuo.solapamiento
        copia.costo = individuo.costo
        return copia
    
    def calcular_costo(self):
        costo_total = 0
        for torre in self.torres:
            costo_total += COSTO_BASE_TORRE + (torre['potencia'] * COSTO_POR_DB)
        self.costo = costo_total
        return costo_total
    
    def obtener_n_torres(self):
        return len(self.torres)
    
    def es_valido(self, presupuesto, min_torres, max_torres):
        n_torres = self.obtener_n_torres()
        if n_torres == 0:
            return False
        if n_torres < min_torres or n_torres > max_torres:
            return False
        costo = self.calcular_costo()
        if costo > presupuesto:
            return False
        return True