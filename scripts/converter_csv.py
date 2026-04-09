import pyproj
import pandas as pd

# Leer CSV original
df = pd.read_csv('datos/pois_tuxtla.csv')

# Convertir
transformer = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32615", always_xy=True)
utm_coords = [transformer.transform(lon, lat) for lat, lon in zip(df['latitud'], df['longitud'])]

df['x'] = [c[0] for c in utm_coords]
df['y'] = [c[1] for c in utm_coords]

# Guardar nuevo CSV
df.to_csv('datos/pois_tuxtla_utm.csv', index=False)
print(df[['nombre', 'x', 'y', 'peso']])