# ag.py
# Algoritmo Genético: selección, cruce, mutación, poda
# Versión OPTIMIZADA con vectorización NumPy y caché
# MODIFICADO: Incluye OBSTÁCULOS (edificios) en la evolución

import random
import copy
import numpy as np
from individuo import Individuo
from config import (
    PROB_CRUCE, PROB_MUTACION, ELITISMO, TAMANO_TORNEO,
    POTENCIA_MIN, POTENCIA_MAX, UMBRAL_DB, ALPHA,
    COSTO_BASE_TORRE, COSTO_POR_DB,
    COBERTURA_OBJETIVO, FACTOR_RUIDO_POR_PRIORIDAD, MAX_RUIDO_DB
)

class AlgoritmoGenetico:
    """
    Implementa las operaciones del Algoritmo Genético
    Incluye:
    - Ruido ambiental: zonas con mayor prioridad tienen umbral más alto
    - Obstáculos: edificios atenúan el sonido
    """
    
    def __init__(self, modelo_acustico, ciudad, presupuesto, min_torres, max_torres):
        self.modelo = modelo_acustico
        self.ciudad = ciudad
        self.presupuesto = presupuesto
        self.min_torres = min_torres
        self.max_torres = max_torres
        self.cache_resultados = {}
        self._posiciones_prioritarias_cache = None
        self._umbral_prioridad_cache = None
        self._puntos_urbanizados_cache = None
        self._puntos_objetivo_cache = None
        self._area_por_celda_cache = None

    def _obtener_cache_puntos_urbanizados(self):
        if self._puntos_urbanizados_cache is not None:
            return self._puntos_urbanizados_cache

        prioridades = self.ciudad.grid_prioridades
        resolucion = self.ciudad.resolucion
        x_vals = np.linspace(0, self.ciudad.largo, resolucion)
        y_vals = np.linspace(0, self.ciudad.ancho, resolucion)

        mascara_urbanizada = prioridades > 0
        idx = np.argwhere(mascara_urbanizada)

        if idx.size == 0:
            self._puntos_urbanizados_cache = {
                'indices': idx,
                'x': np.array([], dtype=float),
                'y': np.array([], dtype=float),
                'prioridades': np.array([], dtype=float),
                'suma_prioridades': 0.0
            }
            return self._puntos_urbanizados_cache

        x_pts = x_vals[idx[:, 0]]
        y_pts = y_vals[idx[:, 1]]
        prioridades_pts = prioridades[idx[:, 0], idx[:, 1]].astype(float)
        suma_prioridades = float(np.sum(prioridades_pts))

        self._puntos_urbanizados_cache = {
            'indices': idx,
            'x': x_pts,
            'y': y_pts,
            'prioridades': prioridades_pts,
            'suma_prioridades': suma_prioridades
        }
        return self._puntos_urbanizados_cache

    def _obtener_cache_puntos_objetivo(self):
        if self._puntos_objetivo_cache is not None:
            return self._puntos_objetivo_cache

        prioridades = self.ciudad.grid_prioridades
        umbral = self._obtener_umbral_prioridad_torre()
        resolucion = self.ciudad.resolucion
        x_vals = np.linspace(0, self.ciudad.largo, resolucion)
        y_vals = np.linspace(0, self.ciudad.ancho, resolucion)

        mascara_objetivo = (prioridades >= umbral) & (prioridades > 0)
        idx = np.argwhere(mascara_objetivo)

        if idx.size == 0:
            self._puntos_objetivo_cache = {
                'indices': idx,
                'x': np.array([], dtype=float),
                'y': np.array([], dtype=float),
                'prioridades': np.array([], dtype=float)
            }
            return self._puntos_objetivo_cache

        x_pts = x_vals[idx[:, 0]]
        y_pts = y_vals[idx[:, 1]]
        prioridades_pts = prioridades[idx[:, 0], idx[:, 1]].astype(float)

        self._puntos_objetivo_cache = {
            'indices': idx,
            'x': x_pts,
            'y': y_pts,
            'prioridades': prioridades_pts
        }
        return self._puntos_objetivo_cache

    def _obtener_area_por_celda(self):
        if self._area_por_celda_cache is None:
            self._area_por_celda_cache = (self.ciudad.largo / self.ciudad.resolucion) * (self.ciudad.ancho / self.ciudad.resolucion)
        return self._area_por_celda_cache

    def _calcular_db_total_y_solapamiento_en_puntos(self, x_pts, y_pts, torres):
        """
        Versión ULTRA-VECTORIZADA: O(1) consultas a matriz
        """
        if x_pts.size == 0:
            return np.array([], dtype=float), 0.0
        if not torres:
            return np.zeros_like(x_pts, dtype=float), 0.0

        n_puntos = len(x_pts)
        n_torres = len(torres)
    
        # Arrays de torres
        torres_x = np.array([t['x'] for t in torres], dtype=float)
        torres_y = np.array([t['y'] for t in torres], dtype=float)
        torres_pot = np.array([t['potencia'] for t in torres], dtype=float)
    
        # Calcular distancias de TODOS los puntos a TODAS las torres (broadcasting)
        # x_pts: (n_puntos,) -> (n_puntos, 1)
        # torres_x: (n_torres,) -> (1, n_torres)
        dx = x_pts[:, np.newaxis] - torres_x[np.newaxis, :]
        dy = y_pts[:, np.newaxis] - torres_y[np.newaxis, :]
        distancias = np.sqrt(dx**2 + dy**2)
        distancias = np.maximum(distancias, 0.1)
    
        # Atenuación base (vectorizada)
        atenuacion_geo = 20 * np.log10(distancias)
        atenuacion_atm = ALPHA * distancias
    
        # === ATENUACIÓN POR OBSTÁCULOS VECTORIZADA ===
        if self.ciudad.matriz_atenuacion is not None and hasattr(self.ciudad, 'obtener_atenuacion_precalculada_vectorizada'):
            # Usar versión vectorizada (UNA SOLA LLAMADA)
            atenuacion_obs = self.ciudad.obtener_atenuacion_precalculada_vectorizada(
                x_pts, y_pts, torres_x, torres_y
            )
        elif self.ciudad.matriz_atenuacion is not None:
            # Fallback: calcular celda por celda pero pre-convertir índices
            atenuacion_obs = np.zeros((n_puntos, n_torres), dtype=float)
        
            # Convertir coordenadas a índices de celda (vectorizado)
            i_pts = np.clip((x_pts / self.ciudad.largo * self.ciudad.resolucion).astype(int), 0, self.ciudad.resolucion - 1)
            j_pts = np.clip((y_pts / self.ciudad.ancho * self.ciudad.resolucion).astype(int), 0, self.ciudad.resolucion - 1)
            i_tor = np.clip((torres_x / self.ciudad.largo * self.ciudad.resolucion).astype(int), 0, self.ciudad.resolucion - 1)
            j_tor = np.clip((torres_y / self.ciudad.ancho * self.ciudad.resolucion).astype(int), 0, self.ciudad.resolucion - 1)
        
            # Obtener índices locales
            idx_global_a_local = self.ciudad.idx_global_a_local
        
            for p in range(n_puntos):
                idx1 = idx_global_a_local[i_pts[p], j_pts[p]]
                if idx1 == -1:
                    continue
                for t in range(n_torres):
                    idx2 = idx_global_a_local[i_tor[t], j_tor[t]]
                    if idx2 != -1:
                        atenuacion_obs[p, t] = self.ciudad.matriz_atenuacion[idx1, idx2]
        else:
            atenuacion_obs = 0.0
    
        # dB por torre
        db_por_torre = torres_pot[np.newaxis, :] - atenuacion_geo - atenuacion_atm - atenuacion_obs
        db_por_torre = np.maximum(db_por_torre, 0)
    
        # Suma energética
        sonido_lineal = np.sum(10 ** (db_por_torre / 10), axis=1)
        db_total = 10 * np.log10(np.maximum(sonido_lineal, 1e-10))
    
        # Interferencia
        if n_torres >= 2:
            max_individual = np.max(db_por_torre, axis=1)
            interferencia = db_total < (max_individual - 3)
            area_interferencia = float(np.sum(interferencia) * self._obtener_area_por_celda())
        else:
            area_interferencia = 0.0
    
        return db_total, area_interferencia

    def _obtener_umbral_prioridad_torre(self):
        if self._umbral_prioridad_cache is not None:
            return self._umbral_prioridad_cache

        if hasattr(self.ciudad, 'obtener_umbral_zona_interes'):
            self._umbral_prioridad_cache = self.ciudad.obtener_umbral_zona_interes()
        else:
            self._umbral_prioridad_cache = 0.0
        return self._umbral_prioridad_cache

    def _es_posicion_valida_para_torre(self, x, y):
        prioridad = self.ciudad.obtener_prioridad_en_punto(x, y)
        return prioridad > 0

    def _obtener_posiciones_prioritarias(self):
        if self._posiciones_prioritarias_cache is not None:
            return self._posiciones_prioritarias_cache

        if hasattr(self.ciudad, 'obtener_posiciones_torres_validas'):
            posiciones = self.ciudad.obtener_posiciones_torres_validas(usar_zona_interes=False)
            self._posiciones_prioritarias_cache = posiciones
            return posiciones

        posiciones = []
        if hasattr(self.ciudad, 'grid_prioridades') and self.ciudad.grid_prioridades is not None:
            resolucion = self.ciudad.resolucion
            for i in range(resolucion):
                for j in range(resolucion):
                    if self.ciudad.grid_prioridades[i, j] > 0:
                        x = ((i + 0.5) / resolucion) * self.ciudad.largo
                        y = ((j + 0.5) / resolucion) * self.ciudad.ancho
                        posiciones.append((x, y))

        self._posiciones_prioritarias_cache = posiciones
        return posiciones

    def _crear_torre_prioritaria_aleatoria(self):
        posiciones = self._obtener_posiciones_prioritarias()
        if posiciones:
            x, y = random.choice(posiciones)
        else:
            x = random.uniform(0, self.ciudad.largo)
            y = random.uniform(0, self.ciudad.ancho)
        return {
            'x': x,
            'y': y,
            'potencia': random.uniform(POTENCIA_MIN, POTENCIA_MAX)
        }

    def _reparar_torres_fuera_de_prioridad(self, individuo):
        posiciones = self._obtener_posiciones_prioritarias()
        if not posiciones:
            return individuo

        for torre in individuo.torres:
            if not self._es_posicion_valida_para_torre(torre['x'], torre['y']):
                nueva_x, nueva_y = random.choice(posiciones)
                torre['x'] = nueva_x
                torre['y'] = nueva_y
        return individuo
    
    def _hash_torres(self, torres):
        if not torres:
            return hash(())

        arr = np.empty((len(torres), 3), dtype=np.float32)
        for i, t in enumerate(torres):
            arr[i, 0] = t['x']
            arr[i, 1] = t['y']
            arr[i, 2] = t['potencia']

        arr = np.round(arr, 2)
        orden = np.lexsort((arr[:, 2], arr[:, 1], arr[:, 0]))
        arr_ordenado = arr[orden]
        return hash(arr_ordenado.tobytes())
    
    def _calcular_penalizacion_zona(self, torres):
        penalizacion = 0.0
        for torre in torres:
            prioridad = self.ciudad.obtener_prioridad_en_punto(torre['x'], torre['y'])
            if prioridad < 1:
                penalizacion += 0.05
            elif prioridad < 3:
                penalizacion += 0.02
            elif prioridad < 5:
                penalizacion += 0.01
        return min(penalizacion, 0.3)
    
    def _calcular_cobertura_urbanizada_vectorizado(self, torres, db_total_urbanizado=None):
        """
        Calcula el porcentaje de área urbanizada cubierta
        CONSIDERANDO RUIDO AMBIENTAL (umbral adaptativo por zona)
        """
        if not torres:
            return 0.0

        cache_urban = self._obtener_cache_puntos_urbanizados()
        suma_prioridades_total = cache_urban['suma_prioridades']

        if db_total_urbanizado is None:
            db_total_urbanizado, _ = self._calcular_db_total_y_solapamiento_en_puntos(
                cache_urban['x'], cache_urban['y'], torres
            )

        # ===== RUIDO AMBIENTAL: umbral adaptativo por punto =====
        prioridades = cache_urban['prioridades']
        
        # Factor de ruido: a mayor prioridad (más urbano), más ruido ambiental
        factor_ruido = np.minimum(MAX_RUIDO_DB, prioridades * FACTOR_RUIDO_POR_PRIORIDAD)
        
        # Umbral efectivo = umbral base + ruido ambiental
        umbral_adaptativo = UMBRAL_DB + factor_ruido
        
        # Verificar qué puntos están cubiertos con el umbral adaptativo
        cubiertas = db_total_urbanizado >= umbral_adaptativo
        
        suma_prioridades_cubiertas = float(np.sum(cache_urban['prioridades'][cubiertas]))

        if suma_prioridades_total == 0:
            return 0.0

        cobertura = (suma_prioridades_cubiertas / suma_prioridades_total) * 100.0
        return cobertura

    def _calcular_cobertura_urbanizada_simple(self, db_total_urbanizado, prioridades_urbanizadas):
        """
        Calcula cobertura simple por celdas urbanizadas (sin ponderar prioridades),
        usando el mismo umbral adaptativo por ruido ambiental.
        """
        if db_total_urbanizado.size == 0:
            return 0.0

        factor_ruido = np.minimum(MAX_RUIDO_DB, prioridades_urbanizadas * FACTOR_RUIDO_POR_PRIORIDAD)
        umbral_adaptativo = UMBRAL_DB + factor_ruido
        cubiertas = db_total_urbanizado >= umbral_adaptativo

        total = db_total_urbanizado.size
        if total == 0:
            return 0.0
        return float(np.sum(cubiertas) / total * 100.0)
    
    def evaluar_fitness(self, individuo):
        """
        Calcula la aptitud de un individuo
        FUNCIÓN MULTIPLICATIVA: prioriza alcanzar cobertura objetivo ANTES de optimizar costo
        CONSIDERA OBSTÁCULOS durante toda la evolución
        """
        if not individuo.es_valido(self.presupuesto, self.min_torres, self.max_torres):
            individuo.fitness = 0.0
            individuo.cobertura = 0.0
            individuo.cobertura_simple = 0.0
            individuo.solapamiento = 0.0
            individuo.costo = individuo.calcular_costo() if individuo.torres else 0
            return 0.0
        
        hash_key = self._hash_torres(individuo.torres)
        if hash_key in self.cache_resultados:
            resultado = self.cache_resultados[hash_key]
            individuo.fitness = resultado['fitness']
            individuo.cobertura = resultado['cobertura']
            individuo.cobertura_simple = resultado.get('cobertura_simple', resultado['cobertura'])
            individuo.solapamiento = resultado['solapamiento']
            individuo.costo = resultado['costo']
            return individuo.fitness
        
        cache_urban = self._obtener_cache_puntos_urbanizados()
        db_total_urban, solapamiento = self._calcular_db_total_y_solapamiento_en_puntos(
            cache_urban['x'], cache_urban['y'], individuo.torres
        )
        cobertura = self._calcular_cobertura_urbanizada_vectorizado(individuo.torres, db_total_urbanizado=db_total_urban)
        cobertura_simple = self._calcular_cobertura_urbanizada_simple(db_total_urban, cache_urban['prioridades'])
        
        costo = individuo.calcular_costo()
        area_total = self.ciudad.largo * self.ciudad.ancho
        penalizacion_zona = self._calcular_penalizacion_zona(individuo.torres)
        
        # Normalizar valores (0-1)
        cobertura_norm = cobertura / 100.0
        solapamiento_norm = min(1.0, solapamiento / (area_total + 1e-10))
        costo_norm = costo / (self.presupuesto + 1e-10)
        
        # Si excede presupuesto, solución inviable
        if costo_norm > 1.0:
            fitness = 0.0
        else:
            # Penalización por solapamiento
            penalizacion_solapamiento = 1.0 / (1.0 + 2.0 * solapamiento_norm)
            
            # Penalización por torres en zonas no prioritarias
            penalizacion_zona_factor = 1.0 - min(penalizacion_zona, 0.2)
            
            # Objetivo de cobertura (95% de área urbanizada)
            cobertura_objetivo_norm = COBERTURA_OBJETIVO / 100.0
            
            if cobertura_norm < cobertura_objetivo_norm:
                # AÚN NO ALCANZA LA COBERTURA OBJETIVO
                # Prioridad absoluta: aumentar cobertura
                deficit = max(0.01, cobertura_objetivo_norm - cobertura_norm)
                penalizacion_deficit = 1.0 / (1.0 + 5.0 * deficit)
                fitness = (cobertura_norm ** 1.5) * penalizacion_solapamiento * penalizacion_zona_factor * penalizacion_deficit
            else:
                # YA ALCANZÓ LA COBERTURA OBJETIVO
                # Ahora optimizar costo (secundario)
                fitness = 1.0 * penalizacion_solapamiento * penalizacion_zona_factor * (1.0 - 0.5 * costo_norm)
        
        # Escalar fitness para mejor legibilidad
        fitness = fitness * 1000.0
        
        individuo.fitness = max(0.0, fitness)
        individuo.cobertura = cobertura
        individuo.cobertura_simple = cobertura_simple
        individuo.solapamiento = solapamiento
        individuo.costo = costo
        
        self.cache_resultados[hash_key] = {
            'fitness': individuo.fitness,
            'cobertura': cobertura,
            'cobertura_simple': cobertura_simple,
            'solapamiento': solapamiento,
            'costo': costo
        }
        
        return individuo.fitness

    def _potencia_aleatoria_factible(self, costo_actual):
        presupuesto_restante = self.presupuesto - costo_actual
        if presupuesto_restante <= COSTO_BASE_TORRE:
            return None

        potencia_max_factible = (presupuesto_restante - COSTO_BASE_TORRE) / COSTO_POR_DB
        potencia_max_factible = min(POTENCIA_MAX, potencia_max_factible)
        if potencia_max_factible < POTENCIA_MIN:
            return None

        return random.uniform(POTENCIA_MIN, potencia_max_factible)

    def _potencia_alta_factible(self, costo_actual):
        """
        Prioriza potencias altas cuando la cobertura aún está lejos del objetivo.
        """
        potencia_max_factible = self._potencia_maxima_factible(costo_actual)
        if potencia_max_factible is None:
            return None

        inicio_alto = max(POTENCIA_MIN, POTENCIA_MIN + 0.70 * (potencia_max_factible - POTENCIA_MIN))
        if inicio_alto >= potencia_max_factible:
            return potencia_max_factible
        return random.uniform(inicio_alto, potencia_max_factible)

    def _potencia_maxima_factible(self, costo_actual):
        presupuesto_restante = self.presupuesto - costo_actual
        if presupuesto_restante <= COSTO_BASE_TORRE:
            return None

        potencia_max_factible = (presupuesto_restante - COSTO_BASE_TORRE) / COSTO_POR_DB
        potencia_max_factible = min(POTENCIA_MAX, potencia_max_factible)
        if potencia_max_factible < POTENCIA_MIN:
            return None

        return potencia_max_factible
    
    def _calcular_cobertura(self, torres):
        return self._calcular_cobertura_urbanizada_vectorizado(torres)

    def _calcular_mascara_no_cubierta(self, torres):
        prioridades = self.ciudad.grid_prioridades
        cache_urban = self._obtener_cache_puntos_urbanizados()
        mascara_no_cubierta = np.zeros_like(prioridades, dtype=bool)

        if cache_urban['indices'].size == 0:
            return mascara_no_cubierta

        db_total_urban, _ = self._calcular_db_total_y_solapamiento_en_puntos(
            cache_urban['x'], cache_urban['y'], torres
        )
        
        # Aplicar umbral adaptativo por ruido
        factor_ruido = np.minimum(MAX_RUIDO_DB, cache_urban['prioridades'] * FACTOR_RUIDO_POR_PRIORIDAD)
        umbral_adaptativo = UMBRAL_DB + factor_ruido
        
        descubiertas = db_total_urban < umbral_adaptativo
        idx_descubiertas = cache_urban['indices'][descubiertas]
        if idx_descubiertas.size > 0:
            mascara_no_cubierta[idx_descubiertas[:, 0], idx_descubiertas[:, 1]] = True
        return mascara_no_cubierta

    @staticmethod
    def _hay_torre_cercana(torres, x, y, distancia_minima):
        for torre in torres:
            distancia = np.sqrt((torre['x'] - x) ** 2 + (torre['y'] - y) ** 2)
            if distancia < distancia_minima:
                return True
        return False

    def _proponer_posicion_por_deficit(self, torres, distancia_minima, top_k=60):
        mascara_no_cubierta = self._calcular_mascara_no_cubierta(torres)
        if not np.any(mascara_no_cubierta):
            return None

        idx = np.argwhere(mascara_no_cubierta)
        if idx.size == 0:
            return None

        prioridades = self.ciudad.grid_prioridades[idx[:, 0], idx[:, 1]]
        orden = np.argsort(prioridades)[::-1]
        k = min(top_k, len(orden))
        candidatos = idx[orden[:k]]

        if len(candidatos) > 1:
            candidatos = candidatos[np.random.permutation(len(candidatos))]

        for i, j in candidatos:
            x = ((i + 0.5) / self.ciudad.resolucion) * self.ciudad.largo
            y = ((j + 0.5) / self.ciudad.resolucion) * self.ciudad.ancho
            if not self._hay_torre_cercana(torres, x, y, distancia_minima):
                return x, y

        return None

    def _inyectar_torres_por_deficit(self, individuo, max_iter=None):
        """NOTA: Esta función está disponible pero NO se usa en evolucionar()"""
        distancia_minima = max(60.0, 0.35 * max(
            self.ciudad.largo / max(self.ciudad.resolucion, 1),
            self.ciudad.ancho / max(self.ciudad.resolucion, 1)
        ))

        if max_iter is None:
            max_iter = self.max_torres - len(individuo.torres)

        for _ in range(max_iter):
            if len(individuo.torres) >= self.max_torres:
                break

            costo_actual = individuo.calcular_costo()
            potencia = self._potencia_maxima_factible(costo_actual)
            if potencia is None:
                break

            posicion = self._proponer_posicion_por_deficit(individuo.torres, distancia_minima=distancia_minima, top_k=120)
            if posicion is None:
                break

            x, y = posicion

            nueva_torre = {'x': x, 'y': y, 'potencia': potencia}
            individuo.torres.append(nueva_torre)

            self.evaluar_fitness(individuo)
            if individuo.cobertura is not None and individuo.cobertura >= COBERTURA_OBJETIVO:
                break

        return individuo
    
    def _calcular_solapamiento(self, torres):
        _, solapamiento, _ = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)
        return solapamiento
    
    def seleccion_torneo(self, poblacion):
        competidores = random.sample(poblacion, min(TAMANO_TORNEO, len(poblacion)))
        competidores_validos = [c for c in competidores if c.fitness is not None]
        if not competidores_validos:
            return random.choice(poblacion)
        mejor = max(competidores_validos, key=lambda ind: ind.fitness)
        return mejor
    
    def cruce(self, padre1, padre2):
        if random.random() > PROB_CRUCE:
            return Individuo.copiar(padre1), Individuo.copiar(padre2)
        
        torres1 = padre1.torres
        torres2 = padre2.torres
        
        if not torres1 or not torres2:
            return Individuo.copiar(padre1), Individuo.copiar(padre2)
        
        n1, n2 = len(torres1), len(torres2)
        punto_cruce = random.randint(1, min(n1, n2))
        
        hijo1_torres = torres1[:punto_cruce] + copy.deepcopy(torres2[punto_cruce:])
        hijo2_torres = torres2[:punto_cruce] + copy.deepcopy(torres1[punto_cruce:])
        
        return Individuo(hijo1_torres), Individuo(hijo2_torres)
    
    def _limpiar_duplicados(self, individuo, distancia_minima=50):
        torres_unicas = []
        indice_espacial = {}
        dist2_min = distancia_minima * distancia_minima

        for torre in individuo.torres:
            x = torre['x']
            y = torre['y']
            bx = int(x // distancia_minima)
            by = int(y // distancia_minima)

            duplicado = False
            for nx in (bx - 1, bx, bx + 1):
                for ny in (by - 1, by, by + 1):
                    for existente in indice_espacial.get((nx, ny), []):
                        dx = existente['x'] - x
                        dy = existente['y'] - y
                        if (dx * dx + dy * dy) < dist2_min:
                            duplicado = True
                            break
                    if duplicado:
                        break
                if duplicado:
                    break

            if not duplicado:
                torres_unicas.append(torre)
                indice_espacial.setdefault((bx, by), []).append(torre)
        
        while len(torres_unicas) < self.min_torres and len(torres_unicas) < len(individuo.torres):
            nueva_torre = self._crear_torre_prioritaria_aleatoria()
            torres_unicas.append(nueva_torre)
        
        individuo.torres = torres_unicas
        individuo = self._reparar_torres_fuera_de_prioridad(individuo)
        return individuo
    
    def mutacion(self, individuo):
        if random.random() > PROB_MUTACION:
            return individuo
        
        cobertura_actual = individuo.cobertura if individuo.cobertura is not None else 0.0
        por_debajo_objetivo = cobertura_actual < COBERTURA_OBJETIVO
        costo_actual = individuo.calcular_costo()
        bajo_uso_presupuesto = costo_actual < self.presupuesto * 0.92

        tipos = ['posicion', 'potencia', 'insertar', 'eliminar', 'intercambiar']
        if por_debajo_objetivo and bajo_uso_presupuesto:
            pesos = [1, 3, 6, 0.1, 0.5]
        else:
            pesos = [1, 1, 2, 1, 1]
        tipo = random.choices(tipos, weights=pesos, k=1)[0]
        
        if tipo == 'posicion' and len(individuo.torres) > 0:
            torre = random.choice(individuo.torres)
            x_original = torre['x']
            y_original = torre['y']
            movida_aplicada = False
            intentos = 0
            while intentos < 10:
                nueva_x = torre['x'] + random.uniform(-200, 200)
                nueva_y = torre['y'] + random.uniform(-200, 200)
                nueva_x = max(0, min(nueva_x, self.ciudad.largo))
                nueva_y = max(0, min(nueva_y, self.ciudad.ancho))
                
                if self._es_posicion_valida_para_torre(nueva_x, nueva_y):
                    torre['x'] = nueva_x
                    torre['y'] = nueva_y
                    movida_aplicada = True
                    break
                intentos += 1
            if not movida_aplicada:
                torre['x'] = x_original
                torre['y'] = y_original
        
        elif tipo == 'potencia' and len(individuo.torres) > 0:
            torre = random.choice(individuo.torres)
            if por_debajo_objetivo and bajo_uso_presupuesto:
                torre['potencia'] += random.uniform(2, 12)
            else:
                torre['potencia'] += random.uniform(-5, 5)
            torre['potencia'] = max(POTENCIA_MIN, min(POTENCIA_MAX, torre['potencia']))
        
        elif tipo == 'insertar':
            if len(individuo.torres) < self.max_torres:
                intentos = -1
                costo_actual = individuo.calcular_costo()
                if por_debajo_objetivo:
                    potencia = self._potencia_alta_factible(costo_actual)
                else:
                    potencia = self._potencia_aleatoria_factible(costo_actual)
                if potencia is not None:
                    posicion = self._proponer_posicion_por_deficit(individuo.torres, distancia_minima=70.0, top_k=80)
                    if posicion is not None:
                        nueva_x, nueva_y = posicion
                        nueva_torre = {
                            'x': nueva_x,
                            'y': nueva_y,
                            'potencia': potencia
                        }
                        individuo.torres.append(nueva_torre)
                    else:
                        intentos = 0
                        while intentos < 20:
                            nueva_x = random.uniform(0, self.ciudad.largo)
                            nueva_y = random.uniform(0, self.ciudad.ancho)
                            if self._es_posicion_valida_para_torre(nueva_x, nueva_y):
                                nueva_torre = {
                                    'x': nueva_x,
                                    'y': nueva_y,
                                    'potencia': potencia
                                }
                                individuo.torres.append(nueva_torre)
                                break
                            intentos += 1
                if len(individuo.torres) < self.max_torres and intentos >= 20:
                    costo_actual = individuo.calcular_costo()
                    if por_debajo_objetivo:
                        potencia = self._potencia_alta_factible(costo_actual)
                    else:
                        potencia = self._potencia_aleatoria_factible(costo_actual)
                    if potencia is not None:
                        nueva_torre = self._crear_torre_prioritaria_aleatoria()
                        nueva_torre['potencia'] = potencia
                        individuo.torres.append(nueva_torre)
        
        elif tipo == 'eliminar':
            if len(individuo.torres) > self.min_torres:
                torre_a_eliminar = random.choice(individuo.torres)
                individuo.torres.remove(torre_a_eliminar)
        
        elif tipo == 'intercambiar' and len(individuo.torres) >= 2:
            t1, t2 = random.sample(individuo.torres, 2)
            t1['x'], t2['x'] = t2['x'], t1['x']
            t1['y'], t2['y'] = t2['y'], t1['y']
            t1['potencia'], t2['potencia'] = t2['potencia'], t1['potencia']
        
        individuo = self._reparar_torres_fuera_de_prioridad(individuo)
        return individuo
    
    def poda(self, poblacion, tamano_objetivo):
        for ind in poblacion:
            if ind.fitness is None:
                ind.fitness = 0.0
        
        poblacion_ordenada = sorted(poblacion, key=lambda ind: ind.fitness if ind.fitness is not None else 0, reverse=True)
        
        n_elite = max(1, int(len(poblacion) * ELITISMO))
        elites = poblacion_ordenada[:n_elite]
        
        nueva_poblacion = [Individuo.copiar(elite) for elite in elites]
        
        intentos = 0
        max_intentos = tamano_objetivo * 3
        
        while len(nueva_poblacion) < tamano_objetivo and intentos < max_intentos:
            intentos += 1
            
            padre1 = self.seleccion_torneo(poblacion_ordenada)
            padre2 = self.seleccion_torneo(poblacion_ordenada)
            
            hijo1, hijo2 = self.cruce(padre1, padre2)
            
            hijo1 = self._limpiar_duplicados(hijo1)
            hijo2 = self._limpiar_duplicados(hijo2)
            
            hijo1 = self.mutacion(hijo1)
            hijo2 = self.mutacion(hijo2)
            
            self.evaluar_fitness(hijo1)
            self.evaluar_fitness(hijo2)
            
            if hijo1.fitness is not None:
                nueva_poblacion.append(hijo1)
            if len(nueva_poblacion) < tamano_objetivo and hijo2.fitness is not None:
                nueva_poblacion.append(hijo2)
        
        while len(nueva_poblacion) < tamano_objetivo:
            nuevo_ind = Individuo.crear_aleatorio(self.min_torres, self.max_torres, self.ciudad)
            self.evaluar_fitness(nuevo_ind)
            nueva_poblacion.append(nuevo_ind)
        
        return nueva_poblacion
    
    def evolucionar(self, poblacion_inicial, generaciones):
        """
        Ejecuta el proceso evolutivo completo
        CONSIDERA OBSTÁCULOS durante toda la evolución
        """
        poblacion = poblacion_inicial

        for ind in poblacion:
            if ind.fitness is None:
                self.evaluar_fitness(ind)

        historial_mejor_fitness = []
        historial_promedio_fitness = []

        for gen in range(generaciones):
            fitnesses = [ind.fitness for ind in poblacion if ind.fitness is not None]

            if not fitnesses:
                for ind in poblacion:
                    self.evaluar_fitness(ind)
                fitnesses = [ind.fitness for ind in poblacion if ind.fitness is not None]

            mejor_fitness = max(fitnesses)
            promedio_fitness = sum(fitnesses) / len(fitnesses)

            historial_mejor_fitness.append(mejor_fitness)
            historial_promedio_fitness.append(promedio_fitness)

            poblacion = self.poda(poblacion, len(poblacion))

            if (gen + 1) % 10 == 0 or gen == 0:
                print(f"Generación {gen+1}: Mejor fitness = {mejor_fitness:.6f}, Promedio = {promedio_fitness:.6f}")

        # Ordenar población final por fitness
        poblacion_ordenada = sorted([Individuo.copiar(ind) for ind in poblacion],
                                    key=lambda ind: ind.fitness if ind.fitness is not None else 0,
                                    reverse=True)

        # El mejor individuo es el primero de la lista ordenada
        mejor_individuo = poblacion_ordenada[0] if poblacion_ordenada else None

        return mejor_individuo, poblacion_ordenada, historial_mejor_fitness, historial_promedio_fitness

    def obtener_mejores_unicos(self, poblacion, cantidad=3):
        """Devuelve los mejores individuos sin repetir genotipos equivalentes."""
        poblacion_ordenada = sorted(
            poblacion,
            key=lambda ind: ind.fitness if ind.fitness is not None else 0,
            reverse=True,
        )

        mejores = []
        hashes_vistos = set()

        for individuo in poblacion_ordenada:
            hash_individuo = self._hash_torres(individuo.torres)
            if hash_individuo in hashes_vistos:
                continue

            hashes_vistos.add(hash_individuo)
            mejores.append(Individuo.copiar(individuo))

            if len(mejores) >= cantidad:
                break

        return mejores
    
    def evolucionar_un_paso(self, poblacion):
        nueva_poblacion = self.poda(poblacion, len(poblacion))
        return nueva_poblacion