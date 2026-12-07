# METAS DE LEGADO: arma legado.json y legado_obras.json, que el dashboard lee desde la rama "fichas" de GitHub.
#  · Métricas del MEF (colegios nuevos, colegios renovados, obras de agua): se cuentan solas cada día
#    con el formato de cierre de inversiones (CIERRE_INVERSIONES.csv).
#  · Métricas del INEI y otras encuestas (anuales): se toman de legado/indicadores.csv.
#    Cuando el INEI publique un dato nuevo, basta editar esa fila en GitHub (valor, año, meta) y guardar:
#    el robot vuelve a publicar en unos minutos.
# Uso: python robot/legado.py CIERRE_INVERSIONES.csv legado/indicadores.csv carpeta_salida AAAA-MM-DD
import csv, json, os, sys
import pandas as pd

cierre, indicadores, salida, corte = sys.argv[1:5]
DESDE = '2026-07-28'  # inicio del gobierno
os.makedirs(salida, exist_ok=True)

# ---------- 1. Obras terminadas desde el 28/07/2026 (misma regla que se muestra en el dashboard)
d = pd.read_csv(cierre, encoding='utf-8-sig', dtype=str)
x = pd.to_datetime(d.CULMINA_EJEC_FISICA, errors='coerce', format='mixed')
d = d[(x >= DESDE) & (x <= corte) & (d.TIPO_INVERSION != 'INVERSIONES IOARR') & d.DES_CIERRE.fillna('').str.match(r'^(Sí|SI)')].copy()
d['fin'] = x[d.index].dt.strftime('%Y-%m-%d')
N = lambda s: str(s).upper().translate(str.maketrans('ÁÉÍÓÚ', 'AEIOU'))
d['N'] = d.NOMBRE_INVERSION.map(N)
COLE = r'\bI\.? ?E\.?\b|\bIE\b|INSTITUCI?ON(?:ES)? EDUCATIVA|II\.? ?EE|LOCAL ESCOLAR|EDUCACION (?:INICIAL|PRIMARIA|SECUNDARIA)|NIVEL (?:INICIAL|PRIMARI|SECUNDARI)'
edu = d[d.FUNCION.isin(['EDUCACIÓN', 'EDUCACION Y CULTURA']) & d.N.str.contains(COLE) & ~d.N.str.contains(r'SUPERIOR|UNIVERSI|TIC\b|LOGROS DE APRENDIZAJE|LOSA')]
nuevo = edu.N.str.match(r'^(CREACION|INSTALACION|CONSTRUCCION)')
agua = d[d.FUNCION == 'SANEAMIENTO']

def filas(t):
    f = lambda v: None if pd.isna(v) or v == '' else float(v)
    tx = lambda v: None if pd.isna(v) or str(v).strip() == '' else str(v).strip()
    def fe(v):
        if pd.isna(v) or str(v).strip() == '': return None
        y = pd.to_datetime(v, errors='coerce', format='mixed')
        return None if pd.isna(y) else y.strftime('%Y-%m-%d')
    return [{'cui': r.CODIGO_UNICO, 'nombre': str(r.NOMBRE_INVERSION).strip(), 'dep': r.DEPARTAMENTO, 'prov': r.PROVINCIA, 'dist': r.DISTRITO,
             'ubigeo': str(r.UBIGEO).zfill(6), 'lat': f(r.LATITUD), 'lon': f(r.LONGITUD), 'monto': f(r.COSTO_ACTUALIZADO) or f(r.MONTO_VIABLE),
             'fin': r.fin, 'entidad': r.ENTIDAD, 'nivel': r.NIVEL, 'viable': f(r.MONTO_VIABLE), 'devengado': f(r.DEVEN_ACUMULADO),
             'beneficiarios': f(r.BENEFICIARIO), 'inicio': fe(r.INICIO_EJEC_FISICA), 'registro': fe(r.FECHA_REGISTRO),
             'primer_dev': fe(r.PRIMER_DEVENGADO), 'ultimo_dev': fe(r.ULTIMO_DEVENGADO), 'modalidad': tx(r.DES_MODALIDAD),
             'tipo': tx(r.TIPO_INVERSION), 'estado': tx(r.ESTADO), 'situacion': tx(r.SITUACION), 'ejecutora': tx(r.NOM_UEP), 'cierre': tx(r.DES_CIERRE)}
            for r in t.sort_values('fin', ascending=False).itertuples()]

