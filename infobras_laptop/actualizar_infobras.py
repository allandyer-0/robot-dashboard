"""Actualiza las OBRAS RECIBIDAS (InfObras, Contraloría) en el dashboard. Se corre desde una computadora en el Perú
(InfObras no responde a servidores de fuera del país). Doble clic en ACTUALIZAR_INFOBRAS.bat.

Regla: una obra está recibida si TODAS sus obras en InfObras tienen recepción total y cubren la inversión
(costo ≥ 80 % del costo actualizado del MEF, o el MEF marca 95 % o más de avance físico).
"""
import datetime as dt, io, os, re, sys, urllib.parse, urllib.request
import pandas as pd, psycopg

AQUI = os.path.dirname(os.path.abspath(__file__))
CONEXION = os.path.join(AQUI, 'conexion.txt')
INFOBRAS = 'https://infobras.contraloria.gob.pe/InfobrasWeb'
AGENTE = {'User-Agent': 'Mozilla/5.0 (Dashboard Presidencial; datos abiertos)'}


def conexion():
    if os.path.exists(CONEXION):
        return open(CONEXION, encoding='utf-8').read().strip()
    print('Primera vez: pegue la dirección de conexión del robot (la misma del secret SUPABASE_DB_URL de GitHub) y presione Enter:')
    url = input('> ').strip()
    open(CONEXION, 'w', encoding='utf-8').write(url)
    print('Guardada en conexion.txt (no la comparta).\n')
    return url


def descargar():
    if len(sys.argv) > 1:  # para pruebas: ruta de un Excel ya descargado
        return open(sys.argv[1], 'rb').read(), dt.date.today().strftime('%d-%m-%Y')
    print('1/3 Descargando InfObras…')
    nombres = []
    try:
        html = urllib.request.urlopen(urllib.request.Request(INFOBRAS + '/DataSets', headers=AGENTE), timeout=60).read().decode('utf-8', 'ignore')
        m = re.search(r'filename=(DataSet-Obras-Publicas[^&"\']+)', html)
        if m: nombres.append(urllib.parse.unquote(m.group(1)))
    except Exception as e:
        print('   no se pudo leer la página:', e)
    hoy = dt.date.today()
    nombres += [f'DataSet-Obras-Publicas {(hoy - dt.timedelta(days=k)):%d-%m-%Y}' for k in range(4)]
    for n in dict.fromkeys(nombres):
        q = urllib.parse.urlencode({'filename': n, 'name': n, 'contentType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'extension': '.xlsx'})
        try:
            b = urllib.request.urlopen(urllib.request.Request(f'{INFOBRAS}/Archivo/DownloadFile?{q}', headers=AGENTE), timeout=300).read()
            if len(b) > 30e6:
                print(f'   ✓ {n} ({len(b) / 1e6:.0f} MB)')
                return b, n.split()[-1]
        except Exception as e:
            print(f'   {n}: {e}')
    raise SystemExit('No se pudo descargar InfObras. ¿Hay internet? Pruebe de nuevo más tarde.')


def main():
    url = conexion()
    archivo, fecha = descargar()
    print('2/3 Calculando obras recibidas…')
    o = pd.read_excel(io.BytesIO(archivo), skiprows=3, dtype=str, engine='openpyxl')
    num = lambda s: pd.to_numeric(s, errors='coerce')
    o['cui'] = o['Codigo unico de inversión'].str.strip().str.replace(r'\.0$', '', regex=True)
    o = o[o.cui.notna() & (o.cui != '')]
    o['rec'] = o['¿Tiene recepción total?'].eq('Si')
    o['costo_obra'] = num(o['Costo de obra en soles según ET en soles']).fillna(num(o['Monto del contrato  en soles']))
    o['frec'] = pd.to_datetime(o['Fecha de recepción'], errors='coerce', dayfirst=True)
    g = o.groupby('cui').agg(rec=('rec', 'all'), costo_obra=('costo_obra', 'sum'), fecha=('frec', 'max'), cod=('Código INFOBRAS', 'first'))

    with psycopg.connect(url, connect_timeout=60) as cx:
        m = pd.DataFrame(cx.execute('select cui, monto, fisico from public.racionalizar_obra').fetchall(), columns=['cui', 'costo', 'av'])
        m[['costo', 'av']] = m[['costo', 'av']].apply(num)
        m = m.join(g, on='cui')
        r = m[(m.rec == True) & ((m.costo_obra >= 0.8 * m.costo) | (m.av >= 95))].drop_duplicates('cui')
        if len(r) < 3000:
            raise SystemExit(f'Solo salen {len(r)} obras recibidas: algo raro en el archivo, no se carga nada.')
        print(f'   {len(r):,} obras recibidas (de {len(o):,} obras en InfObras)')

        print('3/3 Cargando en el dashboard…')
        with cx.cursor() as cur:
            cur.execute('create temp table nueva_recibida (cui text primary key, fecha_recepcion date, codigo_infobras text) on commit drop')
            with cur.copy('copy nueva_recibida from stdin') as cp:
                for x in r.itertuples():
                    cp.write_row((x.cui, None if pd.isna(x.fecha) else x.fecha.date(), None if pd.isna(x.cod) else str(x.cod)))
            cur.execute('insert into public.obra_recibida (cui, fecha_recepcion, codigo_infobras) select cui, fecha_recepcion, codigo_infobras from nueva_recibida '
                        'on conflict (cui) do update set fecha_recepcion = excluded.fecha_recepcion, codigo_infobras = excluded.codigo_infobras '
                        'where (obra_recibida.fecha_recepcion, obra_recibida.codigo_infobras) is distinct from (excluded.fecha_recepcion, excluded.codigo_infobras)')
            nuevas = cur.rowcount
            cur.execute('delete from public.obra_recibida x where not exists (select 1 from nueva_recibida n where n.cui = x.cui)')
            quitadas = cur.rowcount
            cur.execute("insert into public.datos_actualizacion (fuente, fecha_datos, actualizado_at, detalle) values ('InfObras', to_date(%s, 'DD-MM-YYYY'), now(), %s) "
                        "on conflict (fuente) do update set fecha_datos = excluded.fecha_datos, actualizado_at = excluded.actualizado_at, detalle = excluded.detalle",
                        (fecha, f'{len(r)} obras recibidas'))
        cx.commit()
    print(f'\n✓ Listo: InfObras al {fecha} · {nuevas} nuevas o cambiadas, {quitadas} retiradas.')


if __name__ == '__main__':
    try:
        main()
    except SystemExit as e:
        print('\n✗', e)
    except Exception as e:
        print('\n✗ Error:', e)
    input('\nPresione Enter para cerrar…')
