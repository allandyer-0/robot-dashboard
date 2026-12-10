"""Costos unitarios para el asistente → costos.json (rama "fichas", fuera de Supabase).
  agua:       costo por beneficiario (COSTO_ACTUALIZADO / NUM_HABITANTES_BENEF)
  transporte: costo por km (km sacados del texto ALTERNATIVA del MEF)
  salud:      costo por m² construido (área construida/techada total del texto ALTERNATIVA)
El MEF borra puntos y comas del texto ('33702 km' era 33.702 km). Se prueba la lectura habitual y, si el costo
unitario resulta imposible, la siguiente con sentido; si ninguna tiene sentido, la obra no entra.
Solo obras activas del dashboard (sin recibidas ni desactivadas).
Uso: python robot/costos.py salida salida/fichas
"""
import json, os, re, sys, pandas as pd

S, DEST = sys.argv[1].rstrip('/') + '/', sys.argv[2]
NUM = r'(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+[.,]\d+|\d{1,3}(?: \d{3})+(?!\d)|\d+)'


def lecturas(s, orden):
    """Posibles valores de un número al que el MEF le pudo borrar el punto decimal."""
    s = s.replace(' ', '')
    if re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d+)?', s): return [float(s.replace(',', ''))]
    if re.fullmatch(r'\d{1,3}(\.\d{3})+(,\d+)?', s): return [float(s.replace('.', '').replace(',', '.'))]
    if re.search(r'[.,]', s): return [float(s.replace(',', '.'))]
    v, n = int(s), len(s.lstrip('0')) or 1
    return [v / 10 ** k for k in orden(n) if k < n or k == 0]


def orden_km(n):   # lo más común son 2 decimales: 1059 → 10.59 ; 15011 → 150.11 ; si no cuadra, 3 (131574 → 131.574) o menos
    return [2, 3, 1, 0] if n >= 3 else [0, 1]


def orden_m2(n):   # 533952 → 5,339.52 primero
    return [2, 0, 1] if n >= 4 else [0, 2]


# metro, viaducto, túnel o teleférico cuestan mucho más por km que una carretera (o un ferrocarril interurbano)
GRANDE = re.compile(r'metro|viaducto|t[uú]nel|telef[eé]rico|l[ií]nea\s*\d|transporte\s+urbano|paso\s+a\s+desnivel|intercambio\s+vial|puente', re.I)


def km(t, monto, nombre=''):
    if not t or not monto: return None
    tope_n = 1.5e9 if GRANDE.search(nombre) else 2e8      # S/ por km máximo creíble (carretera: 200 millones)
    tope = tope_n
    mejor = None
    for m in re.finditer(r'km\.?\s*(\d{1,3})\s*\+\s*(\d{3})\D{1,25}?km\.?\s*(\d{1,3})\s*\+\s*(\d{3})', t, re.I):  # km 0+000 al km 12+500
        v = abs(int(m.group(3)) + int(m.group(4)) / 1000 - int(m.group(1)) - int(m.group(2)) / 1000)
        if v > 0 and 2e4 <= monto / v <= tope and (not mejor or v > mejor[0]): mejor = (v, m.group(0))
    if mejor: return mejor
    for m in re.finditer(NUM + r'\s*(?:km|kms|kil[oó]metros)\b(?!\s*\d*\s*\+)', t, re.I):
        if re.search(r'km\.?\s*$', t[max(0, m.start() - 6):m.start()], re.I): continue   # "km 12" es progresiva
        tope = 1.5e9 if GRANDE.search(t[max(0, m.start() - 60):m.end()].replace('puente', '')) else tope_n
        for v in lecturas(m.group(1), orden_km):
            if 0.2 <= v <= 600 and 2e4 <= monto / v <= tope:
                if not mejor or v > mejor[0]: mejor = (v, t[max(0, m.start() - 60):m.end()])
                break
    return mejor


AREA = r'(?:[aá]rea\s+(?:total\s+)?(?:construida|techada|de\s+construcci[oó]n|edificada)|(?:construida|techada|edificada)\s+(?:total\s+)?(?:de|es)?)'


def m2(t, monto):
    if not t or not monto: return None
    mejor = None
    for m in re.finditer(AREA + r'[^\d]{0,40}?' + NUM + r'\s*(?:m2|m²|mt2|mts2|metros\s+cuadrados)', t, re.I):
        for v in lecturas(m.group(1), orden_m2):
            if 20 <= v <= 300000 and 800 <= monto / v <= 45000:
                if not mejor or v > mejor[0]: mejor = (v, m.group(0))
                break
    return mejor


