"""
Cotizador del costo de envío internacional (USD) al momento de la compra.

Cuando entra un pedido todavía no se conoce el peso facturado ni el valor de la
guía. El modelo estima el valor final del envío (flete + recargo de combustible
+ protección) con lo que sí se sabe: tipo de producto, unidades, tipo de entrega,
estado de destino y mes. Sirve para definir precios de envío o márgenes en la
tienda web.

Validación: validación cruzada repetida (pocos datos), comparando contra una línea
base (mediana del costo por tipo de producto).
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from config import FIGURES, GREY, NAVY, RANDOM_STATE, TEAL

CAT = ["categoria", "entrega", "region"]
NUM = ["unidades", "mes"]

REGIONES = {  # regiones del censo de EE. UU.
    "Noreste": "CT ME MA NH RI VT NJ NY PA", "Medio Oeste": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "Sur": "DE FL GA MD NC SC VA DC WV AL KY MS TN AR LA OK TX", "Oeste": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}
REGION_DE = {e: r for r, estados in REGIONES.items() for e in estados.split()}


def preparar(df):
    c = df.dropna(subset=["valor_final_usd"]).copy()
    c = c[c["valor_final_usd"] > 0]
    c["region"] = c["estado_destino"].map(REGION_DE).fillna("Otra")
    c["mes"] = c["fecha_compra"].dt.month
    c["unidades"] = c["unidades"].fillna(1)
    # Categorías con pocos casos se agrupan para que el modelo pueda aprender de ellas
    vc = c["categoria"].value_counts()
    c["categoria"] = c["categoria"].where(c["categoria"].map(vc) >= 4, "Otros")
    return c.reset_index(drop=True)


def modelos():
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT),
                             ("num", "passthrough", NUM)])
    return {
        "Ridge (lineal)": make_pipeline(pre, RidgeCV(alphas=np.logspace(-2, 2, 20))),
        "Gradient Boosting": make_pipeline(
            ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT),
                               ("num", "passthrough", NUM)]),
            HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=8,
                                          min_samples_leaf=5, l2_regularization=1.0,
                                          random_state=RANDOM_STATE)),
    }


def evaluar(df):
    c = preparar(df)
    X, y = c[CAT + NUM], c["valor_final_usd"]
    cv = RepeatedKFold(n_splits=5, n_repeats=5, random_state=RANDOM_STATE)
    errores = {n: [] for n in ["Línea base (mediana por producto)", *modelos()]}
    pred_oof = np.zeros(len(c)); cuenta = np.zeros(len(c))
    for tr, te in cv.split(X):
        med = y.iloc[tr].groupby(c["categoria"].iloc[tr]).median()
        base = c["categoria"].iloc[te].map(med).fillna(y.iloc[tr].median())
        errores["Línea base (mediana por producto)"].append(np.abs(y.iloc[te] - base).mean())
        for nombre, m in modelos().items():
            p = m.fit(X.iloc[tr], y.iloc[tr]).predict(X.iloc[te])
            errores[nombre].append(np.abs(y.iloc[te] - p).mean())
            if nombre == "Ridge (lineal)":
                pred_oof[te] += p; cuenta[te] += 1
    res = pd.DataFrame({n: {"MAE_usd": np.mean(e), "MAE_%_del_costo": np.mean(e) / y.mean() * 100}
                        for n, e in errores.items()}).T.round(2).sort_values("MAE_usd")
    c["prediccion"] = pred_oof / np.maximum(cuenta, 1)
    return res, c


def entrenar_final(df, nombre="Ridge (lineal)"):
    c = preparar(df)
    return modelos()[nombre].fit(c[CAT + NUM], c["valor_final_usd"])


def cotizar(modelo, categoria, estado_destino, entrega="Standard", unidades=1, mes=12):
    fila = pd.DataFrame([{"categoria": categoria, "entrega": entrega,
                          "region": REGION_DE.get(estado_destino, "Otra"),
                          "unidades": unidades, "mes": mes}])
    return round(float(modelo.predict(fila)[0]), 2)


def plot_resultados(c):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    g = c.groupby("categoria")["valor_final_usd"].agg(["median", "count"]).sort_values("median")
    axes[0].barh(g.index, g["median"], color=NAVY)
    for i, (v, n) in enumerate(zip(g["median"], g["count"])):
        axes[0].text(v, i, f"  ${v:.0f} (n={n})", va="center", fontsize=8)
    axes[0].set_title("Costo mediano del envío por tipo de producto (USD)")
    axes[1].scatter(c["valor_final_usd"], c["prediccion"], color=TEAL, alpha=0.6)
    lim = [0, c[["valor_final_usd", "prediccion"]].max().max() * 1.05]
    axes[1].plot(lim, lim, "--", color=GREY)
    axes[1].set_xlabel("Costo real (USD)")
    axes[1].set_ylabel("Costo estimado (USD)")
    axes[1].set_title("Cotizador: real vs. estimado (validación cruzada)")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "05_costo_envio.png", bbox_inches="tight")
    return fig
