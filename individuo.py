# individuo.py
# Representación y operaciones de individuos

import random
import copy
from config import (
    LARGO_CIUDAD, ANCHO_CIUDAD, POTENCIA_MIN, POTENCIA_MAX,
    COSTO_BASE_TORRE, COSTO_POR_DB
)

class Individuo:
    """
    Representa una configuración de torres (un individuo del AG)
    Cada individuo tiene un número variable de torres
    """
    
    def __init__(self, torres=None):
        """
        torres: lista de diccionarios [{'x':, 'y':, 'potencia':}, ...]
        """
        self.torres = torres if torres is not None else []
        self.fitness = None
        self.cobertura = None
        self.solapamiento = None
        self.costo = None
    
    @staticmethod
    def crear_aleatorio(min_torres, max_torres):
        """
        Crea un individuo con número aleatorio de torres
        """
        n_torres = random.randint(min_torres, max_torres)
        torres = []
        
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
        """Crea una copia profunda de un individuo"""
        return Individuo(copy.deepcopy(individuo.torres))
    
    def calcular_costo(self):
        """
        Calcula el costo total de instalación
        Costo = sumatoria(costo_base + potencia * costo_por_dB)
        """
        costo_total = 0
        for torre in self.torres:
            costo_total += COSTO_BASE_TORRE + (torre['potencia'] * COSTO_POR_DB)
        self.costo = costo_total
        return costo_total
    
    def obtener_n_torres(self):
        """Retorna el número de torres del individuo"""
        return len(self.torres)
    
    def es_valido(self, presupuesto, min_torres, max_torres):
        """
        Verifica si el individuo cumple las restricciones básicas
        """
        n_torres = self.obtener_n_torres()
        
        # Si no hay torres, no es válido
        if n_torres == 0:
            return False
        
        # Verificar rango de torres
        if n_torres < min_torres or n_torres > max_torres:
            return False
        
        # Verificar presupuesto
        costo = self.calcular_costo()
        if costo > presupuesto:
            return False
        
        return True