from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import json

from django.conf import settings
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.db.models import Sum, Q, F
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.static import serve
from django.core.exceptions import ValidationError

from .models import (
    Patient, Appointment, MedicalHistory, Invoice, 
    MedicalHistoryEntry, Treatment, TreatmentPlanItem, 
    TreatmentPlan, Diagnosis, InvoiceItem, Payment, ClinicSetting
)
from .forms import (
    PatientForm, AppointmentForm, MedicalHistoryEntryForm, 
    MedicalHistoryForm, PaymentForm, TreatmentPlanForm, DiagnosisForm, TreatmentForm
)
from .utils import detect_country_financials

# --- Dashboard ---
@login_required
def dashboard(request):
    today = timezone.localdate()
    first_day_month = today.replace(day=1)
    
    total_patients = Patient.objects.count()
    appointments_today_list = Appointment.objects.filter(date=today).order_by('time')
    
    # Métricas Financieras
    all_invoices = Invoice.objects.exclude(status='cancelled')
    
    # 1. Ingresos del mes
    monthly_payments = Payment.objects.filter(date__date__gte=first_day_month)
    monthly_income = monthly_payments.aggregate(Sum('amount'))['amount__sum'] or Decimal('0.00')
    
    # 2. Deuda Facturada
    pending_invoices = all_invoices.filter(due_date__gte=today).exclude(status='paid')
    total_pending_invoices = sum(inv.balance() for inv in pending_invoices)
    
    # 3. Facturas Vencidas
    overdue_invoices = all_invoices.filter(due_date__lt=today).exclude(status='paid')
    total_overdue = sum(inv.balance() for inv in overdue_invoices)
    
    # 4. Realizado no facturado
    realized_items = TreatmentPlanItem.objects.not_invoiced().filter(status='completed')
    total_unbilled = sum(item.subtotal() for item in realized_items)
    
    return render(request, 'clinic/dashboard.html', {
        'total_patients': total_patients,
        'appointments_today': appointments_today_list.count(),
        'appointments_list': appointments_today_list,
        'monthly_income': monthly_income,
        'pending_payments': total_pending_invoices,
        'overdue_payments': total_overdue,
        'unbilled_amount': total_unbilled,
        'overdue_list': overdue_invoices[:5],
        'today': today
    })

# --- Pacientes ---
class PatientListView(LoginRequiredMixin, ListView):
    model = Patient
    template_name = 'clinic/patient_list.html'
    context_object_name = 'patients'
    ordering = ['last_name', 'first_name']

    def get_queryset(self):
        from django.db.models.functions import Concat
        from django.db.models import Value
        queryset = super().get_queryset()
        query = self.request.GET.get('q', '').strip()
        if query:
            queryset = queryset.annotate(
                full_name=Concat('first_name', Value(' '), 'last_name')
            ).filter(
                Q(full_name__icontains=query) |
                Q(phone__icontains=query) |
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query)
            )
        return queryset

    def get(self, request, *args, **kwargs):
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            self.object_list = self.get_queryset()
            return render(request, 'clinic/patient_list_results.html', {'patients': self.object_list})
        return super().get(request, *args, **kwargs)

class PatientCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('patient_list')
    success_message = "Paciente registrado correctamente."

class PatientUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('patient_list')
    success_message = "Datos del paciente actualizados."

class PatientDetailView(LoginRequiredMixin, DetailView):
    model = Patient
    template_name = 'clinic/patient_detail.html'
    context_object_name = 'patient'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        medical_history, created = MedicalHistory.objects.get_or_create(patient=self.object)
        context['medical_history_entries'] = medical_history.entries.all().order_by('-date')
        context['clinic'] = ClinicSetting.objects.first()
        
        # Obtener tratamientos pendientes de todos los planes activos para la acción rápida
        active_plans = self.object.treatment_plans.filter(is_active=True)
        pending_items = TreatmentPlanItem.objects.filter(
            treatment_plan__in=active_plans,
            status__in=['pending', 'in_progress']
        ).select_related('treatment', 'treatment_plan')
        
        context['pending_treatments'] = pending_items
        context['all_treatments'] = Treatment.objects.all().order_by('name')
        return context

