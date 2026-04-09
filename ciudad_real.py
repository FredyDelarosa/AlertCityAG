# ciudad_real.py
# Carga del shapefile de calles de Tuxtla Gutiérrez
# VERSIÓN LIGERA: Carga matriz precalculada desde archivo

import geopandas as gpd
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
import os
from shapely.geometry import box
from config import GRID_RESOLUCION, PRIORIDAD_MINIMA_TORRE, PERCENTIL_ZONA_INTERES

class CiudadReal:
    """
    Representa la ciudad real de Tuxtla Gutiérrez cargada desde shapefile de calles.
    La matriz de atenuación por obstáculos se carga desde archivo .npz precalculado.
    """
    
    def __init__(self, shp_path_calles, shp_path_manzanas=None, pois_path=None, 
                 densidad_path=None, ruta_matriz=None):
        """
        Constructor de CiudadReal.
        
        Parámetros:
            shp_path_calles: Ruta al shapefile de calles (obligatorio)
            shp_path_manzanas: Ruta al shapefile de manzanas (opcional)
            pois_path: Ruta al CSV de POIs (opcional)
            densidad_path: Ruta al shapefile de densidad (opcional)
            ruta_matriz: Ruta al archivo .npz con matriz precalculada (opcional)
        """
        print(f"Cargando shapefile de calles: {shp_path_calles}")
        self.gdf_calles = gpd.read_file(shp_path_calles)
        print(f"  Calles cargadas: {len(self.gdf_calles)}")
        
        self.gdf_manzanas = None
        if shp_path_manzanas and os.path.exists(shp_path_manzanas):
            print(f"Cargando shapefile de manzanas: {shp_path_manzanas}")
            self.gdf_manzanas = gpd.read_file(shp_path_manzanas)
            print(f"  Manzanas cargadas: {len(self.gdf_manzanas)}")
        
        self.bounds = self.gdf_calles.total_bounds
        self.minx, self.miny, self.maxx, self.maxy = self.bounds
        self.largo = self.maxx - self.minx
        self.ancho = self.maxy - self.miny
        
        print(f"  Extensión: {self.largo:.0f} m × {self.ancho:.0f} m")
        
        self.resolucion = GRID_RESOLUCION
        self.grid_prioridades = np.zeros((self.resolucion, self.resolucion))
        
        self.pois = []
        self._cargar_pois(pois_path)
        
        self.gdf_densidad = None
        self.densidad_col = None
        self._cargar_densidad_poblacional(densidad_path)
        
        self._crear_grid_optimizado()
        self._integrar_pois_en_prioridades()
        self._integrar_densidad_en_prioridades()
        self._normalizar_prioridades()
        
        # Cargar matriz de atenuación precalculada (si se proporcionó ruta)
        self.matriz_atenuacion = None
        self.idx_global_a_local = None
        self.indices_urbanos = None
        self.x_vals = None
        self.y_vals = None
        
        if ruta_matriz is not None:
            if os.path.exists(ruta_matriz):
                self._cargar_matriz_precalculada(ruta_matriz)
            else:
                print(f"\n⚠ ADVERTENCIA: No se encontró {ruta_matriz}")
                print("  Ejecuta primero: python3 precalcular_obstaculos.py")
                print("  La evolución se ejecutará SIN atenuación por obstáculos.\n")
        else:
            print("\n⚠ ADVERTENCIA: No se proporcionó ruta de matriz de obstáculos.")
            print("  La evolución se ejecutará SIN atenuación por obstáculos.\n")
    
    def _cargar_matriz_precalculada(self, ruta_matriz):
        """Carga la matriz precalculada desde archivo .npz"""
        try:
            datos = np.load(ruta_matriz)
            
            # Verificar compatibilidad
            if datos['resolucion'] != self.resolucion:
                print(f"  ⚠ Resolución incompatible: archivo={datos['resolucion']}, actual={self.resolucion}")
                return
            
            if abs(datos['largo'] - self.largo) > 10 or abs(datos['ancho'] - self.ancho) > 10:
                print(f"  ⚠ Dimensiones incompatibles")
                return
            
            self.matriz_atenuacion = datos['matriz_atenuacion']
            self.idx_global_a_local = datos['idx_global_a_local']
            self.indices_urbanos = datos['indices_urbanos']
            
            self.x_vals = np.linspace(0, self.largo, self.resolucion)
            self.y_vals = np.linspace(0, self.ancho, self.resolucion)
            
            n_urbanos = len(self.indices_urbanos)
            print(f"\n✓ Matriz de atenuación cargada: {n_urbanos}x{n_urbanos}")
            print(f"  Celdas urbanizadas: {n_urbanos}")
            
        except Exception as e:
            print(f"\n⚠ Error cargando matriz: {e}")
    
    def _cargar_pois(self, pois_path):
        if pois_path is None or not os.path.exists(pois_path):
            return
        try:
            df = pd.read_csv(pois_path)
            for _, row in df.iterrows():
                self.pois.append({
                    'nombre': row.get('nombre', ''),
                    'tipo': row.get('tipo', ''),
                    'x': float(row['x']),
                    'y': float(row['y']),
                    'peso': float(row['peso'])
                })
            print(f"  POIs cargados: {len(self.pois)}")
        except Exception as e:
            print(f"  Error cargando POIs: {e}")
    
    def _cargar_densidad_poblacional(self, densidad_path):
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
    
    def _integrar_densidad_en_prioridades(self):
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
    
    def _integrar_pois_en_prioridades(self):
        for poi in self.pois:
            x_rel = poi['x'] - self.minx
            y_rel = poi['y'] - self.miny
            if 0 <= x_rel <= self.largo and 0 <= y_rel <= self.ancho:
                i = int((x_rel / self.largo) * self.resolucion)
                j = int((y_rel / self.ancho) * self.resolucion)
                i = max(0, min(i, self.resolucion - 1))
                j = max(0, min(j, self.resolucion - 1))
                self.grid_prioridades[i, j] = min(10, self.grid_prioridades[i, j] + poi['peso'])
                
                radio = max(1, int(poi['peso'] / 3))
                for di in range(-radio, radio + 1):
                    for dj in range(-radio, radio + 1):
                        ni, nj = i + di, j + dj
                        if 0 <= ni < self.resolucion and 0 <= nj < self.resolucion:
                            if di == 0 and dj == 0:
                                continue
                            factor = 0.5 ** (abs(di) + abs(dj))
                            self.grid_prioridades[ni, nj] = min(10, self.grid_prioridades[ni, nj] + poi['peso'] * factor)
    
    def _crear_grid_optimizado(self):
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
        
        if self.gdf_manzanas is not None:
            manzanas_buffer = self.gdf_manzanas.copy()
            manzanas_buffer['geometry'] = manzanas_buffer['geometry'].buffer(5)
            join_manzanas = gpd.sjoin(gdf_celdas, manzanas_buffer, how='left', predicate='intersects')
            conteo_manzanas = join_manzanas.groupby('indice')['index_right'].count().reset_index(name='num_manzanas')
            
            for _, row in conteo_manzanas.iterrows():
                i, j = row['indice']
                bonus = min(5, row['num_manzanas'] * 0.5)
                self.grid_prioridades[i, j] = min(10, self.grid_prioridades[i, j] + bonus)
    
    def _normalizar_prioridades(self):
        max_val = self.grid_prioridades.max()
        if max_val > 0:
            self.grid_prioridades = np.clip((self.grid_prioridades / max_val) * 10, 0, 10)
    
    def obtener_prioridad_en_punto(self, x, y):
        x_rel = max(0, min(x, self.largo)) / self.largo
        y_rel = max(0, min(y, self.ancho)) / self.ancho
        i = int(x_rel * self.resolucion)
        j = int(y_rel * self.resolucion)
        i = max(0, min(i, self.resolucion - 1))
        j = max(0, min(j, self.resolucion - 1))
        return self.grid_prioridades[i, j]
    
    def obtener_umbral_zona_interes(self):
        if self.grid_prioridades is None or self.grid_prioridades.size == 0:
            return 0.0
        umbral = float(np.quantile(self.grid_prioridades, PERCENTIL_ZONA_INTERES))
        return max(PRIORIDAD_MINIMA_TORRE, umbral)
    
    def obtener_posiciones_torres_validas(self, usar_zona_interes=True):
        if self.grid_prioridades is None:
            return []
        umbral = self.obtener_umbral_zona_interes() if usar_zona_interes else 0.0
        posiciones = []
        for i in range(self.resolucion):
            for j in range(self.resolucion):
                if self.grid_prioridades[i, j] >= umbral and self.grid_prioridades[i, j] > 0:
                    x = ((i + 0.5) / self.resolucion) * self.largo
                    y = ((j + 0.5) / self.resolucion) * self.ancho
                    posiciones.append((x, y))
        if not posiciones and usar_zona_interes:
            return self.obtener_posiciones_torres_validas(usar_zona_interes=False)
        return posiciones
    
    def obtener_atenuacion_precalculada_vectorizada(self, x_pts, y_pts, torres_x, torres_y):
        """Obtiene atenuación para múltiples puntos y torres a la vez"""
        if self.matriz_atenuacion is None or self.idx_global_a_local is None:
            return np.zeros((len(x_pts), len(torres_x)), dtype=float)
        
        i_pts = np.clip((x_pts / self.largo * self.resolucion).astype(int), 0, self.resolucion - 1)
        j_pts = np.clip((y_pts / self.ancho * self.resolucion).astype(int), 0, self.resolucion - 1)
        i_tor = np.clip((torres_x / self.largo * self.resolucion).astype(int), 0, self.resolucion - 1)
        j_tor = np.clip((torres_y / self.ancho * self.resolucion).astype(int), 0, self.resolucion - 1)
        
        idx_pts = self.idx_global_a_local[i_pts, j_pts]
        idx_tor = self.idx_global_a_local[i_tor, j_tor]
        
        mask_pts = idx_pts != -1
        mask_tor = idx_tor != -1
        
        resultado = np.zeros((len(x_pts), len(torres_x)), dtype=float)
        
        if np.any(mask_pts) and np.any(mask_tor):
            valid_pts = idx_pts[mask_pts]
            valid_tor = idx_tor[mask_tor]
            for i, p_idx in enumerate(valid_pts):
                resultado[np.where(mask_pts)[0][i], mask_tor] = self.matriz_atenuacion[p_idx, valid_tor]
        
        return resultado
    
    def graficar_mapa_base(self, titulo="Mapa de Calles de Tuxtla Gutiérrez"):
        fig, ax = plt.subplots(1, 1, figsize=(14, 12))
        for _, row in self.gdf_calles.iterrows():
            if row.geometry and hasattr(row.geometry, 'xy'):
                try:
                    x, y = row.geometry.xy
                    ax.plot(x, y, color='black', linewidth=0.3, alpha=0.5)
                except:
                    pass
        if self.gdf_manzanas is not None:
            self.gdf_manzanas.boundary.plot(ax=ax, color='blue', linewidth=0.5, alpha=0.3)
        if self.pois:
            for poi in self.pois:
                ax.plot(poi['x'], poi['y'], 'r*', markersize=8, markeredgecolor='white')
        ax.set_title(titulo)
        ax.set_xlabel('X (metros)')
        ax.set_ylabel('Y (metros)')
        ax.set_aspect('equal')
        plt.tight_layout()
        plt.savefig('mapa_calles_tuxtla.png', dpi=150, bbox_inches='tight')
        plt.close()
        print("  Mapa guardado: mapa_calles_tuxtla.png")
    
    def graficar_grid_prioridades(self):
        plt.figure(figsize=(12, 10))
        im = plt.imshow(self.grid_prioridades.T, origin='lower', cmap='RdYlGn',
                        extent=[0, self.largo, 0, self.ancho], interpolation='bilinear')
        plt.colorbar(im, label='Prioridad (0-10)')
        plt.title('Mapa de Prioridades - Calles + POIs + Densidad')
        plt.xlabel('X (metros)')
        plt.ylabel('Y (metros)')
        plt.savefig('mapa_prioridades_tuxtla.png', dpi=150, bbox_inches='tight')
        plt.close()
        print("  Mapa guardado: mapa_prioridades_tuxtla.png")
    
    def obtener_grid_para_grafico(self):
        return self.grid_prioridades
    
    def obtener_todas_las_coordenadas_grid(self):
        coordenadas = []
        x_vals = np.linspace(0, self.largo, self.resolucion)
        y_vals = np.linspace(0, self.ancho, self.resolucion)
        for i, x in enumerate(x_vals):
            for j, y in enumerate(y_vals):
                coordenadas.append((x, y, self.grid_prioridades[i, j]))
        return coordenadas