# test_cobertura.py
# Script para verificar el cálculo de cobertura real

import numpy as np
import os
from config import UMBRAL_DB
from ciudad_real import CiudadReal
from acustica_fast import ModeloAcusticoFast

def calcular_cobertura_manual(ciudad, modelo, torres):
    """Calcula cobertura manualmente para verificar"""
    resolucion = ciudad.resolucion
    x_vals = np.linspace(0, ciudad.largo, resolucion)
    y_vals = np.linspace(0, ciudad.ancho, resolucion)
    
    cubiertas = 0
    total_urbanizadas = 0
    
    print(f"  Analizando {resolucion}x{resolucion} = {resolucion*resolucion} puntos...")
    
    for i, x in enumerate(x_vals):
        for j, y in enumerate(y_vals):
            prioridad = ciudad.obtener_prioridad_en_punto(x, y)
            if prioridad > 0:
                total_urbanizadas += 1
                sonido = modelo.sonido_total_en_punto(x, y, torres)
                if sonido >= UMBRAL_DB:
                    cubiertas += 1
            # Mostrar progreso cada 10%
            progreso = (i * resolucion + j) / (resolucion * resolucion) * 100
            if int(progreso) % 10 == 0 and int(progreso) != 0:
                print(f"    Progreso: {progreso:.0f}%", end='\r')
    
    print(f"\n  Total celdas urbanizadas: {total_urbanizadas}")
    print(f"  Celdas cubiertas: {cubiertas}")
    
    if total_urbanizadas > 0:
        cobertura = (cubiertas / total_urbanizadas) * 100
        return cobertura
    return 0.0

def main():
    print("="*60)
    print("TEST DE COBERTURA - VERIFICACIÓN MANUAL")
    print("="*60)
    
    # Rutas (ajusta según tu estructura)
    RUTA_CALLES = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-LINESTRING.shp"
    RUTA_MANZANAS = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-MULTILINESTRING.shp"
    RUTA_POIS = "/home/fredy/Documentos/IA/AlertCity/datos/pois_tuxtla_utm.csv"
    RUTA_DENSIDAD = "/home/fredy/Documentos/IA/AlertCity/datos/densidad_tuxtla_ageb.shp"
    
    # Cargar ciudad
    print("\nCargando ciudad...")
    if os.path.exists(RUTA_MANZANAS):
        ciudad = CiudadReal(RUTA_CALLES, RUTA_MANZANAS, RUTA_POIS, RUTA_DENSIDAD)
    else:
        ciudad = CiudadReal(RUTA_CALLES, None, RUTA_POIS, RUTA_DENSIDAD)
    
    modelo = ModeloAcusticoFast()
    
    # Crear configuración de prueba con 370 torres (simulando resultado anterior)
    # Generamos torres aleatorias en zonas urbanizadas
    print("\nGenerando torres de prueba...")
    
    # Obtener posiciones válidas
    posiciones_validas = ciudad.obtener_posiciones_torres_validas(usar_zona_interes=False)
    print(f"  Posiciones válidas disponibles: {len(posiciones_validas)}")
    
    # Crear 370 torres en posiciones válidas
    torres_prueba = []
    for i in range(370):
        import random
        x, y = random.choice(posiciones_validas)
        potencia = random.uniform(90, 120)
        torres_prueba.append({'x': x, 'y': y, 'potencia': potencia})
    
    print(f"  Torres generadas: {len(torres_prueba)}")
    
    # Calcular cobertura
    print("\nCalculando cobertura manual...")
    cobertura_manual = calcular_cobertura_manual(ciudad, modelo, torres_prueba)
    
    print(f"\n" + "="*60)
    print(f"RESULTADO: COBERTURA MANUAL = {cobertura_manual:.2f}%")
    print("="*60)
    
    # También calcular con el método vectorizado para comparar
    print("\nCalculando cobertura con método vectorizado...")
    cobertura_vectorizada, _, _ = modelo.calcular_cobertura_y_solapamiento(torres_prueba, ciudad)
    print(f"  Cobertura vectorizada = {cobertura_vectorizada:.2f}%")
    
    print("\n" + "="*60)
    print("VERIFICACIÓN COMPLETADA")
    print("="*60)

if __name__ == "__main__":
    main()