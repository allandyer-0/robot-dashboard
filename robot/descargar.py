"""Descarga los datos abiertos del MEF y de InfObras (Contraloría) a la carpeta entrada/.
Uso: python robot/descargar.py entrada/
"""
import datetime as dt, email.utils, os, re, sys, time, urllib.parse, urllib.request

DESTINO = sys.argv[1] if len(sys.argv) > 1 else 'entrada'
os.makedirs(DESTINO, exist_ok=True)
AGENTE = {'User-Agent': 'Mozilla/5.0 (robot del Dashboard Presidencial; datos abiertos)'}

MEF = 'https://fs.datosabiertos.mef.gob.pe/datastorefiles/'
ARCHIVOS_MEF = ['DETALLE_INVERSIONES.csv', 'FORMATO_12B.csv', 'ESTADO_SITUACIONAL.csv', 'CIERRE_INVERSIONES.csv', 'INVERSIONES_DESACTIVADAS.csv']
INFOBRAS = 'https://infobras.contraloria.gob.pe/InfobrasWeb'


def bajar(url, destino, minimo_mb, intentos=3, espera=30, timeout=600):
    """Descarga con 3 intentos; falla si el archivo pesa menos de lo esperado (descarga cortada o página de error)."""
    for intento in range(1, intentos + 1):
        try:
            req = urllib.request.Request(url, headers=AGENTE)
            with urllib.request.urlopen(req, timeout=timeout) as r, open(destino + '.tmp', 'wb') as f:
                modificado = r.headers.get('Last-Modified')
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            mb = os.path.getsize(destino + '.tmp') / 1e6
            if mb < minimo_mb: raise RuntimeError(f'pesa solo {mb:.1f} MB (se esperaban más de {minimo_mb} MB)')
            os.replace(destino + '.tmp', destino)
            print(f'  ✓ {os.path.basename(destino)}: {mb:.1f} MB · publicado {modificado or "(sin fecha)"}')
            return modificado
        except Exception as e:
            print(f'  intento {intento} falló: {e}')
            time.sleep(espera * intento)
    raise SystemExit(f'No se pudo descargar {url}')


print('MEF – Datos Abiertos')
MINIMOS = {'DETALLE_INVERSIONES.csv': 150, 'FORMATO_12B.csv': 100, 'ESTADO_SITUACIONAL.csv': 100, 'CIERRE_INVERSIONES.csv': 60, 'INVERSIONES_DESACTIVADAS.csv': 150}
fecha_mef = None
for a in ARCHIVOS_MEF:
    m = bajar(MEF + a, os.path.join(DESTINO, a), MINIMOS[a])
    if a == 'DETALLE_INVERSIONES.csv' and m:
        try: fecha_mef = email.utils.parsedate_to_datetime(m) - dt.timedelta(hours=5)
        except Exception: pass
# Fecha de los datos del MEF: la de publicación del archivo de detalle (si el servidor no la da, la de hoy en Lima)
fecha_mef = fecha_mef or (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=5))
open(os.path.join(DESTINO, 'MEF_FECHA.txt'), 'w').write(f'{fecha_mef:%Y-%m-%d}')
print('  fecha de los datos del MEF:', f'{fecha_mef:%Y-%m-%d}')

print('InfObras – Obras públicas')
# El nombre del archivo lleva la fecha (p. ej. "DataSet-Obras-Publicas 05-12-2026"): se toma de la página; si no, se prueba hoy y los días anteriores
nombre = None
try:
    html = urllib.request.urlopen(urllib.request.Request(INFOBRAS + '/DataSets', headers=AGENTE), timeout=30).read().decode('utf-8', 'ignore')
    m = re.search(r'filename=(DataSet-Obras-Publicas[^&"\']+)', html)
    if m: nombre = urllib.parse.unquote(m.group(1))
except Exception as e:
    print('  no se pudo leer la página de InfObras:', e)
# InfObras bloquea servidores fuera del Perú: si la página no responde, se salta (las obras recibidas quedan como estaban)
if nombre is None:
    print('  ⚠ InfObras no responde desde este servidor: se mantienen las obras recibidas de la última carga')
    raise SystemExit(0)
candidatos = [nombre]
hoy = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=5)  # hora de Lima
candidatos += [f'DataSet-Obras-Publicas {(hoy - dt.timedelta(days=k)):%d-%m-%Y}' for k in range(0, 4)]
# InfObras es opcional: si no responde, se mantienen las obras recibidas de la última carga (el MEF se actualiza igual)
for n in dict.fromkeys(candidatos):
    q = urllib.parse.urlencode({'filename': n, 'name': n, 'contentType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'extension': '.xlsx'})
    try:
        bajar(f'{INFOBRAS}/Archivo/DownloadFile?{q}', os.path.join(DESTINO, 'INFOBRAS_OBRAS.xlsx'), 30, intentos=2, espera=15, timeout=120)
        open(os.path.join(DESTINO, 'INFOBRAS_FECHA.txt'), 'w').write(n.split()[-1])
        break
    except SystemExit:
        continue
else:
    print('  ⚠ InfObras no respondió: se mantienen las obras recibidas de la última carga')
