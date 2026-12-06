"""Tablas complementarias del dashboard a partir de los datos abiertos del MEF y de InfObras.
Salida (en <carpeta_salida>): fechas.csv, geo.csv, desactivada.csv, extra.csv, detalle.csv, recibida.csv
Uso: python robot/tablas.py <carpeta_entrada> <carpeta_salida>
"""
import os, sys, pandas as pd

U, OUT = sys.argv[1].rstrip('/') + '/', sys.argv[2].rstrip('/') + '/'
os.makedirs(OUT, exist_ok=True)
rd = lambda f, c=None: pd.read_csv(U + f, encoding='utf-8-sig', dtype=str, usecols=c, low_memory=False)
d10 = lambda s: pd.to_datetime(s, errors='coerce').dt.strftime('%Y-%m-%d')
num = lambda s: pd.to_numeric(s, errors='coerce')
tipo = lambda s: s.fillna('').str.contains('IOARR|IRI').map({True: 'IOARR', False: 'Proyecto'})

# ---------- Fechas de obra (inicio y culminación). Prioridad: CIERRE (real) > DETALLE (programada) > 12B
c = rd('CIERRE_INVERSIONES.csv', ['CODIGO_UNICO', 'TIPO_INVERSION', 'CULMINADA', 'INICIO_EJEC_FISICA', 'CULMINA_EJEC_FISICA', 'FEC_INI_OPER'])
c = pd.DataFrame({'cui': c.CODIGO_UNICO, 'inicio': d10(c.INICIO_EJEC_FISICA), 'fin': d10(c.CULMINA_EJEC_FISICA).fillna(d10(c.FEC_INI_OPER)),
                  'fin_real': c.CULMINADA.eq('SÍ'), 'tipo': tipo(c.TIPO_INVERSION)})
a = rd('DETALLE_INVERSIONES.csv', ['CODIGO_UNICO', 'TIPO_INVERSION', 'FEC_INI_EJEC_FISICA', 'FEC_FIN_EJEC_FISICA'])
a = pd.DataFrame({'cui': a.CODIGO_UNICO, 'inicio': d10(a.FEC_INI_EJEC_FISICA), 'fin': d10(a.FEC_FIN_EJEC_FISICA), 'fin_real': False, 'tipo': tipo(a.TIPO_INVERSION)})
f = rd('FORMATO_12B.csv', ['CODIGO_UNICO', 'INICIO_EJEC_FISICA', 'CULMINA_EJEC_FISICA'])
f = pd.DataFrame({'cui': f.CODIGO_UNICO, 'inicio': d10(f.INICIO_EJEC_FISICA), 'fin': d10(f.CULMINA_EJEC_FISICA), 'fin_real': False, 'tipo': None})
x = pd.concat([c, a, f]).dropna(subset=['cui'])
x = x[x.cui.str.fullmatch(r'\d+')]
x = x[x.inicio.notna() | x.fin.notna() | x.tipo.notna()].drop_duplicates('cui')
x['fin_real'] = x.fin_real & x.fin.notna()
x.to_csv(OUT + 'fechas.csv', index=False)
print('fechas', len(x))
del c, f, x

# ---------- Detalle (una lectura): ubicación, datos extra y ficha técnica
d = rd('DETALLE_INVERSIONES.csv')
d = d[d.CODIGO_UNICO.notna()].drop_duplicates('CODIGO_UNICO')
d['cui'] = d.CODIGO_UNICO.str.strip()

lat, lon = num(d.LATITUD), num(d.LONGITUD)
ok = lat.between(-18.6, 0.2) & lon.between(-81.5, -68.4)
pd.DataFrame({'cui': d.cui[ok], 'lat': lat[ok].round(5), 'lon': lon[ok].round(5)}).to_csv(OUT + 'geo.csv', index=False)
print('geo', int(ok.sum()))

def etapa(v):
    v = str(v)
    if v.startswith('Ejecución física'): return 'Ejecución física'
    if v.startswith('Expediente técnico'): return 'Expediente técnico'
    if v.startswith('Aprobación'): return 'Antes del expediente técnico'
    if v.startswith('Cierre'): return 'Cierre'
    return ''
def modal(v):
    v = str(v); ct = 'CONTRATA' in v; ad = 'DIRECTA' in v.replace('INDIRECTA', '')
    return 'Mixta' if ct and ad else 'Por contrata' if ct else 'Administración directa' if ad else ''
pd.DataFrame({'cui': d.cui, 'etapa': d.ETAPA_F8.map(etapa), 'uep': d.NOMBRE_UEP.fillna(''), 'saldo': num(d.SALDO_EJECUTAR).round(2),
              'modalidad': d.DES_MODALIDAD.map(modal), 'cierre': d.TIENE_F9.eq('SI')}).to_csv(OUT + 'extra.csv', index=False)

