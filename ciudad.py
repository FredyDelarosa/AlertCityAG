import numpy as np
from config import LARGO_CIUDAD, ANCHO_CIUDAD, GRID_RESOLUCION

class Ciudad:
    def __init__(self):
        self.largo = LARGO_CIUDAD
        self.ancho = ANCHO_CIUDAD
        self.resolucion = GRID_RESOLUCION
        self.grid_prioridades = None
        self._crear_grid_prioridades()
    
    def _crear_grid_prioridades(self):
        self.grid_prioridades = np.zeros((self.resolucion, self.resolucion))
        centro_inicio = self.resolucion // 3
        centro_fin = 2 * self.resolucion // 3
        self.grid_prioridades[centro_inicio:centro_fin, centro_inicio:centro_fin] = 8
        
        for _ in range(3):
            x = np.random.randint(0, self.resolucion)
            y = np.random.randint(0, self.resolucion)
            self.grid_prioridades[x, y] = 10
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    if 0 <= x+dx < self.resolucion and 0 <= y+dy < self.resolucion:
                        self.grid_prioridades[x+dx, y+dy] = max(
                            self.grid_prioridades[x+dx, y+dy], 8
                        )
        
        self.grid_prioridades[:centro_inicio, :centro_inicio] = 5
        self.grid_prioridades[centro_fin:, centro_fin:] = 5
        
        self.grid_prioridades[:centro_inicio, centro_fin:] = 2
        self.grid_prioridades[centro_fin:, :centro_inicio] = 2
        
    def obtener_prioridad_en_punto(self, x, y):
        
        i = int((x / self.largo) * self.resolucion)
        j = int((y / self.ancho) * self.resolucion)
        
        i = max(0, min(i, self.resolucion - 1))
        j = max(0, min(j, self.resolucion - 1))
        
        return self.grid_prioridades[i, j]
    
    def obtener_grid_para_grafico(self):
        return self.grid_prioridades
    
    def obtener_todas_las_coordenadas_grid(self):
        coordenadas = []
        for i in range(self.resolucion):
            for j in range(self.resolucion):
                x = (i / self.resolucion) * self.largo
                y = (j / self.resolucion) * self.ancho
                prioridad = self.grid_prioridades[i, j]
                coordenadas.append((x, y, prioridad))
        return coordenadas