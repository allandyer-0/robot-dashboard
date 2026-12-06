"""Carga las tablas procesadas en Supabase (Postgres), una transacción por tabla: si una falla, esa tabla queda con los datos de ayer.
Solo reemplaza datos del MEF e InfObras: priorizaciones, pedidos e historial NO se tocan.
Uso: SUPABASE_DB_URL=postgresql://... python robot/cargar.py <carpeta_salida> <fecha_corte> <fecha_infobras>
"""
import os, sys, time, psycopg

OUT, CORTE, INFOBRAS = sys.argv[1].rstrip('/') + '/', sys.argv[2], sys.argv[3]
URL = os.environ.get('SUPABASE_DB_URL', '').strip()
if not URL:
    raise SystemExit('Falta el secret SUPABASE_DB_URL en GitHub (Settings → Secrets and variables → Actions). Ver README.')

# Tablas de carga (todo texto, como los CSV) → tabla final
CARGAS = {
    'racionalizar': ('cui, nombre, nivel, gobierno, entidad, funcion, departamento, provincia, distrito, ubigeo, monto, devengado, fisico, financiero, '
                     'beneficiarios, pobreza, registro, primer_dev, ultimo_dev, meses_sin_gasto, anios, costo_benef, ipp, situacion, monto_viable, pim, pmi, '
                     'marco, senales, n_senales, fecha_corte, tipo, fin_programado, meses_atraso, meses_gasto_2026, problema'),
    'fechas': 'cui, inicio, fin, fin_real, tipo',
    'geo': 'cui, lat, lon',
    'desactivada': 'cui, estado',
    'extra': 'cui, etapa, uep, saldo, modalidad, cierre',
    'detalle': ('cui, alternativa, tipo_inversion, tipologia, programa, subprograma, uf, uei, monto_viable, fecha_viabilidad, expediente_tecnico, monto_et, '
                'etapa_f8, tiene_f9, etapa_f9, tiene_f12b, avance_ejecucion, dev_anterior, dev_anio, pia, pim, certificado, comprometido, ctrl_concurrente, '
                'laudo, fianza, pmi, fin_ejecucion, ult_declaracion, ioarr_emergencia, anio_proceso'),
    'recibida': 'cui, fecha_recepcion, codigo_infobras',
}
# Mínimos de seguridad: si un archivo viene incompleto, NO se carga nada
MINIMO = {'racionalizar': 100000, 'fechas': 200000, 'geo': 80000, 'desactivada': 200000, 'extra': 100000, 'detalle': 100000, 'recibida': 5000}

