# ag_parallel.py
# Versión con procesamiento paralelo

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import multiprocessing

from ag import AlgoritmoGenetico

class AlgoritmoGeneticoParallel(AlgoritmoGenetico):
    """Versión con evaluación paralela de individuos"""
    
    def evaluar_poblacion_paralela(self, poblacion):
        """Evalúa todos los individuos en paralelo"""
        with ThreadPoolExecutor(max_workers=multiprocessing.cpu_count()) as executor:
            # Enviar todos los individuos para evaluación
            futures = [executor.submit(self.evaluar_fitness, ind) for ind in poblacion]
            # Esperar resultados
            resultados = [f.result() for f in futures]
        return poblacion
    
    def evolucionar(self, poblacion_inicial, generaciones):
        """Versión con evaluación paralela por generación"""
        poblacion = poblacion_inicial
        
        for gen in range(generaciones):
            # Evaluar población en paralelo
            poblacion = self.evaluar_poblacion_paralela(poblacion)
            
            # Resto del algoritmo igual...
            # (selección, cruce, mutación, poda)