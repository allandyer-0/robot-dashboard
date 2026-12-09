"""Carga las tablas procesadas en Supabase (Postgres), una transacción por tabla y solo las filas que cambiaron.
Solo reemplaza datos del MEF e InfObras: priorizaciones, pedidos e historial NO se tocan.
Uso: SUPABASE_DB_URL=postgresql://... python robot/cargar.py <carpeta_salida> <fecha_corte> <fecha_infobras>
"""
import os, re, sys, time, psycopg
import pandas as pd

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
    'geo': 'cui, lat, lon, rural',
    'desactivada': 'cui, estado',
    'extra': 'cui, etapa, uep, saldo, modalidad, cierre',
    'recibida': 'cui, fecha_recepcion, codigo_infobras',
}
# Mínimos de seguridad: si un archivo viene incompleto, NO se carga nada
MINIMO = {'racionalizar': 100000, 'fechas': 200000, 'geo': 80000, 'desactivada': 200000, 'extra': 100000, 'recibida': 5000}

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
from carga_fechas where nullif(cui, '') is not null
  -- solo las obras que el dashboard usa: activas del MEF y obras de pedidos o priorizadas (ahorra espacio)
  and (cui in (select r.cui from public.racionalizar_obra r) or cui in (select p.cui::text from public.pedido p where p.cui is not null)
       or cui in (select l.cui from public.priorizacion_libre l))
on conflict (cui) do nothing;

truncate public.obra_geo;
insert into public.obra_geo (cui, lat, lon, rural)
select cui, lat::double precision, lon::double precision, coalesce(nullif(rural, '') = '1', false) from carga_geo
where nullif(cui, '') is not null and nullif(lat, '') is not null and nullif(lon, '') is not null on conflict (cui) do nothing;

truncate public.obra_desactivada;
insert into public.obra_desactivada (cui, estado)
select cui, estado from carga_desactivada where nullif(cui, '') is not null and estado in ('temporal', 'permanente')
  -- el dashboard solo consulta las desactivadas que están entre los pedidos (fn_desactivadas)
  and cui in (select p.cui::text from public.pedido p where p.cui is not null)
on conflict (cui) do nothing;

truncate public.obra_extra;
insert into public.obra_extra (cui, etapa, uep, saldo, modalidad, cierre)
select cui, nullif(etapa, ''), null, null::numeric, null, coalesce(nullif(cierre, '')::boolean, false)  -- ejecutora, saldo y modalidad van en las fichas de GitHub
from carga_extra where nullif(cui, '') is not null on conflict (cui) do nothing;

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

# Cada tabla se carga en su propia transacción y SOLO se escriben las filas que cambiaron
# (upsert + borrar las que ya no están). Así Supabase casi no gasta disco: las tablas de carga
# son temporales (no generan WAL) y un día normal cambian pocas miles de obras.
BLOQUES, COLUMNAS = {}, {}
for trozo in PASAR.split('truncate public.')[1:]:
    tabla = trozo.split(';', 1)[0].strip()
    cuerpo = trozo.split(';', 1)[1]
    cuerpo = cuerpo.replace(f'insert into public.{tabla}', f'insert into nuevo_{tabla}', 1)
    m = re.search(rf'insert into nuevo_{tabla} \(([^)]*)\)', cuerpo)
    COLUMNAS[tabla] = [x.strip() for x in m.group(1).split(',')] if m else None  # None = todas las columnas
    BLOQUES[tabla] = f'create temp table nuevo_{tabla} on commit drop as select * from public.{tabla} limit 0; create unique index on nuevo_{tabla} (cui);' + cuerpo
DESTINO = {'racionalizar': 'racionalizar_obra', 'fechas': 'obra_fechas', 'geo': 'obra_geo', 'desactivada': 'obra_desactivada',
           'extra': 'obra_extra', 'detalle': 'obra_detalle', 'recibida': 'obra_recibida'}


def conectar():
    cx = psycopg.connect(URL, autocommit=False, connect_timeout=60)
    cx.execute("set statement_timeout = '30min'")
    return cx


