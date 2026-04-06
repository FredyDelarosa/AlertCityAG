# main.py
# Punto de entrada principal - Versión optimizada

import random
import numpy as np
import importlib.util
import matplotlib
import time

def configurar_backend_matplotlib():
    """Configura un backend interactivo si Tk está disponible; si no, usa fallback seguro."""
    if importlib.util.find_spec("_tkinter") is not None:
        matplotlib.use('TkAgg')
    else:
        print("\nADVERTENCIA: Tkinter no está disponible en este Python.")
        print("Se usará backend 'Agg' y las gráficas se guardarán en archivos PNG.")
        matplotlib.use('Agg')


configurar_backend_matplotlib()

from config import (
    POBLACION_TAMANO, GENERACIONES, LARGO_CIUDAD, ANCHO_CIUDAD,
    COSTO_BASE_TORRE, COSTO_POR_DB, POTENCIA_MIN
)
from ciudad import Ciudad
from acustica_fast import ModeloAcusticoFast
from individuo import Individuo
from ag import AlgoritmoGenetico
from visualizacion import Visualizador

# ===== CONFIGURACIÓN DE REPRODUCIBILIDAD =====
# Cambia USE_FIXED_SEED = True si quieres resultados reproducibles
USE_FIXED_SEED = False      # False para resultados aleatorios cada vez
FIXED_SEED = 42             # Semilla fija (solo si USE_FIXED_SEED = True)

def configurar_semilla():
    """Configura la semilla aleatoria según la configuración"""
    if USE_FIXED_SEED:
        random.seed(FIXED_SEED)
        np.random.seed(FIXED_SEED)
        print(f"\n[INFO] Usando semilla fija: {FIXED_SEED} (resultados reproducibles)")
    else:
        seed = int(time.time())
        random.seed(seed)
        np.random.seed(seed)
        print(f"\n[INFO] Semilla aleatoria: {seed} (resultados diferentes en cada ejecución)")
        print(f"      Para reproducir este resultado, agrega: random.seed({seed})")

def main():
    # ===== PARÁMETROS DEL USUARIO =====
    # Estos valores los proporciona el usuario (Protección Civil)
    presupuesto = 10_000_000      # Pesos mexicanos (aumentado para pruebas)
    min_torres = 5                # Mínimo de torres que acepta el usuario
    
    print("="*60)
    print("ALERTCITY-GA: Optimización de Redes de Alerta Sísmica")
    print("="*60)
    print(f"\nParámetros de entrada:")
    print(f"  Presupuesto: ${presupuesto:,.2f}")
    print(f"  Mínimo de torres: {min_torres}")
    
    # ===== INICIALIZAR COMPONENTES =====
    ciudad = Ciudad()
    modelo_acustico = ModeloAcusticoFast()  # <-- USAR VERSIÓN RÁPIDA
    
    # Calcular máximo de torres según presupuesto
    costo_torre_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
    max_torres = int(presupuesto / costo_torre_min)
    min_torres = min(min_torres, max_torres)
    
    print(f"  Máximo de torres (según presupuesto): {max_torres}")
    print(f"  Rango de torres: {min_torres} - {max_torres}")
    
    # ===== INICIALIZAR ALGORITMO GENÉTICO =====
    ag = AlgoritmoGenetico(modelo_acustico, ciudad, presupuesto, min_torres, max_torres)
    
    # ===== CREAR POBLACIÓN INICIAL =====
    print(f"\nCreando población inicial de {POBLACION_TAMANO} individuos...")
    poblacion = []
    
    for i in range(POBLACION_TAMANO):
        individuo = Individuo.crear_aleatorio(min_torres, max_torres)
        ag.evaluar_fitness(individuo)
        poblacion.append(individuo)
        
        # Mostrar progreso cada 20 individuos
        if (i + 1) % 20 == 0:
            print(f"  Creados {i+1}/{POBLACION_TAMANO} individuos...")
    
    # Verificar que todos tienen fitness evaluado
    sin_fitness = [i for i in poblacion if i.fitness is None]
    if sin_fitness:
        print(f"  ADVERTENCIA: {len(sin_fitness)} individuos sin fitness. Reevaluando...")
        for ind in sin_fitness:
            ag.evaluar_fitness(ind)
    
    # ===== EJECUTAR EVOLUCIÓN =====
    print(f"\nIniciando evolución por {GENERACIONES} generaciones...")
    print("-"*40)
    
    mejor_individuo, historial_mejor, historial_promedio = ag.evolucionar(poblacion, GENERACIONES)
    
    # ===== RESULTADOS =====
    print("\n" + "="*60)
    print("RESULTADOS FINALES")
    print("="*60)
    
    print(f"\nMEJOR CONFIGURACIÓN ENCONTRADA:")
    print(f"  Número de torres: {mejor_individuo.obtener_n_torres()}")
    print(f"  Cobertura: {mejor_individuo.cobertura:.2f}%")
    print(f"  Solapamiento: {mejor_individuo.solapamiento:.2f} m²")
    print(f"  Costo total: ${mejor_individuo.costo:,.2f}")
    print(f"  Aptitud: {mejor_individuo.fitness:.4f}")
    
    # ===== VISUALIZACIONES =====
    visualizador = Visualizador(modelo_acustico, ciudad)
    
    # Gráfica de evolución
    visualizador.graficar_evolucion(historial_mejor, historial_promedio)
    
    # Mapa de cobertura
    visualizador.graficar_mapa_cobertura(mejor_individuo.torres)
    
    # Diagrama de interferencia
    visualizador.graficar_diagrama_interferencia(mejor_individuo.torres)
    
    print("\n" + "="*60)
    print("FINALIZADO")
    print("="*60)

if __name__ == "__main__":
    configurar_semilla()
    main()