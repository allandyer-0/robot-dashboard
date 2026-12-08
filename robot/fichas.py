"""Ficha técnica del MEF por obra → archivos JSON publicados en GitHub (rama "fichas"), fuera de Supabase.
El dashboard lee solo el archivo de la obra que se abre: fichas/<3 últimos dígitos del CUI>.json (~150 obras por archivo).
Uso: python robot/fichas.py salida/detalle.csv salida/fichas [salida/extra.csv]
"""
import json, os, sys, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from textos import limpiar  # descripción técnica legible

ORIGEN, DESTINO = sys.argv[1], sys.argv[2]
os.makedirs(DESTINO, exist_ok=True)
d = pd.read_csv(ORIGEN, dtype=str, keep_default_na=False)
# Ejecutora, saldo por ejecutar y modalidad también viven aquí (no en Supabase)
if len(sys.argv) > 3:
    x = pd.read_csv(sys.argv[3], dtype=str, keep_default_na=False, usecols=['cui', 'uep', 'saldo', 'modalidad']).drop_duplicates('cui')
    d = d.merge(x, on='cui', how='left').fillna('')
NUM = ['saldo', 'monto_viable', 'monto_et', 'avance_ejecucion', 'dev_anterior', 'dev_anio', 'pia', 'pim', 'certificado', 'comprometido', 'ctrl_concurrente', 'laudo', 'fianza']
SINO = ['expediente_tecnico', 'tiene_f9', 'tiene_f12b', 'ioarr_emergencia']
QUITAR = {'pmi', 'anio_proceso'}
grupos = {}
for r in d.to_dict('records'):
    cui = r.pop('cui').strip()
    if not cui: continue
    f = {}
    for k, v in r.items():
        if k in QUITAR or v == '': continue
        if k in NUM:
            try: v = round(float(v), 2)
            except ValueError: continue
        elif k in SINO:
            v = v == 'SI'
        elif k == 'alternativa':
            v = limpiar(v)
        f[k] = v
    grupos.setdefault(cui[-3:].zfill(3), {})[cui] = f
for k, g in grupos.items():
    with open(os.path.join(DESTINO, k + '.json'), 'w', encoding='utf-8') as fh:
        json.dump(g, fh, ensure_ascii=False, separators=(',', ':'))
print('fichas', sum(len(g) for g in grupos.values()), 'en', len(grupos), 'archivos')