LOTE = 20000  # filas por transacción: las tablas temporales nunca pasan de unos pocos MB (el disco gratuito es chico)


def cargar_tabla(cx, k, cols):
    t = DESTINO[k]
    with cx.cursor() as cur:
        cur.execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = %s and column_name <> 'cui' "
                    "and is_generated = 'NEVER' order by ordinal_position", (t,))
        # fecha_corte cambia todos los días en todas las filas: no se compara ni se reescribe (la fecha va en datos_actualizacion)
        c = [f'"{r[0]}"' for r in cur.fetchall() if (COLUMNAS[t] is None or r[0] in COLUMNAS[t]) and r[0] != 'fecha_corte']
        cur.execute(f'drop table if exists quedan_{k}; create temp table quedan_{k} (cui text primary key)')  # CUIs que siguen (dura toda la sesión)
    cx.commit()
    todas = ', '.join(['cui'] + c)
    upsert = (f'insert into public.{t} ({todas}) select {todas} from nuevo_{t} on conflict (cui) do update set ({", ".join(c)}) = row({", ".join("excluded." + x for x in c)}) '
              f'where ({", ".join(f"public.{t}." + x for x in c)}) is distinct from ({", ".join("excluded." + x for x in c)})')
    cambiadas = 0
    for trozo in pd.read_csv(OUT + k + '.csv', dtype=str, keep_default_na=False, chunksize=LOTE):
        datos = trozo.to_csv(index=False).encode('utf-8')
        with cx.cursor() as cur:
            cur.execute(f'create temp table carga_{k} ({", ".join(x.strip() + " text" for x in cols.split(","))}) on commit drop')
            with cur.copy(f'copy carga_{k} ({cols}) from stdin with (format csv, header true)') as cp:
                cp.write(datos)
            cur.execute(BLOQUES[t])
            cur.execute(upsert)
            cambiadas += cur.rowcount
            cur.execute(f'insert into quedan_{k} select cui from nuevo_{t} on conflict do nothing')
        cx.commit()
    # Retirar las que ya no están. Las obras priorizadas (Presidenta, base nacional o Búsqueda libre) NUNCA se retiran:
    # si culminan y salen de la lista de activas del MEF, se quedan con sus últimos datos.
    borradas = 0
    if BORRAR:
        with cx.cursor() as cur:
            cur.execute(f'delete from public.{t} x where not exists (select 1 from quedan_{k} q where q.cui = x.cui) '
                        'and x.cui not in (select cui from public.priorizacion_libre where cui is not null '
                        'union select cui::text from public.pedido where cui is not null)')
            borradas = cur.rowcount
            cur.execute(f'drop table quedan_{k}')
        cx.commit()
    return cambiadas, borradas


t0 = time.time()
cx = conectar()
# Si aún no se corrió el SQL 57 (columna obra_geo.rural), se carga sin la marca rural
with cx.cursor() as _c:
    _c.execute("select 1 from information_schema.columns where table_schema = 'public' and table_name = 'obra_geo' and column_name = 'rural'")
    if not _c.fetchone():
        print('aviso: falta la columna obra_geo.rural (correr SQL 57); se carga sin marca rural')
        BLOQUES['obra_geo'] = BLOQUES['obra_geo'].replace('(cui, lat, lon, rural)', '(cui, lat, lon)').replace(", coalesce(nullif(rural, '') = '1', false) from carga_geo", ' from carga_geo')
        COLUMNAS['obra_geo'] = ['cui', 'lat', 'lon']
cx.commit()
# ---------------------------------------------------------------- Tamaño de la base (plan gratis: 500 MB)
LIMITE_MB = 420  # sobre esto, el robot compacta las tablas grandes (VACUUM FULL devuelve el espacio)
GRANDES = ['racionalizar_obra', 'obra_fechas', 'obra_extra', 'obra_geo', 'obra_recibida', 'obra_detalle']


def tamano(c):
    return c.execute('select pg_database_size(current_database()) / 1e6').fetchone()[0]


