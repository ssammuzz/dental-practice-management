from django.contrib import admin
from .models import (
    Patient, 
    Treatment, 
    Appointment, 
    Diagnosis, 
    TreatmentPlan, 
    TreatmentPlanItem, 
    Invoice, 
    Payment, 
    MedicalHistory,
    MedicalHistoryEntry
)

admin.site.register(Patient)
admin.site.register(Treatment)
admin.site.register(Appointment)
admin.site.register(Diagnosis)
admin.site.register(TreatmentPlan)
admin.site.register(TreatmentPlanItem)
admin.site.register(Invoice)
admin.site.register(Payment)
admin.site.register(MedicalHistory)
admin.site.register(MedicalHistoryEntry)