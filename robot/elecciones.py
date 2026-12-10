"""Segunda vuelta 2026 por distrito → elecciones.json (capa del mapa y filtro rural del dashboard)."""
import csv, json, sys

entrada, salida = sys.argv[1], sys.argv[2]
d, ext = {}, None
for r in csv.DictReader(open(entrada, encoding='utf-8')):
    if r['ubigeo'] == 'EXTRANJERO':  # voto en el extranjero: no tiene distrito, solo suma al total nacional
        ext = [int(r['votos_fuerza_popular']), int(r['votos_juntos_por_el_peru']), int(r['electores'])]
        continue
    d[r['ubigeo'].zfill(6)] = [int(r['votos_fuerza_popular']), int(r['votos_juntos_por_el_peru']), int(r['electores']), int(r['electores_ccpp']), int(r['mesas_ccpp'])]
json.dump({'eleccion': 'Segunda vuelta presidencial 2026', 'fuente': 'ONPE', 'cols': ['fp', 'jp', 'electores', 'electores_ccpp', 'mesas_ccpp'], 'distritos': d, 'extranjero': ext},
          open(f'{salida}/elecciones.json', 'w'), separators=(',', ':'))
print('elecciones', len(d), 'distritos')
