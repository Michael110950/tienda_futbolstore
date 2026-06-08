from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Q
from .models import Producto, Categoria, Carrito, ItemCarrito, OrdenPedido, ItemOrden, Usuario, Descuento, OrdenDespacho, MovimientoFinanciero, Pago
from .forms import RegistroForm, LoginForm
from datetime import timedelta
from django.utils import timezone
from decimal import Decimal
import re

# === PÁGINAS PÚBLICAS ===
def home(request):
    """Página principal con productos destacados"""
    productos_destacados = Producto.objects.filter(activo=True)[:8]
    categorias = Categoria.objects.all()
    
    # Agregar descuentos personalizados
    usuario = request.user if request.user.is_authenticated else None
    productos_con_descuento = []
    for producto in productos_destacados:
        precio_final, descuento = producto.get_precio_con_descuento(usuario)
        productos_con_descuento.append({
            'producto': producto,
            'precio_final': precio_final,
            'descuento': descuento
        })
    
    context = {
        'productos_con_descuento': productos_con_descuento,
        'categorias': categorias,
    }
    return render(request, 'tienda/home.html', context)

def lista_productos(request):
    """Lista de todos los productos con filtros"""
    productos = Producto.objects.filter(activo=True)
    categorias = Categoria.objects.all()
    
    # Filtro por categoría
    categoria_id = request.GET.get('categoria')
    if categoria_id:
        productos = productos.filter(categoria_id=categoria_id)
    
    # Búsqueda
    query = request.GET.get('q')
    if query:
        productos = productos.filter(
            Q(nombre__icontains=query) | 
            Q(descripcion__icontains=query)
        )
    
    # Agregar información de descuentos personalizados
    usuario = request.user if request.user.is_authenticated else None
    productos_con_descuento = []
    for producto in productos:
        precio_final, descuento = producto.get_precio_con_descuento(usuario)
        productos_con_descuento.append({
            'producto': producto,
            'precio_final': precio_final,
            'descuento': descuento
        })
    
    context = {
        'productos_con_descuento': productos_con_descuento,
        'categorias': categorias,
        'categoria_seleccionada': categoria_id,
        'query': query,
    }
    return render(request, 'tienda/productos/lista.html', context)

def detalle_producto(request, pk):
    """Detalle de un producto específico"""
    producto = get_object_or_404(Producto, pk=pk, activo=True)
    usuario = request.user if request.user.is_authenticated else None
    precio_final, descuento = producto.get_precio_con_descuento(usuario)
    
    context = {
        'producto': producto,
        'precio_final': precio_final,
        'descuento': descuento,
    }
    return render(request, 'tienda/productos/detalle.html', context)

# === CARRITO ===
def get_or_create_carrito(request):
    """Obtiene o crea un carrito para el usuario o sesión"""
    if request.user.is_authenticated:
        carrito, created = Carrito.objects.get_or_create(usuario=request.user)
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        carrito, created = Carrito.objects.get_or_create(session_key=session_key)
    return carrito

def ver_carrito(request):
    """Muestra el contenido del carrito"""
    carrito = get_or_create_carrito(request)
    items = carrito.items.all()
    total = carrito.get_total()
    
    context = {
        'carrito': carrito,
        'items': items,
        'total': total,
    }
    return render(request, 'tienda/carrito/ver_carrito.html', context)

def agregar_al_carrito(request, producto_id):
    """Agrega un producto al carrito"""
    producto = get_object_or_404(Producto, pk=producto_id, activo=True)
    carrito = get_or_create_carrito(request)
    
    # Verifica si el producto ya está en el carrito
    item, created = ItemCarrito.objects.get_or_create(
        carrito=carrito,
        producto=producto,
        defaults={'cantidad': 1}
    )
    
    if not created:
        item.cantidad += 1
        item.save()
    
    messages.success(request, f'{producto.nombre} agregado al carrito')
    return redirect('tienda:ver_carrito')

def actualizar_carrito(request, item_id):
    """Actualiza la cantidad de un item en el carrito"""
    if request.method == 'POST':
        item = get_object_or_404(ItemCarrito, pk=item_id)
        cantidad = int(request.POST.get('cantidad', 1))
        
        if cantidad > 0:
            item.cantidad = cantidad
            item.save()
            messages.success(request, 'Carrito actualizado')
        else:
            item.delete()
            messages.success(request, 'Producto eliminado del carrito')
    
    return redirect('tienda:ver_carrito')

def eliminar_del_carrito(request, item_id):
    """Elimina un producto del carrito"""
    item = get_object_or_404(ItemCarrito, pk=item_id)
    item.delete()
    messages.success(request, 'Producto eliminado del carrito')
    return redirect('tienda:ver_carrito')

