from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.db.models import Q

class Usuario(AbstractUser):
    ROLES = (
        ('cliente', 'Cliente'),
        ('vendedor', 'Vendedor (Admin de Productos)'),
        ('bodeguero', 'Bodeguero'),
        ('admin_financiero', 'Administrador Financiero'),
        ('admin_general', 'Administrador General'),
    )
    rol = models.CharField(max_length=20, choices=ROLES, default='cliente')
    telefono = models.CharField(max_length=15, blank=True)
    direccion = models.TextField(blank=True)
    
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='tienda_usuarios',
        blank=True,
        verbose_name='groups',
        help_text='The groups this user belongs to.'
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='tienda_usuarios',
        blank=True,
        verbose_name='user permissions',
        help_text='Specific permissions for this user.'
    )
    
    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
    
    def puede_crear_usuarios(self):
        return self.rol == 'admin_general' or self.is_superuser
    
    def puede_gestionar_productos(self):
        return self.rol in ['vendedor', 'admin_general']
    
    def puede_gestionar_despachos(self):
        return self.rol in ['bodeguero', 'admin_general']
    
    def puede_ver_finanzas(self):
        return self.rol in ['admin_financiero', 'admin_general']

class Categoria(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
    
    def __str__(self):
        return self.nombre
    
    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'

class Producto(models.Model):
    nombre = models.CharField(max_length=200)
    descripcion = models.TextField()
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE, related_name='productos')
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(default=0)
    imagen = models.ImageField(upload_to='productos/', blank=True, null=True)
    activo = models.BooleanField(default=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    destacado = models.BooleanField(default=False, help_text="Mostrar en página principal")
    en_oferta = models.BooleanField(default=False, help_text="Marcar como oferta especial")
    
    def __str__(self):
        return self.nombre
    
    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'
        ordering = ['-fecha_creacion']
    
    def get_precio_con_descuento(self, usuario=None):
        """
        Calcula el precio del producto con descuentos activos aplicados.
        Retorna: (precio_final, descuento_aplicado o None)
        """
        from decimal import Decimal
        
        now = timezone.now()
        precio_original = self.precio
        mejor_precio = precio_original
        descuento_aplicado = None
        
        # Buscar descuentos activos
        descuentos_query = Descuento.objects.filter(
            activo=True,
            fecha_inicio__lte=now,
            fecha_fin__gte=now
        )
        
        # Filtrar por usuario si está autenticado
        if usuario and usuario.is_authenticated:
            descuentos_query = descuentos_query.filter(
                Q(usuario_especifico__isnull=True) | 
                Q(usuario_especifico=usuario)
            )
        else:
            descuentos_query = descuentos_query.filter(usuario_especifico__isnull=True)
        
        # Filtrar por productos y categorías
        descuentos = descuentos_query.filter(
            Q(productos=self) | 
            Q(categorias=self.categoria) | 
            (Q(productos__isnull=True) & Q(categorias__isnull=True))
        ).distinct()
        
        # Aplicar el mejor descuento
        for descuento in descuentos:
            precio_con_descuento = descuento.calcular_precio_con_descuento(precio_original)
            if precio_con_descuento < mejor_precio:
                mejor_precio = precio_con_descuento
                descuento_aplicado = descuento
        
        return (mejor_precio, descuento_aplicado)
    
    def get_porcentaje_descuento(self):
        """Retorna el porcentaje de descuento aplicado"""
        from decimal import Decimal
        precio_final, descuento = self.get_precio_con_descuento()
        if descuento and descuento.tipo == 'porcentaje':
            return descuento.valor
        elif descuento and descuento.tipo == 'monto_fijo':
            ahorro = self.precio - precio_final
            return (ahorro / self.precio * Decimal('100')).quantize(Decimal('0.01'))
        return Decimal('0')

class Carrito(models.Model):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Carrito {self.id}"
    
    def get_total(self):
        return sum(item.get_subtotal() for item in self.items.all())

class ItemCarrito(models.Model):
    carrito = models.ForeignKey(Carrito, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField(default=1)
    
    def get_subtotal(self):
        return self.producto.precio * self.cantidad
    
    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre}"

class OrdenPedido(models.Model):
    ESTADOS = (
        ('confirmada', 'Confirmada'),
        ('preparando_envio', 'Preparando Envío'),
        ('entregada', 'Entregada'),
        ('cancelada', 'Cancelada'),
    )
    
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='ordenes')
    fecha_orden = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='confirmada')
    total = models.DecimalField(max_digits=10, decimal_places=2)
    direccion_envio = models.TextField()
    notas = models.TextField(blank=True)
    
    def __str__(self):
        return f"Orden #{self.id} - {self.usuario.username}"
    
    class Meta:
        verbose_name = 'Orden de Pedido'
        verbose_name_plural = 'Órdenes de Pedido'
        ordering = ['-fecha_orden']

