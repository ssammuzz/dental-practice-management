import json
import tempfile
from datetime import UTC, date, datetime, time
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Appointment, ClinicSetting, Invoice, MedicalHistory, Patient, Treatment, TreatmentPlan, TreatmentPlanItem
)


class ClinicTestCase(TestCase):
    """Usuario con sesión iniciada y datos ficticios."""

    def setUp(self):
        self.user = User.objects.create_user('dentista')
        self.client.force_login(self.user)
        self.patient = Patient.objects.create(first_name='Ana', last_name='Ficticia', phone='0')


class AccessTests(TestCase):
    def test_pages_ask_for_login(self):
        for name in ('dashboard', 'patient_list', 'invoice_list', 'appointments_json', 'income_report'):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertRedirects(
                    response, f"{reverse('login')}?next={reverse(name)}", fetch_redirect_response=False
                )


class CalendarDragTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        self.first = self.book('10:00')
        self.second = self.book('12:00')

    def book(self, at, **extra):
        return Appointment.objects.create(
            patient=self.patient, date=date(2030, 1, 7), time=time.fromisoformat(at), **extra
        )

    def drag(self, appointment, start):
        response = self.client.post(
            reverse('update_appointment_drag'),
            json.dumps({'id': appointment.pk, 'start': start}),
            content_type='application/json',
        )
        appointment.refresh_from_db()
        return response

    def test_free_slot_is_saved(self):
        response = self.drag(self.second, '2030-01-08T09:30:00')
        self.assertEqual(response.status_code, 200)
        self.assertEqual((self.second.date, self.second.time), (date(2030, 1, 8), time(9, 30)))

    def test_overlap_is_rejected_and_nothing_changes(self):
        response = self.drag(self.second, '2030-01-07T10:15:00')
        self.assertEqual(response.status_code, 400)
        self.assertIn('Conflicto de horario', response.json()['message'])
        self.assertEqual(self.second.time, time(12, 0))

    def test_back_to_back_appointments_are_allowed(self):
        self.assertEqual(self.drag(self.second, '2030-01-07T10:30:00').status_code, 200)

    def test_cancelled_appointments_do_not_block_the_slot(self):
        self.first.status = 'cancelled'
        self.first.save()
        self.assertEqual(self.drag(self.second, '2030-01-07T10:15:00').status_code, 200)


class PaymentTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        self.invoice = Invoice.objects.create(patient=self.patient, total_amount=Decimal('100.00'))

    def pay(self, amount):
        self.client.post(
            reverse('add_payment', args=[self.invoice.pk]), {'amount': amount, 'method': 'cash'}
        )
        self.invoice.refresh_from_db()

    def test_partial_and_final_payment(self):
        self.pay('40.00')
        self.assertEqual((self.invoice.status, self.invoice.balance()), ('partial', Decimal('60.00')))
        self.pay('60.00')
        self.assertEqual((self.invoice.status, self.invoice.balance()), ('paid', Decimal('0.00')))
        self.assertEqual(self.invoice.payments.first().processed_by, self.user)

    def test_payment_larger_than_the_balance_is_rejected(self):
        self.pay('100.01')
        self.assertEqual((self.invoice.status, self.invoice.payments.count()), ('pending', 0))

    def test_invoice_with_payments_cannot_be_cancelled(self):
        self.pay('1.00')
        self.client.post(reverse('invoice_cancel', args=[self.invoice.pk]))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, 'partial')


class InvoiceFromPlanTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        ClinicSetting.objects.create(
            name='Clínica Ficticia', address='-', phone='0', email='demo@example.com', tax_percentage=Decimal('13')
        )
        self.treatment = Treatment.objects.create(name='Limpieza', default_price=Decimal('100'))
        self.plan = TreatmentPlan.objects.create(patient=self.patient)
        self.item = self.add_item(self.plan)

    def add_item(self, plan, **extra):
        fields = {'unit_price': Decimal('100'), 'status': 'completed'} | extra
        return TreatmentPlanItem.objects.create(treatment_plan=plan, treatment=self.treatment, **fields)

    def invoice(self, plan, *items):
        return self.client.post(
            reverse('generate_invoice', args=[plan.pk]),
            {'items': [item.pk for item in items], 'due_date': '2030-01-01'},
        )

    def unbilled_total(self):
        return self.client.get(reverse('unbilled_report')).context['grand_total']

    def test_total_includes_quantity_discount_and_tax(self):
        other = self.add_item(self.plan, quantity=2, unit_price=Decimal('50.25'), discount=Decimal('10.50'))
        self.invoice(self.plan, self.item, other)
        invoice = Invoice.objects.get()
        self.assertEqual(invoice.subtotal_amount, Decimal('190.00'))
        self.assertEqual(invoice.tax_amount, Decimal('24.70'))
        self.assertEqual(invoice.total_amount, Decimal('214.70'))

    def test_same_item_cannot_be_invoiced_twice(self):
        self.invoice(self.plan, self.item)
        self.invoice(self.plan, self.item)
        self.assertEqual(Invoice.objects.count(), 1)

    def test_item_of_another_patient_is_rejected(self):
        other_patient = Patient.objects.create(first_name='Beto', last_name='Ficticio', phone='0')
        other_plan = TreatmentPlan.objects.create(patient=other_patient)
        self.invoice(other_plan, self.item)
        self.assertFalse(Invoice.objects.exists())

    def test_invoiced_item_has_no_checkbox(self):
        self.invoice(self.plan, self.item)
        page = self.client.get(reverse('generate_invoice', args=[self.plan.pk]))
        self.assertContains(page, 'Ya facturado')
        self.assertNotContains(page, 'name="items"')

    def test_cancelling_the_invoice_frees_the_item(self):
        self.assertEqual(self.unbilled_total(), Decimal('100'))
        self.invoice(self.plan, self.item)
        self.assertEqual(self.unbilled_total(), 0)
        self.client.post(reverse('invoice_cancel', args=[Invoice.objects.get().pk]))
        self.assertEqual(self.unbilled_total(), Decimal('100'))
        self.invoice(self.plan, self.item)
        self.assertEqual(Invoice.objects.exclude(status='cancelled').count(), 1)

    def test_removing_an_item_keeps_the_tax_in_the_total(self):
        other = self.add_item(self.plan)
        self.invoice(self.plan, self.item, other)
        self.client.post(reverse('delete_treatment_plan_item', args=[other.pk]))
        invoice = Invoice.objects.get()
        self.assertEqual((invoice.subtotal_amount, invoice.total_amount), (Decimal('100.00'), Decimal('113.00')))


class LocalTimeTests(ClinicTestCase):
    def test_evening_payment_counts_in_the_local_month(self):
        # 31 de enero a las 21:00 en Bolivia, cuando en UTC ya es febrero
        with mock.patch('django.utils.timezone.now', return_value=datetime(2030, 2, 1, 1, tzinfo=UTC)):
            self.client.force_login(self.user)  # la sesión de setUp ya venció en 2030
            invoice = Invoice.objects.create(patient=self.patient, total_amount=Decimal('50'))
            self.client.post(reverse('add_payment', args=[invoice.pk]), {'amount': '50', 'method': 'cash'})
            self.assertEqual(self.client.get(reverse('dashboard')).context['today'], date(2030, 1, 31))
            self.assertEqual(self.client.get(reverse('income_report')).context['total_income'], Decimal('50'))


class SeedDemoTests(TestCase):
    def test_creates_data_once(self):
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Patient.objects.count(), 6)
        self.assertTrue(Invoice.objects.filter(status='partial').exists())
        with self.assertRaises(CommandError):
            call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Patient.objects.count(), 6)


class TreatmentPlanItemTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        self.treatment = Treatment.objects.create(name='Limpieza', default_price=Decimal('100'))
        self.plan = TreatmentPlan.objects.create(patient=self.patient)
        self.item = TreatmentPlanItem.objects.create(
            treatment_plan=self.plan, treatment=self.treatment, unit_price=Decimal('100')
        )

    def test_opening_a_link_changes_nothing(self):
        for name in ('toggle_treatment_item_status', 'delete_treatment_plan_item'):
            with self.subTest(name):
                response = self.client.get(reverse(name, args=[self.item.pk]))
                self.assertEqual(response.status_code, 405)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'pending')

    def test_buttons_complete_and_delete(self):
        self.client.post(reverse('toggle_treatment_item_status', args=[self.item.pk]))
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'completed')
        self.client.post(reverse('delete_treatment_plan_item', args=[self.item.pk]))
        self.assertFalse(self.plan.items.exists())

    def test_quick_attend_completes_the_item(self):
        self.client.post(reverse('quick_patient_attend', args=[self.patient.pk]), {'treatment_item_id': self.item.pk})
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, 'completed')

    def test_quick_attend_rejects_items_of_another_patient(self):
        other = Patient.objects.create(first_name='Beto', last_name='Ficticio', phone='0')
        response = self.client.post(
            reverse('quick_patient_attend', args=[other.pk]), {'treatment_item_id': self.item.pk}
        )
        self.item.refresh_from_db()
        self.assertEqual((response.status_code, self.item.status), (404, 'pending'))


class MedicalHistoryTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        self.history = MedicalHistory.objects.create(patient=self.patient, notes='Alergia a la penicilina')

    def test_new_entry_is_saved_with_its_author(self):
        response = self.client.post(
            reverse('add_medical_history_entry', args=[self.patient.pk]),
            {'entry_type': 'evolution', 'title': 'Control', 'description': 'Sin dolor'},
        )
        self.assertRedirects(response, reverse('patient_detail', args=[self.patient.pk]))
        entry = self.history.entries.get()
        self.assertEqual((entry.title, entry.created_by), ('Control', self.user))

    def test_new_entry_without_title_keeps_the_text(self):
        response = self.client.post(
            reverse('add_medical_history_entry', args=[self.patient.pk]),
            {'entry_type': 'evolution', 'title': '', 'description': 'Texto largo'},
        )
        self.assertContains(response, 'Texto largo')
        self.assertTrue(response.context['form'].has_error('title'))
        self.assertFalse(self.history.entries.exists())

    def test_edit_without_title_keeps_the_new_text(self):
        entry = self.history.entries.create(entry_type='evolution', title='Control', description='Antes')
        response = self.client.post(
            reverse('edit_medical_history_entry', args=[entry.pk]),
            {'entry_type': 'evolution', 'title': '', 'description': 'Después'},
        )
        self.assertContains(response, 'Después')
        self.assertTrue(response.context['form'].has_error('title'))
        entry.refresh_from_db()
        self.assertEqual((entry.title, entry.description), ('Control', 'Antes'))

    def test_history_page_shows_the_general_notes(self):
        response = self.client.get(reverse('patient_medical_history', args=[self.patient.pk]))
        self.assertContains(response, 'Alergia a la penicilina')


class AttachmentTests(ClinicTestCase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings = override_settings(MEDIA_ROOT=folder.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.client.post(
            reverse('add_medical_history_entry', args=[self.patient.pk]),
            {
                'entry_type': 'image', 'title': 'Radiografía', 'description': 'Ficticia',
                'attachments': SimpleUploadedFile('radiografia.svg', b'<svg/>'),
            },
        )
        self.url = MedicalHistory.objects.get().entries.get().attachments.url

    def test_file_is_shown_after_login(self):
        response = self.client.get(self.url)
        self.assertEqual(b''.join(response.streaming_content), b'<svg/>')
        self.assertEqual(response['Content-Security-Policy'], "script-src 'none'")

    def test_file_asks_for_login(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('login')}?next={self.url}", fetch_redirect_response=False)

    def test_path_outside_the_folder_is_rejected(self):
        self.assertEqual(self.client.get('/media/../manage.py').status_code, 400)


class CurrencyTests(ClinicTestCase):
    def test_every_page_uses_the_symbol_of_the_clinic(self):
        self.patient.delete()
        call_command('seed_demo', stdout=StringIO())
        ClinicSetting.objects.update(currency_symbol='Bs')
        invoice = Invoice.objects.exclude(status='cancelled').first()
        pages = [
            reverse(name) for name in ('dashboard', 'invoice_list', 'income_report', 'treatment_list', 'unbilled_report')
        ] + [
            reverse('patient_detail', args=[invoice.patient.pk]),
            reverse('invoice_detail', args=[invoice.pk]),
            reverse('treatment_plan_detail', args=[TreatmentPlan.objects.first().pk]),
        ]
        for page in pages:
            with self.subTest(page):
                response = self.client.get(page)
                self.assertRegex(response.content.decode(), r'Bs\d')
                self.assertNotRegex(response.content.decode(), r'\$\s*\d|\(\$\)')
