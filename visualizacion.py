# visualizacion.py
# Visualización de resultados - VERSIÓN COMPLETA CON NUEVAS FUNCIONALIDADES

import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from matplotlib.colors import ListedColormap
from config import UMBRAL_DB, ALPHA, FACTOR_RUIDO_POR_PRIORIDAD, MAX_RUIDO_DB

class Visualizador:
    """
    Genera las visualizaciones del sistema
    Incluye representación del ruido ambiental
    """
    
    def __init__(self, modelo_acustico, ciudad):
        self.modelo = modelo_acustico
        self.ciudad = ciudad
        self.mejor_cobertura = 0
        
        self.x_min = getattr(ciudad, 'minx', 0)
        self.x_max = getattr(ciudad, 'maxx', ciudad.largo)
        self.y_min = getattr(ciudad, 'miny', 0)
        self.y_max = getattr(ciudad, 'maxy', ciudad.ancho)
        self.largo_real = self.x_max - self.x_min
        self.ancho_real = self.y_max - self.y_min
        
        print(f"  Coordenadas reales para visualización:")
        print(f"    X: [{self.x_min:.0f}, {self.x_max:.0f}] (rango: {self.largo_real:.0f} m)")
        print(f"    Y: [{self.y_min:.0f}, {self.y_max:.0f}] (rango: {self.ancho_real:.0f} m)")

    @staticmethod
    def _aplicar_estilo_ax(ax, tema_oscuro=False):
        if tema_oscuro:
            ax.set_facecolor('#2d2d3d')
            ax.tick_params(colors='white')
            ax.xaxis.label.set_color('white')
            ax.yaxis.label.set_color('white')
            ax.title.set_color('white')
        else:
            ax.grid(True, alpha=0.3)

    @staticmethod
    def _calcular_radio_umbral(potencia, umbral_db):
        if potencia <= umbral_db:
            return 100.0

        def f(r):
            return potencia - 20 * np.log10(max(r, 1.0)) - ALPHA * r - umbral_db

        r_min = 1.0
        r_max = 1.0
        while f(r_max) > 0 and r_max < 200000:
            r_max *= 2.0

        if f(r_max) > 0:
            return max(100.0, r_max)

        for _ in range(35):
            r_mid = 0.5 * (r_min + r_max)
            if f(r_mid) > 0:
                r_min = r_mid
            else:
                r_max = r_mid

        return max(100.0, r_max)

    def _calcular_factor_ruido(self, prioridad):
        """Calcula el factor de ruido (dB extra) para una prioridad dada"""
        return min(MAX_RUIDO_DB, prioridad * FACTOR_RUIDO_POR_PRIORIDAD)

    def dibujar_evolucion_en_ax(self, ax, historial_mejor, historial_promedio, tema_oscuro=False):
        ax.clear()
        
        if not historial_mejor or not historial_promedio:
            ax.text(0.5, 0.5, 'Esperando datos...', 
                    transform=ax.transAxes, ha='center', va='center',
                    color='white' if tema_oscuro else 'black')
            self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)
            return
            
        generaciones = range(1, len(historial_mejor) + 1)

        if historial_mejor:
            ax.plot(generaciones, historial_mejor, 'b-', label='Mejor fitness', linewidth=2)
        if historial_promedio:
            ax.plot(generaciones, historial_promedio, 'r--', label='Fitness promedio', linewidth=1.5)

        ax.set_xlabel('Generaciones')
        ax.set_ylabel('Fitness (Aptitud)')
        ax.set_title('Evolución del Algoritmo Genético')
        if historial_mejor or historial_promedio:
            ax.legend()
        ax.set_ylim(0, max(max(historial_mejor), max(historial_promedio)) * 1.1)
        self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)

    def dibujar_mapa_cobertura_en_ax(self, ax, torres, tema_oscuro=False):
        ax.clear()
        print("  Generando mapa de cobertura...")
        
        torres_reales = []
        for torre in torres:
            x_real = self.x_min + torre['x']
            y_real = self.y_min + torre['y']
            torres_reales.append({
                'x': x_real,
                'y': y_real,
                'potencia': torre['potencia']
            })
        
        if hasattr(self.ciudad, 'gdf_calles'):
            print("    Dibujando todas las calles...")
            count = 0
            for _, row in self.ciudad.gdf_calles.iterrows():
                if row.geometry and hasattr(row.geometry, 'xy'):
                    try:
                        x, y = row.geometry.xy
                        ax.plot(x, y, color='#333333', linewidth=0.4, alpha=0.7, zorder=1)
                        count += 1
                    except:
                        pass
            print(f"      Calles dibujadas: {count}")
        
        print("    Calculando mapa de cobertura acústica...")
        
        resolucion = 60
        x_vals = np.linspace(self.x_min, self.x_max, resolucion)
        y_vals = np.linspace(self.y_min, self.y_max, resolucion)
        
        sonido_total = np.zeros((resolucion, resolucion))
        
        print(f"    Torres a dibujar: {len(torres_reales)}")
        
        for i in range(resolucion):
            for j in range(resolucion):
                x = x_vals[i]
                y = y_vals[j]
                suma_lineal = 0
                for torre in torres_reales:
                    dx = x - torre['x']
                    dy = y - torre['y']
                    distancia = np.sqrt(dx*dx + dy*dy)
                    if distancia < 1:
                        distancia = 1
                    dB = torre['potencia'] - 20 * np.log10(distancia) - 0.01 * distancia
                    if dB > 0:
                        suma_lineal += 10 ** (dB / 10)
                if suma_lineal > 0:
                    sonido_total[i, j] = 10 * np.log10(suma_lineal)
                else:
                    sonido_total[i, j] = 0
        
        im = ax.imshow(sonido_total.T, origin='lower', 
                       extent=[self.x_min, self.x_max, self.y_min, self.y_max],
                       cmap='RdYlGn', alpha=0.55, vmin=50, vmax=90, zorder=2)

        # Calcular máscara de urbanización
        mascara_urbanizada = np.zeros_like(sonido_total, dtype=bool)
        for i, x_real in enumerate(x_vals):
            for j, y_real in enumerate(y_vals):
                x_rel = x_real - self.x_min
                y_rel = y_real - self.y_min
                mascara_urbanizada[i, j] = self.ciudad.obtener_prioridad_en_punto(x_rel, y_rel) > 0

        # Calcular umbral adaptativo por ruido
        umbral_adaptativo = np.full_like(sonido_total, UMBRAL_DB)
        for i, x_real in enumerate(x_vals):
            for j, y_real in enumerate(y_vals):
                x_rel = x_real - self.x_min
                y_rel = y_real - self.y_min
                prioridad = self.ciudad.obtener_prioridad_en_punto(x_rel, y_rel)
                umbral_adaptativo[i, j] = UMBRAL_DB + self._calcular_factor_ruido(prioridad)

        # Mostrar cobertura con umbral adaptativo
        estado_cobertura = np.full_like(sonido_total, np.nan, dtype=float)
        estado_cobertura[mascara_urbanizada & (sonido_total < umbral_adaptativo)] = 0.0
        estado_cobertura[mascara_urbanizada & (sonido_total >= umbral_adaptativo)] = 1.0

        cmap_estado = ListedColormap(['#d73027', '#1a9850'])
        cmap_estado.set_bad(alpha=0.0)
        ax.imshow(
            estado_cobertura.T,
            origin='lower',
            extent=[self.x_min, self.x_max, self.y_min, self.y_max],
            cmap=cmap_estado,
            vmin=0,
            vmax=1,
            alpha=0.26,
            zorder=2.2
        )

        # Contorno del umbral base (70 dB) como referencia
        ax.contour(
            x_vals,
            y_vals,
            sonido_total.T,
            levels=[UMBRAL_DB],
            colors='black',
            linewidths=1.2,
            linestyles='--',
            alpha=0.5,
            zorder=2.3
        )
        
        cbar = ax.figure.colorbar(im, ax=ax, shrink=0.7)
        cbar.set_label('Nivel de sonido (dB)', fontsize=10)
        print("      Mapa de calor generado")
        
        print("    Marcando torres en el mapa...")
        for i, torre in enumerate(torres_reales):
            x_real = torre['x']
            y_real = torre['y']
            
            ax.plot(x_real, y_real, 'b^', markersize=14, 
                    markeredgecolor='white', markeredgewidth=1.5, zorder=3)
            
            ax.annotate(str(i+1), (x_real, y_real), 
                       xytext=(10, 10), textcoords='offset points',
                       fontsize=10, color='white', fontweight='bold',
                       bbox=dict(boxstyle='circle', facecolor='blue', alpha=0.85), zorder=4)
            
            radio = self._calcular_radio_umbral(torre['potencia'], UMBRAL_DB)
            circulo = plt.Circle((x_real, y_real), radio, 
                                 fill=False, edgecolor='cyan', linewidth=2.0, alpha=0.5, zorder=2)
            ax.add_patch(circulo)
        
        ax.set_xlim(self.x_min, self.x_max)
        ax.set_ylim(self.y_min, self.y_max)
        
        def format_km(x, pos):
            return f'{x/1000:.0f} km'
        
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_km))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_km))
        
        ax.set_xlabel('X (km)')
        ax.set_ylabel('Y (km)')
        ax.set_title('Mapa de Cobertura Acústica - Tuxtla Gutiérrez (con ruido ambiental)')
        
        info_text = f'Torres: {len(torres_reales)}'
        if self.mejor_cobertura > 0:
            info_text += f' | Cobertura urbanizada: {self.mejor_cobertura:.2f}%'
        info_text += f' | Ruido: +{MAX_RUIDO_DB:.0f}dB máx'
        ax.text(0.02, 0.98, info_text, transform=ax.transAxes, fontsize=11,
                verticalalignment='top', 
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8, edgecolor='gray'), zorder=4)
        
        self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)
        print("    Mapa completado")

    def dibujar_interferencia_en_ax(self, ax, torres, tema_oscuro=False):
        ax.clear()
        
        torres_reales = []
        for torre in torres:
            x_real = self.x_min + torre['x']
            y_real = self.y_min + torre['y']
            torres_reales.append({
                'x': x_real,
                'y': y_real,
                'potencia': torre['potencia']
            })
        
        resolucion = 60
        mapa_interferencia = np.zeros((resolucion, resolucion))

        x_vals = np.linspace(self.x_min, self.x_max, resolucion)
        y_vals = np.linspace(self.y_min, self.y_max, resolucion)
        
        print("  Calculando interferencia...")
        for i, x in enumerate(x_vals):
            for j, y in enumerate(y_vals):
                if len(torres_reales) >= 2:
                    aportes = []
                    for torre in torres_reales:
                        distancia = np.sqrt((x - torre['x'])**2 + (y - torre['y'])**2)
                        if distancia < 1:
                            distancia = 1
                        dB = torre['potencia'] - 20 * np.log10(distancia) - 0.01 * distancia
                        aportes.append(max(dB, 0))
                    
                    max_individual = max(aportes)
                    suma_lineal = sum(10 ** (a/10) for a in aportes)
                    total = 10 * np.log10(suma_lineal) if suma_lineal > 0 else 0
                    
                    if total < max_individual - 3:
                        mapa_interferencia[i, j] = 1

        im = ax.imshow(mapa_interferencia.T, origin='lower', cmap='Reds', alpha=0.7,
                       extent=[self.x_min, self.x_max, self.y_min, self.y_max])

        print("  Marcando torres en diagrama de interferencia...")
        for torre in torres_reales:
            ax.plot(torre['x'], torre['y'], 'b^', markersize=10)

        ax.figure.colorbar(im, ax=ax, ticks=[0, 1], label='Interferencia')
        ax.set_xlabel('X (km)')
        ax.set_ylabel('Y (km)')
        ax.set_title('Diagrama de Interferencia Destructiva')
        
        def format_km(x, pos):
            return f'{x/1000:.0f} km'
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_km))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_km))
        
        self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)
        print("  Diagrama completado")

    def dibujar_mapa_cobertura_sin_torres(self, ax, torres, tema_oscuro=False):
        """
        Dibuja SOLO el mapa de cobertura acústica (heatmap) sin marcar las torres.
        """
        ax.clear()
        
        torres_reales = []
        for torre in torres:
            x_real = self.x_min + torre['x']
            y_real = self.y_min + torre['y']
            torres_reales.append({
                'x': x_real,
                'y': y_real,
                'potencia': torre['potencia']
            })
        
        # Dibujar calles de fondo
        if hasattr(self.ciudad, 'gdf_calles'):
            for _, row in self.ciudad.gdf_calles.iterrows():
                if row.geometry and hasattr(row.geometry, 'xy'):
                    try:
                        x, y = row.geometry.xy
                        ax.plot(x, y, color='#333333', linewidth=0.4, alpha=0.5, zorder=1)
                    except:
                        pass
        
        resolucion = 60
        x_vals = np.linspace(self.x_min, self.x_max, resolucion)
        y_vals = np.linspace(self.y_min, self.y_max, resolucion)
        
        sonido_total = np.zeros((resolucion, resolucion))
        
        for i in range(resolucion):
            for j in range(resolucion):
                x = x_vals[i]
                y = y_vals[j]
                suma_lineal = 0
                for torre in torres_reales:
                    dx = x - torre['x']
                    dy = y - torre['y']
                    distancia = np.sqrt(dx*dx + dy*dy)
                    if distancia < 1:
                        distancia = 1
                    dB = torre['potencia'] - 20 * np.log10(distancia) - 0.01 * distancia
                    if dB > 0:
                        suma_lineal += 10 ** (dB / 10)
                if suma_lineal > 0:
                    sonido_total[i, j] = 10 * np.log10(suma_lineal)
                else:
                    sonido_total[i, j] = 0
        
        im = ax.imshow(sonido_total.T, origin='lower', 
                       extent=[self.x_min, self.x_max, self.y_min, self.y_max],
                       cmap='RdYlGn', alpha=0.7, vmin=50, vmax=90, zorder=2)
        
        cbar = ax.figure.colorbar(im, ax=ax, shrink=0.7)
        cbar.set_label('Nivel de sonido (dB)', fontsize=10)
        
        ax.set_xlim(self.x_min, self.x_max)
        ax.set_ylim(self.y_min, self.y_max)
        
        def format_km(x, pos):
            return f'{x/1000:.0f} km'
        
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_km))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_km))
        
        ax.set_xlabel('X (km)')
        ax.set_ylabel('Y (km)')
        ax.set_title('Mapa de Cobertura Acústica (sin torres)')
        
        self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)
    
    def dibujar_mapa_torres_sobre_calles(self, ax, torres, tema_oscuro=False):
        """
        Dibuja el mapa real de calles con la ubicación de las torres.
        """
        ax.clear()
        
        # Dibujar calles
        if hasattr(self.ciudad, 'gdf_calles'):
            for _, row in self.ciudad.gdf_calles.iterrows():
                if row.geometry and hasattr(row.geometry, 'xy'):
                    try:
                        x, y = row.geometry.xy
                        ax.plot(x, y, color='#555555', linewidth=0.5, alpha=0.8, zorder=1)
                    except:
                        pass
        
        # Dibujar manzanas (opcional)
        if hasattr(self.ciudad, 'gdf_manzanas') and self.ciudad.gdf_manzanas is not None:
            self.ciudad.gdf_manzanas.boundary.plot(ax=ax, color='#444444', linewidth=0.3, alpha=0.4, zorder=1)
        
        # Dibujar torres
        torres_reales = []
        for torre in torres:
            x_real = self.x_min + torre['x']
            y_real = self.y_min + torre['y']
            torres_reales.append((x_real, y_real, torre['potencia']))
        
        # Colorear torres según potencia
        if torres_reales:
            potencias = [t[2] for t in torres_reales]
            norm = plt.Normalize(min(potencias), max(potencias))
            cmap = plt.cm.plasma
            
            for i, (x, y, potencia) in enumerate(torres_reales):
                color = cmap(norm(potencia))
                ax.plot(x, y, 'o', markersize=10, color=color, 
                        markeredgecolor='white', markeredgewidth=1.5, zorder=3)
                ax.annotate(str(i+1), (x, y), 
                           xytext=(8, 8), textcoords='offset points',
                           fontsize=8, color='white', fontweight='bold',
                           bbox=dict(boxstyle='circle', facecolor=color, alpha=0.9, edgecolor='white'), 
                           zorder=4)
            
            # Agregar colorbar de potencia
            sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
            sm.set_array([])
            cbar = ax.figure.colorbar(sm, ax=ax, shrink=0.7)
            cbar.set_label('Potencia (dB)', fontsize=10)
        
        ax.set_xlim(self.x_min, self.x_max)
        ax.set_ylim(self.y_min, self.y_max)
        
        def format_km(x, pos):
            return f'{x/1000:.0f} km'
        
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_km))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_km))
        
        ax.set_xlabel('X (km)')
        ax.set_ylabel('Y (km)')
        ax.set_title(f'Ubicación de Torres sobre Mapa Real ({len(torres)} torres)')
        
        self._aplicar_estilo_ax(ax, tema_oscuro=tema_oscuro)
    
    def obtener_texto_tabla_individuos(self, individuos):
        """
        Retorna el texto formateado de la tabla de los mejores individuos.
        """
        lineas = []
        lineas.append("=" * 80)
        lineas.append("COMPARATIVA DE LOS MEJORES TRES INDIVIDUOS")
        lineas.append("=" * 80)
        
        for idx, ind in enumerate(individuos, 1):
            lineas.append(f"\n--- INDIVIDUO #{idx} ---")
            lineas.append(f"  Número de torres: {ind.obtener_n_torres()}")
            lineas.append(f"  Cobertura: {ind.cobertura:.2f}%")
            if getattr(ind, 'cobertura_simple', None) is not None:
                lineas.append(f"  Cobertura simple: {ind.cobertura_simple:.2f}%")
            lineas.append(f"  Solapamiento: {ind.solapamiento:.2f} m²")
            lineas.append(f"  Costo total: ${ind.costo:,.2f}")
            lineas.append(f"  Aptitud (fitness): {ind.fitness:.4f}")
            lineas.append("\n  Detalle de torres (primeras 10):")
            for i, torre in enumerate(ind.torres[:10], 1):
                x_real = self.x_min + torre['x']
                y_real = self.y_min + torre['y']
                lineas.append(f"    Torre {i:2d}: (x={x_real:.0f}, y={y_real:.0f}), Potencia={torre['potencia']:.1f} dB")
            if len(ind.torres) > 10:
                lineas.append(f"    ... y {len(ind.torres)-10} torres más")
        
        return "\n".join(lineas)

    def _mostrar_o_guardar(self, nombre_archivo):
        backend = plt.get_backend().lower()
        if backend == 'agg':
            salida_dir = Path("resultados")
            salida_dir.mkdir(parents=True, exist_ok=True)
            ruta = salida_dir / nombre_archivo
            plt.savefig(ruta, dpi=150, bbox_inches='tight')
            print(f"  Gráfica guardada en: {ruta}")
            plt.close()
        else:
            plt.show()
    
    def graficar_evolucion(self, historial_mejor, historial_promedio):
        print("\nGenerando gráfica de evolución...")
        fig, ax = plt.subplots(figsize=(12, 6))
        self.dibujar_evolucion_en_ax(ax, historial_mejor, historial_promedio)
        self._mostrar_o_guardar("evolucion_fitness.png")
    
    def graficar_mapa_cobertura(self, torres, cobertura_urbanizada=None, cobertura_urbanizada_simple=None):
        print("\n" + "="*60)
        print("GENERANDO MAPA DE COBERTURA")
        print("="*60)
        
        try:
            prioridades = self.ciudad.grid_prioridades
            n_urbanizadas = int(np.sum(prioridades > 0))
            print(f"    Celdas urbanizadas: {n_urbanizadas} de {prioridades.size}")

            if cobertura_urbanizada is None:
                cobertura_urbanizada, _, _ = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)

            self.mejor_cobertura = cobertura_urbanizada
            print(f"  ★ Cobertura sobre área urbanizada: {cobertura_urbanizada:.2f}% ★")
            if cobertura_urbanizada_simple is not None:
                print(f"  Cobertura urbanizada simple (sin ponderar): {cobertura_urbanizada_simple:.2f}%")
            print(f"  ★ Ruido ambiental: hasta {MAX_RUIDO_DB:.0f} dB extra en zonas urbanas ★")
        except Exception as e:
            print(f"  Error calculando cobertura: {e}")
            self.mejor_cobertura = 0
        
        fig, ax = plt.subplots(figsize=(14, 12))
        self.dibujar_mapa_cobertura_en_ax(ax, torres)
        self._mostrar_o_guardar("mapa_cobertura.png")
    
    def graficar_diagrama_interferencia(self, torres):
        print("\n" + "="*60)
        print("GENERANDO DIAGRAMA DE INTERFERENCIA")
        print("="*60)
        fig, ax = plt.subplots(figsize=(12, 10))
        self.dibujar_interferencia_en_ax(ax, torres)
        self._mostrar_o_guardar("diagrama_interferencia.png")
    
    def mostrar_tabla_individuos(self, individuos):
        print("\n" + "="*80)
        print("COMPARATIVA DE LOS MEJORES TRES INDIVIDUOS")
        print("="*80)
        
        for idx, ind in enumerate(individuos, 1):
            print(f"\n--- INDIVIDUO #{idx} ---")
            print(f"  Número de torres: {ind.obtener_n_torres()}")
            print(f"  Cobertura: {ind.cobertura:.2f}%")
            if getattr(ind, 'cobertura_simple', None) is not None:
                print(f"  Cobertura simple (sin ponderar): {ind.cobertura_simple:.2f}%")
            print(f"  Solapamiento: {ind.solapamiento:.2f} m²")
            print(f"  Costo total: ${ind.costo:,.2f}")
            print(f"  Aptitud (fitness): {ind.fitness:.4f}")
            print("\n  Detalle de torres (primeras 10):")
            for i, torre in enumerate(ind.torres[:10], 1):
                x_real = self.x_min + torre['x']
                y_real = self.y_min + torre['y']
                print(f"    Torre {i:2d}: (x={x_real:.0f}, y={y_real:.0f}), Potencia={torre['potencia']:.1f} dB")
            if len(ind.torres) > 10:
                print(f"    ... y {len(ind.torres)-10} torres más")