class ItemOrden(models.Model):
    orden = models.ForeignKey(OrdenPedido, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    
    def get_subtotal(self):
        return self.precio_unitario * self.cantidad
    
    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre}"

class OrdenCompra(models.Model):
    ESTADOS = (
        ('borrador', 'Borrador'),
        ('enviada', 'Enviada'),
        ('recibida', 'Recibida'),
        ('cancelada', 'Cancelada'),
    )
    
    numero_orden = models.CharField(max_length=50, unique=True)
    proveedor = models.CharField(max_length=200)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_recepcion = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='borrador')
    total = models.DecimalField(max_digits=10, decimal_places=2)
    creado_por = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='ordenes_compra')
    
    def __str__(self):
        return f"OC-{self.numero_orden}"
    
    class Meta:
        verbose_name = 'Orden de Compra'
        verbose_name_plural = 'Órdenes de Compra'

class ItemOrdenCompra(models.Model):
    orden_compra = models.ForeignKey(OrdenCompra, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    
    def get_subtotal(self):
        return self.precio_unitario * self.cantidad

class OrdenDespacho(models.Model):
    ESTADOS = (
        ('pendiente', 'Pendiente'),
        ('en_preparacion', 'En Preparación'),
        ('lista', 'Lista'),
        ('despachada', 'Despachada'),
    )
    
    orden_pedido = models.OneToOneField(OrdenPedido, on_delete=models.CASCADE, related_name='despacho')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_despacho = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    bodeguero = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='despachos')
    observaciones = models.TextField(blank=True)
    
    def __str__(self):
        return f"Despacho #{self.id} - Orden #{self.orden_pedido.id}"
    
    class Meta:
        verbose_name = 'Orden de Despacho'
        verbose_name_plural = 'Órdenes de Despacho'

class MovimientoFinanciero(models.Model):
    TIPOS = (
        ('ingreso', 'Ingreso'),
        ('egreso', 'Egreso'),
    )
    
    tipo = models.CharField(max_length=10, choices=TIPOS)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    concepto = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    fecha = models.DateTimeField(default=timezone.now)
    orden_pedido = models.ForeignKey(OrdenPedido, on_delete=models.SET_NULL, null=True, blank=True)
    orden_compra = models.ForeignKey(OrdenCompra, on_delete=models.SET_NULL, null=True, blank=True)
    registrado_por = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    
    def __str__(self):
        return f"{self.tipo.upper()} - ${self.monto} - {self.concepto}"
    
    class Meta:
        verbose_name = 'Movimiento Financiero'
        verbose_name_plural = 'Movimientos Financieros'
        ordering = ['-fecha']

class Devolucion(models.Model):
    ESTADOS = (
        ('solicitada', 'Solicitada'),
        ('aprobada', 'Aprobada'),
        ('rechazada', 'Rechazada'),
        ('procesada', 'Procesada'),
    )
    
    orden_pedido = models.ForeignKey(OrdenPedido, on_delete=models.CASCADE, related_name='devoluciones')
    fecha_solicitud = models.DateTimeField(auto_now_add=True)
    motivo = models.TextField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='solicitada')
    monto_devolucion = models.DecimalField(max_digits=10, decimal_places=2)
    iva = models.DecimalField(max_digits=5, decimal_places=2, default=15.00, help_text="Porcentaje de IVA")
    observaciones_admin = models.TextField(blank=True, help_text="Observaciones del administrador")
    procesado_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, blank=True, related_name='devoluciones_procesadas')
    fecha_procesamiento = models.DateTimeField(null=True, blank=True)
    
    def get_monto_con_iva(self):
        from decimal import Decimal
        iva_decimal = self.iva / Decimal('100')
        return self.monto_devolucion * (Decimal('1') + iva_decimal)
    
    def __str__(self):
        return f"Devolución #{self.id} - Orden #{self.orden_pedido.id}"
    
    class Meta:
        verbose_name = 'Devolución'
        verbose_name_plural = 'Devoluciones'
        ordering = ['-fecha_solicitud']

