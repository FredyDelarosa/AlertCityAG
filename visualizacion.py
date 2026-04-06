# visualizacion.py
# Visualización de resultados

import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from config import UMBRAL_DB

class Visualizador:
    """
    Genera las visualizaciones del sistema
    """
    
    def __init__(self, modelo_acustico, ciudad):
        self.modelo = modelo_acustico
        self.ciudad = ciudad

    def _mostrar_o_guardar(self, nombre_archivo):
        """Muestra ventana si hay backend interactivo; si no, guarda la figura en PNG."""
        backend = plt.get_backend().lower()
        if backend == 'agg':
            salida_dir = Path("resultados")
            salida_dir.mkdir(parents=True, exist_ok=True)
            ruta = salida_dir / nombre_archivo
            plt.savefig(ruta, dpi=150, bbox_inches='tight')
            print(f"Gráfica guardada en: {ruta}")
            plt.close()
        else:
            plt.show()
    
    def graficar_evolucion(self, historial_mejor, historial_promedio):
        """
        Gráfica de evolución del fitness
        """
        plt.figure(figsize=(12, 6))
        generaciones = range(1, len(historial_mejor) + 1)
        
        plt.plot(generaciones, historial_mejor, 'b-', label='Mejor fitness', linewidth=2)
        plt.plot(generaciones, historial_promedio, 'r--', label='Fitness promedio', linewidth=1.5)
        
        plt.xlabel('Generaciones')
        plt.ylabel('Fitness (Aptitud)')
        plt.title('Evolución del Algoritmo Genético')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.ylim(0, 1)

        self._mostrar_o_guardar("evolucion_fitness.png")
    
    def graficar_mapa_cobertura(self, torres):
        """
        Genera el mapa de cobertura acústica
        """
        # Crear grid para el mapa
        resolucion = self.ciudad.resolucion
        mapa_cobertura = np.zeros((resolucion, resolucion))
        
        # Calcular cobertura en cada punto
        for i in range(resolucion):
            for j in range(resolucion):
                x = (i / resolucion) * self.ciudad.largo
                y = (j / resolucion) * self.ciudad.ancho
                
                sonido = self.modelo.sonido_total_en_punto(x, y, torres)
                
                if sonido >= UMBRAL_DB + 10:
                    mapa_cobertura[i, j] = 2  # Verde (óptima)
                elif sonido >= UMBRAL_DB:
                    mapa_cobertura[i, j] = 1  # Amarillo (aceptable)
                else:
                    mapa_cobertura[i, j] = 0  # Rojo (insuficiente)
        
        # Crear figura
        plt.figure(figsize=(12, 10))
        
        # Mapa de cobertura
        cmap = plt.cm.colors.ListedColormap(['red', 'yellow', 'green'])
        plt.imshow(mapa_cobertura.T, origin='lower', cmap=cmap, alpha=0.7, 
                   extent=[0, self.ciudad.largo, 0, self.ciudad.ancho])
        
        # Marcar torres
        for torre in torres:
            plt.plot(torre['x'], torre['y'], 'b^', markersize=10, label='Torre' if 'label' not in locals() else "")
            # Círculo de radio de influencia (aproximado)
            radio = 10 ** ((torre['potencia'] - UMBRAL_DB) / 20)
            circulo = plt.Circle((torre['x'], torre['y']), radio, 
                                  color='blue', fill=False, linestyle='--', alpha=0.5)
            plt.gca().add_patch(circulo)
        
        plt.colorbar(ticks=[0, 1, 2], label='Cobertura')
        plt.xlabel('X (metros)')
        plt.ylabel('Y (metros)')
        plt.title('Mapa de Cobertura Acústica')
        plt.grid(True, alpha=0.3)

        self._mostrar_o_guardar("mapa_cobertura.png")
    
    def graficar_diagrama_interferencia(self, torres):
        """
        Genera el diagrama de interferencia destructiva
        """
        resolucion = self.ciudad.resolucion
        mapa_interferencia = np.zeros((resolucion, resolucion))
        
        # Calcular interferencia en cada punto
        for i in range(resolucion):
            for j in range(resolucion):
                x = (i / resolucion) * self.ciudad.largo
                y = (j / resolucion) * self.ciudad.ancho
                
                if self.modelo.hay_interferencia_destructiva(x, y, torres):
                    mapa_interferencia[i, j] = 1
        
        # Crear figura
        plt.figure(figsize=(12, 10))
        
        plt.imshow(mapa_interferencia.T, origin='lower', cmap='Reds', alpha=0.7,
                   extent=[0, self.ciudad.largo, 0, self.ciudad.ancho])
        
        # Marcar torres
        for torre in torres:
            plt.plot(torre['x'], torre['y'], 'b^', markersize=10)
        
        plt.colorbar(ticks=[0, 1], label='Interferencia')
        plt.xlabel('X (metros)')
        plt.ylabel('Y (metros)')
        plt.title('Diagrama de Interferencia Destructiva (Zonas Críticas)')
        plt.grid(True, alpha=0.3)

        self._mostrar_o_guardar("diagrama_interferencia.png")
    
    def mostrar_tabla_individuos(self, individuos):
        """
        Muestra tabla comparativa de individuos
        """
        print("\n" + "="*80)
        print("COMPARATIVA DE LOS MEJORES TRES INDIVIDUOS")
        print("="*80)
        
        for idx, ind in enumerate(individuos, 1):
            print(f"\n--- INDIVIDUO #{idx} ---")
            print(f"  Número de torres: {ind.obtener_n_torres()}")
            print(f"  Cobertura: {ind.cobertura:.2f}%")
            print(f"  Solapamiento: {ind.solapamiento:.2f} m²")
            print(f"  Costo total: ${ind.costo:,.2f}")
            print(f"  Aptitud (fitness): {ind.fitness:.4f}")
            print("\n  Detalle de torres:")
            for i, torre in enumerate(ind.torres, 1):
                print(f"    Torre {i}: (x={torre['x']:.1f}, y={torre['y']:.1f}), Potencia={torre['potencia']:.1f} dB")