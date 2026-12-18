# Medición de tiempos de envíos a USA: análisis descriptivo y predictivo

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![lifelines](https://img.shields.io/badge/lifelines-supervivencia-purple) ![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-orange) ![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-yellow) ![Licencia](https://img.shields.io/badge/licencia-MIT-green)

Análisis del proceso de pedidos internacionales de una tienda en línea con envíos a Estados Unidos: desde la compra, pasando por SAC, tienda, calidad, facturación y COMEX, hasta la entrega al cliente. Une un **tablero de Power BI** con **modelos predictivos en Python**:

| Pregunta de negocio | Técnica | Resultado (muestra) |
|---|---|---|
| ¿Cuánto tarda cada etapa? ¿Los datos son confiables? | Días hábiles con festivos de Colombia + auditoría de fechas | Detecta errores de digitación que inflan el tablero |
| ¿Cuándo llegará un pedido que sigue abierto? ¿Cuáles están en riesgo? | Análisis de supervivencia (Kaplan-Meier) + ETA por hito | Error de 1,4 días hábiles vs. 2,4 de la línea base |
| ¿Cuánto costará el envío al momento de la compra? | Regresión (Ridge, Gradient Boosting) | Error medio de USD 6,2 (14 % del costo) |

---

## 1. Tablero de Power BI

![Tablero Power BI](images/tablero_power_bi.png)

Tarjetas: total de pedidos, días SAC, días CEDI, días COMEX, tiempo de contabilidad, tiempo de tránsito y tiempo total. Incluye días promedio por etapa, evolución mensual y el detalle por pedido, con filtros por fecha, transportadora, estado y tipo de entrega.

Medida DAX base de cada tiempo:
```
VAR Dias = NETWORKDAYS(FechaInicio, FechaFin, 1, Festivos) - 1
```
`src/dias_habiles.py` replica esta medida en Python. Con los datos reales, todas las tarjetas coinciden con el tablero.

## 2. Hallazgos

1. **Errores de digitación de fechas inflan el tablero.** Unas pocas fechas con el año equivocado (por ejemplo 2029 en vez de 2026) convierten etapas de 1 día en promedios de varios días. La auditoría (`reports/calidad_datos.csv`) lista cada caso para corregirlo en la hoja.
2. **El proceso interno es ágil.** SAC, facturación y contabilidad tardan menos de 1 día hábil. Los tiempos largos vienen de la **espera de stock en tienda** y del **tránsito internacional**.
3. **El promedio mensual engaña en el último mes.** Solo cuenta los pedidos ya entregados, que son los más rápidos. El análisis de supervivencia corrige ese sesgo.
4. **Hay pedidos con la entrega sin registrar.** Pedidos con guía generada hace más de 20 días hábiles y sin fecha de entrega, que casi seguro ya llegaron.
5. **El recargo de combustible suma un tercio del flete** y cambia mes a mes.

## 3. Modelos

### 3.1 Estimador de fecha de entrega (ETA)
`src/eta.py` · `notebooks/02_estimador_fecha_entrega.ipynb`

- **Kaplan-Meier:** curva del porcentaje de pedidos entregados a los N días hábiles, incluyendo los pedidos abiertos como observaciones censuradas. En la muestra, el 50 % llega en 6 días hábiles y el 80 % en 10.
- **ETA por hito:** con el último hito completado de cada pedido y la distribución histórica del tiempo restante, se estima una fecha probable (P50) y una fecha "segura" (P80). La estimación se afina a medida que el pedido avanza.
- **Validación temporal:** se entrena con los pedidos antiguos y se prueba con los de los últimos 2 meses.

| | Error medio (días hábiles) |
|---|---|
| Línea base (compra + tiempo mediano) | 2,38 |
| **ETA por hito** | **1,40** |
| La fecha P80 se cumplió en | 88 % de los casos |

- Genera `reports/eta_pedidos_abiertos.csv` con la fecha estimada y una alerta para cada pedido abierto: *En tiempo*, *En riesgo*, *Atrasado* o *Revisar registro de entrega*.

![ETA](reports/figures/04_eta_supervivencia.png)

### 3.2 Cotizador del costo de envío
`src/costo_envio.py` · `notebooks/03_cotizador_costo_envio.ipynb`

Estima el valor final del envío (flete + combustible + protección) con lo que se sabe al momento de la compra: producto, unidades, tipo de entrega, región de destino y mes. Se valida con validación cruzada repetida 5×5.

| Modelo | Error medio (USD) | % del costo |
|---|---|---|
| **Gradient Boosting** | **6,23** | **14,0 %** |
| Ridge | 6,37 | 14,3 % |
| Línea base (mediana por producto) | 6,94 | 15,6 % |

Con los datos reales, que tienen pocos envíos con costo registrado, la línea base fue más precisa que los modelos. La mejora con más impacto sería guardar el **peso de cada SKU**, porque con el peso el costo se calcula casi exacto con la tarifa de la transportadora.

![Costo](reports/figures/05_costo_envio.png)

## 4. Estructura

```
├── data/
│   ├── raw/       # exportación real de Google Sheets (NO se sube)
│   └── sample/    # muestra sintética para ejecutar el proyecto
├── images/        # captura del tablero de Power BI
├── notebooks/     # 01 descriptivo · 02 estimador de entrega · 03 cotizador de envío
├── reports/       # gráficos, métricas, ETA de pedidos abiertos, auditoría de datos
└── src/
    ├── config.py · data_loader.py · dias_habiles.py
    ├── descriptive.py · eta.py · costo_envio.py
    ├── run_pipeline.py · build_notebooks.py
```

## 5. Cómo ejecutarlo

```bash
git clone https://github.com/Ramirez-Camilo/tiempos-envios-usa-ml.git
cd tiempos-envios-usa-ml
pip install -r requirements.txt
python src/run_pipeline.py
```

Con datos reales: descarga la hoja como Excel (**Archivo → Descargar → .xlsx**), guárdala en `data/raw/` y vuelve a ejecutar el comando.

## 6. Sobre los datos

La base original tiene datos personales de los clientes (nombre, correo, teléfono y dirección), así que **no se publica**. El repositorio incluye una **muestra sintética** (`data/sample/pedidos_usa_muestra.csv`) generada a partir de las distribuciones de tiempos y costos del proceso real. No tiene ningún dato personal ni copia registros reales, e incluye a propósito un par de errores de digitación para mostrar la auditoría. Las métricas del README salen de esa muestra.

Al cargar la base real, `data_loader.py` descarta automáticamente las columnas con datos personales.

## 7. Herramientas
Python · pandas · lifelines · scikit-learn · matplotlib · Jupyter · Power BI (DAX) · Google Sheets

## Autor
**Camilo Ramírez** · [GitHub](https://github.com/Ramirez-Camilo) · [LinkedIn](https://www.linkedin.com/in/tu-perfil)