obras = {'corte': corte, 'desde': DESDE, 'colegios_nuevos': filas(edu[nuevo]), 'colegios_renovados': filas(edu[~nuevo]), 'obras_agua': filas(agua)}
valores = {k: {'valor': len(obras[k]), 'al': corte} for k in ('colegios_nuevos', 'colegios_renovados', 'obras_agua')}

# ---------- 2. Indicadores del INEI y otras fuentes (legado/indicadores.csv)
avisos = []
with open(indicadores, encoding='utf-8-sig', newline='') as fh:
    for i, r in enumerate(csv.DictReader(fh), start=2):
        k = (r.get('id') or '').strip()
        if not k: continue
        try:
            v = (r.get('valor') or '').strip().replace(',', '')
            valores[k] = {'valor': float(v) if v else None, 'al': (r.get('al') or '').strip() or None}
            m = (r.get('meta') or '').strip().replace(',', '')
            if m: valores[k]['meta'] = float(m)
        except ValueError:
            avisos.append(f'Fila {i} ({k}): el valor o la meta no es un número; se deja el dato anterior.')

# ---------- 3. Ministros responsables de cada eje (legado/responsables.csv + legado/fotos/)
# Las fotos se achican a 240 x 240 px (recorte cuadrado centrado) para que pesen poco.
base = os.path.dirname(indicadores)
responsables = {}
ruta_r = os.path.join(base, 'responsables.csv')
if os.path.exists(ruta_r):
    from PIL import Image, ImageOps
    os.makedirs(os.path.join(salida, 'fotos'), exist_ok=True)
    with open(ruta_r, encoding='utf-8-sig', newline='') as fh:
        for i, r in enumerate(csv.DictReader(fh), start=2):
            eje, nombre = (r.get('eje') or '').strip(), (r.get('nombre') or '').strip()
            if not eje or not nombre: continue  # sin nombre todavía: no se muestra
            x = {'nombre': nombre, 'cargo': (r.get('cargo') or '').strip(), 'foto': None}
            f = (r.get('foto') or '').strip()
            if f:
                try:
                    im = ImageOps.exif_transpose(Image.open(os.path.join(base, 'fotos', f))).convert('RGB')
                    im = ImageOps.fit(im, (240, 240), centering=(0.5, 0.35))
                    nom = os.path.splitext(os.path.basename(f))[0] + '.jpg'
                    im.save(os.path.join(salida, 'fotos', nom), 'JPEG', quality=82, optimize=True)
                    x['foto'] = 'fotos/' + nom
                except Exception as e:
                    avisos.append(f'responsables.csv fila {i}: no se pudo leer la foto {f} ({e}).')
            responsables.setdefault(eje, []).append(x)

# ---------- 4. Series históricas para el gráfico de línea (legado/series.csv: id, anio, valor, fuente)
series = {}
ruta_s = os.path.join(base, 'series.csv')
if os.path.exists(ruta_s):
    with open(ruta_s, encoding='utf-8-sig', newline='') as fh:
        for i, r in enumerate(csv.DictReader(fh), start=2):
            k = (r.get('id') or '').strip()
            if not k: continue
            try:
                series.setdefault(k, []).append({'x': (r.get('anio') or '').strip(), 'v': float((r.get('valor') or '').replace(',', '')), 'f': (r.get('fuente') or '').strip()})
            except ValueError:
                avisos.append(f'series.csv fila {i} ({k}): el valor no es un número.')
    for k in series: series[k].sort(key=lambda p: p['x'])

json.dump({'corte': corte, 'desde': DESDE, 'valores': valores, 'responsables': responsables, 'series': series, 'avisos': avisos}, open(os.path.join(salida, 'legado.json'), 'w'), ensure_ascii=False)
json.dump(obras, open(os.path.join(salida, 'legado_obras.json'), 'w'), ensure_ascii=False)
print('Metas de Legado:', {k: v['valor'] for k, v in valores.items()})
for a in avisos: print('AVISO', a)