# === AUTENTICACIÓN ===
def registro(request):
    """Registro de nuevos usuarios"""
    if request.user.is_authenticated:
        return redirect('tienda:home')
    
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.rol = 'cliente'
            user.save()
            
            # CREAR DESCUENTO DE BIENVENIDA PARA NUEVOS CLIENTES
            crear_descuento_bienvenida(user)
            
            login(request, user)
            messages.success(
                request, 
                '¡Registro exitoso! Bienvenido. 🎉 Has recibido un 10% de descuento válido por 30 días en todos los productos.'
            )
            return redirect('tienda:home')
    else:
        form = RegistroForm()
    
    return render(request, 'tienda/usuarios/registro.html', {'form': form})

def crear_descuento_bienvenida(usuario):
    """Crea un descuento de bienvenida para nuevos usuarios"""
    # Crear descuento válido por 30 días
    Descuento.objects.create(
        nombre=f"🎁 Bienvenida {usuario.username}",
        descripcion="Descuento especial de bienvenida para nuevos clientes",
        tipo='porcentaje',
        valor=10.00,  # 10% de descuento
        activo=True,
        fecha_inicio=timezone.now(),
        fecha_fin=timezone.now() + timedelta(days=30),
        usuario_especifico=usuario,
        creado_por=usuario
    )

def login_view(request):
    """Login de usuarios"""
    if request.user.is_authenticated:
        return redirect('tienda:home')
    
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                login(request, user)
                
                # Verificar si tiene descuentos personales activos
                descuentos_activos = Descuento.objects.filter(
                    usuario_especifico=user,
                    activo=True,
                    fecha_inicio__lte=timezone.now(),
                    fecha_fin__gte=timezone.now()
                ).count()
                
                if descuentos_activos > 0:
                    messages.success(request, f'¡Bienvenido {user.username}! Tienes {descuentos_activos} descuento(s) activo(s). 🎁')
                else:
                    messages.success(request, f'¡Bienvenido {user.username}!')
                
                return redirect('tienda:home')
            else:
                messages.error(request, 'Usuario o contraseña incorrectos')
    else:
        form = LoginForm()
    
    return render(request, 'tienda/usuarios/login.html', {'form': form})

def logout_view(request):
    """Logout de usuarios"""
    logout(request)
    messages.success(request, 'Sesión cerrada correctamente')
    return redirect('tienda:home')

@login_required
def mis_pedidos(request):
    """Muestra los pedidos del usuario"""
    ordenes = OrdenPedido.objects.filter(usuario=request.user).order_by('-fecha_orden')
    return render(request, 'tienda/usuarios/mis_pedidos.html', {'ordenes': ordenes})

@login_required
def mis_descuentos(request):
    """Muestra los descuentos personales del usuario"""
    descuentos = Descuento.objects.filter(
        usuario_especifico=request.user
    ).order_by('-fecha_creacion')
    
    # Separar activos y expirados
    descuentos_activos = descuentos.filter(
        activo=True,
        fecha_inicio__lte=timezone.now(),
        fecha_fin__gte=timezone.now()
    )
    
    descuentos_expirados = descuentos.exclude(
        id__in=descuentos_activos.values_list('id', flat=True)
    )
    
    context = {
        'descuentos_activos': descuentos_activos,
        'descuentos_expirados': descuentos_expirados,
    }
    return render(request, 'tienda/usuarios/mis_descuentos.html', context)

# === DECORADORES DE PERMISOS ===
def es_superusuario(user):
    """Decorador para verificar si es superusuario"""
    return user.is_superuser

def es_vendedor_o_admin(user):
    """Verifica si el usuario es vendedor o admin general"""
    return user.is_authenticated and (user.rol in ['vendedor', 'admin_general'] or user.is_superuser)

def es_bodeguero_o_admin(user):
    """Verifica si el usuario es bodeguero o admin general"""
    return user.is_authenticated and (user.rol in ['bodeguero', 'admin_general'] or user.is_superuser)

def es_admin_financiero_o_admin(user):
    """Verifica si el usuario es admin financiero o admin general"""
    return user.is_authenticated and (user.rol in ['admin_financiero', 'admin_general'] or user.is_superuser)

# === GESTIÓN DE USUARIOS (SUPERUSUARIO) ===
@login_required
@user_passes_test(es_superusuario)
def lista_usuarios(request):
    """Vista para listar todos los usuarios (solo superusuario)"""
    usuarios = Usuario.objects.all().order_by('-date_joined')
    
    # Calcular estadísticas por rol
    stats = {
        'clientes': usuarios.filter(rol='cliente').count(),
        'vendedores': usuarios.filter(rol='vendedor').count(),
        'bodegueros': usuarios.filter(rol='bodeguero').count(),
        'admin_financiero': usuarios.filter(rol='admin_financiero').count(),
        'admin_general': usuarios.filter(rol='admin_general').count(),
    }
    
    context = {
        'usuarios': usuarios,
        'stats': stats,
    }
    return render(request, 'tienda/admin/lista_usuarios.html', context)

