# Normativa Uruguay - scrapers

[![Revisión semanal de IMPO](https://github.com/lucasramosuy/normativa/actions/workflows/scrape-semanal.yml/badge.svg)](https://github.com/lucasramosuy/normativa/actions/workflows/scrape-semanal.yml)
[![Sitio](https://img.shields.io/website?url=https%3A%2F%2Flucasramos.uy%2Fnormativa%2F&label=sitio)](https://lucasramos.uy/normativa/)

Scrapers de normativa uruguaya desde [IMPO](https://www.impo.com.uy). Esta rama solo genera datos.

## Ramas

| Rama | Contenido |
| --- | --- |
| `main` | Scrapers y sus workflows. Genera `data/*.jsonl` y `reports/`. |
| `api` | Solo los datos publicados, más `historial/`. Se actualiza a mano desde `main`. |
| `www` | La web ([lucasramos.uy/normativa](https://lucasramos.uy/normativa/)). Lee `data/` e `historial/` desde `api`. |

## Flujo

1. **Revisión semanal de IMPO** corre los lunes a las 06:17 de Montevideo (o a mano con *Run workflow*). Descarga la Constitución, los códigos (`codigos.json`) y las leyes y decretos (`leyes.json`) y, si cambió el contenido, abre un PR contra `main` con el resumen de artículos modificados, agregados y eliminados. Si una ley falla (por ejemplo, IMPO devuelve 504), se conserva su versión anterior y el error queda en `reports/errores_leyes.json`; la corrida siguiente la vuelve a intentar.
2. Revisar y mergear el PR.
3. Publicar: **Actions → Publicar datos en api → Run workflow**. Copia `data/` y `reports/` a `api`, actualiza `historial/`, vuelve a desplegar la web y, si el catálogo de `www` quedó desactualizado, abre (o actualiza) un PR contra `www` desde la rama `catalogo/auto` con `src/data/leyes.json` y la línea de conteo del README, generados por `scripts/ingest/sync_catalogo.py`. Ese PR se mergea a mano.

## Historial de cambios

`scripts/ingest/historial.py` corre dentro de *Publicar datos en api*. Compara cada publicación con la anterior, artículo por artículo (sin contar `fecha_scraping` ni `hash_contenido`), y escribe en `api`:

- `historial/<norma>.json`: `{norma, desde, total, entradas[]}`. Cada entrada tiene `articulo`, `tipo` (`modificado`, `agregado`, `eliminado`), `campos`, `antes`, `despues`, `publicado` (commit de api), `detectado` (commit de main que trajo el cambio), `main_sha` y `pr`.
- `historial/index.json`: totales por norma y las últimas 300 entradas.

Solo entra lo publicado en `api`. Las fechas son las de detección y publicación en Normativa, no las de vigencia.

## Estructura

```
.github/workflows/
  scrape-semanal.yml    # Constitución + códigos + leyes, abre PR si hay cambios
  publish-api.yml       # main -> api (manual) + historial + redeploy de www
scripts/ingest/         # scrapers, diff_datos.py, historial.py (ver scripts/ingest/README.md)
data/                   # un .jsonl por norma, una línea por artículo
reports/                # last_run*.json: cobertura, validación y sha256
requirements-scraper.txt
```

## Formato de `data/*.jsonl`

Una línea JSON por artículo, claves ordenadas.

| Campo | Descripción |
| --- | --- |
| `articulo` | Número de artículo (entero). |
| `articulo_id` | Id textual, incluye sufijos y rangos (`149BIS`, `131144`). |
| `texto` | Texto del artículo. |
| `documento` | Nombre de la norma. |
| `titulo` | "Artículo N". |
| `titulo_norma`, `libro`, `seccion`, `capitulo` | Ruta de encabezados vigente en IMPO (según la norma). |
| `notas_oficiales` | Notas de IMPO (redacción, derogaciones, referencias). |
| `estado_actual` | Vigencia según IMPO. |
| `fecha_promulgacion`, `fecha_publicacion` | Fechas de la norma. |
| `fecha_scraping` | Momento en que se descargó esta versión del artículo (se conserva si el artículo no cambió, para que los diffs muestren solo cambios reales). |
| `hash_contenido` | sha256 del texto con los espacios normalizados: el wrap de línea que devuelve IMPO no lo cambia. |
| `url_fuente` | URL oficial en IMPO. |

## Setup local

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements-scraper.txt
python scripts/ingest/scrape_codigos.py --user-agent "normativa-uy-scraper/1.0 (+https://github.com/lucasramosuy/normativa)"
python scripts/ingest/scrape_codigos.py --tolerante --config scripts/ingest/leyes.json --user-agent "normativa-uy-scraper/1.0 (+https://github.com/lucasramosuy/normativa)"
```

`codigos.json` lista los códigos y `leyes.json` las leyes, decretos-ley y decretos (con nombre corto, número, año, área y el título de IMPO). Para sumar una norma:

1. Se abre un PR a `main` que agrega a `scripts/ingest/leyes.json` una entrada mínima: `url` de IMPO, `corto` y `area` (por ejemplo `{"url": "https://www.impo.com.uy/bases/leyes/20376-2024", "corto": "Nombre corto", "area": "Penal"}`). Se mergea a mano.
2. **Alta de leyes** corre sola al llegar ese cambio a `main`: completa la entrada desde IMPO (id, número, año, título), descarga solo las normas nuevas y abre un PR de datos (`leyes.json` completo, `data/*.jsonl`, `reports/` y el conteo de abajo). Si una entrada es inválida o IMPO no la tiene, el workflow falla. Sin entradas nuevas no hace nada.
3. Al mergear a mano ese PR de datos, **Publicar datos en api** corre solo: copia los datos a `api` y abre el PR de catálogo contra `www`, que también se mergea a mano; `src/data/leyes.json` de `www` no se edita a mano. El sitio muestra la norma cuando sus datos llegan a `api`.

Los PRs de la revisión semanal de IMPO que cambian `data/` también publican en `api` al mergearse. **Publicar datos en api** sigue pudiendo correrse a mano.

<!-- conteo:inicio -->
Al 12/10/2026: la Constitución, 12 códigos y 255 leyes y decretos en `leyes.json` (268 normas con datos en `main`, 19.043 artículos).
<!-- conteo:fin -->

Tiempo: cada ley o decreto lleva unos 15 s (Crawl-Delay de 10 s más la respuesta de IMPO) y los códigos unos 8 min. El workflow tiene un límite de 240 min, que alcanza para unas 900 normas. Si la lista se acerca a eso, hay que partir la revisión en varios días.

## Criterios

- Se consulta `robots.txt` una sola vez por corrida y se respeta el Crawl-Delay (mínimo 10 s).
- User-agent identificado.
- Validación contra el índice oficial de IMPO: sin faltantes ni duplicados. Si algo no cierra, no se escribe nada para esa norma. Los artículos que IMPO publica sin texto (p. ej. Código Rural, art. 259) o solo con su nota (p. ej. Ley 5.350, art. 6) se guardan vacíos, con la nota si la hay, y se listan en el reporte.
- Casos especiales y detalles de cada scraper: `scripts/ingest/README.md`.

## Pendientes (roadmap)

Actualizado el 27/09/2026.

**Búsqueda**
- Revisar la lentitud en las consultas cortas o muy genéricas ("6", "articulo", que coinciden con miles de páginas).
- Mejorar el orden de resultados (por ejemplo, que "legítima defensa" muestre primero Penal art. 26). En pausa.

**Datos**
- Más leyes y decretos por tandas (se agregan en `leyes.json`).

**Sitio**
- Imagen de vista previa por artículo al compartir links (og).

Hecho: dominio lucasramos.uy/normativa, leyes anteriores a 1925 completadas con los datos abiertos de IMPO (la Ley 5.350 quedó publicada marcada como sin texto en IMPO), API v1 documentada, proxy propio para Sentry y PostHog, historial de cambios por artículo con página de cambios y feed, leyes y decretos en la revisión semanal, página 404 propia y caché larga para `/_astro/`.
