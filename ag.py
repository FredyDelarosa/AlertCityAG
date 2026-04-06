# ag.py
# Algoritmo Genético: selección, cruce, mutación, poda
# Versión OPTIMIZADA con vectorización NumPy y caché

import random
import copy
import numpy as np
from individuo import Individuo
from config import PROB_CRUCE, PROB_MUTACION, ELITISMO, TAMANO_TORNEO, POTENCIA_MIN, POTENCIA_MAX
from acustica_fast import ModeloAcusticoFast

class AlgoritmoGenetico:
    """
    Implementa las operaciones del Algoritmo Genético
    Versión optimizada con:
    - Cálculo vectorizado de cobertura (NumPy)
    - Caché de resultados para evitar recálculos
    """
    
    def __init__(self, modelo_acustico, ciudad, presupuesto, min_torres, max_torres):
        self.modelo = modelo_acustico
        self.ciudad = ciudad
        self.presupuesto = presupuesto
        self.min_torres = min_torres
        self.max_torres = max_torres
        self.cache_resultados = {}  # Caché para resultados ya calculados
    
    def _hash_torres(self, torres):
        """
        Genera un hash único para una configuración de torres
        Permite identificar configuraciones idénticas en el caché
        """
        # Ordenar torres para que configuraciones equivalentes tengan el mismo hash
        torres_ordenadas = sorted([(round(t['x'], 2), round(t['y'], 2), round(t['potencia'], 2)) for t in torres])
        return hash(tuple(torres_ordenadas))
    
    def evaluar_fitness(self, individuo):
        """
        Calcula la aptitud de un individuo
        Aptitud = (cobertura_norm) × (1/(1+solapamiento_norm)) × (1/(1+costo_norm))
        
        Versión optimizada con:
        - Vectorización NumPy para cálculos de sonido
        - Caché para evitar recálculos
        """
        # Verificar restricciones básicas
        if not individuo.es_valido(self.presupuesto, self.min_torres, self.max_torres):
            individuo.fitness = 0.0
            individuo.cobertura = 0.0
            individuo.solapamiento = 0.0
            individuo.costo = individuo.calcular_costo() if individuo.torres else 0
            return 0.0
        
        # Verificar caché
        hash_key = self._hash_torres(individuo.torres)
        if hash_key in self.cache_resultados:
            resultado = self.cache_resultados[hash_key]
            individuo.fitness = resultado['fitness']
            individuo.cobertura = resultado['cobertura']
            individuo.solapamiento = resultado['solapamiento']
            individuo.costo = resultado['costo']
            return individuo.fitness
        
        # Calcular cobertura y solapamiento usando método vectorizado
        cobertura, solapamiento, _ = self.modelo.calcular_cobertura_y_solapamiento(
            individuo.torres, self.ciudad
        )
        
        # Calcular costo
        costo = individuo.calcular_costo()
        
        # Calcular área total
        area_total = self.ciudad.largo * self.ciudad.ancho
        
        # Normalizar y calcular fitness (evitar divisiones por cero)
        cobertura_norm = cobertura / 100.0
        solapamiento_norm = solapamiento / (area_total + 1e-10)
        costo_norm = costo / (self.presupuesto + 1e-10)
        
        # Fórmula de aptitud
        fitness = cobertura_norm * (1.0 / (1.0 + solapamiento_norm)) * (1.0 / (1.0 + costo_norm))
        
        # Guardar métricas en el individuo
        individuo.fitness = fitness
        individuo.cobertura = cobertura
        individuo.solapamiento = solapamiento
        individuo.costo = costo
        
        # Guardar en caché
        self.cache_resultados[hash_key] = {
            'fitness': fitness,
            'cobertura': cobertura,
            'solapamiento': solapamiento,
            'costo': costo
        }
        
        return fitness
    
    def _calcular_cobertura(self, torres):
        """
        Calcula el porcentaje de área cubierta (versión optimizada)
        """
        cobertura, _, _ = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)
        return cobertura
    
    def _calcular_solapamiento(self, torres):
        """
        Calcula el área total donde hay interferencia destructiva (versión optimizada)
        """
        _, solapamiento, _ = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)
        return solapamiento
    
    def seleccion_torneo(self, poblacion):
        """
        Selecciona un padre mediante torneo
        """
        competidores = random.sample(poblacion, min(TAMANO_TORNEO, len(poblacion)))
        # Filtrar individuos con fitness None y asegurar que tengan valor
        competidores_validos = [c for c in competidores if c.fitness is not None]
        if not competidores_validos:
            return random.choice(poblacion)
        mejor = max(competidores_validos, key=lambda ind: ind.fitness)
        return mejor
    
    def cruce(self, padre1, padre2):
        """
        Cruce de dos padres para generar dos hijos
        Cruce uniforme con punto de cruce en número de torres
        """
        if random.random() > PROB_CRUCE:
            # Sin cruce, los hijos son copias
            return Individuo.copiar(padre1), Individuo.copiar(padre2)
        
        # Obtener torres de cada padre
        torres1 = padre1.torres
        torres2 = padre2.torres
        
        # Si alguno no tiene torres, retornar copias
        if not torres1 or not torres2:
            return Individuo.copiar(padre1), Individuo.copiar(padre2)
        
        # Determinar punto de cruce
        n1, n2 = len(torres1), len(torres2)
        punto_cruce = random.randint(1, min(n1, n2))
        
        # Crear hijos
        hijo1_torres = torres1[:punto_cruce] + copy.deepcopy(torres2[punto_cruce:])
        hijo2_torres = torres2[:punto_cruce] + copy.deepcopy(torres1[punto_cruce:])
        
        return Individuo(hijo1_torres), Individuo(hijo2_torres)
    
    def mutacion(self, individuo):
        """
        Aplica mutación al individuo
        Tipos: posición, potencia, insertar, eliminar, intercambiar
        """
        if random.random() > PROB_MUTACION:
            return individuo
        
        # Elegir tipo de mutación
        tipos = ['posicion', 'potencia', 'insertar', 'eliminar', 'intercambiar']
        tipo = random.choice(tipos)
        
        if tipo == 'posicion' and len(individuo.torres) > 0:
            # Modificar posición de una torre
            torre = random.choice(individuo.torres)
            torre['x'] += random.uniform(-200, 200)
            torre['y'] += random.uniform(-200, 200)
            # Asegurar límites
            torre['x'] = max(0, min(torre['x'], self.ciudad.largo))
            torre['y'] = max(0, min(torre['y'], self.ciudad.ancho))
        
        elif tipo == 'potencia' and len(individuo.torres) > 0:
            # Modificar potencia de una torre
            torre = random.choice(individuo.torres)
            torre['potencia'] += random.uniform(-5, 5)
            torre['potencia'] = max(POTENCIA_MIN, min(POTENCIA_MAX, torre['potencia']))
        
        elif tipo == 'insertar':
            # Agregar nueva torre (si no excede max_torres)
            if len(individuo.torres) < self.max_torres:
                nueva_torre = {
                    'x': random.uniform(0, self.ciudad.largo),
                    'y': random.uniform(0, self.ciudad.ancho),
                    'potencia': random.uniform(POTENCIA_MIN, POTENCIA_MAX)
                }
                individuo.torres.append(nueva_torre)
        
        elif tipo == 'eliminar':
            # Eliminar una torre (si no baja de min_torres)
            if len(individuo.torres) > self.min_torres:
                torre_a_eliminar = random.choice(individuo.torres)
                individuo.torres.remove(torre_a_eliminar)
        
        elif tipo == 'intercambiar' and len(individuo.torres) >= 2:
            # Intercambiar características entre dos torres
            t1, t2 = random.sample(individuo.torres, 2)
            t1['x'], t2['x'] = t2['x'], t1['x']
            t1['y'], t2['y'] = t2['y'], t1['y']
            t1['potencia'], t2['potencia'] = t2['potencia'], t1['potencia']
        
        return individuo
    
    def poda(self, poblacion, tamano_objetivo):
        """
        Poda la población, manteniendo elites y generando nuevos individuos
        """
        # Filtrar individuos con fitness None (asignar fitness 0 si es None)
        for ind in poblacion:
            if ind.fitness is None:
                ind.fitness = 0.0
        
        # Ordenar por fitness descendente
        poblacion_ordenada = sorted(poblacion, key=lambda ind: ind.fitness if ind.fitness is not None else 0, reverse=True)
        
        # Calcular cuántos elites mantener
        n_elite = max(1, int(len(poblacion) * ELITISMO))
        elites = poblacion_ordenada[:n_elite]
        
        # Nueva población comienza con elites (copias profundas)
        nueva_poblacion = [Individuo.copiar(elite) for elite in elites]
        
        # Generar el resto hasta alcanzar tamano_objetivo
        intentos = 0
        max_intentos = tamano_objetivo * 3
        
        while len(nueva_poblacion) < tamano_objetivo and intentos < max_intentos:
            intentos += 1
            
            # Seleccionar padres
            padre1 = self.seleccion_torneo(poblacion_ordenada)
            padre2 = self.seleccion_torneo(poblacion_ordenada)
            
            # Cruzar
            hijo1, hijo2 = self.cruce(padre1, padre2)
            
            # Mutar
            hijo1 = self.mutacion(hijo1)
            hijo2 = self.mutacion(hijo2)
            
            # Evaluar fitness de los hijos
            self.evaluar_fitness(hijo1)
            self.evaluar_fitness(hijo2)
            
            # Agregar a la nueva población (solo si tienen fitness válido)
            if hijo1.fitness is not None:
                nueva_poblacion.append(hijo1)
            if len(nueva_poblacion) < tamano_objetivo and hijo2.fitness is not None:
                nueva_poblacion.append(hijo2)
        
        # Si no se alcanzó el tamaño objetivo, llenar con individuos aleatorios
        while len(nueva_poblacion) < tamano_objetivo:
            nuevo_ind = Individuo.crear_aleatorio(self.min_torres, self.max_torres)
            self.evaluar_fitness(nuevo_ind)
            nueva_poblacion.append(nuevo_ind)
        
        return nueva_poblacion
    
    def evolucionar(self, poblacion_inicial, generaciones):
        """
        Ejecuta el proceso evolutivo completo
        """
        poblacion = poblacion_inicial
        
        # Asegurar que todos los individuos tengan fitness evaluado
        for ind in poblacion:
            if ind.fitness is None:
                self.evaluar_fitness(ind)
        
        historial_mejor_fitness = []
        historial_promedio_fitness = []
        
        for gen in range(generaciones):
            # Recolectar fitnesses (todos deberían ser float ahora)
            fitnesses = [ind.fitness for ind in poblacion if ind.fitness is not None]
            
            if not fitnesses:
                # Si por algún motivo no hay fitnesses válidos, reevaluar
                for ind in poblacion:
                    self.evaluar_fitness(ind)
                fitnesses = [ind.fitness for ind in poblacion if ind.fitness is not None]
            
            mejor_fitness = max(fitnesses)
            promedio_fitness = sum(fitnesses) / len(fitnesses)
            
            historial_mejor_fitness.append(mejor_fitness)
            historial_promedio_fitness.append(promedio_fitness)
            
            # Podar y generar nueva generación
            poblacion = self.poda(poblacion, len(poblacion))
            
            if (gen + 1) % 10 == 0 or gen == 0:
                print(f"Generación {gen+1}: Mejor fitness = {mejor_fitness:.6f}, Promedio = {promedio_fitness:.6f}")
        
        # Obtener el mejor individuo final
        mejor_individuo = max(poblacion, key=lambda ind: ind.fitness if ind.fitness is not None else 0)
        
        return mejor_individuo, historial_mejor_fitness, historial_promedio_fitness