PASAR = """
truncate public.racionalizar_obra;
insert into public.racionalizar_obra
select c.cui, c.nombre, c.nivel, c.gobierno, c.entidad, c.funcion, c.departamento, c.provincia, c.distrito, c.ubigeo,
  nullif(c.monto, '')::numeric, nullif(c.devengado, '')::numeric, nullif(c.fisico, '')::numeric, nullif(c.financiero, '')::numeric,
  nullif(c.beneficiarios, '')::numeric::integer, nullif(c.pobreza, '')::numeric, nullif(c.registro, '')::date,
  nullif(c.primer_dev, '')::date, nullif(c.ultimo_dev, '')::date, nullif(c.meses_sin_gasto, '')::numeric::integer,
  nullif(c.anios, '')::numeric, nullif(c.costo_benef, '')::numeric, nullif(c.ipp, '')::numeric,
  nullif(c.situacion, ''), nullif(c.monto_viable, '')::numeric, nullif(c.pim, '')::numeric, nullif(c.pmi, ''), nullif(c.marco, ''),
  coalesce(string_to_array(nullif(c.senales, ''), ','), '{}'), coalesce(nullif(c.n_senales, '')::integer, 0),
  nullif(c.fecha_corte, '')::date, nullif(c.tipo, ''), nullif(c.fin_programado, '')::date, nullif(c.meses_atraso, '')::numeric::integer,
  nullif(c.meses_gasto_2026, '')::numeric::integer, nullif(c.problema, '')
from carga_racionalizar c where nullif(c.cui, '') is not null
on conflict (cui) do nothing;

truncate public.obra_fechas;
insert into public.obra_fechas (cui, inicio, fin, fin_real, tipo)
select cui, nullif(inicio, '')::date, nullif(fin, '')::date, coalesce(nullif(fin_real, '')::boolean, false), nullif(tipo, '')
from carga_fechas where nullif(cui, '') is not null on conflict (cui) do nothing;

truncate public.obra_geo;
insert into public.obra_geo (cui, lat, lon)
select cui, lat::double precision, lon::double precision from carga_geo
where nullif(cui, '') is not null and nullif(lat, '') is not null and nullif(lon, '') is not null on conflict (cui) do nothing;

truncate public.obra_desactivada;
insert into public.obra_desactivada (cui, estado)
select cui, estado from carga_desactivada where nullif(cui, '') is not null and estado in ('temporal', 'permanente') on conflict (cui) do nothing;

truncate public.obra_extra;
insert into public.obra_extra (cui, etapa, uep, saldo, modalidad, cierre)
select cui, nullif(etapa, ''), nullif(uep, ''), nullif(saldo, '')::numeric, nullif(modalidad, ''), coalesce(nullif(cierre, '')::boolean, false)
from carga_extra where nullif(cui, '') is not null on conflict (cui) do nothing;

truncate public.obra_detalle;
insert into public.obra_detalle
select distinct on (trim(cui)) trim(cui), nullif(alternativa, ''), nullif(tipo_inversion, ''), nullif(tipologia, ''), nullif(programa, ''), nullif(subprograma, ''),
       nullif(uf, ''), nullif(uei, ''), nullif(monto_viable, '')::numeric, nullif(fecha_viabilidad, '')::date, expediente_tecnico = 'SI',
       nullif(monto_et, '')::numeric, nullif(etapa_f8, ''), tiene_f9 = 'SI', nullif(etapa_f9, ''), tiene_f12b = 'SI',
       nullif(avance_ejecucion, '')::numeric, nullif(dev_anterior, '')::numeric, nullif(dev_anio, '')::numeric, nullif(pia, '')::numeric,
       nullif(pim, '')::numeric, nullif(certificado, '')::numeric, nullif(comprometido, '')::numeric, nullif(ctrl_concurrente, '')::numeric,
       nullif(laudo, '')::numeric, nullif(fianza, '')::numeric, nullif(pmi, ''), nullif(fin_ejecucion, '')::date, nullif(ult_declaracion, '')::date,
       ioarr_emergencia = 'SI', nullif(anio_proceso, '')::int
from carga_detalle where coalesce(trim(cui), '') <> '';

truncate public.obra_recibida;
insert into public.obra_recibida (cui, fecha_recepcion, codigo_infobras)
select cui, nullif(fecha_recepcion, '')::date, nullif(codigo_infobras, '') from carga_recibida
where nullif(cui, '') is not null on conflict (cui) do nothing;
"""
FECHAS = """
insert into public.datos_actualizacion (fuente, fecha_datos, actualizado_at, detalle) values
  ('MEF', %(corte)s::date, now(), %(mef)s),
  ('InfObras', to_date(%(infobras)s, 'DD-MM-YYYY'), now(), %(inf)s)
on conflict (fuente) do update set fecha_datos = excluded.fecha_datos, actualizado_at = excluded.actualizado_at, detalle = excluded.detalle
"""


def filas(nombre):
    with open(OUT + nombre + '.csv', 'rb') as f:
        return sum(1 for _ in f) - 1  # aproximado (textos con saltos de línea cuentan de más), solo para el control


