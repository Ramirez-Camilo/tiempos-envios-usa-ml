"""
Días hábiles con festivos de Colombia, igual que la medida DAX del tablero:

    NETWORKDAYS(inicio, fin, lunes-viernes, festivos) - 1

Si falta una fecha, o la final es anterior a la inicial, el resultado es vacío (NaN).
Los festivos vienen de la librería `holidays`, que ya incluye el festivo de la
Virgen de Chiquinquirá (Ley 2578 de 2026).
"""
import holidays
import numpy as np
import pandas as pd


def festivos(anio_ini=2020, anio_fin=2030):
    co = holidays.Colombia(years=range(anio_ini, anio_fin + 1))
    return np.array(sorted(co.keys()), dtype="datetime64[D]")


FESTIVOS = festivos()


def dias_habiles(inicio, fin):
    """Vectorizado: recibe dos Series de fechas y devuelve días hábiles (float, NaN si no aplica)."""
    a = pd.to_datetime(inicio).values.astype("datetime64[D]")
    b = pd.to_datetime(fin).values.astype("datetime64[D]")
    out = np.full(len(a), np.nan)
    ok = ~(np.isnat(a) | np.isnat(b))
    ok[ok] &= b[ok] >= a[ok]
    n = np.busday_count(a[ok], b[ok] + np.timedelta64(1, "D"), holidays=FESTIVOS)
    out[np.where(ok)[0]] = np.where(n > 0, n - 1, np.nan)
    return pd.Series(out, index=getattr(inicio, "index", None))


def sumar_dias_habiles(fecha, dias):
    """Fecha + N días hábiles (para proyectar la fecha estimada de entrega)."""
    d = np.datetime64(pd.Timestamp(fecha).date(), "D")
    return pd.Timestamp(np.busday_offset(d, int(round(dias)), roll="forward", holidays=FESTIVOS))
