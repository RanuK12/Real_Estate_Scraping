#!/usr/bin/env python3
"""
Script para generar datos de prueba para el informe de mercado inmobiliario.
Crea un archivo market_data.json con datos de propiedades de ejemplo.
"""

import json
import os
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any

def generate_test_data() -> List[Dict[str, Any]]:
    """Genera datos de prueba de propiedades inmobiliarias."""
    
    # Definir zonas con precios por m2 base
    zonas = [
        {"nombre": "Palermo", "precio_m2_base": 3500},
        {"nombre": "Recoleta", "precio_m2_base": 4200},
        {"nombre": "Belgrano", "precio_m2_base": 3800},
        {"nombre": "Caballito", "precio_m2_base": 2800},
        {"nombre": "Villa Urquiza", "precio_m2_base": 2500},
    ]
    
    propiedades = []
    
    # Generar 100 propiedades de ejemplo
    for i in range(100):
        zona = zonas[i % len(zonas)]
        
        # Variar el precio según la zona (±20%)
        variacion_precio = random.uniform(-0.2, 0.2)
        precio_m2 = int(zona["precio_m2_base"] * (1 + variacion_precio))
        
        # Superficie entre 30 y 200 m2
        superficie = random.randint(30, 200)
        
        # Precio total
        precio_total = int(precio_m2 * superficie)
        
        # Fecha aleatoria en los últimos 90 días
        fecha = datetime.now() - timedelta(days=random.randint(0, 90))
        
        propiedad = {
            "id": f"prop_{i+1:04d}",
            "zona": zona["nombre"],
            "precio_total": precio_total,
            "precio_m2": precio_m2,
            "superficie": superficie,
            "fecha": fecha.strftime("%Y-%m-%d"),
            "tipo": random.choice(["Departamento", "PH", "Casa"]),
            "moneda": "USD"
        }
        
        propiedades.append(propiedad)
    
    return propiedades

def main():
    """Función principal."""
    import random
    
    # Crear directorio data si no existe
    os.makedirs("data", exist_ok=True)
    
    # Generar datos
    datos = generate_test_data()
    
    # Guardar en JSON
    archivo_salida = "data/market_data.json"
    with open(archivo_salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Datos de prueba generados en {archivo_salida}")
    print(f"📊 Total de propiedades: {len(datos)}")
    
    # Mostrar resumen por zona
    resumen = {}
    for prop in datos:
        zona = prop["zona"]
        if zona not in resumen:
            resumen[zona] = {
                "total_propiedades": 0,
                "precio_promedio_m2": 0,
                "precio_total_promedio": 0
            }
        resumen[zona]["total_propiedades"] += 1
        resumen[zona]["precio_promedio_m2"] += prop["precio_m2"]
        resumen[zona]["precio_total_promedio"] += prop["precio_total"]
    
    print("\n📈 Resumen por zona:")
    for zona, datos_zona in resumen.items():
        props = datos_zona["total_propiedades"]
        precio_m2_prom = int(datos_zona["precio_promedio_m2"] / props)
        precio_total_prom = int(datos_zona["precio_total_promedio"] / props)
        print(f"  {zona}: {props} propiedades, USD {precio_m2_prom}/m2, USD {precio_total_prom} promedio")

if __name__ == "__main__":
    main()