@login_required
@user_passes_test(es_superusuario)
def registrar_usuario(request):
    """Vista para que el superusuario registre nuevos usuarios"""
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            usuario = form.save(commit=False)
            # Obtener el rol del formulario POST
            rol = request.POST.get('rol', 'cliente')
            usuario.rol = rol
            usuario.save()
            
            # Si es cliente, crear descuento de bienvenida
            if rol == 'cliente':
                crear_descuento_bienvenida(usuario)
            
            messages.success(request, f'Usuario {usuario.username} creado exitosamente con rol {usuario.get_rol_display()}')
            return redirect('tienda:lista_usuarios')
    else:
        form = RegistroForm()
    
    return render(request, 'tienda/admin/registrar_usuario.html', {'form': form})

@login_required
@user_passes_test(es_superusuario)
def editar_usuario(request, usuario_id):
    """Vista para editar usuarios existentes"""
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    if request.method == 'POST':
        usuario.first_name = request.POST.get('first_name')
        usuario.last_name = request.POST.get('last_name')
        usuario.email = request.POST.get('email')
        usuario.telefono = request.POST.get('telefono')
        usuario.direccion = request.POST.get('direccion')
        usuario.rol = request.POST.get('rol')
        usuario.is_active = request.POST.get('is_active') == 'on'
        usuario.save()
        
        messages.success(request, f'Usuario {usuario.username} actualizado exitosamente')
        return redirect('tienda:lista_usuarios')
    
    return render(request, 'tienda/admin/editar_usuario.html', {'usuario': usuario})

@login_required
@user_passes_test(es_superusuario)
def eliminar_usuario(request, usuario_id):
    """Vista para eliminar/desactivar usuarios"""
    usuario = get_object_or_404(Usuario, id=usuario_id)
    
    if request.method == 'POST':
        # No eliminar, solo desactivar
        usuario.is_active = False
        usuario.save()
        messages.success(request, f'Usuario {usuario.username} desactivado exitosamente')
        return redirect('tienda:lista_usuarios')
    
    # Redirigir si no es POST
    return redirect('tienda:lista_usuarios')

# === PANEL DE VENDEDOR ===
@login_required
@user_passes_test(es_vendedor_o_admin)
def panel_vendedor(request):
    """Dashboard principal del vendedor"""
    productos = Producto.objects.all()
    categorias = Categoria.objects.all()
    
    stats = {
        'total_productos': productos.count(),
        'productos_activos': productos.filter(activo=True).count(),
        'productos_destacados': productos.filter(destacado=True).count(),
        'productos_sin_stock': productos.filter(stock=0).count(),
        'total_categorias': categorias.count(),
    }
    
    # Productos recientes
    productos_recientes = productos.order_by('-fecha_creacion')[:5]
    
    # Productos con bajo stock
    productos_bajo_stock = productos.filter(stock__lte=10, stock__gt=0).order_by('stock')[:5]
    
    context = {
        'stats': stats,
        'productos_recientes': productos_recientes,
        'productos_bajo_stock': productos_bajo_stock,
    }
    return render(request, 'tienda/vendedor/dashboard.html', context)

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_productos(request):
    """Lista de productos para gestión del vendedor"""
    productos = Producto.objects.all().select_related('categoria')
    
    # Filtros
    categoria_id = request.GET.get('categoria')
    if categoria_id:
        productos = productos.filter(categoria_id=categoria_id)
    
    estado = request.GET.get('estado')
    if estado == 'activos':
        productos = productos.filter(activo=True)
    elif estado == 'inactivos':
        productos = productos.filter(activo=False)
    elif estado == 'destacados':
        productos = productos.filter(destacado=True)
    elif estado == 'ofertas':
        productos = productos.filter(en_oferta=True)
    
    busqueda = request.GET.get('q')
    if busqueda:
        productos = productos.filter(
            Q(nombre__icontains=busqueda) | 
            Q(descripcion__icontains=busqueda)
        )
    
    categorias = Categoria.objects.all()
    
    context = {
        'productos': productos,
        'categorias': categorias,
        'categoria_seleccionada': categoria_id,
        'estado_seleccionado': estado,
        'busqueda': busqueda,
    }
    return render(request, 'tienda/vendedor/productos.html', context)

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_crear_producto(request):
    """Crear nuevo producto"""
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        categoria_id = request.POST.get('categoria')
        precio = request.POST.get('precio')
        stock = request.POST.get('stock')
        activo = request.POST.get('activo') == 'on'
        destacado = request.POST.get('destacado') == 'on'
        en_oferta = request.POST.get('en_oferta') == 'on'
        imagen = request.FILES.get('imagen')
        
        producto = Producto.objects.create(
            nombre=nombre,
            descripcion=descripcion,
            categoria_id=categoria_id,
            precio=precio,
            stock=stock,
            activo=activo,
            destacado=destacado,
            en_oferta=en_oferta,
            imagen=imagen
        )
        
        messages.success(request, f'Producto "{producto.nombre}" creado exitosamente')
        return redirect('tienda:vendedor_productos')
    
    categorias = Categoria.objects.all()
    return render(request, 'tienda/vendedor/crear_producto.html', {'categorias': categorias})

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_editar_producto(request, producto_id):
    """Editar producto existente"""
    producto = get_object_or_404(Producto, id=producto_id)
    
    if request.method == 'POST':
        producto.nombre = request.POST.get('nombre')
        producto.descripcion = request.POST.get('descripcion')
        producto.categoria_id = request.POST.get('categoria')
        producto.precio = request.POST.get('precio')
        producto.stock = request.POST.get('stock')
        producto.activo = request.POST.get('activo') == 'on'
        producto.destacado = request.POST.get('destacado') == 'on'
        producto.en_oferta = request.POST.get('en_oferta') == 'on'
        
        if request.FILES.get('imagen'):
            producto.imagen = request.FILES.get('imagen')
        
        producto.save()
        
        messages.success(request, f'Producto "{producto.nombre}" actualizado exitosamente')
        return redirect('tienda:vendedor_productos')
    
    categorias = Categoria.objects.all()
    context = {
        'producto': producto,
        'categorias': categorias,
    }
    return render(request, 'tienda/vendedor/editar_producto.html', context)

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_eliminar_producto(request, producto_id):
    """Eliminar/desactivar producto"""
    producto = get_object_or_404(Producto, id=producto_id)
    
    if request.method == 'POST':
        # No eliminar, solo desactivar
        producto.activo = False
        producto.save()
        messages.success(request, f'Producto "{producto.nombre}" desactivado exitosamente')
        return redirect('tienda:vendedor_productos')
    
    return redirect('tienda:vendedor_productos')

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_categorias(request):
    """Gestión de categorías"""
    categorias = Categoria.objects.all()
    
    # Crear categoría
    if request.method == 'POST' and 'crear' in request.POST:
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        Categoria.objects.create(nombre=nombre, descripcion=descripcion)
        messages.success(request, f'Categoría "{nombre}" creada exitosamente')
        return redirect('tienda:vendedor_categorias')
    
    # Editar categoría
    if request.method == 'POST' and 'editar' in request.POST:
        categoria_id = request.POST.get('categoria_id')
        categoria = get_object_or_404(Categoria, id=categoria_id)
        categoria.nombre = request.POST.get('nombre')
        categoria.descripcion = request.POST.get('descripcion')
        categoria.save()
        messages.success(request, f'Categoría "{categoria.nombre}" actualizada')
        return redirect('tienda:vendedor_categorias')
    
    context = {'categorias': categorias}
    return render(request, 'tienda/vendedor/categorias.html', context)

