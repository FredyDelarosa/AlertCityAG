# validar.py
# Script de validación del AG contra métodos alternativos

import random
import numpy as np
import json
from datetime import datetime

from config import *
from ciudad_real import CiudadReal
from acustica_fast import ModeloAcusticoFast
from individuo import Individuo
from ag import AlgoritmoGenetico


class ValidadorAG:
    """Valida los resultados del AG contra métodos alternativos"""
    
    def __init__(self, ciudad, modelo, presupuesto, min_torres, max_torres):
        self.ciudad = ciudad
        self.modelo = modelo
        self.presupuesto = presupuesto
        self.min_torres = min_torres
        self.max_torres = max_torres
        self.ag = AlgoritmoGenetico(modelo, ciudad, presupuesto, min_torres, max_torres)
        
    def generar_configuracion_aleatoria(self, n_torres=None):
        """Genera una configuración aleatoria"""
        if n_torres is None:
            n_torres = random.randint(self.min_torres, self.max_torres)
        
        torres = []
        costo_total = 0
        costo_min_torre = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
        
        for _ in range(n_torres):
            presupuesto_restante = self.presupuesto - costo_total
            if presupuesto_restante < costo_min_torre:
                break
                
            x = random.uniform(0, self.ciudad.largo)
            y = random.uniform(0, self.ciudad.ancho)
            
            max_pot = min(POTENCIA_MAX, 
                         (presupuesto_restante - COSTO_BASE_TORRE) / COSTO_POR_DB)
            if max_pot < POTENCIA_MIN:
                break
                
            potencia = random.uniform(POTENCIA_MIN, max_pot)
            torres.append({'x': x, 'y': y, 'potencia': potencia})
            costo_total += COSTO_BASE_TORRE + potencia * COSTO_POR_DB
            
        return torres
    
    def generar_configuracion_grilla(self, n_torres=None):
        """Genera una configuración en grilla uniforme"""
        if n_torres is None:
            # Calcular número de torres que caben en el presupuesto
            costo_prom_torre = COSTO_BASE_TORRE + 90 * COSTO_POR_DB
            n_torres = min(self.max_torres, int(self.presupuesto / costo_prom_torre))
        
        torres = []
        
        # Calcular dimensiones de la grilla
        grid_size = int(np.ceil(np.sqrt(n_torres)))
        dx = self.ciudad.largo / (grid_size + 1)
        dy = self.ciudad.ancho / (grid_size + 1)
        
        presupuesto_por_torre = self.presupuesto / n_torres
        potencia = min(POTENCIA_MAX, 
                      (presupuesto_por_torre - COSTO_BASE_TORRE) / COSTO_POR_DB)
        potencia = max(POTENCIA_MIN, potencia)
        
        for i in range(1, grid_size + 1):
            for j in range(1, grid_size + 1):
                if len(torres) >= n_torres:
                    break
                x = i * dx
                y = j * dy
                torres.append({'x': x, 'y': y, 'potencia': potencia})
            if len(torres) >= n_torres:
                break
                
        return torres[:n_torres]
    
    def generar_configuracion_voraz(self):
        """Algoritmo voraz: añade torres donde más falta hacen"""
        torres = []
        presupuesto_usado = 0
        costo_min_torre = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
        
        while presupuesto_usado + costo_min_torre <= self.presupuesto:
            # Evaluar cobertura actual
            if torres:
                cobertura_actual, _, _ = self.modelo.calcular_cobertura_y_solapamiento(
                    torres, self.ciudad)
            else:
                cobertura_actual = 0
            
            # Buscar mejor posición para nueva torre
            mejor_x, mejor_y = 0, 0
            mejor_mejora = 0
            mejor_potencia = POTENCIA_MIN
            
            # Muestrear posiciones candidatas
            posiciones = self.ciudad.obtener_posiciones_torres_validas()
            if not posiciones:
                # Fallback: posiciones aleatorias
                posiciones = [(random.uniform(0, self.ciudad.largo), 
                              random.uniform(0, self.ciudad.ancho)) 
                             for _ in range(50)]
            
            # Limitar a 30 candidatos por eficiencia
            if len(posiciones) > 30:
                posiciones = random.sample(posiciones, 30)
            
            for x, y in posiciones:
                # Probar diferentes potencias
                for potencia in [POTENCIA_MIN, (POTENCIA_MIN+POTENCIA_MAX)//2, POTENCIA_MAX]:
                    costo_torre = COSTO_BASE_TORRE + potencia * COSTO_POR_DB
                    if presupuesto_usado + costo_torre > self.presupuesto:
                        continue
                    
                    torres_temp = torres + [{'x': x, 'y': y, 'potencia': potencia}]
                    cobertura_nueva, _, _ = self.modelo.calcular_cobertura_y_solapamiento(
                        torres_temp, self.ciudad)
                    
                    mejora = cobertura_nueva - cobertura_actual
                    if mejora > mejor_mejora:
                        mejor_mejora = mejora
                        mejor_x, mejor_y = x, y
                        mejor_potencia = potencia
            
            if mejor_mejora <= 0:
                break  # No se puede mejorar más
                
            nueva_torre = {'x': mejor_x, 'y': mejor_y, 'potencia': mejor_potencia}
            torres.append(nueva_torre)
            presupuesto_usado += COSTO_BASE_TORRE + mejor_potencia * COSTO_POR_DB
            
        return torres
    
    def evaluar_configuracion(self, torres):
        """Evalúa una configuración de torres"""
        if not torres:
            return {'cobertura': 0, 'solapamiento': 0, 'costo': 0, 'fitness': 0}
        
        cobertura, solapamiento, _ = self.modelo.calcular_cobertura_y_solapamiento(
            torres, self.ciudad)
        costo = sum(COSTO_BASE_TORRE + t['potencia'] * COSTO_POR_DB for t in torres)
        
        # Calcular fitness similar al AG
        ind_temp = Individuo(torres)
        ind_temp.cobertura = cobertura
        ind_temp.solapamiento = solapamiento
        ind_temp.costo = costo
        self.ag.evaluar_fitness(ind_temp)
        
        return {
            'n_torres': len(torres),
            'cobertura': cobertura,
            'solapamiento': solapamiento,
            'costo': costo,
            'fitness': ind_temp.fitness
        }
    
    def validar(self, solucion_ag, n_aleatorios=50):
        """Compara la solución AG contra métodos alternativos"""
        print("\n" + "="*60)
        print("VALIDACIÓN DEL ALGORITMO GENÉTICO")
        print("="*60)
        
        resultados = {}
        
        # 1. Evaluar solución AG
        print("\n[1] Evaluando solución del AG...")
        resultados['AG'] = self.evaluar_configuracion(solucion_ag)
        print(f"    Cobertura: {resultados['AG']['cobertura']:.2f}%")
        print(f"    Torres: {resultados['AG']['n_torres']}")
        print(f"    Fitness: {resultados['AG']['fitness']:.4f}")
        
        # 2. Promedio de configuraciones aleatorias
        print(f"\n[2] Evaluando {n_aleatorios} configuraciones aleatorias...")
        resultados_aleatorios = []
        for i in range(n_aleatorios):
            torres = self.generar_configuracion_aleatoria()
            resultados_aleatorios.append(self.evaluar_configuracion(torres))
            if (i + 1) % 10 == 0:
                print(f"    Progreso: {i+1}/{n_aleatorios}")
        
        resultados['Aleatorio (prom)'] = {
            'n_torres': np.mean([r['n_torres'] for r in resultados_aleatorios]),
            'cobertura': np.mean([r['cobertura'] for r in resultados_aleatorios]),
            'solapamiento': np.mean([r['solapamiento'] for r in resultados_aleatorios]),
            'costo': np.mean([r['costo'] for r in resultados_aleatorios]),
            'fitness': np.mean([r['fitness'] for r in resultados_aleatorios])
        }
        resultados['Aleatorio (mejor)'] = max(resultados_aleatorios, key=lambda x: x['fitness'])
        
        # 3. Configuración en grilla
        print("\n[3] Evaluando configuración en grilla uniforme...")
        torres_grilla = self.generar_configuracion_grilla(resultados['AG']['n_torres'])
        resultados['Grilla'] = self.evaluar_configuracion(torres_grilla)
        print(f"    Cobertura: {resultados['Grilla']['cobertura']:.2f}%")
        print(f"    Torres: {resultados['Grilla']['n_torres']}")
        print(f"    Fitness: {resultados['Grilla']['fitness']:.4f}")
        
        # 4. Algoritmo voraz
        print("\n[4] Evaluando algoritmo voraz...")
        torres_voraz = self.generar_configuracion_voraz()
        resultados['Voraz'] = self.evaluar_configuracion(torres_voraz)
        print(f"    Cobertura: {resultados['Voraz']['cobertura']:.2f}%")
        print(f"    Torres: {resultados['Voraz']['n_torres']}")
        print(f"    Fitness: {resultados['Voraz']['fitness']:.4f}")
        
        return resultados
    
    def generar_reporte(self, resultados, archivo_salida=None):
        """Genera un reporte de validación"""
        if archivo_salida is None:
            archivo_salida = f"validacion_ag_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        with open(archivo_salida, 'w', encoding='utf-8') as f:
            f.write("="*70 + "\n")
            f.write("REPORTE DE VALIDACIÓN - ALERTCITY-GA\n")
            f.write("="*70 + "\n\n")
            f.write(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Presupuesto: ${self.presupuesto:,.0f}\n")
            f.write(f"Área urbana: {self.ciudad.largo/1000:.1f} km × {self.ciudad.ancho/1000:.1f} km\n\n")
            
            f.write("-"*70 + "\n")
            f.write(f"{'Método':<25} {'Torres':>8} {'Cobertura':>12} {'Costo':>15} {'Fitness':>12}\n")
            f.write("-"*70 + "\n")
            
            ag = resultados['AG']
            f.write(f"{'AG (Algoritmo Genético)':<25} {ag['n_torres']:>8} {ag['cobertura']:>11.2f}% ${ag['costo']:>13,.0f} {ag['fitness']:>12.4f}\n")
            
            ale_prom = resultados['Aleatorio (prom)']
            f.write(f"{'Aleatorio (promedio)':<25} {ale_prom['n_torres']:>8.0f} {ale_prom['cobertura']:>11.2f}% ${ale_prom['costo']:>13,.0f} {ale_prom['fitness']:>12.4f}\n")
            
            ale_mejor = resultados['Aleatorio (mejor)']
            f.write(f"{'Aleatorio (mejor)':<25} {ale_mejor['n_torres']:>8} {ale_mejor['cobertura']:>11.2f}% ${ale_mejor['costo']:>13,.0f} {ale_mejor['fitness']:>12.4f}\n")
            
            grilla = resultados['Grilla']
            f.write(f"{'Grilla Uniforme':<25} {grilla['n_torres']:>8} {grilla['cobertura']:>11.2f}% ${grilla['costo']:>13,.0f} {grilla['fitness']:>12.4f}\n")
            
            voraz = resultados['Voraz']
            f.write(f"{'Algoritmo Voraz':<25} {voraz['n_torres']:>8} {voraz['cobertura']:>11.2f}% ${voraz['costo']:>13,.0f} {voraz['fitness']:>12.4f}\n")
            
            f.write("-"*70 + "\n\n")
            
            # Mejora del AG
            f.write("MEJORA DEL AG SOBRE OTROS MÉTODOS:\n")
            f.write("-"*40 + "\n")
            mejora_ale = ((ag['fitness'] - ale_prom['fitness']) / ale_prom['fitness']) * 100 if ale_prom['fitness'] > 0 else 0
            mejora_grilla = ((ag['fitness'] - grilla['fitness']) / grilla['fitness']) * 100 if grilla['fitness'] > 0 else 0
            mejora_voraz = ((ag['fitness'] - voraz['fitness']) / voraz['fitness']) * 100 if voraz['fitness'] > 0 else 0
            
            f.write(f"Vs. Aleatorio (promedio): +{mejora_ale:.1f}%\n")
            f.write(f"Vs. Grilla Uniforme:       +{mejora_grilla:.1f}%\n")
            f.write(f"Vs. Algoritmo Voraz:       +{mejora_voraz:.1f}%\n")
            
        print(f"\n✅ Reporte guardado: {archivo_salida}")
        return archivo_salida


def main_validacion(solucion_ag=None):
    """Función principal de validación"""
    from main import RUTA_CALLES, RUTA_MANZANAS, RUTA_POIS, RUTA_DENSIDAD, RUTA_MATRIZ_OBSTACULOS
    
    print("\n" + "="*60)
    print("VALIDACIÓN DE ALERTCITY-GA")
    print("="*60)
    
    # Cargar ciudad
    print("\nCargando datos de Tuxtla Gutiérrez...")
    ciudad = CiudadReal(RUTA_CALLES, RUTA_MANZANAS, RUTA_POIS, RUTA_DENSIDAD, ruta_matriz=RUTA_MATRIZ_OBSTACULOS)
    modelo = ModeloAcusticoFast()
    
    presupuesto = 60_000_000
    min_torres = 5
    costo_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
    max_torres = int(presupuesto / costo_min)
    
    validador = ValidadorAG(ciudad, modelo, presupuesto, min_torres, max_torres)
    
    # Si no se proporciona solución AG, ejecutar una optimización rápida
    if solucion_ag is None:
        print("\nEjecutando AG (100 generaciones) para obtener solución de referencia...")
        ag = AlgoritmoGenetico(modelo, ciudad, presupuesto, min_torres, max_torres)
        
        poblacion = []
        for _ in range(50):  # Población reducida para validación
            ind = Individuo.crear_aleatorio(min_torres, max_torres, ciudad)
            ag.evaluar_fitness(ind)
            poblacion.append(ind)
        
        # Evolución rápida
        for gen in range(100):
            poblacion = ag.poda(poblacion, len(poblacion))
            if (gen + 1) % 20 == 0:
                mejor = max(poblacion, key=lambda x: x.fitness or 0)
                print(f"  Gen {gen+1}: Fitness = {mejor.fitness:.4f}")
        
        mejor_ag = max(poblacion, key=lambda x: x.fitness or 0)
        solucion_ag = mejor_ag.torres
    
    # Validar
    resultados = validador.validar(solucion_ag)
    
    # Generar reporte
    validador.generar_reporte(resultados)
    
    print("\n" + "="*60)
    print("VALIDACIÓN COMPLETADA")
    print("="*60)
    
    return resultados


if __name__ == "__main__":
    main_validacion()