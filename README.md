# Robot de datos del Dashboard Presidencial

Cada día a las **6:17 a. m. (hora de Lima)** este robot:

1. Descarga los datos abiertos del **MEF** (Detalle de inversiones, Formato 12B, Estado situacional, Cierre, Desactivadas) y el dataset de **InfObras** (Contraloría).
2. Los procesa: obras activas, señales, fechas, ubicación, ficha técnica y obras recibidas.
3. Los carga en **Supabase** en una sola operación. Si algo falla, el dashboard sigue con los datos del día anterior.

Solo reemplaza datos públicos del MEF e InfObras. **Nunca toca priorizaciones, pedidos, historial ni usuarios**: su usuario de base de datos (`robot_carga`) no tiene permiso para eso.

## Instalación (una sola vez)

1. **Supabase → SQL Editor**: abra `52_robot_actualizacion_diaria.sql`, cambie `CAMBIE_ESTA_CLAVE` por una clave larga (solo letras y números) y ejecútelo.
2. **GitHub**: cree un repositorio **público** (por ejemplo `robot-dashboard`) y suba todos los archivos de esta carpeta, incluida la carpeta `.github`.
3. **Supabase → Connect** (botón arriba) → **Session pooler**. Copie la cadena de conexión y cambie:
   - el usuario `postgres.xxxx` por `robot_carga.xxxx` (mismo código del proyecto después del punto);
   - `[YOUR-PASSWORD]` por la clave del paso 1.

   Queda así: `postgresql://robot_carga.abcdefgh:SUCLAVE@aws-0-xx.pooler.supabase.com:5432/postgres`
4. **GitHub → Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `SUPABASE_DB_URL`
   - Secret: la cadena del paso 3.
5. **GitHub → Actions → "Actualizar datos del dashboard" → Run workflow** para la primera corrida (unos 10 minutos).

## Metas de Legado

- **Del MEF** (colegios nuevos, colegios renovados, obras de agua): el robot las cuenta solo, cada día.
- **Del INEI y otras encuestas** (anemia, pobreza, internet rural, etc.): salen una vez al año. Cuando el INEI publique un dato nuevo:
  1. En GitHub abra **`legado/indicadores.csv`** → lápiz (**Edit**).
  2. Cambie el número de la fila (`valor`), el año (`al`) y, si cambió, la meta al 2031 (`meta`; vacío = por definir).
  3. **Commit changes**. En unos minutos el robot vuelve a publicar y el dashboard muestra la cifra nueva.
- Use punto para decimales (`34.9`) y no borre la columna `id`.

**Gráfico de evolución (línea por año):** `legado/series.csv` tiene una fila por año de cada indicador (`id`, `anio`, `valor`, `fuente`). Cuando salga el dato de un año nuevo, agregue una fila.

**Ministros responsables (foto al lado del título de cada eje):**
1. **Add file → Upload files** dentro de `legado/fotos/` y suba la foto (JPG o PNG, cualquier tamaño: el robot la achica a 240 × 240 px).
2. Edite `legado/responsables.csv`: escriba el `nombre` y el nombre del archivo en `foto` (por ejemplo `ministro-educacion.jpg`). Un eje puede tener varias filas (varios ministros).
3. Filas sin nombre no se muestran. Para quitar a alguien, borre su fila.

## Seguimiento

- **Actions** muestra cada corrida: verde = cargó, rojo = falló (GitHub le avisa por correo).
- El dashboard muestra en Inicio: *"Datos del MEF al … · InfObras al …"*.
- GitHub pausa los robots de repositorios públicos sin cambios por 60 días; si eso pasa, le llega un correo y se reactiva con un clic en **Actions → Enable workflow**.

## Controles de seguridad del robot

- Si un archivo llega incompleto o el MEF trae 20 % menos obras activas que hoy, **no carga nada**.
- La clave de la base vive solo como *secret* de GitHub (cifrada; no aparece en el código ni en los registros).

## Archivos

| Archivo | Qué hace |
|---|---|
| `robot/descargar.py` | Descarga MEF e InfObras |
| `robot/racionalizar.py` | Obras activas, señales e indicadores |
| `robot/tablas.py` | Fechas, ubicación, datos extra, ficha técnica, desactivadas y recibidas |
| `robot/legado.py` | Metas de Legado: cuenta las obras del MEF y publica las cifras del INEI |
| `legado/responsables.csv`, `legado/fotos/` | Ministros responsables de cada eje (nombre, cargo, foto) |
| `legado/series.csv` | Serie histórica de cada indicador (gráfico de línea) |
| `legado/indicadores.csv` | Cifras del INEI y otras encuestas (se editan a mano, una vez al año) |
| `robot/cargar.py` | Carga todo en Supabase (una transacción) |
| `datos/pobreza2018.rda` | Pobreza monetaria por distrito (INEI 2018) |
| `.github/workflows/actualizar.yml` | Horario y pasos del robot |

## InfObras (obras recibidas): un clic desde una computadora en el Perú

InfObras no responde a servidores de fuera del Perú, así que esa parte se corre desde una laptop en Lima:

1. Copie la carpeta `infobras_laptop` a su computadora (Windows, con Python instalado).
2. Doble clic en **`ACTUALIZAR_INFOBRAS.bat`**.
3. La primera vez le pide la dirección de conexión (la misma del secret `SUPABASE_DB_URL`) y la guarda en `conexion.txt` (no la suba a GitHub).

Tarda 2–3 minutos. Basta una vez al mes.
