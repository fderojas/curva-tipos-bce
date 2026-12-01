"""
Curva de tipos de la zona euro con datos oficiales del Banco Central Europeo.

Descarga del ECB Data Portal los tipos al contado (spot) de la curva de deuda pública AAA de la
zona euro, que el BCE estima a diario con el modelo de Svensson, y dibuja la curva en varias fechas.

Uso:
    pip install requests pandas matplotlib
    python curva_tipos_bce.py                              # hoy + fechas por defecto
    python curva_tipos_bce.py --fechas 2022-06-30 2024-12-31
    python curva_tipos_bce.py --tema claro                 # fondo claro

Salida (en la carpeta actual):
    curva_tipos_bce.png   el gráfico
    curva_tipos_bce.csv   los datos usados (fecha x plazo, en %)

Fuente de los datos: Banco Central Europeo, ECB Data Portal, dataset YC
(series YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_*). Autor del código: Fernando de Rojas.
"""
import argparse
import io
import logging
import sys

import matplotlib.pyplot as plt
import pandas as pd
import requests

# ----------------------------------------------------------------------------- configuración
API = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM."
PLAZOS = ["3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y"]
FECHAS_POR_DEFECTO = ["2021-12-31", "2023-09-29"]   # tipos negativos / curva tras las subidas de 2022-23

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
# Dos temas. Las paletas están validadas (contraste y daltonismo) sobre su fondo;
# el primer color es siempre el de la curva más reciente.
TEMAS = {
    "claro": dict(colores=["#e0602a", "#2a78d6", "#1f9e89"], fondo="#F6F4EF", tarjeta="#FFFFFF",
                  borde="#E3DED4", negativo="#ECE7DE", tinta="#1F1F1F", suave="#6B675F",
                  eje="#B9B3A8", rejilla="#E3DED4", brillo=False),
    "oscuro": dict(colores=["#D27D24", "#2FA3AE", "#8B74E8"], fondo="#070B10", tarjeta="#0E151D",
                   borde="#1E2A35", negativo="#0D1620", tinta="#E6EDF2", suave="#8D9AA6",
                   eje="#33424F", rejilla="#141E28", brillo=True),
}
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams.update({"font.family": ["Fira Sans", "Inter", "Helvetica Neue", "Arial", "DejaVu Sans"]})


def plazo_en_anios(codigo):
    """'3M' -> 0.25, '10Y' -> 10."""
    n, unidad = int(codigo[:-1]), codigo[-1]
    return n / 12 if unidad == "M" else float(n)


def plazo_texto(anios):
    if anios < 1:
        return f"{round(anios * 12)} meses"
    return "1 año" if anios == 1 else f"{anios:g} años"


def fecha_es(f):
    return f"{f.day} {MESES[f.month - 1]} {f.year}"


def pct(x):
    return f"{x:.2f} %".replace(".", ",").replace("-", "−")


def describir(c):
    """Forma de la curva, calculada a partir de los datos."""
    if c.iloc[0] < 0:
        negativos = c.lt(0).cumprod().astype(bool)          # tramo negativo desde el plazo más corto
        if negativos.all():
            return "Negativa en todos los plazos"
        return f"Negativa hasta {plazo_texto(c.index[negativos][-1])}"
    pendiente = c[10.0] - c[0.25]
    if pendiente < -0.10:
        return "Invertida: el corto paga más que el largo"
    if pendiente > 0.10:
        return "Con pendiente positiva"
    return "Casi plana"


# ----------------------------------------------------------------------------- descarga
def descargar(**parametros):
    """Pide al BCE las series de todos los plazos y devuelve una tabla larga: fecha, plazo, tipo."""
    url = API + "+".join("SR_" + p for p in PLAZOS)
    r = requests.get(url, params={"format": "csvdata", "detail": "dataonly", **parametros},
                     timeout=60, headers={"Accept": "text/csv"})
    r.raise_for_status()
    if not r.text.strip():
        raise RuntimeError(f"El BCE no ha devuelto datos para {parametros}.")
    df = pd.read_csv(io.StringIO(r.text))
    codigo = (df["DATA_TYPE_FM"] if "DATA_TYPE_FM" in df else df["KEY"].str.split(".").str[-1])
    return pd.DataFrame({
        "fecha": pd.to_datetime(df["TIME_PERIOD"]),
        "plazo": codigo.str.replace("SR_", "", regex=False),
        "tipo": pd.to_numeric(df["OBS_VALUE"], errors="coerce"),
    }).dropna()


def completa(tabla):
    """Fechas en las que están todos los plazos."""
    n = tabla.groupby("fecha")["plazo"].nunique()
    return n[n == len(PLAZOS)].index