class ItemDevolucion(models.Model):
    devolucion = models.ForeignKey(Devolucion, on_delete=models.CASCADE, related_name='items')
    item_orden = models.ForeignKey(ItemOrden, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    
    def __str__(self):
        return f"{self.cantidad}x {self.item_orden.producto.nombre}"

class Descuento(models.Model):
    TIPO_DESCUENTO = (
        ('porcentaje', 'Porcentaje'),
        ('monto_fijo', 'Monto Fijo'),
    )
    
    nombre = models.CharField(max_length=200, help_text="Ej: Descuento Black Friday")
    descripcion = models.TextField(blank=True)
    tipo = models.CharField(max_length=20, choices=TIPO_DESCUENTO, default='porcentaje')
    valor = models.DecimalField(max_digits=10, decimal_places=2, help_text="Porcentaje (15.00) o Monto Fijo (25.00)")
    activo = models.BooleanField(default=True)
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    productos = models.ManyToManyField(Producto, blank=True, related_name='descuentos', 
                                       help_text="Dejar vacío para aplicar a TODOS los productos")
    categorias = models.ManyToManyField(Categoria, blank=True, related_name='descuentos',
                                        help_text="Aplicar a productos de estas categorías")
    creado_por = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='descuentos_creados')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    usuario_especifico = models.ForeignKey(
        Usuario, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='descuentos_personales',
        help_text="Si se asigna un usuario, el descuento solo aplica para él"
    )
    
    def esta_vigente(self):
        now = timezone.now()
        return self.activo and self.fecha_inicio <= now <= self.fecha_fin
    
    def calcular_precio_con_descuento(self, precio_original):
        from decimal import Decimal
        if self.tipo == 'porcentaje':
            descuento_monto = precio_original * (self.valor / Decimal('100'))
            return precio_original - descuento_monto
        else:
            precio_final = precio_original - self.valor
            return precio_final if precio_final > Decimal('0') else Decimal('0')
    
    def __str__(self):
        if self.tipo == 'porcentaje':
            return f"{self.nombre} - {self.valor}% OFF"
        else:
            return f"{self.nombre} - ${self.valor} OFF"
    
    class Meta:
        verbose_name = 'Descuento'
        verbose_name_plural = 'Descuentos'
        ordering = ['-fecha_creacion']
        
class Pago(models.Model):
    ESTADOS_PAGO = (
        ('pendiente', 'Pendiente'),
        ('completado', 'Completado'),
        ('fallido', 'Fallido'),
    )
    
    TIPO_TARJETA = (
        ('visa', 'Visa'),
        ('mastercard', 'Mastercard'),
        ('amex', 'American Express'),
    )
    
    orden_pedido = models.OneToOneField(OrdenPedido, on_delete=models.CASCADE, related_name='pago')
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    estado = models.CharField(max_length=20, choices=ESTADOS_PAGO, default='pendiente')
    
    # Información de la tarjeta (simulada)
    numero_tarjeta = models.CharField(max_length=19, help_text="Últimos 4 dígitos")
    tipo_tarjeta = models.CharField(max_length=20, choices=TIPO_TARJETA, blank=True)
    nombre_titular = models.CharField(max_length=200)
    
    # Timestamps
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_completado = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Pago #{self.id} - Orden #{self.orden_pedido.id} - {self.get_estado_display()}"
    
    class Meta:
        verbose_name = 'Pago'
        verbose_name_plural = 'Pagos'
        ordering = ['-fecha_creacion']