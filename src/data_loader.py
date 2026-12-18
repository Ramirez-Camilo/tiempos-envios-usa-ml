"""Carga y limpieza de la base de pedidos (exportación de la hoja 'PEDIDOS 2')."""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from config import COLUMN_MAP, DATA_RAW, HITOS, SAMPLE

NUMERICAS = ["unidades", "peso_facturado", "flete_internacional", "fuel_usd",
             "proteccion_usd", "valor_final_usd"]


def _norm(texto):
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t).strip().upper()


def _archivo_real():
    for ext in ("*.xlsx", "*.csv"):
        files = sorted(Path(DATA_RAW).glob(ext))
        if files:
            return files[0]
    return None


def categoria_producto(nombre):
    """Primera palabra del nombre del producto (Wallet, Tote, Hat...)."""
    t = str(nombre or "").strip()
    return t.split()[0].title() if t else "Sin dato"


def _fechas(serie):
    """Acepta fechas de Excel, ISO (2026-07-01) o dd/mm/aaaa."""
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie.dt.normalize()
    texto = serie.astype(str).str.strip()
    iso = pd.to_datetime(texto, errors="coerce", format="ISO8601")
    resto = iso.isna()
    iso[resto] = pd.to_datetime(texto[resto], errors="coerce", dayfirst=True)
    return iso.dt.normalize()


def _leer(path):
    path = Path(path)
    if path.suffix == ".xlsx":
        xls = pd.ExcelFile(path)
        hoja = "PEDIDOS 2" if "PEDIDOS 2" in xls.sheet_names else xls.sheet_names[0]
        return pd.read_excel(path, sheet_name=hoja, dtype=object)
    return pd.read_csv(path, dtype=object)


def load(path=None):
    """
    Prioridad: ruta indicada > archivo en data/raw/ (exportación de Google Sheets) > muestra.
    Para usar los datos reales: en Google Sheets, Archivo > Descargar > Microsoft Excel,
    y guarda el archivo en data/raw/.
    """
    path = path or _archivo_real() or SAMPLE
    print(f"Datos: {Path(path).name}")
    df = _leer(path)
    if "pedido" not in df.columns:                       # formato original de la hoja
        df.columns = [_norm(c) for c in df.columns]
        df = df.rename(columns=COLUMN_MAP)
        df = df[[c for c in COLUMN_MAP.values() if c in df.columns]].copy()
        df["categoria"] = df["producto"].map(categoria_producto)
        df = df.drop(columns="producto")
    for c in HITOS:
        if c in df.columns:
            df[c] = _fechas(df[c])
    for c in NUMERICAS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", "."), errors="coerce")
    for c in ("pedido", "estado", "transportadora", "entrega", "estado_destino", "categoria"):
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str).str.strip().replace({"nan": "", "<NA>": ""})
    df["pedido"] = df["pedido"].str.replace(r"\.0$", "", regex=True)
    df["entrega"] = df["entrega"].str.title()
    df = df[(df["pedido"] != "") | df["fecha_compra"].notna()].reset_index(drop=True)
    return df
