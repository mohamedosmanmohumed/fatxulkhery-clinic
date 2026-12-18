from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Clinic, Specialization, DoctorProfile, UserProfile, Patient, PatientVitals, LabRequest, DoctorNote, Prescription, CardiologyAction, ClinicPolicy, PatientReport, Inventory, Payment, ExchangeRate, Expense
from django.utils import timezone

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=False)
    role = forms.ChoiceField(choices=UserProfile.ROLE_CHOICES)
    
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'role', 'password1', 'password2')
    
    def __init__(self, *args, **kwargs):
        # Pop clinic_policy before calling super().__init__
        self.clinic_policy = kwargs.pop('clinic_policy', None)
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            # Create UserProfile
            UserProfile.objects.create(
                user=user,
                role=self.cleaned_data['role'],
                phone=self.cleaned_data.get('phone', '')
            )
            # Create DoctorProfile if role is doctor
            if self.cleaned_data['role'] == 'doctor':
                DoctorProfile.objects.create(user=user)
        return user

class ClinicConfigForm(forms.ModelForm):
    class Meta:
        model = Clinic
        fields = ['name', 'logo', 'email', 'app_password', 'address', 'phone']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Enter clinic name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'clinic@example.com'}),
            'app_password': forms.PasswordInput(attrs={'placeholder': 'Gmail app password'}),
            'address': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Enter clinic address'}),
            'phone': forms.TextInput(attrs={'placeholder': '+1234567890'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class SpecializationForm(forms.ModelForm):
    class Meta:
        model = Specialization
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g., Cardiology, General Medicine'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Describe the specialization'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class DoctorProfileForm(forms.ModelForm):
    class Meta:
        model = DoctorProfile
        fields = ['specialization', 'license_number', 'experience_years', 'consultation_fee', 
                 'available_days', 'available_time_start', 'available_time_end']
        widgets = {
            'license_number': forms.TextInput(attrs={'placeholder': 'Medical license number'}),
            'experience_years': forms.NumberInput(attrs={'min': 0, 'max': 50}),
            'consultation_fee': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'available_days': forms.TextInput(attrs={'placeholder': 'Monday, Tuesday, Wednesday'}),
            'available_time_start': forms.TimeInput(attrs={'type': 'time'}),
            'available_time_end': forms.TimeInput(attrs={'type': 'time'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class PatientRegistrationForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = ['fullname', 'phone', 'age', 'paid_status', 'reference_number']
        widgets = {
            'reference_number': forms.TextInput(attrs={'placeholder': 'Optional - Previous registration or reference number'}),
            'fullname': forms.TextInput(attrs={'placeholder': 'Enter patient full name'}),
            'phone': forms.TextInput(attrs={'placeholder': 'e.g., 252612345678, +252 61 234 5678, (252) 612-345-678'}),
            'age': forms.NumberInput(attrs={'placeholder': 'Optional - Enter age', 'min': 0, 'max': 120}),
            'paid_status': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        clinic_policy = kwargs.pop('clinic_policy', None)
        super().__init__(*args, **kwargs)
        
        # Store user and clinic_policy for use in form logic
        self.user = user
        self.clinic_policy = clinic_policy
        
        for field_name, field in self.fields.items():
            if field_name != 'paid_status':
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        
        # Make age field optional
        self.fields['age'].required = False
    
    def save(self, commit=True):
        patient = super().save(commit=False)
        if not patient.date:
            patient.date = timezone.now().date()
        if not patient.queue_number:
            patient.queue_number = Patient.get_next_queue_number(patient.date)
        if commit:
            patient.save()
        return patient

class PatientVitalsForm(forms.ModelForm):
    class Meta:
        model = PatientVitals
        fields = ['blood_pressure_systolic', 'blood_pressure_diastolic', 'weight', 'temperature', 
                 'heart_rate', 'respiratory_rate', 'oxygen_saturation', 'notes']
        widgets = {
            'blood_pressure_systolic': forms.NumberInput(attrs={'placeholder': '120', 'min': 60, 'max': 250}),
            'blood_pressure_diastolic': forms.NumberInput(attrs={'placeholder': '80', 'min': 40, 'max': 150}),
            'weight': forms.NumberInput(attrs={'placeholder': '70.5', 'step': '0.1', 'min': 0, 'max': 300}),
            'temperature': forms.NumberInput(attrs={'placeholder': '36.5', 'step': '0.1', 'min': 35, 'max': 42}),
            'heart_rate': forms.NumberInput(attrs={'placeholder': '72', 'min': 30, 'max': 200}),
            'respiratory_rate': forms.NumberInput(attrs={'placeholder': '16', 'min': 8, 'max': 40}),
            'oxygen_saturation': forms.NumberInput(attrs={'placeholder': '98', 'min': 70, 'max': 100}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Additional notes about vitals...'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        
        # Make all fields optional
        for field in self.fields.values():
            field.required = False

class LabRequestForm(forms.ModelForm):
    class Meta:
        model = LabRequest
        fields = ['test_types', 'urgency', 'clinical_notes']
        widgets = {
            'test_types': forms.Textarea(attrs={'rows': 4, 'placeholder': 'List the lab tests required (e.g., CBC, CMP, Lipid Panel, etc.)'}),
            'urgency': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'clinical_notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Reason for lab tests and relevant clinical information...'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['test_types'].widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        self.fields['clinical_notes'].widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class DoctorNoteForm(forms.ModelForm):
    class Meta:
        model = DoctorNote
        fields = ['chief_complaint', 'history_of_present_illness', 'examination_findings', 
                 'assessment', 'plan', 'prescription', 'follow_up_instructions', 'is_confidential']
        widgets = {
            'chief_complaint': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Patient\'s main reason for visit...'}),
            'history_of_present_illness': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Detailed history of present illness...'}),
            'examination_findings': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Physical examination findings...'}),
            'assessment': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Doctor\'s assessment and diagnosis...'}),
            'plan': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Treatment plan and next steps...'}),
            'prescription': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Prescribed medications with dosages...'}),
            'follow_up_instructions': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Follow-up care instructions...'}),
            'is_confidential': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-primary bg-slate-100 border-slate-300 rounded focus:ring-primary dark:focus:ring-primary dark:ring-offset-slate-800 focus:ring-2 dark:bg-slate-700 dark:border-slate-600'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name != 'is_confidential':
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['phone', 'email', 'profile_photo', 'address', 'assigned_doctor']
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': 'Phone number'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Email address'}),
            'profile_photo': forms.FileInput(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'address': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Your residential address (optional)'}),
            'assigned_doctor': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name != 'profile_photo':
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        
        # Filter assigned_doctor choices to only include doctors
        if 'assigned_doctor' in self.fields:
            from django.contrib.auth.models import User
            self.fields['assigned_doctor'].queryset = User.objects.filter(
                user_profile__role='doctor'
            )
            self.fields['assigned_doctor'].required = False
        
        # Make address and phone optional
        self.fields['address'].required = False
        self.fields['phone'].required = False

class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ['medications', 'diagnosis', 'instructions', 'is_active']
        widgets = {
            'medications': forms.Textarea(attrs={'rows': 4, 'placeholder': 'List prescribed medications with dosage and instructions...'}),
            'diagnosis': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Diagnosis for this prescription...'}),
            'instructions': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Special instructions for patient...'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-primary bg-slate-100 border-slate-300 rounded focus:ring-primary dark:focus:ring-primary dark:ring-offset-slate-800 focus:ring-2 dark:bg-slate-700 dark:border-slate-600'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name != 'is_active':
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class CardiologyActionForm(forms.ModelForm):
    class Meta:
        model = CardiologyAction
        fields = ['action_type', 'reason', 'urgency', 'status', 'notes']
        widgets = {
            'action_type': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'reason': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Reason for this cardiology action...'}),
            'urgency': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'status': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Additional notes...'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class ClinicPolicyForm(forms.ModelForm):
    class Meta:
        model = ClinicPolicy
        fields = ['reception_policy', 'developer_email']
        widgets = {
            'reception_policy': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'developer_email': forms.EmailInput(attrs={'placeholder': 'developer@example.com'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})

class PatientReportForm(forms.ModelForm):
    class Meta:
        model = PatientReport
        fields = ['patient_name', 'reg_no', 'phone', 'gender', 'ref_doctor', 'clinic_name', 
                 'location', 'specialization', 'patient', 'ivsdd', 'ivssd', 'lvdd', 'lvsd', 
                 'lvpwdd', 'lpwsd', 'ef_percent', 'aod', 'lad', 'rad', 'rvd', 'tapse', 
                 'comment', 'conclusion', 'conclusion_hl_lines', 'conclusion_hl_color']
        widgets = {
            'patient_name': forms.TextInput(attrs={'placeholder': 'Patient name'}),
            'reg_no': forms.TextInput(attrs={'placeholder': 'Registration number'}),
            'phone': forms.TextInput(attrs={'placeholder': 'Phone number'}),
            'gender': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'ref_doctor': forms.TextInput(attrs={'placeholder': 'Referring doctor'}),
            'clinic_name': forms.TextInput(attrs={'placeholder': 'Clinic name'}),
            'location': forms.TextInput(attrs={'placeholder': 'Location'}),
            'specialization': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'patient': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'ivsdd': forms.NumberInput(attrs={'placeholder': 'IVSDD'}),
            'ivssd': forms.NumberInput(attrs={'placeholder': 'IVSSD'}),
            'lvdd': forms.NumberInput(attrs={'placeholder': 'LVDD'}),
            'lvsd': forms.NumberInput(attrs={'placeholder': 'LVSD'}),
            'lvpwdd': forms.NumberInput(attrs={'placeholder': 'LVPWDD'}),
            'lpwsd': forms.NumberInput(attrs={'placeholder': 'LPWSD'}),
            'ef_percent': forms.NumberInput(attrs={'placeholder': 'EF%'}),
            'aod': forms.NumberInput(attrs={'placeholder': 'AOD'}),
            'lad': forms.NumberInput(attrs={'placeholder': 'LAD'}),
            'rad': forms.NumberInput(attrs={'placeholder': 'RAD'}),
            'rvd': forms.NumberInput(attrs={'placeholder': 'RVD'}),
            'tapse': forms.NumberInput(attrs={'placeholder': 'TAPSE'}),
            'comment': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Comment...'}),
            'conclusion': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Conclusion...'}),
            'conclusion_hl_lines': forms.TextInput(attrs={'placeholder': 'Line numbers to highlight (e.g., 1,3)'}),
            'conclusion_hl_color': forms.TextInput(attrs={'type': 'color', 'value': '#FFF59D', 'class': 'w-full h-10 px-2 py-1 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200 cursor-pointer'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if hasattr(field.widget, 'attrs'):
                if field_name == 'conclusion_hl_color':
                    # Color picker already has custom styling
                    continue
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
    
    def save(self, commit=True):
        report = super().save(commit=False)
        
        # Auto-capitalize each word in patient_name
        if report.patient_name:
            report.patient_name = ' '.join(word.capitalize() for word in report.patient_name.split())
        
        if commit:
            report.save()
        return report

class InventoryForm(forms.ModelForm):
    class Meta:
        model = Inventory
        fields = ['name', 'unit_type', 'quantity', 'units_per_box', 'box_quantity', 'unit_quantity', 
                 'sell_by_unit', 'cost_price', 'selling_price', 'box_price', 'production_date', 'expire_date', 'thumbnail']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Item name'}),
            'unit_type': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'quantity': forms.NumberInput(attrs={'min': 0, 'placeholder': 'Quantity'}),
            'units_per_box': forms.NumberInput(attrs={'min': 1, 'placeholder': 'Units per box (e.g., 100 tablets)'}),
            'box_quantity': forms.NumberInput(attrs={'min': 0, 'placeholder': 'Number of boxes'}),
            'unit_quantity': forms.NumberInput(attrs={'min': 0, 'placeholder': 'Individual units'}),
            'sell_by_unit': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-primary bg-slate-100 border-slate-300 rounded focus:ring-primary dark:focus:ring-primary dark:ring-offset-slate-800 focus:ring-2 dark:bg-slate-700 dark:border-slate-600'}),
            'cost_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Cost price (optional)'}),
            'selling_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Selling price'}),
            'box_price': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Box price (for full boxes)'}),
            'production_date': forms.DateInput(attrs={'type': 'date'}),
            'expire_date': forms.DateInput(attrs={'type': 'date'}),
            'thumbnail': forms.FileInput(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name not in ['thumbnail', 'sell_by_unit']:
                field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        
        # Make optional fields
        self.fields['cost_price'].required = False
        self.fields['production_date'].required = False
        self.fields['thumbnail'].required = False
        self.fields['units_per_box'].required = False
        self.fields['box_quantity'].required = False
        self.fields['unit_quantity'].required = False
        self.fields['sell_by_unit'].required = False
        self.fields['box_price'].required = False
        
        # Initially hide unit-specific fields
        self._update_field_visibility()
    
    def _update_field_visibility(self):
        """Show/hide fields based on unit_type selection"""
        unit_type = self.data.get('unit_type') if self.data else self.initial.get('unit_type', 'box')
        sell_by_unit = self.data.get('sell_by_unit') if self.data else self.initial.get('sell_by_unit', False)
        
        # Fields for unit-type items
        unit_fields = ['units_per_box', 'box_quantity', 'unit_quantity', 'sell_by_unit', 'selling_price', 'box_price']
        # Fields for non-unit items
        regular_fields = ['quantity']
        
        if unit_type == 'unit':
            # Show unit-specific fields, hide regular quantity
            for field in unit_fields:
                if field in self.fields:
                    if field == 'units_per_box':
                        self.fields[field].required = True  # Always required for unit type
                    elif field == 'selling_price':
                        self.fields[field].required = False  # Never required at field level - handle in clean()
                    elif field == 'box_price':
                        self.fields[field].required = False  # Never required at field level - handle in clean()
                    else:
                        self.fields[field].required = False
            for field in regular_fields:
                if field in self.fields:
                    self.fields[field].required = False
        else:
            # Show regular quantity, hide unit-specific fields
            for field in unit_fields:
                if field in self.fields:
                    self.fields[field].required = False
            for field in regular_fields:
                if field in self.fields:
                    self.fields[field].required = True
    
    def clean(self):
        cleaned_data = super().clean()
        production_date = cleaned_data.get('production_date')
        expire_date = cleaned_data.get('expire_date')
        unit_type = cleaned_data.get('unit_type')
        sell_by_unit = cleaned_data.get('sell_by_unit')
        selling_price = cleaned_data.get('selling_price')
        box_price = cleaned_data.get('box_price')
        units_per_box = cleaned_data.get('units_per_box')
        box_quantity = cleaned_data.get('box_quantity')
        unit_quantity = cleaned_data.get('unit_quantity')
        quantity = cleaned_data.get('quantity')
        
        # Validate that expire_date is after production_date if both are provided
        if production_date and expire_date:
            if expire_date <= production_date:
                raise forms.ValidationError(
                    "Expire date must be after the production date."
                )
        
        # Validate that expire_date is not in the past
        if expire_date and expire_date < timezone.now().date():
            raise forms.ValidationError(
                "Expire date cannot be in the past."
            )
        
        # Validate unit-type specific fields
        if unit_type == 'unit':
            if not units_per_box:
                raise forms.ValidationError(
                    "Units per box is required for tablet/capsule items."
                )
            if units_per_box and units_per_box < 1:
                raise forms.ValidationError(
                    "Units per box must be at least 1."
                )
            # Ensure at least one of box_quantity or unit_quantity is provided
            if not box_quantity and not unit_quantity:
                raise forms.ValidationError(
                    "Please provide either box quantity or unit quantity (or both)."
                )
            
            # Pricing validation for unit-type items
            if sell_by_unit:
                if not selling_price:
                    raise forms.ValidationError(
                        "Unit price is required when allowing individual unit sales."
                    )
                # Box price is optional when selling individual units
            else:
                # When individual sales are NOT allowed, box price is required
                if not box_price:
                    raise forms.ValidationError(
                        "Box price is required when individual unit sales are not allowed."
                    )
                # Unit price is optional when selling boxes only - no validation needed
        else:
            # For non-unit types, quantity and selling price should be provided
            if not quantity:
                raise forms.ValidationError(
                    "Quantity is required for this item type."
                )
            if not selling_price:
                raise forms.ValidationError(
                    "Selling price is required for this item type."
                )
        
        return cleaned_data

class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            'customer_name', 'phone_number', 'payment_method', 'cash_amount', 
            'zaad_amount', 'edahab_amount', 'promise_date', 'discount_percentage', 
            'discount_amount', 'vat_percentage', 'amount_paid', 'remarks'
        ]
        widgets = {
            'customer_name': forms.TextInput(attrs={'placeholder': 'Customer name'}),
            'phone_number': forms.TextInput(attrs={'placeholder': 'Phone number'}),
            'payment_method': forms.Select(attrs={'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'cash_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Cash amount'}),
            'zaad_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Zaad amount'}),
            'edahab_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Edahab amount'}),
            'promise_date': forms.DateInput(attrs={'type': 'date'}),
            'discount_percentage': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'max': '100', 'placeholder': 'Discount %'}),
            'discount_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Discount amount'}),
            'vat_percentage': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'max': '100', 'placeholder': 'VAT %'}),
            'amount_paid': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Amount paid'}),
            'remarks': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Additional remarks (optional)'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            field.widget.attrs.update({'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'})
        
        # Make optional fields
        self.fields['promise_date'].required = False
        self.fields['cash_amount'].required = False
        self.fields['zaad_amount'].required = False
        self.fields['edahab_amount'].required = False
        self.fields['discount_percentage'].required = False
        self.fields['discount_amount'].required = False
        self.fields['vat_percentage'].required = False
        self.fields['amount_paid'].required = False
        self.fields['remarks'].required = False
    
    def clean(self):
        cleaned_data = super().clean()
        payment_method = cleaned_data.get('payment_method')
        cash_amount = cleaned_data.get('cash_amount')
        zaad_amount = cleaned_data.get('zaad_amount')
        edahab_amount = cleaned_data.get('edahab_amount')
        amount_paid = cleaned_data.get('amount_paid')
        total_amount = cleaned_data.get('total_amount')
        
        # Validate payment method amounts
        if payment_method == 'hybrid':
            if not cash_amount and not zaad_amount and not edahab_amount:
                raise forms.ValidationError(
                    "At least one payment amount is required for hybrid payment method."
                )
            # Calculate total paid from hybrid amounts
            total_paid = 0
            if cash_amount:
                total_paid += cash_amount
            if zaad_amount:
                total_paid += zaad_amount
            if edahab_amount:
                total_paid += edahab_amount
            if total_paid <= 0:
                raise forms.ValidationError(
                    "Total payment amount must be greater than 0 for hybrid payments."
                )
        elif payment_method in ['cash', 'zaad', 'edahab']:
            # For single payment methods, amount_paid should match the payment amount
            if amount_paid and amount_paid <= 0:
                raise forms.ValidationError(
                    "Amount paid must be greater than 0."
                )
        
        # Validate promise date requirement
        if total_amount and amount_paid and amount_paid < total_amount:
            if not cleaned_data.get('promise_date'):
                raise forms.ValidationError(
                    "Promise date is required when amount paid is less than total amount."
                )
        
        return cleaned_data

