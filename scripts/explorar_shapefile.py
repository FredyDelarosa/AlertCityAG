# explorar_shapefile.py

import geopandas as gpd

# Cambia por la ruta de tu archivo
shp_path = "/home/fredy/Descargas/mygeodata/Tuxtla_Gutierrez/entities-POLYGON.shp"

gdf = gpd.read_file(shp_path)

print("="*50)
print("INFORMACIÓN DEL SHAPEFILE")
print("="*50)
print(f"Número de entidades: {len(gdf)}")
print(f"\nColumnas disponibles:")
for col in gdf.columns:
    print(f"  - {col}")
print(f"\nSistema de coordenadas: {gdf.crs}")
print(f"\nExtensión (bounds): {gdf.total_bounds}")
print(f"\nPrimeras 5 filas:")
print(gdf.head())