def curva(tabla, fecha):
    c = tabla[tabla["fecha"] == fecha].set_index("plazo")["tipo"]
    c = c.reindex(PLAZOS)
    c.index = [plazo_en_anios(p) for p in PLAZOS]
    return c


def curva_mas_reciente():
    tabla = descargar(lastNObservations=5)
    fecha = max(completa(tabla))
    return fecha, curva(tabla, fecha)


def curva_en(fecha):
    """Curva del último día hábil con datos en o antes de la fecha pedida."""
    fecha = pd.Timestamp(fecha)
    tabla = descargar(startPeriod=(fecha - pd.Timedelta(days=15)).date().isoformat(),
                      endPeriod=fecha.date().isoformat())
    validas = [f for f in completa(tabla) if f <= fecha]
    if not validas:
        raise RuntimeError(f"No hay curva completa en los 15 días anteriores a {fecha.date()}.")
    f = max(validas)
    return f, curva(tabla, f)


# ----------------------------------------------------------------------------- gráfico
def dibujar(curvas, archivo, tema="oscuro", marca_agua=None):
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from matplotlib.scale import FuncScale
    import numpy as np

    t = TEMAS[tema]
    COLORES, FONDO, TARJETA, NEGATIVO = t["colores"], t["fondo"], t["tarjeta"], t["negativo"]
    TINTA, SUAVE, EJE, REJILLA = t["tinta"], t["suave"], t["eje"], t["rejilla"]

    fig = plt.figure(figsize=(12, 6.27), dpi=200, facecolor=FONDO)
    ax = fig.add_axes([0.07, 0.15, 0.585, 0.62], facecolor=FONDO)
    for sp in ["top", "right", "left"]:
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(EJE)
    ax.tick_params(colors=SUAVE, labelsize=11.5, length=0, pad=9)
    ax.grid(axis="y", color=REJILLA, lw=0.9)
    ax.set_axisbelow(True)

    # eje x en escala raíz cuadrada: separa los plazos cortos, donde la curva cambia más
    ax.set_xscale(FuncScale(ax, (np.sqrt, np.square)))
    ax.set_xlim(0.12, 31)
    ax.set_xticks([0.25, 1, 2, 5, 10, 20, 30])
    ax.set_xticklabels(["3 meses", "1 año", "2", "5", "10", "20", "30 años"])

    todos = pd.concat([c for _, c in curvas])
    ymin, ymax = np.floor(min(todos.min(), 0) - 0.3), np.ceil(todos.max() + 0.3)
    ax.set_ylim(ymin, ymax)
    ax.yaxis.set_major_locator(plt.MultipleLocator(1))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f} %".replace("-", "−"))
    if ymin < 0:   # zona de tipos negativos
        ax.axhspan(ymin, 0, color=NEGATIVO, zorder=0, lw=0)
        ax.axhline(0, color=EJE, lw=1.1, zorder=1)
        ax.text(29, ymin + 0.12, "Por debajo del 0 %, prestar cuesta dinero", color=SUAVE,
                fontsize=10.5, ha="right", va="bottom", style="italic")

    # curvas: la más reciente encima y más gruesa; 3 meses y 10 años, con punto grande
    for i, (f, c) in reversed(list(enumerate(curvas))):
        color = COLORES[i % len(COLORES)]
        if i == 0 and t["brillo"]:
            for ancho, alfa in [(11, 0.06), (7, 0.10)]:
                ax.plot(c.index, c.values, color=color, lw=ancho, alpha=alfa, zorder=4,
                        solid_capstyle="round")
        ax.plot(c.index, c.values, color=color, lw=3.2 if i == 0 else 2.2, zorder=5 - i,
                solid_capstyle="round")
        ax.plot(c.index, c.values, "o", ms=4, color=color, mec=FONDO, mew=1, zorder=5 - i)
        ax.plot([0.25, 10], [c[0.25], c[10.0]], "o", ms=8, color=color, mec=FONDO, mew=1.6,
                zorder=6)

    # tarjetas a la derecha, a la altura del final de cada curva y unidas a ella
    alto, hueco = 0.205, 0.035
    pos = []
    for i, (f, c) in enumerate(curvas):
        y = (c.iloc[-1] - ymin) / (ymax - ymin)
        pos.append([y, i])
    pos.sort()
    for k in range(1, len(pos)):
        pos[k][0] = max(pos[k][0], pos[k - 1][0] + alto + hueco)
    exceso = pos[-1][0] + alto / 2 - 1.0
    if exceso > 0:
        for p_ in pos:
            p_[0] -= exceso
    for y, i in pos:
        f, c = curvas[i]
        color = COLORES[i % len(COLORES)]
        x0, ancho = 1.07, 0.47
        ax.add_patch(FancyBboxPatch((x0, y - alto / 2), ancho, alto, transform=ax.transAxes,
                                    boxstyle="round,pad=0,rounding_size=0.012", fc=TARJETA,
                                    ec=t["borde"], lw=0.8, clip_on=False, zorder=7))
        ax.add_patch(Rectangle((x0, y - alto / 2), 0.012, alto, transform=ax.transAxes,
                               fc=color, lw=0, clip_on=False, zorder=8))
        ax.annotate("", xy=(c.index[-1], c.iloc[-1]), xycoords="data",
                    xytext=(x0, y), textcoords="axes fraction",
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.1,
                                    connectionstyle="arc3,rad=0"), zorder=4)
        titulo = fecha_es(f) + ("  ·  la más reciente" if i == 0 else "")
        tx = x0 + 0.035
        ax.text(tx, y + 0.058, titulo, transform=ax.transAxes, color=TINTA, fontsize=12.5,
                fontweight="semibold", ha="left", va="center", zorder=9)
        ax.text(tx, y + 0.0, describir(c), transform=ax.transAxes, color=SUAVE, fontsize=11,
                ha="left", va="center", zorder=9)
        ax.text(tx, y - 0.058, f"3 meses: {pct(c[0.25])}   10 años: {pct(c[10.0])}",
                transform=ax.transAxes, color=TINTA, fontsize=11, ha="left", va="center", zorder=9)

    # cabecera y pie
    n = len(curvas)
    numeros = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco"}
    titulo = "La curva de tipos de la zona euro" + (f" en {numeros.get(n, n)} momentos" if n > 1 else "")
    fig.patches.append(Rectangle((0.07, 0.905), 0.028, 0.007, transform=fig.transFigure,
                                 fc=COLORES[0], lw=0))
    fig.text(0.07, 0.945, "CURVA DE TIPOS  ·  ZONA EURO", color=SUAVE, fontsize=10.5,
             fontweight="bold", ha="left", va="center")
    fig.text(0.07, 0.868, titulo, color=TINTA, fontsize=20, fontweight="semibold", ha="left", va="center")
    fig.text(0.07, 0.822, "Rentabilidad de la deuda pública AAA de la zona euro según el plazo",
             color=SUAVE, fontsize=12.5, ha="left", va="center")
    fig.text(0.07, 0.045, "Fuente: Banco Central Europeo, tipos al contado de la curva AAA. "
             "Eje horizontal comprimido en los plazos largos.", color=SUAVE, fontsize=10, ha="left",
             va="center")
    fig.text(0.965, 0.045, "Fernando de Rojas", color=SUAVE, fontsize=10.5, fontweight="bold",
             ha="right", va="center")
    if marca_agua:
        fig.text(0.42, 0.45, marca_agua, color="#D0021B" if tema == "claro" else "#FF6B6B", alpha=0.2 if tema == "claro" else 0.32, fontsize=54,
                 fontweight="bold", ha="center", va="center", rotation=18, zorder=20)
    fig.savefig(archivo, dpi=200, facecolor=FONDO)
    plt.close(fig)


