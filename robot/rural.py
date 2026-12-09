"""Obras en zona rural: a menos de 3 km de un local de votación de centro poblado (mesas 900 mil, ONPE 2026).
Agrega la columna `rural` (1/0) a salida/geo.csv y publica los locales en salida/fichas/locales_ccpp.json.
Uso: python robot/rural.py elecciones/locales_ccpp_2026.csv salida
"""
import csv, json, math, sys
import numpy as np
import pandas as pd

LOCALES, OUT = sys.argv[1], sys.argv[2].rstrip('/')
RADIO_KM = 3.0
L = pd.read_csv(LOCALES, dtype={'ubigeo': str})
G = pd.read_csv(f'{OUT}/geo.csv', dtype={'cui': str})

# Rejilla de ~0.05° para buscar solo los locales cercanos
celda = 0.05
rej = {}
for i, (la, lo) in enumerate(zip(L.lat, L.lon)):
    rej.setdefault((int(math.floor(la / celda)), int(math.floor(lo / celda))), []).append(i)
lat_l, lon_l = np.radians(L.lat.to_numpy()), np.radians(L.lon.to_numpy())


def cerca(la, lo):
    ci, cj = int(math.floor(la / celda)), int(math.floor(lo / celda))
    ids = [k for di in (-1, 0, 1) for dj in (-1, 0, 1) for k in rej.get((ci + di, cj + dj), [])]
    if not ids:
        return 0
    a, b = math.radians(la), math.radians(lo)
    d = 2 * 6371 * np.arcsin(np.sqrt(np.sin((lat_l[ids] - a) / 2) ** 2 + math.cos(a) * np.cos(lat_l[ids]) * np.sin((lon_l[ids] - b) / 2) ** 2))
    return int((d <= RADIO_KM).any())


G['rural'] = [cerca(la, lo) for la, lo in zip(G.lat, G.lon)]
G.to_csv(f'{OUT}/geo.csv', index=False)
json.dump({'radio_km': RADIO_KM, 'fuente': 'ONPE 2026, locales de votación en centros poblados',
           'cols': ['ubigeo', 'centro_poblado', 'lat', 'lon', 'electores', 'mesas'], 'locales': L.values.tolist()},
          open(f'{OUT}/fichas/locales_ccpp.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('rural', int(G.rural.sum()), 'de', len(G), 'obras con coordenadas · locales', len(L))
