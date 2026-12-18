"""
Estimador de fecha de entrega (ETA) con análisis de supervivencia.

Problema: los pedidos que todavía no se entregan no tienen "tiempo total". Si
se ignoran, el promedio se sesga (solo cuenta los rápidos que ya llegaron).
El análisis de supervivencia los trata como observaciones CENSURADAS: sabemos
que llevan al menos N días sin entregarse.

1. Kaplan-Meier: probabilidad de que un pedido esté entregado a los N días hábiles.
2. ETA por hito: para un pedido abierto, se toma el último hito completado y la
   distribución histórica del tiempo restante desde ese hito hasta la entrega.
   Así la estimación se actualiza a medida que el pedido avanza.
3. Validación temporal: se entrena con pedidos antiguos y se evalúa en los más
   recientes, comparando contra una línea base que ignora el avance del pedido.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter

from config import ALERT, FIGURES, GREY, HITOS, NAVY, TEAL, UMBRAL_ATIPICO_DIAS
from dias_habiles import dias_habiles, sumar_dias_habiles

NOMBRES_HITO = {
    "fecha_compra": "Compra", "registro_sac": "Registro SAC", "solicitud_tienda": "Solicitud a tienda",
    "salida_calidad": "Salida de calidad", "solicitud_factura": "Solicitud de factura",
    "fecha_facturacion": "Facturado", "solicitud_guia": "Solicitud de guía",
    "generacion_guia": "Guía generada", "fecha_envio": "Enviado",
}


def fecha_corte_por_defecto(df):
    """Última fecha de compra registrada (las fechas futuras suelen ser errores de digitación)."""
    return df["fecha_compra"].max()


def preparar(df, fecha_corte=None):
    """Duración (días hábiles) desde la compra hasta la entrega, o hasta la fecha de corte si sigue abierto."""
    corte = pd.Timestamp(fecha_corte) if fecha_corte else fecha_corte_por_defecto(df)
    d = df[df["fecha_compra"].notna() & (df["estado"] != "NO DESPACHAR")].copy()
    entregado = d["fecha_entrega"].notna() & (d["fecha_entrega"] <= corte)
    fin = d["fecha_entrega"].where(entregado, corte)
    d["duracion"] = dias_habiles(d["fecha_compra"], fin).fillna(0).values
    d["entregado"] = entregado.astype(int)
    d = d[d["duracion"] <= UMBRAL_ATIPICO_DIAS]
    return d, corte


def kaplan_meier(d):
    kmf = KaplanMeierFitter(label="Todos los pedidos")
    kmf.fit(d["duracion"], d["entregado"])
    return kmf


def ultimo_hito(fila, corte):
    """Último hito completado (en orden del proceso) a la fecha de corte."""
    ultimo = "fecha_compra"
    for h in HITOS[:-1]:
        if pd.notna(fila[h]) and fila[h] <= corte:
            ultimo = h
    return ultimo


def tabla_restante(historia):
    """Para cada hito: distribución de días hábiles restantes hasta la entrega (pedidos entregados)."""
    ent = historia[historia["fecha_entrega"].notna()]
    filas = []
    for h in HITOS[:-1]:
        r = dias_habiles(ent[h], ent["fecha_entrega"]).dropna()
        r = r[r <= UMBRAL_ATIPICO_DIAS]
        if len(r) >= 5:
            filas.append({"hito": h, "n": len(r), "p50": r.quantile(0.5), "p80": r.quantile(0.8),
                          "p95": r.quantile(0.95)})
    return pd.DataFrame(filas).set_index("hito")


def alerta(hito, eta50, eta80, corte, dias_abierto):
    # Con guía generada y más de 20 días hábiles abierto, lo más probable es que el
    # pedido sí se entregó pero no se registró la fecha de entrega en la hoja.
    if hito in ("generacion_guia", "fecha_envio") and dias_abierto > 20:
        return "Revisar registro de entrega"
    if eta80 < corte:
        return "Atrasado"
    return "En riesgo" if eta50 < corte else "En tiempo"


def estimar_abiertos(df, fecha_corte=None):
    """ETA para los pedidos abiertos a la fecha de corte."""
    corte = pd.Timestamp(fecha_corte) if fecha_corte else fecha_corte_por_defecto(df)
    tabla = tabla_restante(df[df["fecha_entrega"] <= corte])
    abiertos = df[df["fecha_compra"].notna() & (df["fecha_entrega"].isna() | (df["fecha_entrega"] > corte))
                  & (df["estado"] != "NO DESPACHAR")].copy()
    filas = []
    for _, p in abiertos.iterrows():
        h = ultimo_hito(p, corte)
        if h not in tabla.index:
            continue
        t = tabla.loc[h]
        eta50 = sumar_dias_habiles(p[h], t["p50"])
        eta80 = sumar_dias_habiles(p[h], t["p80"])
        lleva = dias_habiles(pd.Series([p["fecha_compra"]]), pd.Series([corte])).iloc[0]
        filas.append({"pedido": p["pedido"], "fecha_compra": p["fecha_compra"].date(),
                      "ultimo_hito": NOMBRES_HITO[h], "dias_habiles_abierto": lleva,
                      "eta_probable": eta50.date(), "eta_80%": eta80.date(),
                      "alerta": alerta(h, eta50, eta80, corte, lleva)})
    return pd.DataFrame(filas).sort_values(["alerta", "dias_habiles_abierto"], ascending=[True, False])


def backtest(df, n_meses_prueba=2):
    """
    Entrena con pedidos comprados antes del corte y evalúa en los posteriores ya entregados.
    Para cada pedido de prueba y cada hito alcanzado, compara la entrega real con:
      - ETA por hito (este modelo)
      - Línea base: fecha de compra + tiempo total mediano (ignora el avance del pedido)
    """
    corte = df["fecha_compra"].max() - pd.DateOffset(months=n_meses_prueba)
    train = df[df["fecha_compra"] < corte]
    test = df[(df["fecha_compra"] >= corte) & df["fecha_entrega"].notna()]
    tabla = tabla_restante(train)
    base = dias_habiles(train["fecha_compra"], train["fecha_entrega"]).dropna()
    base = base[base <= UMBRAL_ATIPICO_DIAS].median()
    filas = []
    for _, p in test.iterrows():
        for h in tabla.index:
            if pd.isna(p[h]) or p[h] > p["fecha_entrega"]:
                continue
            real = dias_habiles(pd.Series([p[h]]), pd.Series([p["fecha_entrega"]])).iloc[0]
            if np.isnan(real) or real > UMBRAL_ATIPICO_DIAS:
                continue
            eta = sumar_dias_habiles(p[h], tabla.at[h, "p50"])
            eta80 = sumar_dias_habiles(p[h], tabla.at[h, "p80"])
            eta_base = sumar_dias_habiles(p["fecha_compra"], base)
            err = lambda e: abs(dias_habiles(pd.Series([min(e, p["fecha_entrega"])]),
                                             pd.Series([max(e, p["fecha_entrega"])])).iloc[0])
            filas.append({"hito": NOMBRES_HITO[h], "error_eta": err(eta), "error_base": err(eta_base),
                          "dentro_p80": p["fecha_entrega"] <= eta80})
    r = pd.DataFrame(filas)
    orden = [NOMBRES_HITO[h] for h in tabla.index]
    resumen = (r.groupby("hito").agg(casos=("error_eta", "size"), MAE_eta=("error_eta", "mean"),
                                     MAE_base=("error_base", "mean"),
                                     cobertura_p80=("dentro_p80", "mean"))
               .reindex(orden).dropna().round(2))
    global_ = {"casos": len(r), "MAE_eta_dias": round(r["error_eta"].mean(), 2),
               "MAE_base_dias": round(r["error_base"].mean(), 2),
               "cobertura_p80_%": round(r["dentro_p80"].mean() * 100, 1),
               "corte_entrenamiento": str(corte.date())}
    return resumen, global_


def plot_supervivencia(d, kmf, resumen_bt):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    ax = axes[0]
    entregado = 1 - kmf.survival_function_.iloc[:, 0]
    ax.step(entregado.index, entregado.values * 100, where="post", color=NAVY, lw=2)
    ci = kmf.confidence_interval_
    ax.fill_between(ci.index, (1 - ci.iloc[:, 1]) * 100, (1 - ci.iloc[:, 0]) * 100,
                    step="post", color=NAVY, alpha=0.12)
    for q, c in ((0.5, TEAL), (0.8, ALERT)):
        dia = entregado[entregado >= q].index.min()
        ax.axhline(q * 100, color=c, ls=":", lw=1)
        ax.annotate(f"{int(q*100)}% entregado en {dia:.0f} días", (dia, q * 100),
                    xytext=(8, -14), textcoords="offset points", fontsize=9, color=c)
    ax.set_xlabel("Días hábiles desde la compra")
    ax.set_ylabel("% de pedidos entregados")
    ax.set_title("Curva de entrega (Kaplan-Meier, incluye pedidos abiertos)")
    ax.set_xlim(0, 20)

    ax = axes[1]
    x = np.arange(len(resumen_bt))
    ax.bar(x - 0.2, resumen_bt["MAE_base"], 0.4, color=GREY, label="Línea base (solo fecha de compra)")
    ax.bar(x + 0.2, resumen_bt["MAE_eta"], 0.4, color=TEAL, label="ETA por hito")
    ax.set_xticks(x, [h.replace(" ", "\n", 1) for h in resumen_bt.index], fontsize=8)
    ax.set_ylabel("Error medio (días hábiles)")
    ax.set_title("Error de la fecha estimada según el avance del pedido")
    ax.legend(fontsize=8)
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "04_eta_supervivencia.png", bbox_inches="tight")
    return fig
