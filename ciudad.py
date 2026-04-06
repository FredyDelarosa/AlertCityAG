import numpy as np
from config import LARGO_CIUDAD, ANCHO_CIUDAD, GRID_RESOLUCION

class Ciudad:
    """
    Representa la ciudad con su mapa de prioridades
    FASE 1: Mapa simplificado con pesos simulados
    FASE 2: Cargará datos reales de shapefile
    """
    
    def __init__(self):
        self.largo = LARGO_CIUDAD
        self.ancho = ANCHO_CIUDAD
        self.resolucion = GRID_RESOLUCION
        self.grid_prioridades = None
        self._crear_grid_prioridades()
    
    def _crear_grid_prioridades(self):
        """
        Crea un grid de prioridades (simulado para FASE 1)
        Cada celda tiene un peso entre 0 y 10
        """
        self.grid_prioridades = np.zeros((self.resolucion, self.resolucion))
        
        # Simulación: crear zonas con diferentes prioridades
        # Esto será reemplazado por datos reales en FASE 2
        
        # Zona centro (prioridad alta)
        centro_inicio = self.resolucion // 3
        centro_fin = 2 * self.resolucion // 3
        self.grid_prioridades[centro_inicio:centro_fin, centro_inicio:centro_fin] = 8
        
        # Zona hospital/escuela (prioridad máxima)
        # Simular 3 hospitales/escuelas en posiciones aleatorias
        for _ in range(3):
            x = np.random.randint(0, self.resolucion)
            y = np.random.randint(0, self.resolucion)
            self.grid_prioridades[x, y] = 10
            # Extender influencia a celdas vecinas
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    if 0 <= x+dx < self.resolucion and 0 <= y+dy < self.resolucion:
                        self.grid_prioridades[x+dx, y+dy] = max(
                            self.grid_prioridades[x+dx, y+dy], 8
                        )
        
        # Zona residencial (prioridad media)
        # Simular área residencial
        self.grid_prioridades[:centro_inicio, :centro_inicio] = 5
        self.grid_prioridades[centro_fin:, centro_fin:] = 5
        
        # Zona industrial (prioridad baja)
        self.grid_prioridades[:centro_inicio, centro_fin:] = 2
        self.grid_prioridades[centro_fin:, :centro_inicio] = 2
        
        # Área verde (sin prioridad)
        # Dejar algunas celdas en 0
    
    def obtener_prioridad_en_punto(self, x, y):
        """
        Obtiene la prioridad de una coordenada (x,y) en metros
        """
        # Convertir coordenadas a índices del grid
        i = int((x / self.largo) * self.resolucion)
        j = int((y / self.ancho) * self.resolucion)
        
        # Validar límites
        i = max(0, min(i, self.resolucion - 1))
        j = max(0, min(j, self.resolucion - 1))
        
        return self.grid_prioridades[i, j]
    
    def obtener_grid_para_grafico(self):
        """
        Retorna el grid de prioridades para visualización
        """
        return self.grid_prioridades
    
    def obtener_todas_las_coordenadas_grid(self):
        """
        Retorna todas las coordenadas del grid para evaluar cobertura
        """
        coordenadas = []
        for i in range(self.resolucion):
            for j in range(self.resolucion):
                x = (i / self.resolucion) * self.largo
                y = (j / self.resolucion) * self.ancho
                prioridad = self.grid_prioridades[i, j]
                coordenadas.append((x, y, prioridad))
        return coordenadas