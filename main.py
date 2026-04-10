# main.py
# Punto de entrada principal - Versión con SHAPEFILE REAL + POIs + Densidad + Ruido + Obstáculos
# INCLUYE GENERACIÓN AUTOMÁTICA DE VISUALIZACIÓN 3D AL FINALIZAR

import random
import numpy as np
import importlib.util
import matplotlib
import time
import os
import sys

def configurar_backend_matplotlib():
    if importlib.util.find_spec("_tkinter") is not None:
        matplotlib.use('TkAgg')
    else:
        print("\nADVERTENCIA: Tkinter no está disponible en este Python.")
        print("Se usará backend 'Agg' y las gráficas se guardarán en archivos PNG.")
        matplotlib.use('Agg')


configurar_backend_matplotlib()

from config import (
    POBLACION_TAMANO, GENERACIONES, COSTO_BASE_TORRE, COSTO_POR_DB, POTENCIA_MIN, UMBRAL_DB
)
from ciudad_real import CiudadReal
from acustica_fast import ModeloAcusticoFast
from individuo import Individuo
from ag import AlgoritmoGenetico
from visualizacion import Visualizador

USE_FIXED_SEED = False
FIXED_SEED = 42

RUTA_CALLES = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-LINESTRING.shp"
RUTA_MANZANAS = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-MULTILINESTRING.shp"
RUTA_POIS = "/home/fredy/Documentos/IA/AlertCity/datos/pois_tuxtla_utm.csv"
RUTA_DENSIDAD = "/home/fredy/Documentos/IA/AlertCity/datos/densidad_tuxtla_ageb.shp"
RUTA_MATRIZ_OBSTACULOS = "/home/fredy/Documentos/IA/AlertCity/datos/matriz_atenuacion_tuxtla.npz"


def configurar_semilla():
    if USE_FIXED_SEED:
        random.seed(FIXED_SEED)
        np.random.seed(FIXED_SEED)
        print(f"\n[INFO] Usando semilla fija: {FIXED_SEED}")
    else:
        seed = int(time.time())
        random.seed(seed)
        np.random.seed(seed)
        print(f"\n[INFO] Semilla aleatoria: {seed}")


def calcular_cobertura_con_obstaculos(ciudad, modelo, torres):
    """
    Calcula la cobertura considerando obstáculos (edificios)
    """
    resolucion = ciudad.resolucion
    x_vals = np.linspace(0, ciudad.largo, resolucion)
    y_vals = np.linspace(0, ciudad.ancho, resolucion)
    
    prioridades = ciudad.grid_prioridades
    mascara_urbanizada = prioridades > 0
    suma_prioridades_total = np.sum(prioridades[mascara_urbanizada])
    
    if suma_prioridades_total == 0:
        return 0.0
    
    suma_prioridades_cubiertas = 0.0
    
    print(f"    Calculando cobertura con obstáculos ({resolucion}x{resolucion} puntos)...")
    
    primera_vez = True
    
    for i, x in enumerate(x_vals):
        for j, y in enumerate(y_vals):
            if mascara_urbanizada[i, j]:
                prioridad = prioridades[i, j]
                sonido = modelo.sonido_total_en_punto(x, y, torres, ciudad=ciudad)
                
                if primera_vez:
                    sonido_sin_obs = modelo.sonido_total_en_punto(x, y, torres, ciudad=None)
                    print(f"    [DEBUG] Primer punto: con obstáculos={sonido:.2f} dB, sin obstáculos={sonido_sin_obs:.2f} dB")
                    primera_vez = False
                
                if sonido >= UMBRAL_DB:
                    suma_prioridades_cubiertas += prioridad
        
        if (i + 1) % 10 == 0:
            print(f"      Progreso: {i+1}/{resolucion} filas...")
    
    return (suma_prioridades_cubiertas / suma_prioridades_total) * 100.0


