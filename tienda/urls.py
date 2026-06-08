from django.urls import path
from . import views

app_name = 'tienda'

urlpatterns = [
    # Páginas públicas
    path('', views.home, name='home'),
    path('productos/', views.lista_productos, name='lista_productos'),
    path('producto/<int:pk>/', views.detalle_producto, name='detalle_producto'),
    
    # Carrito
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/agregar/<int:producto_id>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/actualizar/<int:item_id>/', views.actualizar_carrito, name='actualizar_carrito'),
    path('carrito/eliminar/<int:item_id>/', views.eliminar_del_carrito, name='eliminar_del_carrito'),
    
    # Autenticación
    path('registro/', views.registro, name='registro'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('mis-pedidos/', views.mis_pedidos, name='mis_pedidos'),
    path('mis-descuentos/', views.mis_descuentos, name='mis_descuentos'),  # NUEVA RUTA
    
    # Gestión de Usuarios (Superusuario)
    path('admin-panel/usuarios/', views.lista_usuarios, name='lista_usuarios'),
    path('admin-panel/usuarios/registrar/', views.registrar_usuario, name='registrar_usuario'),
    path('admin-panel/usuarios/editar/<int:usuario_id>/', views.editar_usuario, name='editar_usuario'),
    path('admin-panel/usuarios/eliminar/<int:usuario_id>/', views.eliminar_usuario, name='eliminar_usuario'),
    
    # Panel de Vendedor
    path('vendedor/', views.panel_vendedor, name='panel_vendedor'),
    path('vendedor/productos/', views.vendedor_productos, name='vendedor_productos'),
    path('vendedor/productos/crear/', views.vendedor_crear_producto, name='vendedor_crear_producto'),
    path('vendedor/productos/editar/<int:producto_id>/', views.vendedor_editar_producto, name='vendedor_editar_producto'),
    path('vendedor/productos/eliminar/<int:producto_id>/', views.vendedor_eliminar_producto, name='vendedor_eliminar_producto'),
    path('vendedor/categorias/', views.vendedor_categorias, name='vendedor_categorias'),
    path('vendedor/pedidos/', views.vendedor_ver_pedidos, name='vendedor_ver_pedidos'),
    
    # Panel de Bodeguero
    path('bodeguero/', views.panel_bodeguero, name='panel_bodeguero'),
    path('bodeguero/inventario/', views.bodeguero_inventario, name='bodeguero_inventario'),
    path('bodeguero/inventario/actualizar/<int:producto_id>/', views.bodeguero_actualizar_stock, name='bodeguero_actualizar_stock'),
    path('bodeguero/pedidos/', views.bodeguero_pedidos, name='bodeguero_pedidos'),
    path('bodeguero/pedidos/<int:pedido_id>/', views.bodeguero_detalle_pedido, name='bodeguero_detalle_pedido'),
    path('bodeguero/pedidos/cambiar-estado/<int:pedido_id>/', views.bodeguero_cambiar_estado_pedido, name='bodeguero_cambiar_estado_pedido'),
    path('bodeguero/despachos/', views.bodeguero_despachos, name='bodeguero_despachos'),
    
    # Panel de Admin Financiero
    path('financiero/', views.panel_financiero, name='panel_financiero'),
    path('financiero/ventas/', views.financiero_ventas, name='financiero_ventas'),
    path('financiero/ventas/exportar/', views.financiero_exportar_ventas, name='financiero_exportar_ventas'),
    path('financiero/descuentos/', views.financiero_descuentos, name='financiero_descuentos'),
    path('financiero/descuentos/crear/', views.financiero_crear_descuento, name='financiero_crear_descuento'),
    path('financiero/descuentos/editar/<int:descuento_id>/', views.financiero_editar_descuento, name='financiero_editar_descuento'),
    path('financiero/movimientos/', views.financiero_movimientos, name='financiero_movimientos'),
    
    # Checkout y Pagos
    path('checkout/', views.checkout, name='checkout'),
    path('checkout/procesar/', views.procesar_pago, name='procesar_pago'),
    path('checkout/confirmacion/<int:orden_id>/', views.confirmacion_pago, name='confirmacion_pago'),
]