# ----------------------------------------------------------------------------- principal
def main(argv=None):
    p = argparse.ArgumentParser(description="Curva de tipos de la zona euro (BCE).")
    p.add_argument("--fechas", nargs="*", default=FECHAS_POR_DEFECTO,
                   help="fechas AAAA-MM-DD a comparar con la curva más reciente")
    p.add_argument("--salida", default="curva_tipos_bce", help="nombre base de los archivos")
    p.add_argument("--tema", choices=list(TEMAS), default="oscuro", help="fondo oscuro (por defecto) o claro")
    a = p.parse_args(argv)

    curvas = [curva_mas_reciente()] + [curva_en(f) for f in a.fechas]

    tabla = pd.DataFrame({f.date().isoformat(): c.values for f, c in curvas}, index=PLAZOS).T
    tabla.index.name = "fecha"
    tabla.round(4).to_csv(a.salida + ".csv")
    dibujar(curvas, a.salida + ".png", tema=a.tema)

    pd.set_option("display.width", 200)
    print("Curva de tipos AAA de la zona euro (BCE), tipos al contado en %:\n")
    print(tabla.round(2).to_string())
    print("\nPendiente 10 años - 3 meses (puntos porcentuales) y forma:")
    for f, c in curvas:
        print(f"  {f.date()}: {c[10.0] - c[0.25]:+.2f}   {describir(c)}")
    print(f"\nGuardado: {a.salida}.png y {a.salida}.csv")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as e:
        sys.exit(f"No se pudo conectar con el BCE: {e}")