# --- Catálogo de Tratamientos ---
class TreatmentListView(LoginRequiredMixin, ListView):
    model = Treatment
    template_name = 'clinic/treatment_list.html'
    context_object_name = 'treatments'

class TreatmentCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Treatment
    form_class = TreatmentForm
    template_name = 'clinic/treatment_form.html'
    success_url = reverse_lazy('treatment_list')
    success_message = "Tratamiento añadido al catálogo."

class TreatmentUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Treatment
    form_class = TreatmentForm
    template_name = 'clinic/treatment_form.html'
    success_url = reverse_lazy('treatment_list')
    success_message = "Tratamiento actualizado."

# --- Diagnósticos ---
class DiagnosisCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Diagnosis
    form_class = DiagnosisForm
    template_name = 'clinic/diagnosis_form.html'
    success_message = "Diagnóstico guardado con éxito."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = get_object_or_404(Patient, pk=self.kwargs['patient_pk'])
        return context

    def form_valid(self, form):
        form.instance.patient = get_object_or_404(Patient, pk=self.kwargs['patient_pk'])
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.kwargs['patient_pk']})

class DiagnosisUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Diagnosis
    form_class = DiagnosisForm
    template_name = 'clinic/diagnosis_form.html'
    success_message = "Diagnóstico actualizado."
    
    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.object.patient.pk})

class DiagnosisDeleteView(LoginRequiredMixin, DeleteView):
    model = Diagnosis
    template_name = 'clinic/diagnosis_confirm_delete.html'
    
    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.object.patient.pk})
    
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, "Diagnóstico eliminado.")
        return super().delete(request, *args, **kwargs)

# --- Planes de Tratamiento ---
class TreatmentPlanCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = TreatmentPlan
    form_class = TreatmentPlanForm
    template_name = 'clinic/treatment_plan_form.html'
    success_message = "Plan de tratamiento iniciado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = get_object_or_404(Patient, pk=self.kwargs['patient_pk'])
        return context

    def form_valid(self, form):
        form.instance.patient = get_object_or_404(Patient, pk=self.kwargs['patient_pk'])
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.kwargs['patient_pk']})

class TreatmentPlanDetailView(LoginRequiredMixin, DetailView):
    model = TreatmentPlan
    template_name = 'clinic/treatment_plan_detail.html'
    context_object_name = 'plan'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        items = self.object.items.all()
        total_items = items.count()
        completed_items = items.filter(status='completed').count()
        
        progress_percentage = 0
        if total_items > 0:
            progress_percentage = int((completed_items / total_items) * 100)
            
        total_price = sum(item.subtotal() for item in items)
        
        context['total_plan'] = total_price
        context['treatments'] = Treatment.objects.all()
        context['clinic'] = ClinicSetting.objects.first()
        context['progress_percentage'] = progress_percentage
        context['completed_count'] = completed_items
        context['total_count'] = total_items
        return context

class TreatmentPlanUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = TreatmentPlan
    form_class = TreatmentPlanForm
    template_name = 'clinic/treatment_plan_form.html'
    success_message = "Plan de tratamiento actualizado."
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['patient'] = self.object.patient
        return context

    def get_success_url(self):
        return reverse_lazy('treatment_plan_detail', kwargs={'pk': self.object.pk})

class TreatmentPlanDeleteView(LoginRequiredMixin, DeleteView):
    model = TreatmentPlan
    template_name = 'clinic/treatment_plan_confirm_delete.html'
    
    def get_success_url(self):
        return reverse_lazy('patient_detail', kwargs={'pk': self.object.patient.pk})
    
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, "Plan de tratamiento eliminado.")
        return super().delete(request, *args, **kwargs)

