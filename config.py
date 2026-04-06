# ===== DIMENSIONES DE LA CIUDAD =====
LARGO_CIUDAD = 15000      # metros (15 km)
ANCHO_CIUDAD = 10000      # metros (10 km)

# ===== PARÁMETROS DE SONIDO =====
POTENCIA_MIN = 60         # decibelios (dB)
POTENCIA_MAX = 120        # decibelios (dB)
UMBRAL_DB = 70            # dB mínimo para considerar zona cubierta
ALPHA = 0.01              # coeficiente de absorción atmosférica (dB/m)

# ===== PARÁMETROS DE COSTO =====
COSTO_BASE_TORRE = 80000  # pesos
COSTO_POR_DB = 500        # pesos por decibelio

# ===== PARÁMETROS DEL ALGORITMO GENÉTICO =====
POBLACION_TAMANO = 100    # número de individuos
GENERACIONES = 200        # número de generaciones
PROB_CRUCE = 0.8          # probabilidad de cruce (80%)
PROB_MUTACION = 0.05      # probabilidad de mutación (5%)
ELITISMO = 0.05           # porcentaje de élite (5%)
TAMANO_TORNEO = 3         # tamaño del torneo para selección

# ===== PARÁMETROS DE GRID (mapa simplificado) =====
GRID_RESOLUCION = 50      # grid de 50x50 celdas

# ===== PESOS DE PRIORIDAD POR ZONA (simulado) =====
# Estos valores serán reemplazados por datos reales en FASE 2
PESOS_POR_ZONA = {
    'hospital': 10,
    'escuela': 10,
    'mercado': 8,
    'centro': 8,
    'residencial': 5,
    'periferia': 3,
    'industrial': 2,
    'area_verde': 0
}