# Datos reales (no se suben a GitHub)

1. En Google Sheets: **Archivo → Descargar → Microsoft Excel (.xlsx)**.
2. Guarda el archivo en esta carpeta.
3. Ejecuta `python src/run_pipeline.py`.

El proyecto lee la pestaña `PEDIDOS 2` y **descarta al cargar** las columnas con datos personales: nombre, correo, teléfono, dirección, código postal y número de guía.
