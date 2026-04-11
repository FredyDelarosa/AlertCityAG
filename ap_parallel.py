from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import multiprocessing

from ag import AlgoritmoGenetico

class AlgoritmoGeneticoParallel(AlgoritmoGenetico):
    
    def evaluar_poblacion_paralela(self, poblacion):
        with ThreadPoolExecutor(max_workers=multiprocessing.cpu_count()) as executor:
            futures = [executor.submit(self.evaluar_fitness, ind) for ind in poblacion]
            resultados = [f.result() for f in futures]
        return poblacion
    
    def evolucionar(self, poblacion_inicial, generaciones):
        poblacion = poblacion_inicial
        
        for gen in range(generaciones):
            poblacion = self.evaluar_poblacion_paralela(poblacion)
        