from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    
    # Pacientes
    path('patients/', views.PatientListView.as_view(), name='patient_list'),
    path('patients/new/', views.PatientCreateView.as_view(), name='patient_create'),
    path('patients/<int:pk>/', views.PatientDetailView.as_view(), name='patient_detail'),
    path('patients/<int:pk>/edit/', views.PatientUpdateView.as_view(), name='patient_update'),
    path('patients/<int:patient_pk>/diagnosis/new/', views.DiagnosisCreateView.as_view(), name='patient_diagnosis_create'),
    path('diagnosis/<int:pk>/edit/', views.DiagnosisUpdateView.as_view(), name='diagnosis_update'),
    path('diagnosis/<int:pk>/delete/', views.DiagnosisDeleteView.as_view(), name='diagnosis_delete'),
    
    path('patients/<int:patient_pk>/treatment-plan/new/', views.TreatmentPlanCreateView.as_view(), name='patient_treatment_plan_create'),
    path('treatment-plan/<int:pk>/', views.TreatmentPlanDetailView.as_view(), name='treatment_plan_detail'),
    path('treatment-plan/<int:pk>/edit/', views.TreatmentPlanUpdateView.as_view(), name='treatment_plan_update'),
    path('treatment-plan/<int:pk>/delete/', views.TreatmentPlanDeleteView.as_view(), name='treatment_plan_delete'),
    path('treatment-plan/item/<int:plan_pk>/add/', views.add_treatment_plan_item, name='add_treatment_plan_item'),
    path('treatment-plan/item/<int:pk>/toggle/', views.toggle_treatment_item_status, name='toggle_treatment_item_status'),
    path('treatment-plan/item/<int:pk>/delete/', views.delete_treatment_plan_item, name='delete_treatment_plan_item'),
    path('treatment-plan/<int:plan_pk>/invoice/generate/', views.generate_invoice_from_plan, name='generate_invoice'),
    
    # Facturas y Pagos
    path('invoices/', views.InvoiceListView.as_view(), name='invoice_list'),
    path('invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice_detail'),
    path('invoices/<int:invoice_pk>/payment/add/', views.add_payment, name='add_payment'),
    path('invoices/<int:pk>/cancel/', views.invoice_cancel, name='invoice_cancel'),
    path('reports/income/', views.income_report, name='income_report'),
    path('reports/unbilled/', views.unbilled_treatments_report, name='unbilled_report'),
    path('settings/', views.clinic_settings, name='clinic_settings'),
    
    # Catálogo de Tratamientos
    path('treatments/', views.TreatmentListView.as_view(), name='treatment_list'),
    path('treatments/new/', views.TreatmentCreateView.as_view(), name='treatment_create'),
    path('treatments/<int:pk>/edit/', views.TreatmentUpdateView.as_view(), name='treatment_update'),
    path('patients/<int:pk>/medical_history/notes/update/', views.update_medical_history_notes, name='update_medical_history_notes'),
    
    # Citas
    path('appointments/', views.AppointmentListView.as_view(), name='appointment_list'),
    path('appointments/calendar/', views.calendar_view, name='appointment_calendar'),
    path('appointments/api/json/', views.appointments_json, name='appointments_json'),
    path('appointments/api/update_drag/', views.update_appointment_drag, name='update_appointment_drag'),
    path('appointments/new/', views.AppointmentCreateView.as_view(), name='appointment_create'),
    path('appointments/<int:pk>/', views.AppointmentDetailView.as_view(), name='appointment_detail'),
    path('appointments/<int:pk>/edit/', views.AppointmentUpdateView.as_view(), name='appointment_update'),
    
    # Historia Clínica
    path('patients/<int:pk>/medical_history/', views.patient_medical_history, name='patient_medical_history'),
    path('patients/<int:pk>/medical_history/add/', views.add_medical_history_entry, name='add_medical_history_entry'),
    path('medical_history/entry/<int:entry_pk>/edit/', views.edit_medical_history_entry, name='edit_medical_history_entry'),
    path('medical_history/entry/<int:entry_pk>/delete/', views.delete_medical_history_entry, name='delete_medical_history_entry'),

    # Acción Rápida
    path('patient/<int:patient_pk>/quick-attend/', views.quick_patient_attend, name='quick_patient_attend'),
    ]