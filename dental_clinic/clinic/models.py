from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.core.exceptions import ValidationError
from datetime import datetime, timedelta

class ClinicSetting(models.Model):
    """Configuración de identidad de la clínica (Marca blanca)"""
    name = models.CharField(max_length=100, verbose_name="Nombre de la Clínica")
    logo = models.ImageField(upload_to='clinic_logo/', blank=True, null=True, verbose_name="Logo de la Clínica")
    address = models.TextField(verbose_name="Dirección")
    phone = models.CharField(max_length=20, verbose_name="Teléfono de contacto")
    email = models.EmailField(verbose_name="Correo de la clínica")
    tax_number = models.CharField(max_length=50, blank=True, verbose_name="NIT / Identificación Fiscal")
    invoice_footer = models.TextField(blank=True, verbose_name="Pie de página de facturas")
    
    # Nuevos campos financieros Pro
    tax_name = models.CharField(max_length=10, default="IVA", verbose_name="Nombre del Impuesto (ej. IVA, IGV)")
    tax_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name="Porcentaje de Impuesto (%)")
    currency_symbol = models.CharField(max_length=5, default="$", verbose_name="Símbolo de Moneda")
    currency_code = models.CharField(max_length=3, default="USD", verbose_name="Código de Moneda (ej. USD, MXN, PEN)")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Configuración de la Clínica"
        verbose_name_plural = "Configuración de la Clínica"


