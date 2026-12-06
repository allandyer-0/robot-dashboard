"""Obras activas del MEF con señales de racionalización e indicadores (tabla racionalizar_obra del dashboard).
Entrada: DETALLE_INVERSIONES.csv, FORMATO_12B.csv, ESTADO_SITUACIONAL.csv (+ pobreza2018.rda de INEI).
Salida: <carpeta_salida>/racionalizar.csv. Sin nombres de personas.
Uso: python robot/racionalizar.py <carpeta_entrada> <pobreza2018.rda> <carpeta_salida> <fecha_corte AAAA-MM-DD>
"""
import sys, os, glob, math, re, numpy as np, pandas as pd, pyreadr

U, POB, OUT = sys.argv[1].rstrip('/') + '/', sys.argv[2], sys.argv[3]
CORTE = pd.Timestamp(sys.argv[4]) if len(sys.argv) > 4 else pd.Timestamp.today().normalize()
rd = lambda f, c=None: pd.read_csv(U + f, encoding='utf-8-sig', dtype=str, usecols=c, low_memory=False)
num = lambda s: pd.to_numeric(s, errors='coerce')
fecha = lambda s: pd.to_datetime(s, errors='coerce').dt.normalize()
def ym(s):
    s = num(s); ok = s.between(200001, 203012) & (s % 100).between(1, 12)
    return pd.to_datetime(s.where(ok).astype('Int64').astype(str) + '01', format='%Y%m%d', errors='coerce')

a = rd('DETALLE_INVERSIONES.csv')
a = a[a.CODIGO_UNICO.notna()].drop_duplicates('CODIGO_UNICO').copy()

# ---- pobreza INEI 2018 por distrito
p = list(pyreadr.read_r(POB).values())[0][['ubigeo', 'pobreza_monetaria']]
a['ubi'] = a.UBIGEO.str.zfill(6)
a = a.merge(p.rename(columns={'ubigeo': 'ubi'}), on='ubi', how='left')

# ---- 12B: meses con gasto en 2026
f = rd('FORMATO_12B.csv').drop_duplicates('CODIGO_UNICO')
MES = 'ENE FEB MAR ABR MAY JUN JUL AGO SET OCT NOV DIC'.split()
f['meses_gasto_2026'] = sum((num(f[f'DEV_{m}_AÑO_VIG']) > 0).astype(int) for m in MES)
a = a.merge(f[['CODIGO_UNICO', 'meses_gasto_2026']], on='CODIGO_UNICO', how='left')

# ---- Estado situacional (últimos 12 meses): problema grave declarado / obra declarada culminada
e = rd('ESTADO_SITUACIONAL.csv', ['CODIGO_UNICO', 'TIP_REGISTRO', 'FECHA_REGISTRO', 'DESCRIPCION'])
e['f'] = pd.to_datetime(e.FECHA_REGISTRO, errors='coerce')
e = e[(e.f >= CORTE - pd.DateOffset(months=12)) & e.CODIGO_UNICO.isin(a.CODIGO_UNICO)]
txt = (e.TIP_REGISTRO.fillna('') + ' ' + e.DESCRIPCION.fillna('')).str.upper()
txt = txt.str.normalize('NFD').str.replace(r'[̀-ͯ]', '', regex=True)
PROB = [('Paralizada', r'PARALIZ'), ('Arbitraje', r'ARBITRA'), ('Contrato resuelto', r'RESOLUCION (DEL? )?CONTRATO|RESOLVIO EL CONTRATO|CONTRATO RESUELTO'),
        ('Abandonada', r'ABANDON'), ('Suspendida', r'SUSPENDID|SUSPENSION DE (LA )?OBRA'), ('Sin financiamiento', r'FALTA DE (FINANCIAMIENTO|PRESUPUESTO|RECURSOS)|SIN FINANCIAMIENTO|RESTRICCION DE RECURSOS')]
NEG = r'\b(NO|NINGUN[AO]?|SIN) (SE )?(PRESENTA|EXISTE|HAY|REGISTRA|TIENE|IDENTIFICA)'
es_prob = e.TIP_REGISTRO.fillna('').str.startswith('PROBLEMA') & ~txt.str.contains(NEG)
e['problema'] = None
for nom, pat in PROB[::-1]:  # el primero de la lista gana
    e.loc[es_prob & txt.str.contains(pat), 'problema'] = nom