@login_required
@user_passes_test(es_vendedor_o_admin)
def vendedor_ver_pedidos(request):
    """Ver pedidos (solo lectura)"""
    pedidos = OrdenPedido.objects.all().select_related('usuario').order_by('-fecha_orden')
    
    # Filtros
    estado = request.GET.get('estado')
    if estado:
        pedidos = pedidos.filter(estado=estado)
    
    context = {
        'pedidos': pedidos,
        'estado_seleccionado': estado,
    }
    return render(request, 'tienda/vendedor/pedidos.html', context)

# === PANEL DE BODEGUERO ===
@login_required
@user_passes_test(es_bodeguero_o_admin)
def panel_bodeguero(request):
    """Dashboard principal del bodeguero"""
    productos = Producto.objects.all()
    pedidos_pendientes = OrdenPedido.objects.filter(estado='confirmada')
    despachos_pendientes = OrdenDespacho.objects.filter(estado__in=['pendiente', 'en_preparacion'])
    
    stats = {
        'total_productos': productos.count(),
        'productos_sin_stock': productos.filter(stock=0).count(),
        'productos_bajo_stock': productos.filter(stock__lte=10, stock__gt=0).count(),
        'pedidos_pendientes': pedidos_pendientes.count(),
        'despachos_pendientes': despachos_pendientes.count(),
    }
    
    # Productos críticos (sin stock o bajo stock)
    productos_criticos = productos.filter(stock__lte=10).order_by('stock')[:10]
    
    # Pedidos recientes pendientes
    pedidos_recientes = pedidos_pendientes.order_by('-fecha_orden')[:5]
    
    context = {
        'stats': stats,
        'productos_criticos': productos_criticos,
        'pedidos_recientes': pedidos_recientes,
    }
    return render(request, 'tienda/bodeguero/dashboard.html', context)

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_inventario(request):
    """Gestión de inventario y stock"""
    productos = Producto.objects.all().select_related('categoria')
    
    # Filtros
    categoria_id = request.GET.get('categoria')
    if categoria_id:
        productos = productos.filter(categoria_id=categoria_id)
    
    estado_stock = request.GET.get('stock')
    if estado_stock == 'agotado':
        productos = productos.filter(stock=0)
    elif estado_stock == 'bajo':
        productos = productos.filter(stock__lte=10, stock__gt=0)
    elif estado_stock == 'disponible':
        productos = productos.filter(stock__gt=10)
    
    busqueda = request.GET.get('q')
    if busqueda:
        productos = productos.filter(
            Q(nombre__icontains=busqueda) | 
            Q(id__icontains=busqueda)
        )
    
    categorias = Categoria.objects.all()
    
    context = {
        'productos': productos,
        'categorias': categorias,
        'categoria_seleccionada': categoria_id,
        'estado_stock_seleccionado': estado_stock,
        'busqueda': busqueda,
    }
    return render(request, 'tienda/bodeguero/inventario.html', context)

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_actualizar_stock(request, producto_id):
    """Actualizar stock de un producto"""
    producto = get_object_or_404(Producto, id=producto_id)
    
    if request.method == 'POST':
        accion = request.POST.get('accion')
        cantidad = int(request.POST.get('cantidad', 0))
        
        if accion == 'agregar':
            producto.stock += cantidad
            messages.success(request, f'Stock actualizado: +{cantidad} unidades de {producto.nombre}')
        elif accion == 'restar':
            if producto.stock >= cantidad:
                producto.stock -= cantidad
                messages.success(request, f'Stock actualizado: -{cantidad} unidades de {producto.nombre}')
            else:
                messages.error(request, 'No hay suficiente stock para restar')
        elif accion == 'establecer':
            producto.stock = cantidad
            messages.success(request, f'Stock establecido en {cantidad} unidades para {producto.nombre}')
        
        # Marcar como agotado/disponible automáticamente
        if producto.stock == 0:
            producto.activo = False
            messages.warning(request, f'{producto.nombre} marcado como agotado (inactivo)')
        elif not producto.activo and producto.stock > 0:
            producto.activo = True
            messages.success(request, f'{producto.nombre} marcado como disponible')
        
        producto.save()
        return redirect('tienda:bodeguero_inventario')
    
    return redirect('tienda:bodeguero_inventario')

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_pedidos(request):
    """Ver y gestionar pedidos pendientes"""
    pedidos = OrdenPedido.objects.all().select_related('usuario').order_by('-fecha_orden')
    
    # Filtros
    estado = request.GET.get('estado')
    if estado:
        pedidos = pedidos.filter(estado=estado)
    else:
        # Por defecto mostrar solo confirmadas y preparando envío
        pedidos = pedidos.filter(estado__in=['confirmada', 'preparando_envio'])
    
    context = {
        'pedidos': pedidos,
        'estado_seleccionado': estado,
    }
    return render(request, 'tienda/bodeguero/pedidos.html', context)

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_cambiar_estado_pedido(request, pedido_id):
    """Cambiar estado de un pedido"""
    pedido = get_object_or_404(OrdenPedido, id=pedido_id)
    
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        notas = request.POST.get('notas', '')
        
        # Validar transiciones permitidas
        if pedido.estado == 'confirmada' and nuevo_estado == 'preparando_envio':
            pedido.estado = nuevo_estado
            
            # Crear o actualizar orden de despacho
            despacho, created = OrdenDespacho.objects.get_or_create(
                orden_pedido=pedido,
                defaults={
                    'bodeguero': request.user,
                    'estado': 'en_preparacion',
                    'observaciones': notas
                }
            )
            if not created:
                despacho.estado = 'en_preparacion'
                despacho.observaciones = notas
                despacho.save()
            
            pedido.save()
            messages.success(request, f'Pedido #{pedido.id} marcado como "Preparando Envío"')
            
        elif pedido.estado == 'preparando_envio' and nuevo_estado == 'entregada':
            pedido.estado = nuevo_estado
            
            # Actualizar despacho
            if hasattr(pedido, 'despacho'):
                pedido.despacho.estado = 'despachada'
                pedido.despacho.fecha_despacho = timezone.now()
                pedido.despacho.save()
            
            pedido.save()
            messages.success(request, f'Pedido #{pedido.id} marcado como "Entregada"')
        else:
            messages.error(request, 'Transición de estado no permitida')
        
        return redirect('tienda:bodeguero_pedidos')
    
    return redirect('tienda:bodeguero_pedidos')

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_detalle_pedido(request, pedido_id):
    """Ver detalle completo de un pedido"""
    pedido = get_object_or_404(OrdenPedido, id=pedido_id)
    
    context = {
        'pedido': pedido,
    }
    return render(request, 'tienda/bodeguero/detalle_pedido.html', context)