# Si InfObras no respondió hoy, no se tocan las obras recibidas (quedan las de la última carga)
CON_INFOBRAS = os.path.exists(OUT + 'recibida.csv')
if not CON_INFOBRAS:
    del CARGAS['recibida']
    PASAR = PASAR[:PASAR.index('truncate public.obra_recibida;')]
cuentas = {k: filas(k) for k in CARGAS}
print('filas:', cuentas)
malos = [k for k in CARGAS if cuentas[k] < MINIMO[k]]
if malos:
    raise SystemExit(f'Datos incompletos en {malos}: no se carga nada (el dashboard sigue con los datos anteriores).')

# Cada tabla se carga en su propia transacción (menos memoria y disco en Supabase a la vez);
# si una falla, esa tabla queda con los datos de ayer y se reintenta una vez con conexión nueva.
BLOQUES = {}
for trozo in PASAR.split('truncate public.')[1:]:
    tabla = trozo.split(';', 1)[0].strip()
    BLOQUES[tabla] = 'truncate public.' + trozo
DESTINO = {'racionalizar': 'racionalizar_obra', 'fechas': 'obra_fechas', 'geo': 'obra_geo', 'desactivada': 'obra_desactivada',
           'extra': 'obra_extra', 'detalle': 'obra_detalle', 'recibida': 'obra_recibida'}


def conectar():
    cx = psycopg.connect(URL, autocommit=False, connect_timeout=60)
    cx.execute("set statement_timeout = '30min'")
    return cx


def cargar_tabla(cx, k, cols):
    with cx.cursor() as cur:
        cur.execute(f'create temp table carga_{k} ({", ".join(c.strip() + " text" for c in cols.split(","))}) on commit drop')
        with cur.copy(f'copy carga_{k} ({cols}) from stdin with (format csv, header true)') as cp, open(OUT + k + '.csv', 'rb') as f:
            while b := f.read(1 << 20):
                cp.write(b)
        cur.execute(BLOQUES[DESTINO[k]])
    cx.commit()


t0 = time.time()
cx = conectar()
# Control: el universo nuevo no puede caer más de 20 % frente al actual
actual = cx.execute('select count(*) from public.racionalizar_obra').fetchone()[0]
cx.commit()
if actual and cuentas['racionalizar'] < 0.8 * actual:
    raise SystemExit(f'El MEF trae {cuentas["racionalizar"]} obras activas y hoy hay {actual}: caída sospechosa, no se carga.')
fallas = []
for k, cols in CARGAS.items():
    t1 = time.time()
    for intento in (1, 2):
        try:
            cargar_tabla(cx, k, cols)
            print(f'  ✓ {DESTINO[k]} ({time.time() - t1:.0f} s)')
            break
        except psycopg.OperationalError as e:
            print(f'  ✗ {DESTINO[k]} intento {intento}: {str(e)[:200]}')
            try: cx.close()
            except Exception: pass
            time.sleep(20)
            cx = conectar()
    else:
        fallas.append(DESTINO[k])
    try:
        cx.autocommit = True
        cx.execute(f'analyze public.{DESTINO[k]}')
    except Exception:
        pass
    finally:
        cx.autocommit = False
if fallas:
    raise SystemExit(f'No se pudieron cargar: {fallas} (esas tablas siguen con los datos anteriores).')
cx.execute(FECHAS if CON_INFOBRAS else FECHAS.replace("  ('InfObras', to_date(%(infobras)s, 'DD-MM-YYYY'), now(), %(inf)s)", '').replace('%(mef)s),', '%(mef)s)'),
           {'corte': CORTE, 'infobras': INFOBRAS, 'mef': f"{cuentas['racionalizar']} obras activas", 'inf': f"{cuentas.get('recibida', 0)} obras recibidas"})
cx.commit()
cx.close()
print(f'Listo: datos del MEF al {CORTE}' + (f' e InfObras al {INFOBRAS}' if CON_INFOBRAS else ' (InfObras sin cambios)') + f' cargados en {time.time() - t0:.0f} s')
