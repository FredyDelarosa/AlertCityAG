# visualizacion_3d_correcta.py
# Visualización 3D interactiva - VERSIÓN FINAL CORREGIDA

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import random
from config import UMBRAL_DB, ALPHA, COSTO_BASE_TORRE, COSTO_POR_DB


class Visualizador3DReal:
    
    def __init__(self, ciudad, modelo_acustico):
        self.ciudad = ciudad
        self.modelo = modelo_acustico
        self.x_min = getattr(ciudad, 'minx', 0)
        self.x_max = getattr(ciudad, 'maxx', ciudad.largo)
        self.y_min = getattr(ciudad, 'miny', 0)
        self.y_max = getattr(ciudad, 'maxy', ciudad.ancho)
        
        print(f"  Rango X: {self.x_min:.0f} - {self.x_max:.0f}")
        print(f"  Rango Y: {self.y_min:.0f} - {self.y_max:.0f}")
        
    def _color_por_potencia(self, potencia):
        if potencia >= 110: return '#00ff00'
        elif potencia >= 100: return '#88ff00'
        elif potencia >= 90: return '#ffff00'
        elif potencia >= 80: return '#ffaa00'
        else: return '#ff4444'
    
    def crear_visualizacion_3d(self, torres, titulo="Red de Alerta Sísmica - Tuxtla Gutiérrez"):
        """
        Crea una visualización 3D con calles, manzanas, cobertura y torres
        """
        fig = go.Figure()
        
        # ===== 1. CALLES =====
        if hasattr(self.ciudad, 'gdf_calles'):
            print("  Extrayendo calles...")
            calles = list(self.ciudad.gdf_calles.iterrows())
            
            if len(calles) > 3000:
                calles = random.sample(calles, 3000)
            
            calles_dibujadas = 0
            for _, row in calles:
                if row.geometry is not None:
                    try:
                        if row.geometry.geom_type == 'LineString':
                            coords = list(row.geometry.coords)
                            if len(coords) > 0:
                                x = [c[0] for c in coords]
                                y = [c[1] for c in coords]
                                z = [0.1] * len(x)
                                fig.add_trace(go.Scatter3d(
                                    x=x, y=y, z=z,
                                    mode='lines',
                                    line=dict(color='#aaaaaa', width=2.5),
                                    opacity=0.7,
                                    showlegend=False,
                                    hoverinfo='skip'
                                ))
                                calles_dibujadas += 1
                        elif row.geometry.geom_type == 'MultiLineString':
                            for line in row.geometry.geoms:
                                coords = list(line.coords)
                                if len(coords) > 0:
                                    x = [c[0] for c in coords]
                                    y = [c[1] for c in coords]
                                    z = [0.1] * len(x)
                                    fig.add_trace(go.Scatter3d(
                                        x=x, y=y, z=z,
                                        mode='lines',
                                        line=dict(color='#aaaaaa', width=2.5),
                                        opacity=0.7,
                                        showlegend=False,
                                        hoverinfo='skip'
                                    ))
                                    calles_dibujadas += 1
                    except:
                        pass
            
            print(f"    ✓ {calles_dibujadas} calles dibujadas en 3D")
        
        # ===== 2. MANZANAS =====
        if hasattr(self.ciudad, 'gdf_manzanas') and self.ciudad.gdf_manzanas is not None:
            print("  Extrayendo manzanas...")
            manzanas = list(self.ciudad.gdf_manzanas.iterrows())
            if len(manzanas) > 500:
                manzanas = random.sample(manzanas, 500)
            
            manzanas_dibujadas = 0
            for _, row in manzanas:
                if row.geometry is not None:
                    try:
                        if row.geometry.geom_type == 'Polygon':
                            coords = list(row.geometry.exterior.coords)
                            if len(coords) > 0:
                                x = [c[0] for c in coords]
                                y = [c[1] for c in coords]
                                z = [0.2] * len(x)
                                fig.add_trace(go.Scatter3d(
                                    x=x, y=y, z=z,
                                    mode='lines',
                                    line=dict(color='#6666aa', width=3),
                                    opacity=0.6,
                                    showlegend=False,
                                    hoverinfo='skip'
                                ))
                                manzanas_dibujadas += 1
                        elif row.geometry.geom_type == 'MultiPolygon':
                            for poly in row.geometry.geoms:
                                coords = list(poly.exterior.coords)
                                if len(coords) > 0:
                                    x = [c[0] for c in coords]
                                    y = [c[1] for c in coords]
                                    z = [0.2] * len(x)
                                    fig.add_trace(go.Scatter3d(
                                        x=x, y=y, z=z,
                                        mode='lines',
                                        line=dict(color='#6666aa', width=3),
                                        opacity=0.6,
                                        showlegend=False,
                                        hoverinfo='skip'
                                    ))
                                    manzanas_dibujadas += 1
                    except:
                        pass
            print(f"    ✓ {manzanas_dibujadas} manzanas dibujadas")
        
        # ===== 3. POIs =====
        if hasattr(self.ciudad, 'pois') and self.ciudad.pois:
            print("  Marcando zonas prioritarias...")
            pois_x = [p['x'] for p in self.ciudad.pois]
            pois_y = [p['y'] for p in self.ciudad.pois]
            pois_z = [3] * len(pois_x)
            pois_nombres = [p.get('nombre', 'POI') for p in self.ciudad.pois]
            
            fig.add_trace(go.Scatter3d(
                x=pois_x, y=pois_y, z=pois_z,
                mode='markers+text',
                marker=dict(size=12, color='red', symbol='diamond', line=dict(color='white', width=2)),
                text=pois_nombres,
                textposition='top center',
                textfont=dict(size=11, color='white'),
                name='Zonas Prioritarias',
                hovertemplate='<b>%{text}</b><br>X: %{x:.0f}<br>Y: %{y:.0f}<extra></extra>'
            ))
        
        # ===== 4. COBERTURA =====
        print("  Calculando superficie de cobertura...")
        cobertura_real, _, sonido_db = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)
        
        if sonido_db is not None:
            resolucion = self.ciudad.resolucion
            x_vals = np.linspace(0, self.ciudad.largo, resolucion)
            y_vals = np.linspace(0, self.ciudad.ancho, resolucion)
            x_utm = self.x_min + x_vals
            y_utm = self.y_min + y_vals
            X, Y = np.meshgrid(x_utm, y_utm)
            
            Z_surface = np.clip(sonido_db.T / 8, 0.5, 15)
            
            fig.add_trace(go.Surface(
                x=X, y=Y, z=Z_surface,
                surfacecolor=sonido_db.T,
                colorscale=[
                    [0, 'rgba(180,0,0,0.7)'],
                    [0.25, 'rgba(255,50,0,0.7)'],
                    [0.5, 'rgba(255,200,0,0.7)'],
                    [0.75, 'rgba(100,255,0,0.7)'],
                    [1, 'rgba(0,180,0,0.7)']
                ],
                cmin=40, cmax=90,
                opacity=0.6,
                name='Cobertura Acústica',
                colorbar=dict(
                    title=dict(text='dB', font=dict(color='white')),
                    tickfont=dict(color='white')
                ),
                hovertemplate='<b>Cobertura</b><br>X: %{x:.0f}<br>Y: %{y:.0f}<br>Sonido: %{surfacecolor:.1f} dB<extra></extra>'
            ))
            print("  ✓ Superficie de cobertura generada")
        
        # ===== 5. TORRES =====
        print("  Dibujando torres...")
        primera_por_grupo = {grupo: True for grupo in ['Alta (≥110 dB)', 'Media-Alta (100-109 dB)', 
                                                       'Media (90-99 dB)', 'Media-Baja (80-89 dB)', 'Baja (<80 dB)']}
        
        for t in torres:
            x = self.x_min + t['x']
            y = self.y_min + t['y']
            altura = t['potencia'] / 8
            color = self._color_por_potencia(t['potencia'])
            potencia = t['potencia']
            
            if potencia >= 110: grupo = 'Alta (≥110 dB)'
            elif potencia >= 100: grupo = 'Media-Alta (100-109 dB)'
            elif potencia >= 90: grupo = 'Media (90-99 dB)'
            elif potencia >= 80: grupo = 'Media-Baja (80-89 dB)'
            else: grupo = 'Baja (<80 dB)'
            
            showlegend = primera_por_grupo[grupo]
            if showlegend:
                primera_por_grupo[grupo] = False
            
            fig.add_trace(go.Scatter3d(
                x=[x, x], y=[y, y], z=[0.5, altura],
                mode='lines',
                line=dict(color=color, width=8),
                name=grupo if showlegend else None,
                legendgroup=grupo,
                showlegend=showlegend,
                hovertemplate=f'<b>Torre</b><br>Potencia: {potencia:.0f} dB<br>X: {x:.0f}<br>Y: {y:.0f}<extra></extra>'
            ))
            
            fig.add_trace(go.Scatter3d(
                x=[x], y=[y], z=[altura],
                mode='markers',
                marker=dict(size=6, color=color, symbol='circle', line=dict(color='white', width=1)),
                legendgroup=grupo,
                showlegend=False,
                hoverinfo='skip'
            ))
        
        # ===== 6. CONFIGURAR LAYOUT =====
        costo_total = sum(COSTO_BASE_TORRE + t['potencia']*COSTO_POR_DB for t in torres)
        
        fig.update_layout(
            title=dict(
                text=f"<b>{titulo}</b><br><sup>{len(torres)} torres | Cobertura: {cobertura_real:.1f}% | Costo: ${costo_total:,.0f}</sup>",
                font=dict(size=18, color='white'),
                x=0.5, xanchor='center'
            ),
            scene=dict(
                xaxis=dict(title='X (m)', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white'),
                yaxis=dict(title='Y (m)', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white'),
                zaxis=dict(title='Altura / Potencia', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white', range=[0, 18]),
                bgcolor='#0a0a15',
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.2),
                    center=dict(x=0, y=0, z=0.3)
                ),
                aspectmode='manual',
                aspectratio=dict(x=1.8, y=1.2, z=0.5)
            ),
            paper_bgcolor='#1e1e2e',
            font=dict(color='white'),
            hovermode='closest',
            width=1500,
            height=950,
            legend=dict(
                x=0.01, y=0.99,
                bgcolor='rgba(20,20,35,0.95)',
                bordercolor='white',
                borderwidth=1,
                title=dict(text='<b>Potencia</b>', font=dict(color='white'))
            )
        )
        
        print("  ✓ Visualización 3D completada")
        return fig
    
    def crear_comparativa_3d(self, torres_ini, torres_fin):
        """
        Comparativa lado a lado
        """
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=(
                '<b>🔴 Configuración Aleatoria</b>',
                '<b>🟢 Configuración Optimizada (AG)</b>'
            ),
            specs=[[{'type': 'scene'}, {'type': 'scene'}]],
            horizontal_spacing=0.02
        )
        
        for col, torres in enumerate([torres_ini, torres_fin], 1):
            cobertura, _, sonido_db = self.modelo.calcular_cobertura_y_solapamiento(torres, self.ciudad)
            
            if sonido_db is not None:
                resolucion = self.ciudad.resolucion
                x_vals = np.linspace(0, self.ciudad.largo, resolucion)
                y_vals = np.linspace(0, self.ciudad.ancho, resolucion)
                x_utm = self.x_min + x_vals
                y_utm = self.y_min + y_vals
                X, Y = np.meshgrid(x_utm, y_utm)
                Z_surface = np.clip(sonido_db.T / 8, 0.5, 15)
                
                fig.add_trace(go.Surface(
                    x=X, y=Y, z=Z_surface,
                    surfacecolor=sonido_db.T,
                    colorscale=[[0,'rgba(180,0,0,0.7)'],[0.5,'rgba(255,255,0,0.7)'],[1,'rgba(0,180,0,0.7)']],
                    cmin=40, cmax=90,
                    opacity=0.7,
                    showscale=(col==1),
                    colorbar=dict(
                        title=dict(text='dB', font=dict(color='white')),
                        tickfont=dict(color='white'),
                        len=0.8
                    ) if col==1 else None,
                    name='Cobertura'
                ), row=1, col=col)
            
            for t in torres:
                x = self.x_min + t['x']
                y = self.y_min + t['y']
                z = t['potencia'] / 8
                color = '#ff4444' if col == 1 else self._color_por_potencia(t['potencia'])
                
                fig.add_trace(go.Scatter3d(
                    x=[x, x], y=[y, y], z=[0.5, z],
                    mode='lines',
                    line=dict(color=color, width=6),
                    showlegend=False,
                    hoverinfo='skip'
                ), row=1, col=col)
        
        cob_ini, _, _ = self.modelo.calcular_cobertura_y_solapamiento(torres_ini, self.ciudad)
        cob_fin, _, _ = self.modelo.calcular_cobertura_y_solapamiento(torres_fin, self.ciudad)
        mejora = cob_fin - cob_ini
        
        fig.update_layout(
            title=dict(
                text=f"<b>Optimización de Red de Alerta Sísmica</b><br><sup>🔴 {len(torres_ini)} torres | {cob_ini:.1f}% → 🟢 {len(torres_fin)} torres | {cob_fin:.1f}% (Mejora: {'+' if mejora>0 else ''}{mejora:.1f}%)</sup>",
                font=dict(size=16, color='white')
            ),
            paper_bgcolor='#1e1e2e',
            font=dict(color='white'),
            showlegend=False,
            width=1600,
            height=700
        )
        
        for i in [1, 2]:
            fig.update_scenes(
                xaxis=dict(title='X (m)', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white'),
                yaxis=dict(title='Y (m)', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white'),
                zaxis=dict(title='', backgroundcolor='#0a0a15', gridcolor='#1a1a2a', color='white', range=[0, 18]),
                bgcolor='#0a0a15',
                camera=dict(eye=dict(x=1.5, y=1.5, z=1.2)),
                aspectmode='manual',
                aspectratio=dict(x=1.5, y=1, z=0.5),
                row=1, col=i
            )
        
        return fig
    
    def guardar_html(self, fig, nombre):
        fig.write_html(nombre)
        print(f"✅ Guardado: {nombre}")
        return nombre


# ===== FUNCIONES PÚBLICAS =====

def generar_visualizacion_3d(ciudad, modelo, torres, titulo="Red de Alerta Sísmica"):
    viz = Visualizador3DReal(ciudad, modelo)
    fig = viz.crear_visualizacion_3d(torres, titulo)
    viz.guardar_html(fig, "alertcity_3d.html")
    return fig


def generar_comparativa_3d(ciudad, modelo, torres_ini, torres_fin):
    viz = Visualizador3DReal(ciudad, modelo)
    fig = viz.crear_comparativa_3d(torres_ini, torres_fin)
    viz.guardar_html(fig, "alertcity_comparativa_3d.html")
    return fig