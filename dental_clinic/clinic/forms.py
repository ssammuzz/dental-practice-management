from django import forms
from .models import Patient, Appointment, MedicalHistory, MedicalHistoryEntry, Payment, Invoice, TreatmentPlan, Diagnosis, Treatment

# --- Mixin para dar estilo profesional a todos los campos ---
class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            # Si es un checkbox (como 'is_active'), usamos la clase de interruptor
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            # Para TODO lo demás (texto, áreas grandes, fechas, números, selectores)
            else:
                # Obtenemos las clases que ya tenga el campo
                existing_classes = field.widget.attrs.get('class', '')
                
                # Forzamos form-control y form-select según corresponda
                if isinstance(field.widget, forms.Select):
                    new_classes = f"{existing_classes} form-select".strip()
                else:
                    new_classes = f"{existing_classes} form-control".strip()
                
                field.widget.attrs['class'] = new_classes
                
                # SÓLO añadimos el placeholder si NO se ha definido uno manualmente (ni siquiera uno vacío)
                if 'placeholder' not in field.widget.attrs:
                    field.widget.attrs['placeholder'] = field.label

# --- Formularios Estilizados ---

class PatientForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Patient
        fields = ['first_name', 'last_name', 'email', 'phone', 'address', 'birth_date']
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'address': forms.Textarea(attrs={'rows': 2}),
        }

class AppointmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['patient', 'date', 'time', 'duration', 'reason', 'notes', 'status']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'time': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }
    
    def __init__(self, *args, **kwargs):
        patient_id = kwargs.pop('patient_id', None)
        super().__init__(*args, **kwargs)
        if patient_id:
            self.fields['patient'].initial = patient_id
        
        # Aseguramos que los valores existentes se muestren en el formato correcto
        if self.instance:
            if self.instance.date:
                self.initial['date'] = self.instance.date.strftime('%Y-%m-%d')
            if self.instance.time:
                self.initial['time'] = self.instance.time.strftime('%H:%M')

class PaymentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['amount', 'method', 'reference', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 2}),
        }

class TreatmentPlanForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = TreatmentPlan
        fields = ['diagnosis_text', 'prognosis', 'plan_description', 'notes', 'is_active']
        widgets = {
            'diagnosis_text': forms.Textarea(attrs={'rows': 3, 'placeholder': ''}),
            'prognosis': forms.Textarea(attrs={'rows': 3, 'placeholder': ''}),
            'plan_description': forms.Textarea(attrs={'rows': 4, 'placeholder': ''}),
            'notes': forms.Textarea(attrs={'rows': 2, 'placeholder': ''}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

class MedicalHistoryEntryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MedicalHistoryEntry
        fields = ['entry_type', 'title', 'description', 'attachments']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }

class MedicalHistoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = MedicalHistory
        fields = ['notes']

class DiagnosisForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Diagnosis
        fields = ['description', 'notes', 'attachments']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }

class TreatmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Treatment
        fields = ['name', 'description', 'default_price']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
