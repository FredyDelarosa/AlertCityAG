import geopandas as gpd
import pandas as pd
import os

os.makedirs("datos", exist_ok=True)

df_pob = pd.read_csv("datos/poblacion_tuxtla_ageb.csv")
print(f"Población cargada: {len(df_pob)} AGEB")

gdf_ageb = gpd.read_file("/home/fredy/Documentos/IA/AlertCity/datos/07_chiapas/conjunto_de_datos/07a.shp")
print(f"AGEB cargadas: {len(gdf_ageb)}")

gdf_tuxtla = gdf_ageb[gdf_ageb['CVEGEO'].str.startswith('07101')].copy()
print(f"AGEB en Tuxtla: {len(gdf_tuxtla)}")

gdf_tuxtla = gdf_tuxtla.merge(df_pob[['CVEGEO_AGEB', 'POBTOT']], 
                               left_on='CVEGEO', right_on='CVEGEO_AGEB', 
                               how='left')

gdf_tuxtla['area_m2'] = gdf_tuxtla.geometry.area
gdf_tuxtla['densidad_hab_km2'] = (gdf_tuxtla['POBTOT'] / gdf_tuxtla['area_m2'].clip(lower=1)) * 1_000_000
gdf_tuxtla['densidad_h'] = gdf_tuxtla['densidad_hab_km2']

print(f"\nEstadísticas:")
print(f"  Población total: {gdf_tuxtla['POBTOT'].sum():,.0f} habitantes")
print(f"  AGEB con datos: {gdf_tuxtla['POBTOT'].notna().sum()}")
print(f"  Densidad media: {gdf_tuxtla['densidad_h'].mean():.0f} hab/km²")
print(f"  Densidad máxima: {gdf_tuxtla['densidad_h'].max():.0f} hab/km²")

gdf_tuxtla.to_file("datos/densidad_tuxtla_ageb.shp")
print(f"\nArchivo guardado: datos/densidad_tuxtla_ageb.shp")
print(f"   Columnas disponibles: {list(gdf_tuxtla.columns)}")