class Patient(models.Model):
    """Modelo para almacenar datos del paciente"""
    first_name = models.CharField(max_length=50, verbose_name="Nombre")
    last_name = models.CharField(max_length=50, verbose_name="Apellidos")
    email = models.EmailField(blank=True, null=True, verbose_name="Correo electrónico")
    phone = models.CharField(max_length=20, verbose_name="Teléfono")
    address = models.TextField(blank=True, verbose_name="Dirección")
    birth_date = models.DateField(verbose_name="Fecha de nacimiento", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def total_debt(self):
        """Calcula el saldo pendiente total del paciente basado en sus facturas"""
        invoices = self.invoices.exclude(status__in=['cancelled', 'paid'])
        return sum(inv.balance() for inv in invoices)

    class Meta:
        verbose_name = "Paciente"
        verbose_name_plural = "Pacientes"
        ordering = ['last_name', 'first_name']


class Treatment(models.Model):
    """Catálogo de tratamientos dentales"""
    name = models.CharField(max_length=100, verbose_name="Nombre del tratamiento")
    description = models.TextField(blank=True, verbose_name="Descripción")
    default_price = models.DecimalField(
        max_digits=10, decimal_places=2, 
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name="Precio por defecto"
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Tratamiento"
        verbose_name_plural = "Tratamientos"


class Appointment(models.Model):
    """Citas en la agenda"""
    STATUS_CHOICES = [
        ('scheduled', 'Programada'),
        ('confirmed', 'Confirmada'),
        ('in_progress', 'En curso'),
        ('completed', 'Completada'),
        ('cancelled', 'Cancelada'),
        ('no_show', 'No asistió'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments', verbose_name="Paciente")
    date = models.DateField(verbose_name="Fecha")
    time = models.TimeField(verbose_name="Hora")
    duration = models.IntegerField(default=30, help_text="Duración en minutos", verbose_name="Duración")
    reason = models.CharField(max_length=200, blank=True, verbose_name="Motivo de la cita")
    notes = models.TextField(blank=True, verbose_name="Notas")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled', verbose_name="Estado")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient} - {self.date} {self.time}"

    def clean(self):
        """Valida que no haya solapamiento de citas real"""
        super().clean()
        if not self.date or not self.time:
            return

        # Calcular inicio y fin de la nueva cita (o movimiento)
        nueva_cita_inicio = datetime.combine(self.date, self.time)
        nueva_cita_fin = nueva_cita_inicio + timedelta(minutes=self.duration)

        # Buscar otras citas en la misma fecha, excluyendo la actual
        citas_existentes = Appointment.objects.filter(date=self.date).exclude(pk=self.pk).exclude(status='cancelled')

        for cita in citas_existentes:
            existente_inicio = datetime.combine(cita.date, cita.time)
            existente_fin = existente_inicio + timedelta(minutes=cita.duration)

            # Condicion de solapamiento: (Inicio1 < Fin2) Y (Inicio2 < Fin1)
            if nueva_cita_inicio < existente_fin and existente_inicio < nueva_cita_fin:
                raise ValidationError(
                    f"Conflicto de horario: El paciente {cita.patient} ya ocupa el bloque de "
                    f"{cita.time.strftime('%H:%M')} a {existente_fin.strftime('%H:%M')}."
                )

    class Meta:
        verbose_name = "Cita"
        verbose_name_plural = "Citas"
        ordering = ['date', 'time']
        unique_together = ['date', 'time']


class Diagnosis(models.Model):
    """Diagnóstico de un paciente"""
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='diagnoses', verbose_name="Paciente")
    date = models.DateField(auto_now_add=True, verbose_name="Fecha de diagnóstico")
    description = models.TextField(verbose_name="Descripción del diagnóstico")
    notes = models.TextField(blank=True, verbose_name="Notas adicionales")
    attachments = models.FileField(upload_to='diagnosis_attachments/', blank=True, null=True, verbose_name="Archivos adjuntos")

    def __str__(self):
        return f"Diagnóstico de {self.patient} - {self.date}"

    class Meta:
        verbose_name = "Diagnóstico"
        verbose_name_plural = "Diagnósticos"
        ordering = ['-date']


class TreatmentPlan(models.Model):
    """Plan de tratamiento asociado a un paciente (puede tener múltiples tratamientos)"""
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='treatment_plans', verbose_name="Paciente")
    diagnosis = models.ForeignKey(Diagnosis, on_delete=models.SET_NULL, null=True, blank=True, related_name='treatment_plans', verbose_name="Diagnóstico relacionado")
    
    # Campos de escritura libre pedidos
    diagnosis_text = models.TextField(blank=True, verbose_name="1.- Diagnóstico")
    prognosis = models.TextField(blank=True, verbose_name="2.- Pronóstico")
    plan_description = models.TextField(blank=True, verbose_name="3.- Plan de Tratamiento")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de creación")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    notes = models.TextField(blank=True, verbose_name="Notas adicionales")

    def __str__(self):
        return f"Plan de {self.patient} - {self.created_at.date()}"

    class Meta:
        verbose_name = "Plan de tratamiento"
        verbose_name_plural = "Planes de tratamiento"


class TreatmentPlanItemQuerySet(models.QuerySet):
    def not_invoiced(self):
        """Ítems que no están en ninguna factura vigente (una anulada no cuenta)"""
        active = InvoiceItem.objects.filter(treatment_item=models.OuterRef('pk')).exclude(invoice__status='cancelled')
        return self.filter(~models.Exists(active))


class TreatmentPlanItem(models.Model):
    """Ítem dentro de un plan de tratamiento (cada tratamiento con precio y estado)"""
    treatment_plan = models.ForeignKey(TreatmentPlan, on_delete=models.CASCADE, related_name='items', verbose_name="Plan de tratamiento")
    treatment = models.ForeignKey(Treatment, on_delete=models.CASCADE, verbose_name="Tratamiento")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Cantidad")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))], verbose_name="Precio unitario")
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(Decimal('0.00'))], verbose_name="Descuento")
    STATUS_CHOICES = [
        ('pending', 'Pendiente'),
        ('in_progress', 'En progreso'),
        ('completed', 'Completado'),
        ('cancelled', 'Cancelado'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Estado")
    notes = models.TextField(blank=True, verbose_name="Notas")

    objects = TreatmentPlanItemQuerySet.as_manager()

    def subtotal(self):
        return (self.unit_price * self.quantity) - self.discount

    def __str__(self):
        return f"{self.treatment} - {self.quantity}"

    class Meta:
        verbose_name = "Detalle de tratamiento"
        verbose_name_plural = "Detalles de tratamiento"


class Invoice(models.Model):
    """Factura / Cobro generado a partir de un plan de tratamiento o ítems"""
    STATUS_CHOICES = [
        ('pending', 'Pendiente'),
        ('partial', 'Pago parcial'),
        ('paid', 'Pagado'),
        ('overdue', 'Vencido'),
        ('cancelled', 'Anulado'),
    ]
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='invoices', verbose_name="Paciente")
    treatment_plan = models.ForeignKey(TreatmentPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices', verbose_name="Plan asociado")
    number = models.CharField(max_length=20, unique=True, verbose_name="Número de factura", blank=True)
    date = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de emisión")
    due_date = models.DateField(verbose_name="Fecha de vencimiento", null=True, blank=True)
    
    # Campos financieros desglosados
    subtotal_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Subtotal")
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Monto Impuesto")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Monto total")
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Monto pagado")
    
    # Multimoneda
    currency = models.CharField(max_length=3, default="USD", verbose_name="Moneda")
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=4, default=1.0000, verbose_name="Tipo de Cambio")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Estado")
    notes = models.TextField(blank=True, verbose_name="Notas")

    def save(self, *args, **kwargs):
        if not self.number:
            # Generar número correlativo simple F-AÑO-ID
            last_invoice = Invoice.objects.all().order_by('id').last()
            next_id = 1 if not last_invoice else last_invoice.id + 1
            self.number = f"F-{datetime.now().year}-{next_id:04d}"
        
        if not self.due_date:
            # Por defecto 30 días
            self.due_date = (datetime.now() + timedelta(days=30)).date()
            
        super().save(*args, **kwargs)

    def balance(self):
        return self.total_amount - self.paid_amount

    def __str__(self):
        return f"{self.number} - {self.patient}"

    class Meta:
        verbose_name = "Factura"
        verbose_name_plural = "Facturas"
        ordering = ['-date']


