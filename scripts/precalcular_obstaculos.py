#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script independiente para precalcular la matriz de atenuación por obstáculos.
Solo necesita ejecutarse UNA VEZ (o cuando cambien los shapefiles).

Uso:
    python3 precalcular_obstaculos.py

Genera:
    matriz_atenuacion_tuxtla.npz
"""

import os
import sys
import time
import numpy as np
import geopandas as gpd
from shapely.geometry import LineString, box
import pandas as pd

# ===== CONFIGURACIÓN =====
GRID_RESOLUCION = 50

RUTA_CALLES = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-LINESTRING.shp"
RUTA_MANZANAS = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-MULTILINESTRING.shp"
RUTA_POIS = "/home/fredy/Documentos/IA/AlertCity/datos/pois_tuxtla_utm.csv"
RUTA_DENSIDAD = "/home/fredy/Documentos/IA/AlertCity/datos/densidad_tuxtla_ageb.shp"

ARCHIVO_SALIDA = "datos/matriz_atenuacion_tuxtla.npz"


class PrecalculadorObstaculos:
    """
    Clase específica para precalcular la matriz de atenuación por obstáculos.
    No hereda de CiudadReal para mantener independencia.
    """
    
    def __init__(self, shp_calles, shp_manzanas=None, pois_path=None, densidad_path=None):
        print("=" * 60)
        print("PRECALCULADOR DE MATRIZ DE ATENUACIÓN POR OBSTÁCULOS")
        print("=" * 60)
        
        # Cargar shapefiles
        print(f"\nCargando shapefile de calles: {shp_calles}")
        self.gdf_calles = gpd.read_file(shp_calles)
        print(f"  Calles cargadas: {len(self.gdf_calles)}")
        
        self.gdf_manzanas = None
        if shp_manzanas and os.path.exists(shp_manzanas):
            print(f"Cargando shapefile de manzanas: {shp_manzanas}")
            self.gdf_manzanas = gpd.read_file(shp_manzanas)
            print(f"  Manzanas cargadas: {len(self.gdf_manzanas)}")
        else:
            print("  No se encontró shapefile de manzanas.")
        
        # Obtener bounds
        self.bounds = self.gdf_calles.total_bounds
        self.minx, self.miny, self.maxx, self.maxy = self.bounds
        self.largo = self.maxx - self.minx
        self.ancho = self.maxy - self.miny
        
        print(f"\nExtensión: {self.largo:.0f} m × {self.ancho:.0f} m")
        print(f"Esquina inferior: ({self.minx:.0f}, {self.miny:.0f})")
        print(f"Esquina superior: ({self.maxx:.0f}, {self.maxy:.0f})")
        
        self.resolucion = GRID_RESOLUCION
        
        # Cargar POIs y densidad para calcular grid de prioridades
        self.pois = []
        self._cargar_pois(pois_path)
        
        self.gdf_densidad = None
        self.densidad_col = None
        self._cargar_densidad(densidad_path)
        
        # Crear grid de prioridades (para saber qué celdas son urbanas)
        print("\nCreando grid de prioridades...")
        self.grid_prioridades = np.zeros((self.resolucion, self.resolucion))
        self._crear_grid_prioridades()
        self._integrar_pois()
        self._integrar_densidad()
        self._normalizar_prioridades()
        
        n_urbanas = np.sum(self.grid_prioridades > 0)
        print(f"  Celdas urbanizadas: {n_urbanas} de {self.resolucion**2}")
        
        # Estructuras para la matriz
        self.matriz_atenuacion = None
        self.idx_global_a_local = None
        self.indices_urbanos = None
    
    def _cargar_pois(self, pois_path):
        if pois_path is None or not os.path.exists(pois_path):
            return
        try:
            df = pd.read_csv(pois_path)
            for _, row in df.iterrows():
                self.pois.append({
                    'x': float(row['x']),
                    'y': float(row['y']),
                    'peso': float(row['peso'])
                })
            print(f"  POIs cargados: {len(self.pois)}")
        except Exception as e:
            print(f"  Error cargando POIs: {e}")
    
    def _cargar_densidad(self, densidad_path):
        if densidad_path is None or not os.path.exists(densidad_path):
            return
        try:
            self.gdf_densidad = gpd.read_file(densidad_path)
            for col in ['densidad_h', 'densidad_hab_km2', 'densidad']:
                if col in self.gdf_densidad.columns:
                    self.densidad_col = col
                    break
            print(f"  Densidad cargada: {len(self.gdf_densidad)} AGEB")
        except Exception as e:
            print(f"  Error cargando densidad: {e}")
    
    def _crear_grid_prioridades(self):
        cell_width = self.largo / self.resolucion
        cell_height = self.ancho / self.resolucion
        
        celdas = []
        indices = []
        for i in range(self.resolucion):
            for j in range(self.resolucion):
                x_min = self.minx + i * cell_width
                y_min = self.miny + j * cell_height
                celda = box(x_min, y_min, x_min + cell_width, y_min + cell_height)
                celdas.append(celda)
                indices.append((i, j))
        
        gdf_celdas = gpd.GeoDataFrame({'indice': indices, 'geometry': celdas}, crs=self.gdf_calles.crs)
        
        join = gpd.sjoin(gdf_celdas, self.gdf_calles, how='left', predicate='intersects')
        conteo = join.groupby('indice')['index_right'].count().reset_index(name='num_calles')
        
        for _, row in conteo.iterrows():
            i, j = row['indice']
            self.grid_prioridades[i, j] = min(10, min(row['num_calles'], 50) * 0.2)
    
    def _integrar_pois(self):
        for poi in self.pois:
            x_rel = poi['x'] - self.minx
            y_rel = poi['y'] - self.miny
            if 0 <= x_rel <= self.largo and 0 <= y_rel <= self.ancho:
                i = int((x_rel / self.largo) * self.resolucion)
                j = int((y_rel / self.ancho) * self.resolucion)
                i = max(0, min(i, self.resolucion - 1))
                j = max(0, min(j, self.resolucion - 1))
                self.grid_prioridades[i, j] = min(10, self.grid_prioridades[i, j] + poi['peso'])
    
    def _integrar_densidad(self):
        if self.gdf_densidad is None or self.densidad_col is None:
            return
        
        cell_width = self.largo / self.resolucion
        cell_height = self.ancho / self.resolucion
        
        for _, row in self.gdf_densidad.iterrows():
            if row.geometry is None:
                continue
            densidad = row.get(self.densidad_col, 0)
            if densidad is None or densidad <= 0:
                continue
            
            peso = min(5, densidad / 5000)
            bounds = row.geometry.bounds
            i_min = max(0, int((bounds[0] - self.minx) / self.largo * self.resolucion))
            i_max = min(self.resolucion, int((bounds[2] - self.minx) / self.largo * self.resolucion) + 1)
            j_min = max(0, int((bounds[1] - self.miny) / self.ancho * self.resolucion))
            j_max = min(self.resolucion, int((bounds[3] - self.miny) / self.ancho * self.resolucion) + 1)
            
            for i in range(i_min, i_max):
                for j in range(j_min, j_max):
                    x_min = i * cell_width
                    y_min = j * cell_height
                    celda = box(x_min, y_min, x_min + cell_width, y_min + cell_height)
                    if row.geometry.intersects(celda):
                        self.grid_prioridades[i, j] = min(10, self.grid_prioridades[i, j] + peso)
    
    def _normalizar_prioridades(self):
        max_val = self.grid_prioridades.max()
        if max_val > 0:
            self.grid_prioridades = np.clip((self.grid_prioridades / max_val) * 10, 0, 10)
    
    def _atenuacion_entre_puntos(self, x1, y1, x2, y2, atenuacion_por_obstaculo=1.0):
        """Calcula atenuación geométrica por edificios entre dos puntos."""
        if self.gdf_manzanas is None or self.gdf_manzanas.empty:
            return 0.0
        
        x1_real = self.minx + x1
        y1_real = self.miny + y1
        x2_real = self.minx + x2
        y2_real = self.miny + y2
        
        linea = LineString([(x1_real, y1_real), (x2_real, y2_real)])
        if linea.length < 10:
            return 0.0
        
        try:
            intersecciones = self.gdf_manzanas[self.gdf_manzanas.intersects(linea)]
            return min(len(intersecciones) * atenuacion_por_obstaculo, 10.0)
        except:
            return 0.0
    
    def precalcular(self):
        """Ejecuta el precalculo completo y guarda el resultado."""
        start_time = time.time()
        
        # Identificar celdas urbanizadas
        mascara_urbana = self.grid_prioridades > 0
        self.indices_urbanos = np.argwhere(mascara_urbana)
        n_urbanos = len(self.indices_urbanos)
        
        print(f"\nCeldas urbanizadas: {n_urbanos} de {self.resolucion**2}")
        print(f"Pares a calcular: {n_urbanos * n_urbanos:,}")
        
        # Mapeo global -> local
        self.idx_global_a_local = -np.ones((self.resolucion, self.resolucion), dtype=int)
        for idx_local, (i, j) in enumerate(self.indices_urbanos):
            self.idx_global_a_local[i, j] = idx_local
        
        # Coordenadas
        x_vals = np.linspace(0, self.largo, self.resolucion)
        y_vals = np.linspace(0, self.ancho, self.resolucion)
        
        # Matriz
        self.matriz_atenuacion = np.zeros((n_urbanos, n_urbanos), dtype=np.float32)
        cache_local = {}
        
        print("\nCalculando matriz...")
        for idx1 in range(n_urbanos):
            i1, j1 = self.indices_urbanos[idx1]
            x1, y1 = x_vals[i1], y_vals[j1]
            
            for idx2 in range(idx1, n_urbanos):
                i2, j2 = self.indices_urbanos[idx2]
                
                key = (i1, j1, i2, j2) if (i1, j1) < (i2, j2) else (i2, j2, i1, j1)
                
                if key in cache_local:
                    atenuacion = cache_local[key]
                else:
                    x2, y2 = x_vals[i2], y_vals[j2]
                    atenuacion = self._atenuacion_entre_puntos(x1, y1, x2, y2)
                    cache_local[key] = atenuacion
                
                self.matriz_atenuacion[idx1, idx2] = atenuacion
                self.matriz_atenuacion[idx2, idx1] = atenuacion
            
            if (idx1 + 1) % 100 == 0:
                elapsed = time.time() - start_time
                pct = (idx1 + 1) / n_urbanos * 100
                print(f"  Progreso: {idx1+1}/{n_urbanos} filas ({pct:.1f}%) - {elapsed:.1f}s")
        
        elapsed = time.time() - start_time
        print(f"\n✓ Matriz completada en {elapsed:.1f} segundos")
        print(f"  Caché: {len(cache_local)} pares únicos")
        print(f"  Dimensiones: {n_urbanos}x{n_urbanos}")
        
        return True
    
    def guardar(self, ruta_archivo):
        """Guarda la matriz y metadatos en archivo .npz"""
        print(f"\nGuardando en: {ruta_archivo}")
        
        np.savez_compressed(
            ruta_archivo,
            matriz_atenuacion=self.matriz_atenuacion,
            idx_global_a_local=self.idx_global_a_local,
            indices_urbanos=self.indices_urbanos,
            resolucion=self.resolucion,
            largo=self.largo,
            ancho=self.ancho,
            minx=self.minx,
            miny=self.miny,
            maxx=self.maxx,
            maxy=self.maxy
        )
        
        tamaño_mb = os.path.getsize(ruta_archivo) / 1024 / 1024
        print(f"  Archivo guardado: {tamaño_mb:.1f} MB")
        return True


def main():
    print("\n" + "=" * 60)
    print("PRECÁLCULO DE MATRIZ DE ATENUACIÓN POR OBSTÁCULOS")
    print("Tuxtla Gutiérrez, Chiapas")
    print("=" * 60)
    
    # Verificar que existen los archivos
    if not os.path.exists(RUTA_CALLES):
        print(f"\nERROR: No se encuentra el shapefile de calles:")
        print(f"  {RUTA_CALLES}")
        sys.exit(1)
    
    # Crear precalculador
    precalc = PrecalculadorObstaculos(
        RUTA_CALLES, 
        RUTA_MANZANAS, 
        RUTA_POIS, 
        RUTA_DENSIDAD
    )
    
    # Ejecutar precalculo
    precalc.precalcular()
    
    # Guardar resultado
    precalc.guardar(ARCHIVO_SALIDA)
    
    print("\n" + "=" * 60)
    print("¡PRECÁLCULO COMPLETADO EXITOSAMENTE!")
    print(f"Archivo generado: {ARCHIVO_SALIDA}")
    print("=" * 60)
    print("\nAhora puedes ejecutar main.py y la matriz se cargará automáticamente.")


if __name__ == "__main__":
    main()