from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from clinic.models import (
    Appointment, ClinicSetting, Invoice, InvoiceItem, Patient, Payment, Treatment, TreatmentPlan, TreatmentPlanItem
)

PATIENTS = [
    ('Ana', 'Ejemplo'), ('Bruno', 'Muestra'), ('Carla', 'Prueba'),
    ('Diego', 'Ficticio'), ('Elena', 'Demo'), ('Fabio', 'Inventado'),
]
TREATMENTS = [('Limpieza dental', 150), ('Obturación con resina', 250), ('Endodoncia', 900), ('Blanqueamiento', 700)]


class Command(BaseCommand):
    help = 'Crea pacientes, citas y facturas ficticias. Solo funciona si no hay pacientes.'

    @transaction.atomic
    def handle(self, *args, **options):
        if Patient.objects.exists():
            raise CommandError('Ya hay pacientes en la base de datos. No se cambió nada.')

        clinic, _ = ClinicSetting.objects.get_or_create(pk=1)
        clinic.name, clinic.address, clinic.phone = 'Clínica Demo', 'Calle Ficticia 123', '000-0000'
        clinic.email = 'demo@example.com'
        clinic.currency_symbol, clinic.currency_code = 'Bs', 'BOB'
        clinic.tax_percentage = Decimal('13')
        clinic.save()

        treatments = [
            Treatment.objects.create(name=name, default_price=Decimal(price)) for name, price in TREATMENTS
        ]
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())

        for number, (first_name, last_name) in enumerate(PATIENTS):
            patient = Patient.objects.create(first_name=first_name, last_name=last_name, phone=f'000-000{number}')
            for week_day, hour in ((number % 5, 9 + number), ((number + 2) % 5, 14 + number % 4)):
                Appointment.objects.create(
                    patient=patient, date=monday + timedelta(days=week_day), time=time(hour), duration=60,
                    reason=treatments[number % 4].name,
                )
            plan = TreatmentPlan.objects.create(patient=patient, plan_description='Plan de demostración')
            items = [
                TreatmentPlanItem.objects.create(
                    treatment_plan=plan, treatment=treatment, unit_price=treatment.default_price, status='completed'
                )
                for treatment in (treatments[number % 4], treatments[(number + 1) % 4])
            ]
            if number < 4:
                self.invoice(patient, plan, items[0], clinic, paid_share=(1, Decimal('0.5'), 0, 1)[number])

        self.stdout.write(self.style.SUCCESS('Datos de demostración creados.'))

    def invoice(self, patient, plan, item, clinic, paid_share):
        subtotal = item.subtotal()
        tax = subtotal * clinic.tax_percentage / 100
        paid = ((subtotal + tax) * paid_share).quantize(Decimal('0.01'))
        invoice = Invoice.objects.create(
            patient=patient, treatment_plan=plan, currency=clinic.currency_code,
            subtotal_amount=subtotal, tax_amount=tax, total_amount=subtotal + tax, paid_amount=paid,
            status={0: 'pending', 1: 'paid'}.get(paid_share, 'partial'),
        )
        InvoiceItem.objects.create(
            invoice=invoice, treatment_item=item, description=item.treatment.name, unit_price=item.unit_price
        )
        if paid:
            Payment.objects.create(invoice=invoice, amount=paid)