@login_required
def add_treatment_plan_item(request, plan_pk):
    plan = get_object_or_404(TreatmentPlan, pk=plan_pk)
    if request.method == 'POST':
        treatment_id = request.POST.get('treatment')
        quantity = int(request.POST.get('quantity', 1))
        discount = Decimal(request.POST.get('discount', '0.00'))
        treatment = get_object_or_404(Treatment, pk=treatment_id)
        TreatmentPlanItem.objects.create(
            treatment_plan=plan,
            treatment=treatment,
            quantity=quantity,
            unit_price=treatment.default_price,
            discount=discount
        )
        messages.success(request, f'Se ha añadido {treatment.name} al plan.')
    return redirect('treatment_plan_detail', pk=plan_pk)

@login_required
@require_POST
def toggle_treatment_item_status(request, pk):
    item = get_object_or_404(TreatmentPlanItem, pk=pk)
    item.status = 'pending' if item.status == 'completed' else 'completed'
    item.save()
    return redirect('treatment_plan_detail', pk=item.treatment_plan.pk)

@login_required
@require_POST
def delete_treatment_plan_item(request, pk):
    item = get_object_or_404(TreatmentPlanItem, pk=pk)
    plan_pk = item.treatment_plan.pk
    invoice_items = item.invoiceitem_set.all()
    
    can_delete = True
    invoices_to_update = []

    for inv_item in invoice_items:
        invoice = inv_item.invoice
        if invoice.status in ['paid', 'partial'] or invoice.paid_amount > 0:
            can_delete = False
            break
        invoices_to_update.append(invoice)

    if not can_delete:
        messages.error(request, 'No se puede eliminar este tratamiento porque ya existen pagos registrados.')
        return redirect('treatment_plan_detail', pk=plan_pk)

    for inv_item in invoice_items:
        inv_item.delete()

    item.delete()

    for invoice in invoices_to_update:
        # Se conserva la proporción de impuesto con la que se emitió la factura
        old_subtotal = invoice.subtotal_amount
        tax_rate = invoice.tax_amount / old_subtotal if old_subtotal else Decimal('0')
        invoice.subtotal_amount = sum((i.subtotal() for i in invoice.items.all()), Decimal('0.00'))
        invoice.tax_amount = (invoice.subtotal_amount * tax_rate).quantize(Decimal('0.01'), ROUND_HALF_UP)
        invoice.total_amount = invoice.subtotal_amount + invoice.tax_amount
        invoice.save()

    messages.success(request, 'Tratamiento eliminado.')
    return redirect('treatment_plan_detail', pk=plan_pk)

# --- Facturación y Cobros ---
class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = 'clinic/invoice_list.html'
    context_object_name = 'invoices'
    ordering = ['-date']

    def get_queryset(self):
        queryset = super().get_queryset()
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        return queryset

class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    template_name = 'clinic/invoice_detail.html'
    context_object_name = 'invoice'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['payment_form'] = PaymentForm()
        context['payments'] = self.object.payments.all()
        context['clinic'] = ClinicSetting.objects.first()
        return context