def compactar(c, motivo):
    """Compacta las tablas del MEF. Corre a las 6 a. m., cuando nadie usa el dashboard (cada tabla se bloquea unos segundos)."""
    antes = tamano(c); c.commit()
    c.autocommit = True
    try:
        c.execute('set default_transaction_read_only = off')  # por si Supabase puso la base en solo lectura al pasar el límite
    except Exception as e:
        print('aviso:', e)
    try:  # obra_detalle ya no la lee el dashboard (las fichas están en GitHub): se vacía
        if c.execute('select exists (select 1 from public.obra_detalle limit 1)').fetchone()[0]:
            c.execute('truncate public.obra_detalle'); print('obra_detalle vaciada (las fichas se leen desde GitHub)')
    except Exception as e:
        print('aviso obra_detalle:', e)
    for t in GRANDES:
        try:
            t0 = time.time(); c.execute(f'vacuum full analyze public.{t}'); print(f'  compactada {t} ({time.time() - t0:.0f} s)')
        except Exception as e:
            print(f'aviso: no se pudo compactar {t}:', e)
    c.autocommit = False
    print(f'Compactación ({motivo}): {antes:.0f} MB → {tamano(c):.0f} MB'); c.commit()


# Estado de la base (para el registro)
ro = cx.execute('show default_transaction_read_only').fetchone()[0]
mb = tamano(cx)
print(f'Base: {mb:.0f} MB · solo lectura: {ro}')
cx.commit()
# Si ya está casi llena (o en solo lectura), se compacta ANTES de cargar para que la carga tenga espacio
if mb > 470 or ro == 'on':
    compactar(cx, 'antes de cargar')
# Seguridad: si el robot no logra ver los CUI de las obras priorizadas (permiso faltante), no retira ninguna obra
try:
    BORRAR = cx.execute('select count(*) from public.pedido where cui is not null').fetchone()[0] > 0
except Exception:
    cx.rollback(); BORRAR = False
cx.commit()
if not BORRAR:
    print('  ⚠ No se ven las obras priorizadas (falta correr el SQL 52 completo): hoy solo se agregan y actualizan obras, no se retira ninguna')
if mb > 600:
    raise SystemExit(f'La base pesa {mb:.0f} MB (el plan gratuito aguanta ~650 MB con el WAL fijo de 1 GB): no se carga para no llenar el disco.')
if ro == 'on':
    raise SystemExit('Supabase está en modo solo lectura (disco casi lleno). Se reintenta mañana; no se cargó nada.')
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
            cambiadas, borradas = cargar_tabla(cx, k, cols)
            print(f'  ✓ {DESTINO[k]}: {cambiadas} nuevas o cambiadas, {borradas} retiradas ({time.time() - t1:.0f} s)')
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
        cx.rollback()
        cx.autocommit = True
        cx.execute(f'vacuum (analyze) public.{DESTINO[k]}')  # deja reutilizable el espacio de las filas reemplazadas (evita que la base crezca)
    except Exception:
        pass
    finally:
        try: cx.autocommit = False
        except Exception: pass
if fallas:
    raise SystemExit(f'No se pudieron cargar: {fallas} (esas tablas siguen con los datos anteriores).')
cx.execute(FECHAS if CON_INFOBRAS else FECHAS.replace("  ('InfObras', to_date(%(infobras)s, 'DD-MM-YYYY'), now(), %(inf)s)", '').replace('%(mef)s),', '%(mef)s)'),
           {'corte': CORTE, 'infobras': INFOBRAS, 'mef': f"{cuentas['racionalizar']} obras activas", 'inf': f"{cuentas.get('recibida', 0)} obras recibidas"})
cx.commit()
mb = tamano(cx); cx.commit()
if mb > LIMITE_MB:
    compactar(cx, f'después de cargar, la base estaba en {mb:.0f} MB')
else:
    print(f'Base después de cargar: {mb:.0f} MB (no hace falta compactar)')
cx.close()
print(f'Listo: datos del MEF al {CORTE}' + (f' e InfObras al {INFOBRAS}' if CON_INFOBRAS else ' (InfObras sin cambios)') + f' cargados en {time.time() - t0:.0f} s')