ult_prob = e[e.problema.notna()].sort_values('f').groupby('CODIGO_UNICO').problema.last()
sit = e[e.TIP_REGISTRO.isin(['SITGNRAL', 'SITUACION'])].sort_values('f').groupby('CODIGO_UNICO').tail(1)
st = txt[sit.index]
culm = sit.CODIGO_UNICO[st.str.contains(r'(OBRA|INVERSION|PROYECTO|EJECUCION)[A-Z ]{0,30}(CULMINAD|CONCLUID|TERMINAD|FINALIZAD)') & ~st.str.contains(r'\bNO (SE )?(HA )?(CULMIN|CONCLU|TERMIN)|POR CULMINAR|PENDIENTE')]
a['problema'] = a.CODIGO_UNICO.map(ult_prob)
a['culminada_declarada'] = a.CODIGO_UNICO.isin(set(culm))

# ---- variables
a['registro'] = fecha(a.FECHA_REGISTRO); a['primer'] = ym(a.PRIMER_DEVENGADO); a['ultimo'] = ym(a.ULTIMO_DEVENGADO)
a['monto'] = num(a.COSTO_ACTUALIZADO).fillna(0)
a['dev'] = (num(a.DEVEN_ACUMUL_ANIO_ANT).fillna(0) + num(a.DEV_ANIO_ACTUAL).fillna(0))
a['gasto'] = (a.dev > 0) | a.ultimo.notna()
a['meses'] = np.where(a.ultimo.notna(), (CORTE.year - a.ultimo.dt.year) * 12 + CORTE.month - a.ultimo.dt.month, np.nan)
a['edad'] = (CORTE - a.registro).dt.days / 365.25
a['fisico'] = num(a.AVANCE_FISICO).where(a.TIENE_AVAN_FISICO.eq('SI'))
a['financiero'] = np.where(a.monto > 0, (a.dev / a.monto * 100).clip(0, 100), np.nan)
a['benef'] = num(a.NUM_HABITANTES_BENEF)
a['cpb'] = np.where((a.benef > 0) & (a.monto > 0), a.monto / a.benef, np.nan)
a['viable'] = num(a.MONTO_VIABLE); a['pim'] = num(a.PIM_ANIO_ACTUAL).fillna(0)
a['fin_prog'] = fecha(a.FEC_FIN_EJEC_FISICA)
a['atraso'] = np.where(a.fin_prog.notna() & (a.fin_prog < CORTE), (CORTE - a.fin_prog).dt.days / 30.44, 0).round()
a['ioarr'] = a.TIPO_INVERSION.fillna('').str.contains('IOARR|IRI')
liq = a.ETAPA_F9.fillna('').str.contains('liquidaci', case=False)
p95 = np.nanpercentile(a.cpb, 95)

S = {
    'antigua': a.edad > 10,
    'paralizada': a.gasto & (a.meses >= 12) & ~liq,
    'sin_inicio': ~a.gasto & (a.edad > 2),
    'sin_avance': a.fisico.notna() & (a.fisico < 20) & (a.edad > 5),
    'costo': a.cpb > p95,
    'sobrecosto': (a.viable > 0) & (a.monto > 2 * a.viable),
    'sin_benef': ~(a.benef > 0) & (a.monto > 1e6),
    'sin_viabilidad': a.SITUACION.isin(['NO VIABLE', 'NO APROBADO', 'EN FORMULACION']),
    'sin_pmi': a.REGISTRADO_PMI.eq('NO'),
    'sin_presupuesto': a.pim <= 0,
    'snip': a.MARCO.eq('SNIP'),
    # nuevas
    'vencida': (a.atraso >= 12) & ~(a.fisico >= 100) & ~liq,
    'problema': a.problema.notna(),
    'culminada': a.culminada_declarada | liq,
}
for k, v in S.items(): print(f'{k:16} {int(v.sum()):>7,}')
print('p95 costo/benef', round(p95))
claves = list(S)
M = np.column_stack([S[k].values for k in claves])
a['senales'] = [','.join(k for k, x in zip(claves, fila) if x) for fila in M]
a['n_senales'] = M.sum(1)

