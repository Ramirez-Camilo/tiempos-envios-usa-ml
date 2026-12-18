"""
Ejecuta todo el proyecto: descriptivo -> ETA (supervivencia) -> cotizador de envío.

Uso:
    python src/run_pipeline.py                       # muestra o data/raw/
    python src/run_pipeline.py ruta/PEDIDOS.xlsx     # exportación de Google Sheets
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")

import costo_envio as ce
import descriptive as d
import eta
from config import REPORTS
from data_loader import load


def main(path=None):
    df = load(path)
    REPORTS.mkdir(exist_ok=True)

    print("\n=== 1. Descriptivo (tarjetas del tablero) ===")
    t = d.tarjetas(df)
    print(t)
    print("Sin errores de digitación:", d.tarjetas(df, excluir_atipicos=True))
    calidad = d.calidad_datos(df)
    calidad.to_csv(REPORTS / "calidad_datos.csv", index=False, encoding="utf-8-sig")
    print(f"Problemas de calidad de datos: {len(calidad)} (reports/calidad_datos.csv)")
    for f in (d.plot_etapas, d.plot_mensual, d.plot_distribucion_total):
        f(df)

    print("\n=== 2. Estimador de fecha de entrega (ETA) ===")
    dd, corte = eta.preparar(df)
    km = eta.kaplan_meier(dd)
    resumen_bt, global_bt = eta.backtest(df)
    print(resumen_bt.to_string())
    print(global_bt)
    abiertos = eta.estimar_abiertos(df)
    abiertos.to_csv(REPORTS / "eta_pedidos_abiertos.csv", index=False, encoding="utf-8-sig")
    print(abiertos["alerta"].value_counts().to_string())
    eta.plot_supervivencia(dd, km, resumen_bt)

    print("\n=== 3. Cotizador del costo de envío ===")
    res_costo, c = ce.evaluar(df)
    print(res_costo.to_string())
    ce.plot_resultados(c)

    metricas = {
        "tarjetas": t,
        "tarjetas_sin_atipicos": d.tarjetas(df, excluir_atipicos=True),
        "problemas_calidad_datos": int(len(calidad)),
        "km_mediana_dias": float(km.median_survival_time_),
        "eta_backtest": global_bt,
        "eta_backtest_por_hito": resumen_bt.to_dict(orient="index"),
        "pedidos_abiertos_por_alerta": abiertos["alerta"].value_counts().to_dict(),
        "costo_envio": res_costo.to_dict(orient="index"),
        "resumen_costos": d.resumen_costos(df),
    }
    with open(REPORTS / "metricas.json", "w", encoding="utf-8") as f:
        json.dump(metricas, f, ensure_ascii=False, indent=2, default=str)
    print("\nListo: reports/figures, reports/metricas.json, reports/eta_pedidos_abiertos.csv, "
          "reports/calidad_datos.csv")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
