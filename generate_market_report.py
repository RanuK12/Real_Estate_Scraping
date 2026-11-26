#!/usr/bin/env python3
import json, os, sys
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import defaultdict
from datetime import datetime

# Configurar rutas
data_path = "data/market_data.json"
out_path = "reports/market_report.pdf"
chart_path = "reports/chart.png"


def load_data():
    """Carga los datos del archivo JSON."""
    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Archivo de datos no encontrado: {data_path}")
    
    with open(data_path, encoding="utf-8") as f:
        return json.load(f)


def aggregate(records):
    """Agrega los datos por zona y calcula estadísticas."""
    # Agrupar por zona y luego por mes
    zone_data = defaultdict(list)  # zona -> lista de (fecha, precio_m2)
    
    for r in records:
        zona = r.get("zona")
        if not zona:
            continue
            
        # Obtener precio por m2 (usamos el campo directo o calculamos)
        precio_m2 = r.get("precio_m2")
        precio_total = r.get("precio_total")
        superficie = r.get("superficie")
        
        if precio_m2 is not None:
            price_m2 = precio_m2
        elif precio_total is not None and superficie and superficie > 0:
            price_m2 = precio_total / superficie
        else:
            continue
            
        fecha_str = r.get("fecha")
        try:
            date = datetime.strptime(fecha_str, "%Y-%m-%d")
        except:
            continue
            
        zone_data[zona].append((date, price_m2))
    
    # Calcular estadísticas por zona
    rows = []
    chart_data = {}
    
    for zone, entries in zone_data.items():
        if not entries:
            continue
            
        entries.sort(key=lambda x: x[0])
        
        # Agrupar por mes para promedio mensual
        monthly = defaultdict(list)
        for date, price_m2 in entries:
            key = date.strftime("%Y-%m")
            monthly[key].append(price_m2)
        
        # Calcular promedio por mes
        months_sorted = sorted(monthly.keys())
        avg_per_month = [sum(monthly[m])/len(monthly[m]) for m in months_sorted]
        
        # Estadísticas generales
        avg_price_m2 = sum(avg_per_month)/len(avg_per_month) if avg_per_month else 0
        stock = len(entries)
        
        # Variación porcentual del primer al último mes
        if len(avg_per_month) >= 2:
            first = avg_per_month[0]
            last = avg_per_month[-1]
            variation = ((last - first) / first) * 100 if first != 0 else 0
        else:
            variation = 0
        
        # Formatear filas para la tabla
        rows.append([
            zone,
            f"${avg_price_m2:,.0f}",
            stock,
            f"{variation:+.1f}%"
        ])
        
        # Guardar datos para el gráfico
        chart_data[zone] = (months_sorted, avg_per_month)
    
    return rows, chart_data


def build_pdf(rows, chart_data):
    """Construye el PDF con el informe de mercado."""
    # Crear directorio reports si no existe
    os.makedirs("reports", exist_ok=True)
    
    doc = SimpleDocTemplate(out_path, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
    styles = getSampleStyleSheet()
    
    # Estilos personalizados
    title_style = styles["Title"]
    title_style.fontSize = 24
    title_style.textColor = colors.darkblue
    
    heading_style = styles["Heading2"]
    heading_style.fontSize = 14
    heading_style.textColor = colors.darkblue
    
    # Contenido del PDF
    elems = [
        Paragraph("Informe de Mercado Inmobiliario", title_style),
        Paragraph(f"Generado el: {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles["Normal"]),
        Spacer(1, 20)
    ]
    
    # Tabla de datos
    data = [["Zona", "Precio m² (USD)", "Stock", "Variación %"]] + rows
    
    # Crear tabla con mejor estilo
    t = Table(data, hAlign="LEFT", colWidths=[200, 120, 80, 100])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 12),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
        ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    
    elems.append(t)
    elems.append(Spacer(1, 30))
    
    # Gráfico si hay datos
    if chart_data:
        create_chart(chart_data)
        
        if os.path.exists(chart_path):
            elems.append(Paragraph("Evolución de Precios por Zona", heading_style))
            elems.append(Spacer(1, 12))
            
            # Añadir imagen con mejor tamaño
            img = Image(chart_path, width=500, height=300, kind="proportional")
            elems.append(img)
            elems.append(Spacer(1, 20))
    
    # Añadir información adicional
    total_propiedades = sum(row[2] for row in rows)
    precio_promedio_general = sum(float(row[1].replace('$', '').replace(',', '')) for row in rows) / len(rows) if rows else 0
    
    elems.append(Paragraph("Resumen General", heading_style))
    elems.append(Paragraph(f"Total de propiedades analizadas: {total_propiedades}", styles["Normal"]))
    elems.append(Paragraph(f"Precio promedio general: ${precio_promedio_general:,.0f}/m²", styles["Normal"]))
    
    doc.build(elems)


def create_chart(chart_data):
    """Crea un gráfico de evolución de precios por zona."""
    plt.figure(figsize=(12, 7))
    
    # Colores para cada zona
    colors = plt.cm.Set3(range(len(chart_data)))
    
    for i, (zone, (months, prices)) in enumerate(chart_data.items()):
        plt.plot(months, prices, marker='o', linewidth=2, markersize=6, 
                label=zone, color=colors[i])
    
    plt.xlabel("Mes", fontsize=12, fontweight='bold')
    plt.ylabel("Precio por m2 (USD)", fontsize=12, fontweight='bold')
    plt.title("Evolución de Precios por Zona - Mercado Inmobiliario", 
              fontsize=16, fontweight='bold', pad=20)
    
    # Mejorar la leyenda
    plt.legend(bbox_to_anchor=(1.02, 1), loc='upper left', fontsize=10)
    
    # Cuadrícula mejorada
    plt.grid(True, alpha=0.3, linestyle='--')
    
    # Rotación de etiquetas del eje X
    plt.xticks(rotation=45, ha='right')
    
    # Ajustar márgenes para que no se corte nada
    plt.tight_layout()
    
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()


if __name__ == "__main__":
    try:
        recs = load_data()
        rows, chart_data = aggregate(recs)
        build_pdf(rows, chart_data)
        print(f"✅ Reporte generado: {out_path}")
        print(f"📊 Total de zonas analizadas: {len(rows)}")
        print(f"🏠 Total de propiedades: {sum(row[2] for row in rows)}")
    except Exception as e:
        sys.stderr.write(f"❌ Error: {e}\n")
        sys.exit(1)