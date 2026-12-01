# Curva de tipos de la zona euro con datos del BCE

Script en Python que descarga del [ECB Data Portal](https://data.ecb.europa.eu/) la curva de tipos de la deuda pública AAA de la zona euro y la dibuja en varias fechas.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/fderojas/curva-tipos-bce/blob/main/curva_tipos_bce.ipynb)

![Curva de tipos de la zona euro en tres fechas](ejemplo.png)

## Cómo ejecutarlo

**En el navegador, sin instalar nada:** pulsa el botón "Abrir en Colab" y luego *Entorno de ejecución → Ejecutar todas*.

**En tu ordenador:**

```
pip install -r requirements.txt
python curva_tipos_bce.py                                  # última curva + 31-12-2021 y 29-09-2023
python curva_tipos_bce.py --fechas 2022-06-30 2024-12-31   # otras fechas
python curva_tipos_bce.py --tema claro                     # fondo claro
```

Genera `curva_tipos_bce.png` (el gráfico) y `curva_tipos_bce.csv` (los datos usados), y muestra en pantalla los tipos de cada plazo, la pendiente entre 10 años y 3 meses y la forma de cada curva.

## Qué datos usa

Tipos al contado (spot) de la curva que el BCE estima cada día hábil con el modelo de Svensson a partir de los bonos de los Estados de la zona euro con calificación AAA, con plazos de 3 meses a 30 años. Son las series `YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_*` del dataset `YC`.

Si una fecha no es día hábil, el script usa el último día anterior con datos.

## Créditos

Datos: Banco Central Europeo. Código: Fernando de Rojas, con licencia MIT (ver `LICENSE`).