fe = lambda s: s.fillna('').str.slice(0, 10)
n2 = lambda s: num(s).round(2)
pd.DataFrame({
    'cui': d.cui, 'alternativa': d.ALTERNATIVA.fillna('').str.replace(r'\s+', ' ', regex=True).str.strip(),
    'tipo_inversion': d.TIPO_INVERSION, 'tipologia': d.DES_TIPOLOGIA, 'programa': d.PROGRAMA, 'subprograma': d.SUBPROGRAMA,
    'uf': d.NOMBRE_UF, 'uei': d.NOMBRE_UEI, 'monto_viable': n2(d.MONTO_VIABLE), 'fecha_viabilidad': fe(d.FECHA_VIABILIDAD),
    'expediente_tecnico': d.EXPEDIENTE_TECNICO, 'monto_et': n2(d.MONTO_ET_F8), 'etapa_f8': d.ETAPA_F8, 'tiene_f9': d.TIENE_F9, 'etapa_f9': d.ETAPA_F9,
    'tiene_f12b': d.TIENE_F12B, 'avance_ejecucion': n2(d.AVANCE_EJECUCION), 'dev_anterior': n2(d.DEVEN_ACUMUL_ANIO_ANT), 'dev_anio': n2(d.DEV_ANIO_ACTUAL),
    'pia': n2(d.PIA_ANIO_ACTUAL), 'pim': n2(d.PIM_ANIO_ACTUAL), 'certificado': n2(d.CERTIF_ANIO_ACTUAL), 'comprometido': n2(d.COMPROM_ANUAL_ANIO_ACTUAL),
    'ctrl_concurrente': n2(d.CTRL_CONCURR), 'laudo': n2(d.MONTO_LAUDO), 'fianza': n2(d.MONTO_FIANZA),
    'pmi': pd.concat([num(d[f'PMI_ANIO_{k}']).round().map(lambda v: '' if pd.isna(v) else str(int(v))) for k in (1, 2, 3, 4)], axis=1).agg('|'.join, axis=1),
    'fin_ejecucion': fe(d.FEC_FIN_EJECUCION), 'ult_declaracion': fe(d.ULT_FEC_DECLA_ESTIM), 'ioarr_emergencia': d.IND_IOARR_EMERG, 'anio_proceso': d.ANIO_PROCESO,
}).to_csv(OUT + 'detalle.csv', index=False)
print('detalle', len(d))
m = d[['cui']].assign(av=num(d.AVANCE_FISICO), costo=num(d.COSTO_ACTUALIZADO))
del d

# ---------- Desactivadas (temporal / permanente)
s = rd('INVERSIONES_DESACTIVADAS.csv', ['CODIGO_UNICO', 'ESTADO'])
s = pd.DataFrame({'cui': s.CODIGO_UNICO.str.strip(), 'estado': s.ESTADO.fillna('').str.upper().map(lambda v: 'temporal' if 'TEMPORAL' in v else 'permanente' if 'PERMANENTE' in v else None)})
s = s.dropna().drop_duplicates('cui')
s.to_csv(OUT + 'desactivada.csv', index=False)
print('desactivadas', len(s))

# ---------- Obras recibidas según InfObras: todas las obras de ese CUI con recepción total
#            y que cubren la inversión (costo ≥ 80 % del costo actualizado del MEF, o el MEF marca 95 % o más de avance físico)
if not os.path.exists(U + 'INFOBRAS_OBRAS.xlsx'):
    print('recibidas: sin archivo de InfObras, se mantienen las de la última carga')
else:
    o = pd.read_excel(U + 'INFOBRAS_OBRAS.xlsx', skiprows=3, dtype=str, engine='openpyxl')
    o['cui'] = o['Codigo unico de inversión'].str.strip().str.replace(r'\.0$', '', regex=True)
    o = o[o.cui.notna() & (o.cui != '')]
    o['rec'] = o['¿Tiene recepción total?'].eq('Si')
    o['costo_obra'] = num(o['Costo de obra en soles según ET en soles']).fillna(num(o['Monto del contrato  en soles']))
    o['frec'] = pd.to_datetime(o['Fecha de recepción'], errors='coerce', dayfirst=True)
    g = o.groupby('cui').agg(rec=('rec', 'all'), costo_obra=('costo_obra', 'sum'), fecha=('frec', 'max'), cod=('Código INFOBRAS', 'first'))
    m = m.join(g, on='cui')
    r = m[(m.rec == True) & ((m.costo_obra >= 0.8 * m.costo) | (m.av >= 95))]
    pd.DataFrame({'cui': r.cui, 'fecha_recepcion': r.fecha.dt.strftime('%Y-%m-%d'), 'codigo_infobras': r.cod}).drop_duplicates('cui').to_csv(OUT + 'recibida.csv', index=False)
    print('recibidas', len(r), '| obras InfObras', len(o))
