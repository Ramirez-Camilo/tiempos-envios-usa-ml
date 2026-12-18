"""Crea y ejecuta los notebooks del proyecto (python src/build_notebooks.py)."""
from pathlib import Path

import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

NB_DIR = Path(__file__).resolve().parents[1] / "notebooks"

SETUP = """import sys, warnings
sys.path.append("../src")
warnings.filterwarnings("ignore")
import pandas as pd
pd.set_option("display.max_columns", 30)
from data_loader import load
df = load()"""

NOTEBOOKS = {
    "01_analisis_descriptivo.ipynb": [
        ("md", """# 01 · Medición de tiempos de pedidos a USA: análisis descriptivo

Reproduce en Python las tarjetas y gráficos del tablero de Power BI (`images/tablero_power_bi.png`) y agrega una **auditoría de calidad de datos**.

Todos los tiempos están en **días hábiles**: lunes a viernes, sin festivos de Colombia, con la regla `NETWORKDAYS(inicio, fin) − 1`."""),
        ("code", SETUP),
        ("code", "df.head()"),
        ("md", "## 1. Tarjetas del tablero"),
        ("code", "import descriptive as d\npd.Series(d.tarjetas(df)).to_frame('valor')"),
        ("md", "## 2. Días promedio por etapa"),
        ("code", "d.etapas(df)"),
        ("md", """## 3. Auditoría de calidad de datos

Una etapa de cientos de días o una fecha final anterior a la inicial casi siempre es un error de digitación, por ejemplo el año equivocado. Unos pocos registros así **inflan el promedio de toda la etapa** en el tablero."""),
        ("code", "calidad = d.calidad_datos(df)\ncalidad"),
        ("code", "d.plot_etapas(df);"),
        ("md", "## 4. Evolución mensual y distribución"),
        ("code", "d.plot_mensual(df);"),
        ("md", """⚠️ El promedio del último mes se ve más bajo porque **solo cuenta los pedidos que ya llegaron**, que son los más rápidos. Los que siguen en camino no tienen tiempo total. Este sesgo se corrige con el análisis de supervivencia del notebook 02."""),
        ("code", "d.plot_distribucion_total(df);"),
        ("md", "## 5. Costos de envío"),
        ("code", "pd.Series(d.resumen_costos(df)).to_frame('valor')"),
        ("md", """## Conclusiones
- El proceso interno (SAC → facturación) es rápido. Los mayores tiempos están en la **espera de stock en tienda** y en el **tránsito internacional**.
- Los **errores de digitación de fechas** distorsionan el tablero: una sola fecha con el año mal puesto puede subir varios días el promedio de una etapa. Conviene validar las fechas en la hoja, por ejemplo con validación de datos de Google Sheets.
- El recargo por combustible (fuel) suma cerca de un tercio del flete, así que es un componente importante del costo."""),
    ],
    "02_estimador_fecha_entrega.ipynb": [
        ("md", """# 02 · Estimador de fecha de entrega (análisis de supervivencia)

**Pregunta:** para un pedido que todavía no ha llegado, ¿cuándo se va a entregar y cuáles están en riesgo?

**Por qué supervivencia:** los pedidos abiertos no tienen tiempo total. Si se descartan, se subestima el tiempo real porque solo quedan los rápidos. Kaplan-Meier los incluye como **observaciones censuradas**: se sabe que llevan al menos N días sin llegar.

**ETA por hito:** se toma el último hito completado de cada pedido (registro SAC, salida de calidad, guía generada…) y la distribución histórica de días que faltan desde ese hito hasta la entrega. Se reporta la fecha probable (percentil 50) y una fecha "segura" (percentil 80)."""),
        ("code", SETUP + "\nimport eta"),
        ("md", "## 1. Curva de entrega (Kaplan-Meier)"),
        ("code", """dd, corte = eta.preparar(df)
km = eta.kaplan_meier(dd)
print(f'Fecha de corte: {corte:%Y-%m-%d} | pedidos: {len(dd)} | abiertos (censurados): {(dd.entregado == 0).sum()}')
print(f'Mediana de entrega: {km.median_survival_time_:.0f} días hábiles')"""),
        ("code", """entregado = (1 - km.survival_function_.iloc[:, 0]) * 100
pd.DataFrame({'% entregado': entregado}).loc[[5, 7, 10, 15]].round(1) if all(x in entregado.index for x in [5, 7, 10, 15]) else entregado.round(1).head(20)"""),
        ("md", "## 2. Tiempo restante desde cada hito (pedidos entregados)"),
        ("code", "eta.tabla_restante(df[df.fecha_entrega <= corte]).rename(index=eta.NOMBRES_HITO)"),
        ("md", "## 3. Validación temporal (backtest)\nSe entrena con los pedidos antiguos y se evalúa con los de los últimos 2 meses. La línea base estima la entrega como *fecha de compra + tiempo total mediano*, sin tener en cuenta en qué etapa va el pedido."),
        ("code", "resumen, global_ = eta.backtest(df)\nprint(global_)\nresumen"),
        ("code", "eta.plot_supervivencia(dd, km, resumen);"),
        ("md", "## 4. ETA de los pedidos abiertos"),
        ("code", "abiertos = eta.estimar_abiertos(df)\nabiertos['alerta'].value_counts()"),
        ("code", "abiertos.head(15)"),
        ("md", """## Conclusiones
- A medida que el pedido avanza, la fecha estimada mejora: desde *salida de calidad* el error baja a cerca de 1 día hábil, frente a unos 2,4 días de la línea base.
- La fecha del percentil 80 se cumplió en cerca del 88 % de los casos del backtest, así que sirve como **fecha a comunicar al cliente**.
- La alerta **"Revisar registro de entrega"** marca pedidos con guía generada hace más de 20 días hábiles y sin fecha de entrega. Lo más probable es que sí llegaron y falta registrar la entrega, lo que también afecta los indicadores del tablero."""),
    ],
    "03_cotizador_costo_envio.ipynb": [
        ("md", """# 03 · Cotizador del costo de envío

**Pregunta:** al momento de la compra, cuando todavía no hay guía ni peso facturado, ¿cuánto costará enviar el pedido a EE. UU.?

Variables: tipo de producto, unidades, tipo de entrega (Standard o Express), región de destino y mes (el recargo de combustible cambia mes a mes). Se compara una regresión Ridge y un Gradient Boosting contra una línea base: la mediana del costo por tipo de producto. Como hay pocos envíos, se usa validación cruzada repetida 5×5."""),
        ("code", SETUP + "\nimport costo_envio as ce"),
        ("code", "res, c = ce.evaluar(df)\nres"),
        ("code", "ce.plot_resultados(c);"),
        ("md", "## Cotizar un envío"),
        ("code", """modelo = ce.entrenar_final(df)
for cat, est, ent in [('Wallet', 'FL', 'Standard'), ('Hat', 'CA', 'Standard'), ('Tote', 'NY', 'Express')]:
    print(f'{cat:8s} a {est} ({ent}): USD {ce.cotizar(modelo, cat, est, ent)}')"""),
        ("md", """## Conclusiones
- El **tipo de producto** explica la mayor parte del costo, porque define el peso (por ejemplo, un sombrero pesa varias veces lo que una billetera).
- Con pocos envíos la ventaja de los modelos sobre la mediana por producto es pequeña. **Siguiente paso:** registrar el peso de cada SKU en un maestro de productos. Con el peso, el costo se calcula casi exacto con la tarifa de la transportadora."""),
    ],
}


def build():
    NB_DIR.mkdir(exist_ok=True)
    ep = ExecutePreprocessor(timeout=900, kernel_name="python3")
    for name, cells in NOTEBOOKS.items():
        nb = nbf.v4.new_notebook()
        nb.cells = [nbf.v4.new_markdown_cell(c) if t == "md" else nbf.v4.new_code_cell(c)
                    for t, c in cells]
        nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
        ep.preprocess(nb, {"metadata": {"path": str(NB_DIR)}})
        nbf.write(nb, NB_DIR / name)
        print("Notebook ejecutado:", name)


if __name__ == "__main__":
    build()