r = pd.read_csv(S + 'racionalizar.csv', dtype={'cui': str, 'ubigeo': str}, low_memory=False,
                usecols=['cui', 'nombre', 'funcion', 'departamento', 'provincia', 'distrito', 'ubigeo', 'monto', 'beneficiarios', 'fisico'])
fuera = set()
for f in ('recibida.csv', 'desactivada.csv'):
    if os.path.exists(S + f): fuera |= set(pd.read_csv(S + f, dtype=str, usecols=['cui']).cui.str.strip())
r = r[~r.cui.isin(fuera) & r.ubigeo.fillna('').str.fullmatch(r'\d{6}') & (r.monto > 0)]
alt = pd.read_csv(S + 'detalle.csv', dtype=str, usecols=['cui', 'alternativa'], keep_default_na=False).drop_duplicates('cui').set_index('cui').alternativa
r['alt'] = r.cui.map(alt).fillna('')

tt = lambda x: str(x or '').title()
def fila(x, medida, unidad, texto=None):
    o = {'cui': x.cui, 'nombre': str(x.nombre)[:160], 'lugar': f'{tt(x.distrito)}, {tt(x.provincia)}, {tt(x.departamento)}', 'dep': tt(x.departamento),
         'inversion': round(float(x.monto)), 'avance_fisico': None if pd.isna(x.fisico) else round(float(x.fisico), 1),
         unidad: round(medida, 2), 'costo_unitario': round(float(x.monto) / medida)}
    if texto: o['texto_mef'] = re.sub(r'\s+', ' ', texto).strip()[:140]
    return o

out, nota = {}, {}
# agua: costo por beneficiario (se descartan menos de 50 beneficiarios o más de S/ 150 mil por persona: registro dudoso)
a = r[r.funcion.isin(['SANEAMIENTO', 'SALUD Y SANEAMIENTO'])]
b = a[a.beneficiarios >= 50]
u = b.monto / b.beneficiarios
ok = b[u <= 150000]
nota['agua'] = f'{len(ok):,} de {len(a):,} obras de agua y saneamiento con beneficiarios registrados; se excluyen {len(a) - len(b):,} con menos de 50 o sin beneficiarios y {len(b) - len(ok):,} con más de S/ 150 mil por beneficiario (registro dudoso del MEF).'
out['agua'] = [fila(x, x.beneficiarios, 'beneficiarios') for x in ok.itertuples()]
# transporte: costo por km
t = r[r.funcion.isin(['TRANSPORTE', 'COMUNICACIONES'])]
xs = []
for x in t.itertuples():
    k = km(x.alt, x.monto, str(x.nombre))
    if k: xs.append(fila(x, k[0], 'km', k[1]))
nota['transporte'] = f'{len(xs):,} de {len(t):,} obras de transporte indican su longitud en km en la ficha del MEF; el resto no se puede medir por km.'
out['transporte'] = xs
# salud: costo por m² construido
s = r[r.funcion == 'SALUD']
xs = []
for x in s.itertuples():
    k = m2(x.alt, x.monto)
    if k: xs.append(fila(x, k[0], 'm2', k[1]))
nota['salud'] = f'{len(xs):,} de {len(s):,} obras de salud indican su área construida total en la ficha del MEF.'
out['salud'] = xs

# Se guardan las 40 más caras del país y las 10 más caras (y 5 más baratas) de cada región, por tipo
res = {}
for k, xs in out.items():
    d = pd.DataFrame(xs)
    if d.empty: res[k] = []; continue
    d = d.sort_values('costo_unitario', ascending=False)
    keep = set(d.head(40).index) | set(d.groupby('dep').head(10).index) | set(d.groupby('dep').tail(5).index) | set(d.tail(20).index)
    d = d.loc[sorted(keep, key=lambda i: -d.loc[i, 'costo_unitario'])]
    res[k] = json.loads(d.drop(columns='dep').to_json(orient='records', force_ascii=False))
    # mediana para dar contexto
    nota[k] += f' Costo típico (mediana): S/ {int(pd.DataFrame(xs).costo_unitario.median()):,}.'
os.makedirs(DEST, exist_ok=True)
with open(os.path.join(DEST, 'costos.json'), 'w', encoding='utf-8') as fh:
    json.dump({'nota': nota, 'obras': res}, fh, ensure_ascii=False, separators=(',', ':'))
print('costos', {k: len(v) for k, v in res.items()}, '|', nota)
