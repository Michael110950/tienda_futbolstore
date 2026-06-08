from django import template

register = template.Library()

@register.filter
def formato_precio(valor):
    """Formatea el precio con 2 decimales"""
    try:
        return f"{float(valor):.2f}"
    except (ValueError, TypeError):
        return valor

@register.filter
def calcular_porcentaje_ahorro(precio_original, precio_final):
    """Calcula el porcentaje de ahorro"""
    try:
        from decimal import Decimal
        precio_original = Decimal(str(precio_original))
        precio_final = Decimal(str(precio_final))
        
        if precio_original > 0:
            ahorro = precio_original - precio_final
            porcentaje = (ahorro / precio_original * Decimal('100'))
            return int(porcentaje)
        return 0
    except:
        return 0