class InvoiceItem(models.Model):
    """Línea de detalle de una factura"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items', verbose_name="Factura")
    treatment_item = models.ForeignKey(TreatmentPlanItem, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Ítem del plan")
    description = models.CharField(max_length=255, verbose_name="Concepto")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Cantidad")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Precio unitario")
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Descuento")

    def subtotal(self):
        return (self.unit_price * self.quantity) - self.discount

    def __str__(self):
        return self.description


class Payment(models.Model):
    """Pagos recibidos (pueden ser parciales)"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments', verbose_name="Factura")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))], verbose_name="Monto")
    date = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de pago")
    method = models.CharField(max_length=50, choices=[('cash', 'Efectivo'), ('card', 'Tarjeta'), ('transfer', 'Transferencia')], default='cash', verbose_name="Método")
    reference = models.CharField(max_length=100, blank=True, verbose_name="Referencia")
    notes = models.TextField(blank=True, verbose_name="Notas")
    
    # Trazabilidad Pro
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Procesado por")

    def __str__(self):
        return f"Pago de {self.amount} a factura #{self.invoice.id}"

    class Meta:
        verbose_name = "Pago"
        verbose_name_plural = "Pagos"


class MedicalHistory(models.Model):
    """Historial clínico general del paciente"""
    patient = models.OneToOneField(Patient, on_delete=models.CASCADE, related_name='medical_history', verbose_name="Paciente")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True, verbose_name="Notas generales")

    def __str__(self):
        return f"Historial de {self.patient}"

    class Meta:
        verbose_name = "Historial clínico"
        verbose_name_plural = "Historiales clínicos"


class MedicalHistoryEntry(models.Model):
    """Entrada individual en el historial clínico (como evolución, nota, procedimiento)"""
    ENTRY_TYPES = [
        ('note', 'Nota general'),
        ('evolution', 'Evolución'),
        ('procedure', 'Procedimiento'),
        ('prescription', 'Prescripción'),
        ('lab', 'Resultado de laboratorio'),
        ('image', 'Imagen'),
        ('other', 'Otro'),
    ]
    medical_history = models.ForeignKey(MedicalHistory, on_delete=models.CASCADE, related_name='entries', verbose_name="Historial")
    date = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")
    entry_type = models.CharField(max_length=20, choices=ENTRY_TYPES, default='note', verbose_name="Tipo")
    title = models.CharField(max_length=200, verbose_name="Título")
    description = models.TextField(verbose_name="Descripción")
    attachments = models.FileField(upload_to='medical_history/', blank=True, null=True, verbose_name="Archivos adjuntos")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Creado por")

    def __str__(self):
        return f"{self.get_entry_type_display()}: {self.title} - {self.date.strftime('%d/%m/%Y')}"

    class Meta:
        verbose_name = "Entrada de historial"
        verbose_name_plural = "Entradas de historial"
        ordering = ['-date']