class ExchangeRateForm(forms.ModelForm):
    class Meta:
        model = ExchangeRate
        fields = ['date', 'usd_to_slsh']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
            'usd_to_slsh': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Exchange rate (1 USD = X SLSH)', 'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set default date to today if not editing
        if not self.instance.pk:
            self.fields['date'].initial = timezone.now().date()
        
        # Add help text and styling
        self.fields['date'].help_text = "Date for this exchange rate"
        self.fields['usd_to_slsh'].help_text = "Enter the exchange rate: 1 USD = X SLSH"
    
    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('date')
        usd_to_slsh = cleaned_data.get('usd_to_slsh')
        
        # Validate exchange rate is positive
        if usd_to_slsh and usd_to_slsh <= 0:
            raise forms.ValidationError("Exchange rate must be greater than 0.")
        
        # Validate date is not in the future
        if date and date > timezone.now().date():
            raise forms.ValidationError("Exchange rate date cannot be in the future.")
        
        return cleaned_data

class ExpenseForm(forms.ModelForm):
    """Form for adding expenses"""
    class Meta:
        model = Expense
        fields = ['expense_name', 'currency', 'amount', 'date']
        widgets = {
            'expense_name': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200',
                'placeholder': 'Enter expense name (e.g., Office Rent, Electricity, Supplies)'
            }),
            'currency': forms.Select(attrs={
                'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200',
            }),
            'amount': forms.NumberInput(attrs={
                # Leave room for the "$" prefix shown in the template
                'class': 'w-full pl-8 pr-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200',
                'placeholder': '0.00',
                'min': '0',
                'step': '0.01'
            }),
            'date': forms.DateInput(attrs={
                'class': 'w-full px-3 py-2 border border-slate-300/50 dark:border-slate-600/50 rounded-xl bg-white/50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-500 dark:placeholder-slate-400 focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all duration-200',
                'type': 'date'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set default date to today if no date is provided
        if not self.instance.date and not self.initial.get('date'):
            self.initial['date'] = timezone.now().date()
    
    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount and amount <= 0:
            raise forms.ValidationError("Expense amount must be greater than 0.")
        return amount
    
    def clean_date(self):
        date = self.cleaned_data.get('date')
        if date and date > timezone.now().date():
            raise forms.ValidationError("Expense date cannot be in the future.")
        return date