@login_required
@user_passes_test(es_bodeguero_o_admin)
def bodeguero_despachos(request):
    """Gestionar órdenes de despacho"""
    despachos = OrdenDespacho.objects.all().select_related('orden_pedido', 'bodeguero').order_by('-fecha_creacion')
    
    # Filtros
    estado = request.GET.get('estado')
    if estado:
        despachos = despachos.filter(estado=estado)

    context = {
        'despachos': despachos,
        'estado_seleccionado': estado,
    }
    return render(request, 'tienda/bodeguero/despachos.html', context)

# === PANEL DE ADMIN FINANCIERO ===
@login_required
@user_passes_test(es_admin_financiero_o_admin)
def panel_financiero(request):
    """Dashboard principal del admin financiero"""
    from django.db.models import Sum, Count
    from datetime import datetime, timedelta
    
    # Fechas para filtros
    hoy = timezone.now().date()
    inicio_mes = hoy.replace(day=1)
    fin_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    
    # Estadísticas generales
    ordenes_mes = OrdenPedido.objects.filter(fecha_orden__month=hoy.month, fecha_orden__year=hoy.year)
    
    stats = {
        'ventas_hoy': OrdenPedido.objects.filter(
            fecha_orden__date=hoy, 
            estado__in=['confirmada', 'preparando_envio', 'entregada']
        ).aggregate(total=Sum('total'))['total'] or 0,
        
        'ventas_mes': ordenes_mes.filter(
            estado__in=['confirmada', 'preparando_envio', 'entregada']
        ).aggregate(total=Sum('total'))['total'] or 0,
        
        'pedidos_mes': ordenes_mes.filter(
            estado__in=['confirmada', 'preparando_envio', 'entregada']
        ).count(),
        
        'ticket_promedio': (ordenes_mes.filter(
            estado__in=['confirmada', 'preparando_envio', 'entregada']
        ).aggregate(total=Sum('total'))['total'] or 0) / max(ordenes_mes.count(), 1),
        
        'descuentos_activos': Descuento.objects.filter(
            activo=True,
            fecha_inicio__lte=timezone.now(),
            fecha_fin__gte=timezone.now()
        ).count(),
    }
    
    # Ventas por día (últimos 7 días)
    ventas_diarias = []
    for i in range(6, -1, -1):
        fecha = hoy - timedelta(days=i)
        total = OrdenPedido.objects.filter(
            fecha_orden__date=fecha,
            estado__in=['confirmada', 'preparando_envio', 'entregada']
        ).aggregate(total=Sum('total'))['total'] or 0
        ventas_diarias.append({
            'fecha': fecha.strftime('%d/%m'),
            'total': float(total)
        })
    
    # Pedidos recientes
    pedidos_recientes = OrdenPedido.objects.filter(
        estado__in=['confirmada', 'preparando_envio', 'entregada']
    ).select_related('usuario').order_by('-fecha_orden')[:5]
    
    context = {
        'stats': stats,
        'ventas_diarias': ventas_diarias,
        'pedidos_recientes': pedidos_recientes,
    }
    return render(request, 'tienda/financiero/dashboard.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_ventas(request):
    """Reporte detallado de ventas"""
    from django.db.models import Sum, Count, Avg
    
    # Filtros de fecha
    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')
    
    ordenes = OrdenPedido.objects.filter(
        estado__in=['confirmada', 'preparando_envio', 'entregada']
    ).select_related('usuario')
    
    if fecha_desde:
        ordenes = ordenes.filter(fecha_orden__date__gte=fecha_desde)
    if fecha_hasta:
        ordenes = ordenes.filter(fecha_orden__date__lte=fecha_hasta)
    
    # Estadísticas del período
    stats_periodo = {
        'total_ventas': ordenes.aggregate(total=Sum('total'))['total'] or 0,
        'total_pedidos': ordenes.count(),
        'ticket_promedio': ordenes.aggregate(avg=Avg('total'))['avg'] or 0,
    }
    
    context = {
        'ordenes': ordenes.order_by('-fecha_orden'),
        'stats_periodo': stats_periodo,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
    }
    return render(request, 'tienda/financiero/ventas.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_descuentos(request):
    """Gestión de cupones y descuentos"""
    descuentos = Descuento.objects.all().order_by('-fecha_creacion')
    
    # Separar por estado
    descuentos_activos = descuentos.filter(
        activo=True,
        fecha_inicio__lte=timezone.now(),
        fecha_fin__gte=timezone.now()
    )
    
    descuentos_programados = descuentos.filter(
        activo=True,
        fecha_inicio__gt=timezone.now()
    )
    
    descuentos_expirados = descuentos.exclude(
        id__in=list(descuentos_activos.values_list('id', flat=True)) + 
        list(descuentos_programados.values_list('id', flat=True))
    )
    
    context = {
        'descuentos_activos': descuentos_activos,
        'descuentos_programados': descuentos_programados,
        'descuentos_expirados': descuentos_expirados,
    }
    return render(request, 'tienda/financiero/descuentos.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_crear_descuento(request):
    """Crear nuevo cupón de descuento"""
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        tipo = request.POST.get('tipo')
        valor = request.POST.get('valor')
        fecha_inicio = request.POST.get('fecha_inicio')
        fecha_fin = request.POST.get('fecha_fin')
        categorias_ids = request.POST.getlist('categorias')
        productos_ids = request.POST.getlist('productos')
        
        descuento = Descuento.objects.create(
            nombre=nombre,
            descripcion=descripcion,
            tipo=tipo,
            valor=valor,
            activo=True,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            creado_por=request.user
        )
        
        if categorias_ids:
            descuento.categorias.set(categorias_ids)
        if productos_ids:
            descuento.productos.set(productos_ids)
        
        messages.success(request, f'Descuento "{descuento.nombre}" creado exitosamente')
        return redirect('tienda:financiero_descuentos')
    
    categorias = Categoria.objects.all()
    productos = Producto.objects.filter(activo=True)
    
    context = {
        'categorias': categorias,
        'productos': productos,
    }
    return render(request, 'tienda/financiero/crear_descuento.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_editar_descuento(request, descuento_id):
    """Editar descuento existente"""
    descuento = get_object_or_404(Descuento, id=descuento_id)
    
    if request.method == 'POST':
        descuento.nombre = request.POST.get('nombre')
        descuento.descripcion = request.POST.get('descripcion')
        descuento.tipo = request.POST.get('tipo')
        descuento.valor = request.POST.get('valor')
        descuento.fecha_inicio = request.POST.get('fecha_inicio')
        descuento.fecha_fin = request.POST.get('fecha_fin')
        descuento.activo = request.POST.get('activo') == 'on'
        
        categorias_ids = request.POST.getlist('categorias')
        productos_ids = request.POST.getlist('productos')
        
        descuento.categorias.set(categorias_ids if categorias_ids else [])
        descuento.productos.set(productos_ids if productos_ids else [])
        
        descuento.save()
        
        messages.success(request, f'Descuento "{descuento.nombre}" actualizado exitosamente')
        return redirect('tienda:financiero_descuentos')
    
    categorias = Categoria.objects.all()
    productos = Producto.objects.filter(activo=True)
    
    context = {
        'descuento': descuento,
        'categorias': categorias,
        'productos': productos,
    }
    return render(request, 'tienda/financiero/editar_descuento.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_movimientos(request):
    """Ver movimientos financieros"""
    movimientos = MovimientoFinanciero.objects.all().select_related(
        'registrado_por', 'orden_pedido', 'orden_compra'
    ).order_by('-fecha')
    
    # Filtros
    tipo = request.GET.get('tipo')
    if tipo:
        movimientos = movimientos.filter(tipo=tipo)
    
    fecha_desde = request.GET.get('desde')
    if fecha_desde:
        movimientos = movimientos.filter(fecha__date__gte=fecha_desde)
    
    fecha_hasta = request.GET.get('hasta')
    if fecha_hasta:
        movimientos = movimientos.filter(fecha__date__lte=fecha_hasta)
    
    # Calcular totales
    from django.db.models import Sum
    ingresos = movimientos.filter(tipo='ingreso').aggregate(total=Sum('monto'))['total'] or 0
    egresos = movimientos.filter(tipo='egreso').aggregate(total=Sum('monto'))['total'] or 0
    balance = ingresos - egresos
    
    context = {
        'movimientos': movimientos,
        'ingresos': ingresos,
        'egresos': egresos,
        'balance': balance,
        'tipo_seleccionado': tipo,
        'fecha_desde': fecha_desde,
        'fecha_hasta': fecha_hasta,
    }
    return render(request, 'tienda/financiero/movimientos.html', context)

@login_required
@user_passes_test(es_admin_financiero_o_admin)
def financiero_exportar_ventas(request):
    """Exportar reporte de ventas a CSV"""
    import csv
    from django.http import HttpResponse
    
    # Filtros
    fecha_desde = request.GET.get('desde')
    fecha_hasta = request.GET.get('hasta')
    
    ordenes = OrdenPedido.objects.filter(
        estado__in=['confirmada', 'preparando_envio', 'entregada']
    ).select_related('usuario')
    
    if fecha_desde:
        ordenes = ordenes.filter(fecha_orden__date__gte=fecha_desde)
    if fecha_hasta:
        ordenes = ordenes.filter(fecha_orden__date__lte=fecha_hasta)
    
    # Crear respuesta CSV
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="ventas_{timezone.now().strftime("%Y%m%d")}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['ID Orden', 'Fecha', 'Cliente', 'Email', 'Total', 'Estado'])
    
    for orden in ordenes:
        writer.writerow([
            orden.id,
            orden.fecha_orden.strftime('%Y-%m-%d %H:%M'),
            orden.usuario.username,
            orden.usuario.email,
            orden.total,
            orden.get_estado_display()
        ])
    
    return response

@login_required
def checkout(request):
    """Vista del checkout - paso previo al pago"""
    carrito = get_or_create_carrito(request)
    items = carrito.items.all()
    
    if not items:
        messages.warning(request, 'Tu carrito está vacío')
        return redirect('tienda:ver_carrito')
    
    # Calcular totales
    subtotal = carrito.get_total()
    iva = subtotal * Decimal('0.15')
    total = subtotal + iva
    
    context = {
        'carrito': carrito,
        'items': items,
        'subtotal': subtotal,
        'iva': iva,
        'total': total,
    }
    return render(request, 'tienda/checkout/checkout.html', context)

def validar_numero_tarjeta(numero):
    """Validación SIMPLE para simulador - solo verifica formato básico"""
    # Eliminar espacios y guiones
    numero = numero.replace(' ', '').replace('-', '')
    
    # Debe tener entre 13 y 19 dígitos
    if not numero.isdigit() or len(numero) < 13 or len(numero) > 19:
        return False, None
    
    # Detectar tipo de tarjeta por los primeros dígitos
    if numero.startswith('4'):
        tipo = 'visa'
    elif numero.startswith(('51', '52', '53', '54', '55', '2')):
        tipo = 'mastercard'
    elif numero.startswith(('34', '37')):
        tipo = 'amex'
    else:
        tipo = 'visa'  # Por defecto
    
    # Para simulador: SIEMPRE retorna True
    return True, tipo

@login_required
def procesar_pago(request):
    """Procesar el pago simulado"""
    if request.method != 'POST':
        return redirect('tienda:checkout')
    
    carrito = get_or_create_carrito(request)
    items = carrito.items.all()
    
    if not items:
        messages.error(request, 'Tu carrito está vacío')
        return redirect('tienda:ver_carrito')
    
    # Obtener datos del formulario
    direccion_envio = request.POST.get('direccion_envio')
    telefono = request.POST.get('telefono')
    notas = request.POST.get('notas', '')
    
    # Datos de la tarjeta
    numero_tarjeta = request.POST.get('numero_tarjeta')
    nombre_titular = request.POST.get('nombre_titular')
    fecha_expiracion = request.POST.get('fecha_expiracion')
    cvv = request.POST.get('cvv')
    
    # Validaciones
    if not all([direccion_envio, telefono, numero_tarjeta, nombre_titular, fecha_expiracion, cvv]):
        messages.error(request, 'Por favor completa todos los campos obligatorios')
        return redirect('tienda:checkout')
    
    # Validar número de tarjeta
    valida, tipo_tarjeta = validar_numero_tarjeta(numero_tarjeta)
    if not valida:
        messages.error(request, 'Número de tarjeta inválido. Por favor verifica e intenta nuevamente.')
        return redirect('tienda:checkout')
    
    # Validar CVV (3 o 4 dígitos)
    if not cvv.isdigit() or len(cvv) not in [3, 4]:
        messages.error(request, 'CVV inválido')
        return redirect('tienda:checkout')
    
    # Validar fecha de expiración (formato MM/YY)
    try:
        mes, año = fecha_expiracion.split('/')
        mes, año = int(mes), int(año)
        
        if mes < 1 or mes > 12:
            raise ValueError()
        
        # Verificar que no esté vencida
        año_completo = 2000 + año if año < 100 else año
        from datetime import datetime
        fecha_exp = datetime(año_completo, mes, 1)
        if fecha_exp < datetime.now():
            messages.error(request, 'La tarjeta está vencida')
            return redirect('tienda:checkout')
            
    except (ValueError, AttributeError):
        messages.error(request, 'Fecha de expiración inválida. Formato: MM/YY')
        return redirect('tienda:checkout')
    
    # Calcular total
    subtotal = carrito.get_total()
    iva = subtotal * Decimal('0.15')
    total = subtotal + iva
    
    try:
        # Crear la orden de pedido
        orden = OrdenPedido.objects.create(
            usuario=request.user,
            total=total,
            direccion_envio=f"{direccion_envio}\nTeléfono: {telefono}",
            notas=notas,
            estado='confirmada'
        )
        
        # Crear los items de la orden
        for item in items:
            ItemOrden.objects.create(
                orden=orden,
                producto=item.producto,
                cantidad=item.cantidad,
                precio_unitario=item.producto.precio
            )
            
            # Reducir stock
            item.producto.stock -= item.cantidad
            item.producto.save()
        
        # Guardar solo los últimos 4 dígitos de la tarjeta
        numero_limpio = numero_tarjeta.replace(' ', '').replace('-', '')
        ultimos_4 = '**** **** **** ' + numero_limpio[-4:]
        
        # Crear registro de pago
        pago = Pago.objects.create(
            orden_pedido=orden,
            monto=total,
            estado='completado',
            numero_tarjeta=ultimos_4,
            tipo_tarjeta=tipo_tarjeta,
            nombre_titular=nombre_titular,
            fecha_completado=timezone.now()
        )
        
        # Crear movimiento financiero
        MovimientoFinanciero.objects.create(
            tipo='ingreso',
            monto=total,
            concepto=f'Pago de Orden #{orden.id}',
            descripcion=f'Pago con tarjeta {tipo_tarjeta} terminada en {numero_limpio[-4:]}',
            orden_pedido=orden,
            registrado_por=request.user
        )
        
        # Limpiar el carrito
        carrito.items.all().delete()
        
        messages.success(request, f'¡Pago procesado exitosamente! Número de orden: #{orden.id}')
        return redirect('tienda:confirmacion_pago', orden_id=orden.id)
        
    except Exception as e:
        messages.error(request, f'Error al procesar el pago: {str(e)}')
        return redirect('tienda:checkout')

@login_required
def confirmacion_pago(request, orden_id):
    """Página de confirmación después del pago"""
    orden = get_object_or_404(OrdenPedido, id=orden_id, usuario=request.user)
    
    context = {
        'orden': orden,
    }
    return render(request, 'tienda/checkout/confirmacion.html', context)