# ---- IPP con la vigencia nueva (km_mejorado.py). Una sola curva, igual que criterios.js
VP = [1.0, 1.047, 0.986, 0.939, 0.841, 0.727, 0.654, 0.59, 0.55, 0.51, 0.487, 0.475, 0.433, 0.436, 0.461, 0.445, 0.377, 0.288, 0.248, 0.25, 0.299]
VI = [1.0, 0.597, 0.347, 0.19, 0.132, 0.107, 0.121, 0.211]  # IOARR: solo hay datos hasta 7 años (existen desde 2017)
V1 = [1.0, 0.87, 0.76, 0.689, 0.611, 0.534, 0.498, 0.477, 0.458, 0.425, 0.406, 0.396, 0.36, 0.363, 0.384, 0.371, 0.314, 0.24, 0.207, 0.208, 0.249]  # dato real de KM, sin forzar
POR_TIPO = False  # True cuando Control presidencial también use la curva por tipo (mismo IPP en todo el dashboard)
def vig(t, ioarr):
    V = (VI if ioarr else VP) if POR_TIPO else V1
    if pd.isna(t): return 1.0
    t = max(0.0, t); i = int(t)
    return V[-1] if i >= len(V) - 1 else V[i] + (V[i + 1] - V[i]) * (t - i)
pct = lambda s: s.rank(pct=True, method='max')
nota = lambda x: 0.05 + 0.95 * x.fillna(0.5).clip(0, 1)
A = nota(pd.Series(np.where(a.fisico.notna(), a.fisico / 100, np.where(~a.gasto, 0, np.nan)), index=a.index))
P = nota(pct(a.pobreza_monetaria)); B = nota(pct(a.benef.where(a.benef > 0))); Mo = nota(pct(a.monto.where(a.monto > 0)))
a['vigencia'] = [vig(t, i) for t, i in zip(a.edad, a.ioarr)]
a['ipp'] = (100 * A ** .375 * P ** .25 * B ** .25 * Mo ** .125 * a.vigencia).round(1)

ent = a.ENTIDAD.fillna('').str.upper(); niv = a.NIVEL
a['gobierno'] = np.select([niv.eq('GN'), niv.eq('GR'), ent.str.contains('PROVINCIAL')],
                          ['Gobierno Nacional', 'Gobierno Regional', 'Municipalidad provincial'], 'Municipalidad distrital')
d10 = lambda s: s.dt.strftime('%Y-%m-%d')
out = pd.DataFrame({
    'cui': a.CODIGO_UNICO, 'nombre': a.NOMBRE_INVERSION.str.replace(r'\s+', ' ', regex=True).str.strip(),
    'nivel': niv, 'gobierno': a.gobierno, 'entidad': a.ENTIDAD, 'funcion': a.FUNCION,
    'departamento': a.DEPARTAMENTO, 'provincia': a.PROVINCIA, 'distrito': a.DISTRITO, 'ubigeo': a.ubi,
    'monto': a.monto.round(2), 'devengado': a.dev.round(2), 'fisico': a.fisico.round(1), 'financiero': a.financiero.round(1),
    'beneficiarios': a.benef.astype('Int64'), 'pobreza': a.pobreza_monetaria.round(1),
    'registro': d10(a.registro), 'primer_dev': d10(a.primer), 'ultimo_dev': d10(a.ultimo),
    'meses_sin_gasto': pd.Series(a.meses).astype('Int64'), 'anios': a.edad.round(1), 'costo_benef': a.cpb.round(2), 'ipp': a.ipp,
    'situacion': a.SITUACION, 'monto_viable': a.viable.round(2), 'pim': a.pim.round(2),
    'pmi': np.where(a.REGISTRADO_PMI.eq('SI'), 'SI', 'NO'), 'marco': a.MARCO,
    'senales': a.senales, 'n_senales': a.n_senales, 'fecha_corte': CORTE.strftime('%Y-%m-%d'),
    # nuevas
    'tipo': np.where(a.ioarr, 'IOARR', 'Proyecto'), 'fin_programado': d10(a.fin_prog),
    'meses_atraso': pd.Series(a.atraso).astype('Int64'), 'meses_gasto_2026': a.meses_gasto_2026.astype('Int64'),
    'problema': a.problema,
})
os.makedirs(OUT, exist_ok=True)
out.to_csv(f'{OUT}/racionalizar.csv', index=False)
print('obras', len(out), '| IPP mediana', out.ipp.median(), '| con 0 señales', int((out.n_senales == 0).sum()))