@login_required
def generate_invoice_from_plan(request, plan_pk):
    plan = get_object_or_404(TreatmentPlan, pk=plan_pk)
    clinic = ClinicSetting.objects.first() or ClinicSetting.objects.create(name="Mi Clínica Dental")
    items = plan.items.all()
    available_items = plan.items.not_invoiced()
    default_due_date = timezone.localdate() + timedelta(days=30)
    
    if request.method == 'POST':
        selected_item_ids = set(request.POST.getlist('items'))
        if not selected_item_ids:
            messages.error(request, "Debe seleccionar al menos un tratamiento.")
            return redirect('generate_invoice', plan_pk=plan_pk)
        
        # Solo se aceptan ítems de este plan que no estén ya en una factura vigente
        selected_items = [item for item in available_items if str(item.pk) in selected_item_ids]
        if len(selected_items) != len(selected_item_ids):
            messages.error(request, "Alguno de los tratamientos ya fue facturado o no pertenece a este plan.")
            return redirect('generate_invoice', plan_pk=plan_pk)
        
        due_date = request.POST.get('due_date')
        notes = request.POST.get('notes', '')
        subtotal = sum((item.subtotal() for item in selected_items), Decimal('0.00'))
        tax_amount = (subtotal * clinic.tax_percentage / 100).quantize(Decimal('0.01'), ROUND_HALF_UP)
        
        with transaction.atomic():
            invoice = Invoice.objects.create(
                patient=plan.patient,
                treatment_plan=plan,
                due_date=due_date,
                notes=notes,
                currency=clinic.currency_code,
                status='pending',
                subtotal_amount=subtotal,
                tax_amount=tax_amount,
                total_amount=subtotal + tax_amount
            )
            for plan_item in selected_items:
                InvoiceItem.objects.create(
                    invoice=invoice,
                    treatment_item=plan_item,
                    description=plan_item.treatment.name,
                    quantity=plan_item.quantity,
                    unit_price=plan_item.unit_price,
                    discount=plan_item.discount
                )
        
        messages.success(request, f"Factura {invoice.number} generada correctamente.")
        return redirect('invoice_detail', pk=invoice.id)
    
    return render(request, 'clinic/invoice_generate_selection.html', {
        'plan': plan, 'items': items, 'available_items': available_items, 'default_due_date': default_due_date, 'clinic': clinic
    })

@login_required
def add_payment(request, invoice_pk):
    invoice = get_object_or_404(Invoice, pk=invoice_pk)
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            payment = form.save(commit=False)
            if payment.amount > invoice.balance():
                messages.error(request, f"El monto supera el saldo.")
                return redirect('invoice_detail', pk=invoice_pk)
            payment.invoice = invoice
            payment.processed_by = request.user
            payment.save()
            invoice.paid_amount += payment.amount
            invoice.status = 'paid' if invoice.paid_amount >= invoice.total_amount else 'partial'
            invoice.save()
            messages.success(request, f"Pago registrado correctamente.")
    return redirect('invoice_detail', pk=invoice_pk)

