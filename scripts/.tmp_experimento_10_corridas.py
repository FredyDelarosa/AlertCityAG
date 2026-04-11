import time
import random
import numpy as np
import statistics as stats
from ciudad_real import CiudadReal
from acustica_fast import ModeloAcusticoFast
from individuo import Individuo
from ag import AlgoritmoGenetico
from config import POBLACION_TAMANO, GENERACIONES, COSTO_BASE_TORRE, COSTO_POR_DB, POTENCIA_MIN

RUTA_CALLES = '/home/fredy/Documentos/IA/AlertCity/datos/mygeodata/Tuxtla_Gutierrez/entities-LINESTRING.shp'
RUTA_MANZANAS = '/home/fredy/Documentos/IA/AlertCity/datos/mygeodata/Tuxtla_Gutierrez/entities-MULTILINESTRING.shp'
PRESUPUESTO = 60_000_000
MIN_TORRES = 5
SEEDS = [1775586001, 1775586002, 1775586003, 1775586004, 1775586005, 1775586006, 1775586007, 1775586008, 1775586009, 1775586010]

print('=== EXPERIMENTO 10 CORRIDAS (300 generaciones) ===')
print('Semillas:', SEEDS)

t0_global = time.perf_counter()

ciudad = CiudadReal(RUTA_CALLES, RUTA_MANZANAS)
modelo = ModeloAcusticoFast()

costo_torre_min = COSTO_BASE_TORRE + POTENCIA_MIN * COSTO_POR_DB
max_torres = int(PRESUPUESTO / costo_torre_min)
min_torres = min(MIN_TORRES, max_torres)

resultados = []

for idx, seed in enumerate(SEEDS, start=1):
    random.seed(seed)
    np.random.seed(seed)

    ag = AlgoritmoGenetico(modelo, ciudad, PRESUPUESTO, min_torres, max_torres)

    poblacion = []
    for _ in range(POBLACION_TAMANO):
        ind = Individuo.crear_aleatorio(min_torres, max_torres, ciudad)
        ag.evaluar_fitness(ind)
        poblacion.append(ind)

    t0 = time.perf_counter()
    mejor, _, _ = ag.evolucionar(poblacion, GENERACIONES)
    t1 = time.perf_counter()

    r = {
        'run': idx,
        'seed': seed,
        'cobertura': float(mejor.cobertura or 0.0),
        'torres': int(mejor.obtener_n_torres()),
        'costo': float(mejor.costo or 0.0),
        'fitness': float(mejor.fitness or 0.0),
        'segundos': float(t1 - t0),
    }
    resultados.append(r)
    print(
        f"RUN {idx:02d} | seed={seed} | cob={r['cobertura']:.2f}% | "
        f"torres={r['torres']} | costo=${r['costo']:,.2f} | "
        f"fit={r['fitness']:.4f} | t={r['segundos']:.1f}s"
    )

cob = [r['cobertura'] for r in resultados]
tor = [r['torres'] for r in resultados]
cos = [r['costo'] for r in resultados]
fit = [r['fitness'] for r in resultados]
tim = [r['segundos'] for r in resultados]

mean_c = stats.mean(cob)
std_c = stats.pstdev(cob)
min_c = min(cob)
max_c = max(cob)

p5 = float(np.percentile(cob, 5))
p25 = float(np.percentile(cob, 25))
p50 = float(np.percentile(cob, 50))
p75 = float(np.percentile(cob, 75))
p95 = float(np.percentile(cob, 95))

best = max(resultados, key=lambda r: r['cobertura'])
worst = min(resultados, key=lambda r: r['cobertura'])

print('\n=== RESUMEN ESTADISTICO ===')
print(f"Cobertura media: {mean_c:.2f}%")
print(f"Desv. estandar cobertura: {std_c:.2f}")
print(f"Cobertura min-max: {min_c:.2f}% - {max_c:.2f}%")
print(f"Percentiles cobertura: P5={p5:.2f}, P25={p25:.2f}, P50={p50:.2f}, P75={p75:.2f}, P95={p95:.2f}")
print(f"Torres media: {stats.mean(tor):.1f} (min={min(tor)}, max={max(tor)})")
print(f"Costo medio: ${stats.mean(cos):,.2f}")
print(f"Fitness medio: {stats.mean(fit):.4f}")
print(f"Tiempo medio por corrida (solo AG): {stats.mean(tim):.1f}s")
print(f"Tiempo total experimento: {time.perf_counter() - t0_global:.1f}s")
print(f"Mejor corrida: run={best['run']} seed={best['seed']} cob={best['cobertura']:.2f}%")
print(f"Peor corrida: run={worst['run']} seed={worst['seed']} cob={worst['cobertura']:.2f}%")

n = len(cob)
if n > 1:
    sem = std_c / (n ** 0.5)
    ic_low = mean_c - 1.96 * sem
    ic_high = mean_c + 1.96 * sem
    print(f"IC95% media cobertura (aprox): [{ic_low:.2f}%, {ic_high:.2f}%]")
