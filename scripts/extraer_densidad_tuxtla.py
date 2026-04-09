# extraer_densidad_tuxtla.py

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Ruta al archivo Excel
ruta_excel = "/home/fredy/Documentos/IA/AlertCity/datos/RESAGEBURB_07XLSX20.xlsx"

print("Cargando archivo Excel...")
df = pd.read_excel(ruta_excel)
print(f"  Filas totales: {len(df)}")

# Filtrar Tuxtla Gutiérrez (ENTIDAD=7, MUN=101)
df_tuxtla = df[(df['ENTIDAD'] == 7) & (df['MUN'] == 101)]
print(f"  Filas en Tuxtla: {len(df_tuxtla)}")

# Ver columnas de ubicación
print(f"\nColumnas de ubicación disponibles:")
for col in ['ENTIDAD', 'MUN', 'LOC', 'AGEB', 'MZA']:
    if col in df_tuxtla.columns:
        print(f"  - {col}: valores únicos = {df_tuxtla[col].nunique()}")

# Verificar si hay coordenadas (lat/lon o UTM)
coord_cols = []
for col in df_tuxtla.columns:
    if 'LAT' in col.upper() or 'LON' in col.upper() or 'X' in col.upper() or 'Y' in col.upper():
        coord_cols.append(col)
        print(f"  - Posible coordenada: '{col}'")

if coord_cols:
    print(f"\nCoordenadas encontradas: {coord_cols}")
else:
    print("\n⚠️ No hay coordenadas en este archivo.")
    print("   Necesitamos unir con shapefile de AGEB para obtener geometrías.")

# Mostrar columnas de población
print(f"\n📊 Columnas de población disponibles:")
pob_cols = [col for col in df_tuxtla.columns if 'POB' in col.upper()]
for col in pob_cols[:10]:  # Mostrar primeras 10
    print(f"  - {col}")

# Crear columna de clave completa para unir con shapefile
df_tuxtla['CVEGEO'] = df_tuxtla['ENTIDAD'].astype(str).str.zfill(2) + \
                      df_tuxtla['MUN'].astype(str).str.zfill(3) + \
                      df_tuxtla['LOC'].astype(str).str.zfill(4) + \
                      df_tuxtla['AGEB'].astype(str).str.zfill(4) + \
                      df_tuxtla['MZA'].astype(str).str.zfill(3)

print(f"\n✅ Clave CVEGEO creada (ejemplo): {df_tuxtla['CVEGEO'].iloc[0]}")

# Guardar CSV con población por AGEB (agrupando por AGEB, sin manzana)
df_ageb = df_tuxtla.groupby(['ENTIDAD', 'MUN', 'LOC', 'AGEB']).agg({
    'POBTOT': 'sum',
    'POBFEM': 'sum',
    'POBMAS': 'sum'
}).reset_index()

df_ageb['CVEGEO_AGEB'] = df_ageb['ENTIDAD'].astype(str).str.zfill(2) + \
                         df_ageb['MUN'].astype(str).str.zfill(3) + \
                         df_ageb['LOC'].astype(str).str.zfill(4) + \
                         df_ageb['AGEB'].astype(str).str.zfill(4)

print(f"\n📊 Resumen por AGEB:")
print(f"  AGEB en Tuxtla: {len(df_ageb)}")
print(f"  Población total: {df_ageb['POBTOT'].sum():,.0f} habitantes")

# Guardar CSV
output_path = "datos/poblacion_tuxtla_ageb.csv"
df_ageb.to_csv(output_path, index=False)
print(f"\n✅ Archivo guardado: {output_path}")

# Mostrar primeras filas
print(f"\nPrimeras 5 filas:")
print(df_ageb[['CVEGEO_AGEB', 'POBTOT']].head())