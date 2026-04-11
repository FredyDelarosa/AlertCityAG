# ===== DIMENSIONES DE LA CIUDAD =====
LARGO_CIUDAD = 15000
ANCHO_CIUDAD = 10000

# ===== PARÁMETROS DE SONIDO =====
POTENCIA_MIN = 60         # decibelios (dB)
POTENCIA_MAX = 120        # decibelios (dB)
UMBRAL_DB = 70            # dB mínimo para considerar zona cubierta
ALPHA = 0.01              # coeficiente de absorción atmosférica (dB/m)

# ===== PARÁMETROS DE RUIDO AMBIENTAL =====
FACTOR_RUIDO_POR_PRIORIDAD = 0.5 
MAX_RUIDO_DB = 5.0

# ===== PARÁMETROS DE COSTO =====
COSTO_BASE_TORRE = 80000  # pesos
COSTO_POR_DB = 500        # pesos por decibelio

# ===== PARÁMETROS DEL ALGORITMO GENÉTICO =====
POBLACION_TAMANO = 100
GENERACIONES = 300
PROB_CRUCE = 0.8
PROB_MUTACION = 0.05      
ELITISMO = 0.05
TAMANO_TORNEO = 3        

# ===== PARÁMETROS DE GRID =====
GRID_RESOLUCION = 50

# ===== RESTRICCIÓN DE UBICACIÓN DE TORRES =====
PRIORIDAD_MINIMA_TORRE = 3.0
PERCENTIL_ZONA_INTERES = 0.70

# ===== PESOS DE LA FUNCIÓN DE APTITUD =====
PESO_COBERTURA = 0.60     # Prioridad alta
PESO_SOLAPAMIENTO = 0.20  # Interferencia destructiva
PESO_COSTO = 0.20         # Eficiencia presupuestaria

# ===== OBJETIVOS DE OPTIMIZACIÓN=====
COBERTURA_OBJETIVO = 95.0
PESO_PENALIZACION_DEFICIT = 2.0
FACTOR_COSTO_BAJO_COBERTURA = 0.05
FACTOR_COSTO_EN_OBJETIVO = 0.35
PENALIZACION_DEFICIT = 5.0
PESO_COSTO_POST_COBERTURA = 0.5 

# ===== PESOS DE PRIORIDAD POR ZONA =====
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