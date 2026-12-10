# Segunda vuelta presidencial 2026 (por distrito)

`segunda_vuelta_2026.csv`: resultados oficiales ONPE agregados por distrito (solo Perú, sin extranjero).
Solo votos por partido (sin blancos, nulos ni impugnados). La fila `EXTRANJERO` es el voto en el extranjero (no tiene distrito; se suma al total nacional).

- `ubigeo`: código INEI del distrito (el de ONPE se cruzó por nombre y, en los distritos nuevos, por ubicación en el mapa).
- `votos_fuerza_popular`, `votos_juntos_por_el_peru`
- `electores`: electores hábiles del distrito
- `electores_ccpp`, `mesas_ccpp`: electores y mesas en centros poblados (mesas 900 mil, zona rural)

`locales_ccpp_2026.csv`: locales de votación en centros poblados (mesas 900 mil), con coordenadas ONPE.
Columnas: ubigeo (INEI), centro_poblado, lat, lon, electores, mesas.
El robot marca como **rural** toda obra con coordenadas a menos de 3 km de uno de estos locales (`robot/rural.py`).
