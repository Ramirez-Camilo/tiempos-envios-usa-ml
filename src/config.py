"""Configuración: rutas, columnas, etapas del proceso y constantes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample" / "pedidos_usa_muestra.csv"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

# Encabezado original de la hoja "PEDIDOS 2" -> nombre estándar del proyecto.
# Las columnas con datos personales (nombre, correo, teléfono, dirección, guía,
# código postal) NO se mapean: se descartan al cargar.
COLUMN_MAP = {
    "PEDIDO INTERNO": "pedido",
    "ESTADO PEDIDO": "estado",
    "TRANSPORTADORA": "transportadora",
    "ENTREGA": "entrega",
    "ABREVIATURA POSTAL": "estado_destino",
    "NOMBRE PRODUCTO": "producto",
    "UNIDADES": "unidades",
    "FECHA COMPRA": "fecha_compra",
    "REGISTRO SAC": "registro_sac",
    "SOLICITUD A TIENDA": "solicitud_tienda",
    "SALIDA CALIDAD": "salida_calidad",
    "SOLICITUD FACTURA": "solicitud_factura",
    "FECHA FACTURACION": "fecha_facturacion",
    "SOLICITUD GUIA": "solicitud_guia",
    "GENERACION DE GUIA": "generacion_guia",
    "FECHA DE ENVIO": "fecha_envio",
    "FECHA DE ENTREGA": "fecha_entrega",
    "PESO FACTURADO": "peso_facturado",
    "FLETE INTERNACIONAL": "flete_internacional",
    "FUEL - USD": "fuel_usd",
    "PROTECCION DEL ENVIO-USD": "proteccion_usd",
    "VALOR FINAL USD": "valor_final_usd",
}

# Hitos del proceso, en orden
HITOS = ["fecha_compra", "registro_sac", "solicitud_tienda", "salida_calidad",
         "solicitud_factura", "fecha_facturacion", "solicitud_guia", "generacion_guia",
         "fecha_envio", "fecha_entrega"]

# Etapas del gráfico "Días promedio por etapa" del tablero
ETAPAS = {
    "SAC": ("fecha_compra", "registro_sac"),
    "Solicitud Tienda": ("registro_sac", "solicitud_tienda"),
    "Calidad": ("solicitud_tienda", "salida_calidad"),
    "Solicitud Factura": ("salida_calidad", "solicitud_factura"),
    "Facturación": ("solicitud_factura", "fecha_facturacion"),
    "COMEX (Guía)": ("solicitud_guia", "generacion_guia"),
    "Tránsito": ("fecha_envio", "fecha_entrega"),
}

# Tarjetas del tablero
TARJETAS = {
    "Días SAC": ("fecha_compra", "registro_sac"),
    "Días CEDI": ("registro_sac", "fecha_facturacion"),
    "Días COMEX": ("solicitud_guia", "generacion_guia"),
    "Tiempo Contabilidad": ("solicitud_factura", "fecha_facturacion"),
    "Tiempo Tránsito": ("generacion_guia", "fecha_entrega"),
    "Tiempo Total": ("fecha_compra", "fecha_entrega"),
}

# Una etapa de más de este número de días hábiles se marca como posible error de digitación
UMBRAL_ATIPICO_DIAS = 60

RANDOM_STATE = 42
NAVY, TEAL, TEAL_SOFT, ALERT, GREY = "#3D405B", "#1F6F78", "#7FB8B0", "#E07A5F", "#9E9E9E"