@login_required
def invoice_cancel(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if request.method == 'POST':
        if invoice.paid_amount > 0:
            messages.error(request, "No se puede anular con pagos.")
        else:
            invoice.status = 'cancelled'
            invoice.save()
            messages.success(request, f"Factura anulada.")
        return redirect('invoice_detail', pk=invoice.pk)
    return render(request, 'clinic/invoice_confirm_cancel.html', {'invoice': invoice})

@login_required
def income_report(request):
    now = timezone.localtime()
    payments = Payment.objects.filter(date__year=now.year, date__month=now.month)
    total_income = payments.aggregate(Sum('amount'))['amount__sum'] or Decimal('0.00')
    return render(request, 'clinic/income_report.html', {
        'payments': payments, 'total_income': total_income, 'month': now.strftime('%B %Y')
    })

@login_required
def unbilled_treatments_report(request):
    unbilled_items = TreatmentPlanItem.objects.not_invoiced().filter(status='completed').select_related('treatment_plan__patient', 'treatment')
    report = {}
    for item in unbilled_items:
        patient = item.treatment_plan.patient
        if patient not in report: report[patient] = {'items': [], 'total': Decimal('0.00')}
        report[patient]['items'].append(item)
        report[patient]['total'] += item.subtotal()
    return render(request, 'clinic/unbilled_treatments.html', {
        'report': report, 'grand_total': sum(d['total'] for d in report.values())
    })

# --- Agenda y Citas ---
class AppointmentListView(LoginRequiredMixin, ListView):
    model = Appointment
    template_name = 'clinic/appointment_list.html'
    context_object_name = 'appointments'

    def get_queryset(self):
        queryset = Appointment.objects.all().select_related('patient').order_by('-date', '-time')
        query = self.request.GET.get('q', '').strip()
        if query:
            queryset = queryset.filter(Q(patient__first_name__icontains=query) | Q(patient__last_name__icontains=query))
        return queryset

@login_required
def calendar_view(request):
    return render(request, 'clinic/calendar.html')

@login_required
def appointments_json(request):
    appointments = Appointment.objects.all().select_related('patient')
    events = []
    for app in appointments:
        start_dt = datetime.combine(app.date, app.time)
        events.append({
            'id': app.id, 'title': f"{app.patient}", 'start': start_dt.isoformat(),
            'backgroundColor': '#3788d8', 'allDay': False
        })
    return JsonResponse(events, safe=False)

@login_required
def update_appointment_drag(request):
    """Actualiza la fecha y hora de una cita al ser arrastrada en el calendario"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            appointment_id = data.get('id')
            new_start = data.get('start') # Formato ISO: "2023-10-27T10:30:00"
            
            if not appointment_id or not new_start:
                return JsonResponse({'status': 'error', 'message': 'Datos incompletos'}, status=400)
            
            appointment = get_object_or_404(Appointment, id=appointment_id)
            
            # Parsear la fecha y hora. Manejar el posible sufijo 'Z' de UTC
            dt_str = new_start.replace('Z', '')
            # FullCalendar a veces envía el offset o solo T00:00:00
            dt = datetime.fromisoformat(dt_str)
            
            appointment.date = dt.date()
            appointment.time = dt.time()
            appointment.full_clean()  # save() no ejecuta clean(), donde está la regla de solapamiento
            appointment.save()
            
            return JsonResponse({'status': 'success'})
        except ValidationError as e:
            return JsonResponse({'status': 'error', 'message': ' '.join(e.messages)}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

class AppointmentDetailView(LoginRequiredMixin, DetailView):
    model = Appointment
    template_name = 'clinic/appointment_detail.html'

class AppointmentCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Appointment
    form_class = AppointmentForm
    template_name = 'clinic/appointment_form.html'
    success_url = reverse_lazy('appointment_list')
    success_message = "Cita programada."

class AppointmentUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Appointment
    form_class = AppointmentForm
    template_name = 'clinic/appointment_form.html'
    success_url = reverse_lazy('appointment_list')

# --- Historia Clínica ---
@login_required
def update_medical_history_notes(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    history, created = MedicalHistory.objects.get_or_create(patient=patient)
    if request.method == 'POST':
        history.notes = request.POST.get('notes')
        history.save()
        messages.success(request, 'Notas actualizadas.')
    return redirect('patient_detail', pk=pk)

@login_required
def patient_medical_history(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    history, created = MedicalHistory.objects.get_or_create(patient=patient)
    entries = history.entries.all().order_by('-date')
    return render(request, 'clinic/medical_history.html', {
        'patient': patient, 'medical_history': history, 'entries': entries,
    })

@login_required
def add_medical_history_entry(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    history, _ = MedicalHistory.objects.get_or_create(patient=patient)
    if request.method == 'POST':
        form = MedicalHistoryEntryForm(request.POST, request.FILES)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.medical_history = history
            entry.created_by = request.user
            entry.save()
            return redirect('patient_detail', pk=patient.pk)
    else:
        form = MedicalHistoryEntryForm()
    return render(request, 'clinic/medical_history_entry_form.html', {'form': form, 'patient': patient})

@login_required
def edit_medical_history_entry(request, entry_pk):
    entry = get_object_or_404(MedicalHistoryEntry, pk=entry_pk)
    if request.method == 'POST':
        form = MedicalHistoryEntryForm(request.POST, request.FILES, instance=entry)
        if form.is_valid():
            form.save()
            messages.success(request, 'Entrada actualizada.')
            return redirect('patient_detail', pk=entry.medical_history.patient.pk)
    else:
        form = MedicalHistoryEntryForm(instance=entry)
    return render(request, 'clinic/medical_history_entry_form.html', {
        'form': form, 'entry': entry, 'patient': entry.medical_history.patient,
    })

@login_required
def delete_medical_history_entry(request, entry_pk):
    entry = get_object_or_404(MedicalHistoryEntry, pk=entry_pk)
    patient_pk = entry.medical_history.patient.pk
    if request.method == 'POST':
        entry.delete()
        messages.success(request, 'Entrada eliminada.')
        return redirect('patient_detail', pk=patient_pk)
    return render(request, 'clinic/medical_history_entry_confirm_delete.html', {'entry': entry})

# --- Archivos adjuntos ---
@login_required
def patient_file(request, path):
    """Entrega un archivo subido solo a quien inició sesión."""
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    # Un archivo HTML o SVG no puede ejecutar código con la sesión de quien lo abre.
    response['Content-Security-Policy'] = "script-src 'none'"
    response['Cache-Control'] = 'private'
    return response

# --- ACCIÓN RÁPIDA ATENCIÓN ---
@login_required
def quick_patient_attend(request, patient_pk):
    patient = get_object_or_404(Patient, pk=patient_pk)
    if request.method == 'POST':
        item_id = request.POST.get('treatment_item_id')
        new_treatment_id = request.POST.get('new_treatment_id')
        note_content = request.POST.get('note_content', '')
        
        # 1. Procesar tratamiento existente del plan
        if item_id:
            item = get_object_or_404(TreatmentPlanItem, pk=item_id, treatment_plan__patient=patient)
            item.status = 'completed'
            item.save()
            
        # 2. Procesar tratamiento NUEVO (ej. la limpieza que pidió en el momento)
        if new_treatment_id:
            treatment = get_object_or_404(Treatment, pk=new_treatment_id)
            # Buscar plan activo o crear uno
            plan = patient.treatment_plans.filter(is_active=True).first()
            if not plan:
                plan = TreatmentPlan.objects.create(
                    patient=patient, 
                    plan_description="Plan de Tratamientos Rápidos",
                    notes="Creado automáticamente desde atención rápida"
                )
            
            TreatmentPlanItem.objects.create(
                treatment_plan=plan,
                treatment=treatment,
                quantity=1,
                unit_price=treatment.default_price,
                status='completed'
            )
            messages.info(request, f'Se ha añadido y completado: {treatment.name}')

        # 3. Guardar nota de evolución
        if note_content.strip():
            history, _ = MedicalHistory.objects.get_or_create(patient=patient)
            MedicalHistoryEntry.objects.create(
                medical_history=history, entry_type='evolution',
                title="Evolución en consulta", description=note_content,
                created_by=request.user
            )
        messages.success(request, 'Atención guardada correctamente.')
    return redirect('patient_detail', pk=patient_pk)

@login_required
def clinic_settings(request):
    setting, _ = ClinicSetting.objects.get_or_create(id=1)
    suggestion = None
    if not setting.currency_code or setting.currency_code == 'USD' and setting.tax_percentage == 0:
        suggestion = detect_country_financials(request)
    if request.method == 'POST':
        setting.name = request.POST.get('name')
        setting.address = request.POST.get('address')
        setting.phone = request.POST.get('phone')
        setting.email = request.POST.get('email')
        setting.tax_name = request.POST.get('tax_name', 'IVA')
        setting.tax_percentage = Decimal(request.POST.get('tax_percentage', '0'))
        setting.currency_symbol = request.POST.get('currency_symbol', '$')
        setting.currency_code = request.POST.get('currency_code', 'USD').upper()
        if request.FILES.get('logo'): setting.logo = request.FILES.get('logo')
        setting.save()
        messages.success(request, "Configuración actualizada.")
        return redirect('clinic_settings')
    return render(request, 'clinic/clinic_settings.html', {'setting': setting, 'suggestion': suggestion})
