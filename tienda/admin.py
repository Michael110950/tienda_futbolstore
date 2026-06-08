from django.contrib import admin
from .models import (
    Usuario, Categoria, Producto, Carrito, ItemCarrito,
    OrdenPedido, ItemOrden, OrdenCompra, ItemOrdenCompra,
    OrdenDespacho, MovimientoFinanciero, Devolucion, ItemDevolucion,
    Descuento
)

@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ['username', 'email', 'rol', 'is_active']
    list_filter = ['rol', 'is_active']
    search_fields = ['username', 'email']

@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'descripcion']
    search_fields = ['nombre']

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'categoria', 'precio', 'stock', 'activo', 'fecha_creacion']
    list_filter = ['categoria', 'activo']
    search_fields = ['nombre', 'descripcion']
    list_editable = ['precio', 'stock', 'activo']

@admin.register(Carrito)
class CarritoAdmin(admin.ModelAdmin):
    list_display = ['id', 'usuario', 'fecha_creacion']

@admin.register(ItemCarrito)
class ItemCarritoAdmin(admin.ModelAdmin):
    list_display = ['carrito', 'producto', 'cantidad']

@admin.register(OrdenPedido)
class OrdenPedidoAdmin(admin.ModelAdmin):
    list_display = ['id', 'usuario', 'fecha_orden', 'estado', 'total']
    list_filter = ['estado', 'fecha_orden']
    search_fields = ['usuario__username']

@admin.register(ItemOrden)
class ItemOrdenAdmin(admin.ModelAdmin):
    list_display = ['orden', 'producto', 'cantidad', 'precio_unitario']

@admin.register(OrdenCompra)
class OrdenCompraAdmin(admin.ModelAdmin):
    list_display = ['numero_orden', 'proveedor', 'estado', 'total', 'fecha_creacion']
    list_filter = ['estado']
    search_fields = ['numero_orden', 'proveedor']

@admin.register(ItemOrdenCompra)
class ItemOrdenCompraAdmin(admin.ModelAdmin):
    list_display = ['orden_compra', 'producto', 'cantidad', 'precio_unitario']

@admin.register(OrdenDespacho)
class OrdenDespachoAdmin(admin.ModelAdmin):
    list_display = ['id', 'orden_pedido', 'estado', 'bodeguero', 'fecha_creacion']
    list_filter = ['estado']

@admin.register(MovimientoFinanciero)
class MovimientoFinancieroAdmin(admin.ModelAdmin):
    list_display = ['tipo', 'monto', 'concepto', 'fecha', 'registrado_por']
    list_filter = ['tipo', 'fecha']

@admin.register(Devolucion)
class DevolucionAdmin(admin.ModelAdmin):
    list_display = ['id', 'orden_pedido', 'estado', 'monto_devolucion', 'fecha_solicitud']
    list_filter = ['estado']

@admin.register(ItemDevolucion)
class ItemDevolucionAdmin(admin.ModelAdmin):
    list_display = ['devolucion', 'item_orden', 'cantidad']

@admin.register(Descuento)
class DescuentoAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'tipo', 'valor', 'activo', 'fecha_inicio', 'fecha_fin']
    list_filter = ['activo', 'tipo']
    search_fields = ['nombre']