def generar_visualizacion_3d_resultado(ciudad, modelo_acustico, mejor_individuo, min_torres, max_torres):
    try:
        from visualizacion_3d_correcta import generar_visualizacion_3d, generar_comparativa_3d
        from individuo import Individuo
        
        print("\n" + "="*60)
        print("GENERANDO VISUALIZACIONES 3D INTERACTIVAS")
        print("="*60)
        
        print("  Creando configuración aleatoria de referencia...")
        ind_aleatorio = Individuo.crear_aleatorio(min_torres, max_torres, ciudad)
        
        print("  Generando comparativa 3D...")
        generar_comparativa_3d(ciudad, modelo_acustico, ind_aleatorio.torres, mejor_individuo.torres)
        
        print("  Generando visualización 3D completa...")
        cobertura = mejor_individuo.cobertura if mejor_individuo.cobertura else 0.0
        n_torres = mejor_individuo.obtener_n_torres()
        generar_visualizacion_3d(
            ciudad, modelo_acustico, mejor_individuo.torres,
            titulo=f"Red Óptima AG - Tuxtla Gutiérrez ({cobertura:.1f}% cobertura, {n_torres} torres)"
        )
        
        print("\n✅ Visualizaciones 3D generadas:")
        print("   📁 alertcity_comparativa_3d.html")
        print("   📁 alertcity_3d.html")
        return True
    except Exception as e:
        print(f"\n⚠ No se pudo generar: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    presupuesto = 60_000_000
    min_torres = 5
    
    print("="*60)
    print("ALERTCITY-GA: Optimización de Redes de Alerta Sísmica")
    print("="*60)
    print("\nParámetros de entrada:")
    print(f"  Presupuesto: ${presupuesto:,.2f}")
    print(f"  Mínimo de torres: {min_torres}")
    
    print("\nCargando shapefile de Tuxtla Gutiérrez...")
    
    if not os.path.exists(RUTA_CALLES):
        print(f"ERROR: No se encuentra el shapefile en: {RUTA_CALLES}")
        return
    
    # Verificar matriz de obstáculos
    if os.path.exists(RUTA_MATRIZ_OBSTACULOS):
        print(f"✓ Matriz de obstáculos encontrada: {RUTA_MATRIZ_OBSTACULOS}")
    else:
        print(f"⚠ ADVERTENCIA: No se encontró {RUTA_MATRIZ_OBSTACULOS}")
        print("  La evolución se ejecutará SIN atenuación por obstáculos.\n")
    
    # Cargar ciudad con todos los componentes
    if os.path.exists(RUTA_MANZANAS):
        ciudad = CiudadReal(RUTA_CALLES, RUTA_MANZANAS, RUTA_POIS, RUTA_DENSIDAD, ruta_matriz=RUTA_MATRIZ_OBSTACULOS)
    else:
        ciudad = CiudadReal(RUTA_CALLES, None, RUTA_POIS, RUTA_DENSIDAD, ruta_matriz=RUTA_MATRIZ_OBSTACULOS)
    
    ciudad.graficar_mapa_base()
    ciudad.graficar_grid_prioridades()
    
    modelo_acustico = ModeloAcusticoFast()
    
    costo_torre_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
    max_torres = int(presupuesto / costo_torre_min)
    min_torres = min(min_torres, max_torres)
    
    print(f"\n  Dimensiones ciudad real: {ciudad.largo:.0f} m × {ciudad.ancho:.0f} m")
    print(f"  Máximo de torres (según presupuesto): {max_torres}")
    print(f"  Rango de torres: {min_torres} - {max_torres}")
    
    ag = AlgoritmoGenetico(modelo_acustico, ciudad, presupuesto, min_torres, max_torres)
    
    print(f"\nCreando población inicial de {POBLACION_TAMANO} individuos...")
    poblacion = []
    
    for i in range(POBLACION_TAMANO):
        individuo = Individuo.crear_aleatorio(min_torres, max_torres, ciudad)
        ag.evaluar_fitness(individuo)
        poblacion.append(individuo)
        
        if (i + 1) % 20 == 0:
            print(f"  Creados {i+1}/{POBLACION_TAMANO} individuos...")
    
    sin_fitness = [i for i in poblacion if i.fitness is None]
    if sin_fitness:
        print(f"  ADVERTENCIA: {len(sin_fitness)} individuos sin fitness. Reevaluando...")
        for ind in sin_fitness:
            ag.evaluar_fitness(ind)
    
    print(f"\nIniciando evolución por {GENERACIONES} generaciones...")
    print("-"*40)
    
    mejor_individuo, poblacion_ordenada, historial_mejor, historial_promedio = ag.evolucionar(poblacion, GENERACIONES)
    
    cobertura_urbanizada = mejor_individuo.cobertura if mejor_individuo.cobertura is not None else 0.0
    cobertura_urbanizada_simple = (
        mejor_individuo.cobertura_simple if mejor_individuo.cobertura_simple is not None else cobertura_urbanizada
    )
    
    print("\n" + "="*60)
    print("RESULTADOS FINALES")
    print("="*60)
    
    print("\nMEJOR CONFIGURACIÓN ENCONTRADA:")
    print(f"  Número de torres: {mejor_individuo.obtener_n_torres()}")
    print(f"  ★ COBERTURA (ÁREA URBANIZADA, CON OBSTÁCULOS): {cobertura_urbanizada:.2f}% ★")
    print(f"  Cobertura urbanizada simple (sin ponderar): {cobertura_urbanizada_simple:.2f}%")
    print(f"  Solapamiento: {mejor_individuo.solapamiento:.2f} m²")
    print(f"  Costo total: ${mejor_individuo.costo:,.2f}")
    print(f"  Presupuesto utilizado: {mejor_individuo.costo / presupuesto * 100:.1f}%")
    print(f"  Aptitud: {mejor_individuo.fitness:.4f}")
    
    # Diagnóstico rápido
    print("\n--- DIAGNÓSTICO ---")
    potencias = [t['potencia'] for t in mejor_individuo.torres]
    print(f"  Potencia promedio: {np.mean(potencias):.1f} dB")
    print(f"  Potencia mínima: {np.min(potencias):.1f} dB")
    print(f"  Potencia máxima: {np.max(potencias):.1f} dB")
    
    visualizador = Visualizador(modelo_acustico, ciudad)
    visualizador.graficar_evolucion(historial_mejor, historial_promedio)
    visualizador.graficar_mapa_cobertura(
        mejor_individuo.torres,
        cobertura_urbanizada=cobertura_urbanizada,
        cobertura_urbanizada_simple=cobertura_urbanizada_simple
    )


if __name__ == "__main__":
    # Si se pasa --gui como argumento, inicia la interfaz gráfica
    if len(sys.argv) > 1 and sys.argv[1] == "--gui":
        configurar_semilla()
        
        print("\nIniciando AlertCity-GA en modo GUI...")
        
        if not os.path.exists(RUTA_CALLES):
            print(f"ERROR: No se encuentra el shapefile en: {RUTA_CALLES}")
            sys.exit(1)
        
        if os.path.exists(RUTA_MATRIZ_OBSTACULOS):
            print(f"✓ Matriz de obstáculos encontrada: {RUTA_MATRIZ_OBSTACULOS}")
        else:
            print(f"⚠ ADVERTENCIA: No se encontró {RUTA_MATRIZ_OBSTACULOS}")
        
        if os.path.exists(RUTA_MANZANAS):
            ciudad = CiudadReal(RUTA_CALLES, RUTA_MANZANAS, RUTA_POIS, RUTA_DENSIDAD, ruta_matriz=RUTA_MATRIZ_OBSTACULOS)
        else:
            ciudad = CiudadReal(RUTA_CALLES, None, RUTA_POIS, RUTA_DENSIDAD, ruta_matriz=RUTA_MATRIZ_OBSTACULOS)
        
        modelo_acustico = ModeloAcusticoFast()
        visualizador = Visualizador(modelo_acustico, ciudad)
        
        from gui import iniciar_gui
        iniciar_gui(ciudad, modelo_acustico, visualizador)
    else:
        # Modo consola (comportamiento original)
        configurar_semilla()
        main()