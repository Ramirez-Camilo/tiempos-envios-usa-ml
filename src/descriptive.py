"""Análisis descriptivo: tarjetas del tablero, etapas, calidad de datos y costos."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import ALERT, ETAPAS, FIGURES, GREY, NAVY, TARJETAS, TEAL, UMBRAL_ATIPICO_DIAS
from dias_habiles import dias_habiles

plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "axes.titleweight": "bold",
                     "axes.titlesize": 12, "font.size": 10})


def _save(fig, nombre):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{nombre}.png", bbox_inches="tight")


def agregar_tiempos(df):
    """Agrega una columna de días hábiles por cada etapa y tarjeta."""
    out = df.copy()
    for nombre, (a, b) in {**ETAPAS, **TARJETAS}.items():
        out[f"d_{nombre}"] = dias_habiles(out[a], out[b]).values
    return out


def tarjetas(df, excluir_atipicos=False):
    t = agregar_tiempos(df)
    res = {"Total Pedidos": int(df.loc[df["pedido"] != "", "pedido"].nunique())}
    for nombre in TARJETAS:
        v = t[f"d_{nombre}"]
        if excluir_atipicos:
            v = v[v <= UMBRAL_ATIPICO_DIAS]
        res[nombre] = round(float(v.mean()), 2)
    return res


def etapas(df, excluir_atipicos=False):
    t = agregar_tiempos(df)
    filas = []
    for nombre in ETAPAS:
        v = t[f"d_{nombre}"].dropna()
        if excluir_atipicos:
            v = v[v <= UMBRAL_ATIPICO_DIAS]
        filas.append({"etapa": nombre, "pedidos": len(v), "promedio": round(v.mean(), 2),
                      "mediana": v.median(), "p90": v.quantile(0.9)})
    return pd.DataFrame(filas).set_index("etapa")


def calidad_datos(df):
    """Detecta fechas fuera de orden y etapas con duraciones imposibles."""
    t = agregar_tiempos(df)
    problemas = []
    for nombre, (a, b) in ETAPAS.items():
        dias = t[f"d_{nombre}"]
        for i in t.index[dias > UMBRAL_ATIPICO_DIAS]:
            problemas.append({"pedido": t.at[i, "pedido"], "etapa": nombre, "dias": int(dias[i]),
                              "desde": t.at[i, a].date(), "hasta": t.at[i, b].date(),
                              "problema": "Duración atípica (¿año mal digitado?)"})
    for nombre, (a, b) in ETAPAS.items():
        mal = t[(t[a].notna()) & (t[b].notna()) & (t[b] < t[a])]
        for i in mal.index:
            problemas.append({"pedido": t.at[i, "pedido"], "etapa": nombre, "dias": None,
                              "desde": t.at[i, a].date(), "hasta": t.at[i, b].date(),
                              "problema": "Fecha final anterior a la inicial"})
    cols = ["pedido", "etapa", "dias", "desde", "hasta", "problema"]
    return pd.DataFrame(problemas, columns=cols).sort_values(["problema", "etapa"]).reset_index(drop=True)


def plot_etapas(df):
    con = etapas(df)["promedio"]
    sin = etapas(df, excluir_atipicos=True)["promedio"]
    x = np.arange(len(con))
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.bar(x - 0.2, con.values, 0.4, color=GREY, label="Como en el tablero")
    ax.bar(x + 0.2, sin.values, 0.4, color=NAVY, label=f"Sin atípicos (> {UMBRAL_ATIPICO_DIAS} días)")
    for i, (a, b) in enumerate(zip(con.values, sin.values)):
        ax.text(i - 0.2, a + 0.2, f"{a:.1f}", ha="center", fontsize=8, color="#555")
        ax.text(i + 0.2, b + 0.2, f"{b:.1f}", ha="center", fontsize=8, color=NAVY, fontweight="bold")
    ax.set_xticks(x, [n.replace(" ", "\n", 1) for n in con.index])
    ax.set_ylabel("Días hábiles promedio")
    ax.set_title("Días promedio por etapa: efecto de los errores de digitación")
    ax.legend()
    _save(fig, "01_dias_por_etapa")
    return fig


def plot_mensual(df):
    t = agregar_tiempos(df)
    t["mes"] = t["fecha_compra"].dt.to_period("M")
    m = t.groupby("mes").agg(pedidos=("pedido", "nunique"), total=("d_Tiempo Total", "mean"),
                             p90=("d_Tiempo Total", lambda s: s.quantile(0.9)))
    fig, ax1 = plt.subplots(figsize=(10, 4))
    ax1.bar(m.index.astype(str), m["pedidos"], color="#E3E6EC", label="Pedidos")
    ax1.set_ylabel("Pedidos")
    ax2 = ax1.twinx()
    ax2.plot(m.index.astype(str), m["total"], marker="o", color=NAVY, lw=2, label="Promedio")
    ax2.plot(m.index.astype(str), m["p90"], marker="o", color=ALERT, lw=1.5, ls="--", label="Percentil 90")
    ax2.set_ylabel("Días hábiles compra → entrega")
    ax2.grid(False)
    ax1.set_title("Pedidos y tiempo total por mes de compra")
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)
    _save(fig, "02_evolucion_mensual")
    return fig


def plot_distribucion_total(df):
    t = agregar_tiempos(df)
    v = t["d_Tiempo Total"].dropna()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].hist(v, bins=range(0, int(v.max()) + 2), color=TEAL, edgecolor="white")
    axes[0].axvline(v.mean(), color=NAVY, ls="--", label=f"Promedio {v.mean():.1f}")
    axes[0].axvline(v.quantile(0.9), color=ALERT, ls="--", label=f"P90 {v.quantile(0.9):.0f}")
    axes[0].set_title("Distribución del tiempo total (días hábiles)")
    axes[0].legend()
    g = t.groupby("categoria")["d_Tiempo Total"].agg(["mean", "count"])
    g = g[g["count"] >= 5].sort_values("mean")
    axes[1].barh(g.index, g["mean"], color=NAVY)
    axes[1].set_title("Tiempo total promedio por tipo de producto")
    fig.tight_layout()
    _save(fig, "03_distribucion_tiempo_total")
    return fig


def resumen_costos(df):
    c = df.dropna(subset=["valor_final_usd"])
    c = c[c["valor_final_usd"] > 0]
    return {
        "envios_con_costo": len(c),
        "costo_promedio_usd": round(c["valor_final_usd"].mean(), 2),
        "costo_mediano_usd": round(c["valor_final_usd"].median(), 2),
        "participacion_flete_%": round(c["flete_internacional"].sum() / c["valor_final_usd"].sum() * 100, 1),
        "participacion_fuel_%": round(c["fuel_usd"].sum() / c["valor_final_usd"].sum() * 100, 1),
        "recargo_fuel_sobre_flete_%": round((c["fuel_usd"] / c["flete_internacional"]).median() * 100, 1),
    }
