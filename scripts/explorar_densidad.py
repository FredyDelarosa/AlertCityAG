# explorar_densidad.py

import pandas as pd

# Ruta a tu archivo Excel
ruta_excel = "/home/fredy/Documentos/IA/AlertCity/datos/RESAGEBURB_07XLSX20.xlsx"

# Cargar el archivo
df = pd.read_excel(ruta_excel)

print("="*60)
print("ESTRUCTURA DEL ARCHIVO")
print("="*60)

print(f"\nDimensiones: {df.shape[0]} filas × {df.shape[1]} columnas")

print(f"\nColumnas disponibles:")
for col in df.columns:
    print(f"  - {col}")

print(f"\nPrimeras 5 filas:")
print(df.head())

print(f"\nInformación de tipos de datos:")
print(df.dtypes)

# Buscar columnas de población
print(f"\n🔍 Buscando columnas de población...")
for col in df.columns:
    if 'POB' in col.upper() or 'HAB' in col.upper() or 'POBL' in col.upper():
        print(f"  ✅ Posible columna de población: '{col}'")
        print(f"     Valores únicos (primeros 5): {df[col].dropna().head().tolist()}")