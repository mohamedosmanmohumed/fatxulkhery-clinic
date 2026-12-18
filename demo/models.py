from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
import uuid
import random
from django.utils import timezone

class Clinic(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    logo = models.ImageField(upload_to='clinic_logos/', blank=True, null=True)
    email = models.EmailField()
    app_password = models.CharField(max_length=200, help_text="Gmail app password for sending emails")
    address = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name

class ClinicPolicy(models.Model):
    POLICY_CHOICES = [
        ('centralized', 'Centralized Reception - One receptionist registers all patients'),
        ('decentralized', 'Decentralized Reception - Each doctor has their own receptionist'),
    ]
    
    clinic = models.OneToOneField(Clinic, on_delete=models.CASCADE, related_name='policy')
    reception_policy = models.CharField(max_length=20, choices=POLICY_CHOICES, default='centralized')
    developer_email = models.EmailField(max_length=254, blank=True, null=True, 
                                   help_text="Developer email for sending verification codes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.clinic.name} - {self.get_reception_policy_display()}"

class Specialization(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = "Specialization"
        verbose_name_plural = "Specializations"

class DoctorProfile(models.Model):
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='doctor_profile')
    specialization = models.ForeignKey(Specialization, on_delete=models.SET_NULL, null=True, blank=True)
    license_number = models.CharField(max_length=50, blank=True, null=True)
    experience_years = models.PositiveIntegerField(default=0)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    available_days = models.CharField(max_length=100, help_text="e.g., Monday, Tuesday, Wednesday")
    available_time_start = models.TimeField(null=True, blank=True)
    available_time_end = models.TimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Dr. {self.user.get_full_name() or self.user.username}"

class UserProfile(models.Model):
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='user_profile')
    ROLE_CHOICES = [
        ('developer', 'Developer'),
        ('admin', 'Admin'),
        ('doctor', 'Doctor'),
        ('reception', 'Reception'),
        ('lab', 'Lab Technician'),
        ('cashier', 'Cashier'),
        ('accountant', 'Accountant'),
    ]
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='admin')
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(max_length=254, blank=True, null=True)
    email_verified = models.BooleanField(default=False)
    profile_photo = models.ImageField(upload_to='profile_photos/', blank=True, null=True, 
                               help_text="Upload your profile photo")
    address = models.TextField(blank=True, null=True, help_text="Residential address (optional)")
    assigned_doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, 
                                      related_name='assigned_receptionists', help_text="For decentralized policy")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"
    
    @property
    def full_name(self):
        """Get user's full name"""
        if self.user.first_name and self.user.last_name:
            return f"{self.user.first_name} {self.user.last_name}"
        return self.user.username

class EmailVerification(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='email_verifications')
    email = models.EmailField(max_length=254)
    verification_code = models.CharField(max_length=6)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    def __str__(self):
        return f"Verification for {self.email}"
    
    @classmethod
    def generate_code(cls):
        return ''.join([str(random.randint(0, 9)) for _ in range(6)])
    
    def is_expired(self):
        return timezone.now() > self.expires_at

class PasswordReset(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='password_resets')
    email = models.EmailField(max_length=254)
    reset_code = models.CharField(max_length=6)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    def __str__(self):
        return f"Password reset for {self.email}"
    
    @classmethod
    def generate_code(cls):
        return ''.join([str(random.randint(0, 9)) for _ in range(6)])
    
    def is_expired(self):
        return timezone.now() > self.expires_at

class Patient(models.Model):
    PAID_CHOICES = [
        ('paid', 'Paid'),
        ('not_paid', 'Not Paid'),
        ('jawaab', 'Jawaab (Follow-up)'),
    ]
    
    STATUS_CHOICES = [
        ('waiting', 'Waiting'),
        ('entered', 'Entered Doctor'),
        ('cancelled', 'Cancelled'),
    ]

    SOURCE_CHOICES = [
        ('reception', 'Reception'),
        ('lab_walkin', 'Lab Walk-in'),
    ]
    
    fullname = models.CharField(max_length=200)
    phone = models.CharField(max_length=20, validators=[
        RegexValidator(regex=r'^[\d\s\-\(\)\+]+$', message="Phone number can only contain digits, spaces, hyphens, parentheses, and plus sign."),
        RegexValidator(regex=r'^(?=.*\d{7})[\d\s\-\(\)\+]+$', message="Phone number must contain at least 7 digits.")
    ])
    age = models.PositiveIntegerField(null=True, blank=True, help_text="Optional field")
    paid_status = models.CharField(max_length=10, choices=PAID_CHOICES, default='not_paid')
    reference_number = models.CharField(max_length=50, null=True, blank=True, 
                                      help_text="Enter patient's previous registration or reference number (optional)")
    queue_number = models.PositiveIntegerField(null=True, blank=True, help_text="Daily queue number")
    date = models.DateField(help_text="Registration date")
    entered_status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='waiting')
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='reception',
                              help_text="Where this patient was registered from")
    assigned_doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, 
                                       related_name='assigned_patients', help_text="Doctor assigned to this patient")
    is_cancelled = models.BooleanField(default=False, help_text="Mark patient as cancelled/refunded")
    cancelled_at = models.DateTimeField(null=True, blank=True, help_text="When the patient was cancelled")
    cancelled_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, 
                                    related_name='cancelled_patients', help_text="User who cancelled the patient")
    cancellation_reason = models.TextField(blank=True, null=True, help_text="Reason for cancellation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['date', 'queue_number']
        # Remove unique_together constraint to allow multiple jawaab patients per day
        # Queue numbers should be unique only for regular patients, not follow-up patients
        verbose_name = "Patient"
        verbose_name_plural = "Patients"
    
    def save(self, *args, **kwargs):
        # Auto-capitalize each word in fullname
        if self.fullname:
            self.fullname = ' '.join(word.capitalize() for word in self.fullname.split())
        super().save(*args, **kwargs)
    
    def __str__(self):
        if self.queue_number:
            return f"{self.fullname} - #{self.queue_number} ({self.date})"
        else:
            return f"{self.fullname} - {self.paid_status} ({self.date})"
    
    @classmethod
    def get_next_queue_number(cls, date):
        """Get the next queue number for a given date (excluding jawaab and cancelled patients)"""
        last_patient = cls.objects.filter(
            date=date
        ).exclude(
            paid_status='jawaab'
        ).exclude(
            is_cancelled=True
        ).order_by('-queue_number').first()
        return (last_patient.queue_number + 1) if last_patient else 1
    
    @classmethod
    def get_next_queue_number_for_all(cls, date):
        """Get the next queue number for a given date (including all patients for proper FIFO, excluding cancelled)"""
        last_patient = cls.objects.filter(
            date=date
        ).exclude(
            is_cancelled=True
        ).order_by('-queue_number').first()
        return (last_patient.queue_number + 1) if last_patient else 1
    
    def cancel_patient(self, cancelled_by, reason=""):
        """Cancel a patient (for refund) and compact remaining waiting queue numbers."""
        from django.utils import timezone
        from django.db.models import Max

        patient_date = self.date
        self.is_cancelled = True
        self.entered_status = 'cancelled'
        self.cancelled_at = timezone.now()
        self.cancelled_by = cancelled_by
        self.cancellation_reason = reason
        self.save()
        self.realign_waiting_queue(patient_date)

    @classmethod
    def realign_waiting_queue(cls, date):
        """Keep waiting queue numbers consecutive after a cancellation."""
        from django.db.models import Max

        max_entered = cls.objects.filter(
            date=date,
            entered_status='entered',
            is_cancelled=False,
        ).exclude(
            paid_status='jawaab'
        ).exclude(
            source='lab_walkin'
        ).exclude(
            queue_number__isnull=True
        ).aggregate(Max('queue_number'))['queue_number__max'] or 0

        waiting_patients = list(
            cls.objects.filter(
                date=date,
                entered_status='waiting',
                is_cancelled=False,
            ).exclude(
                paid_status='jawaab'
            ).exclude(
                source='lab_walkin'
            ).exclude(
                queue_number__isnull=True
            ).order_by('queue_number', 'created_at')
        )

        # Avoid unique collisions while shifting numbers downward.
        for offset, patient in enumerate(reversed(waiting_patients), 1):
            patient.queue_number = 100000 + offset
            patient.save(update_fields=['queue_number'])

        for index, patient in enumerate(waiting_patients, max_entered + 1):
            if patient.queue_number != index:
                patient.queue_number = index
                patient.save(update_fields=['queue_number'])

class DoctorAssignment(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='doctor_assignments')
    doctor = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='patient_assignments')
    assigned_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        unique_together = ['patient', 'doctor']
    
    def __str__(self):
        return f"{self.patient.fullname} -> Dr. {self.doctor.get_full_name() or self.doctor.username}"

class PatientVitals(models.Model):
    patient = models.OneToOneField(Patient, on_delete=models.CASCADE, related_name='vitals')
    blood_pressure_systolic = models.PositiveIntegerField(null=True, blank=True, help_text="Systolic BP (mmHg)")
    blood_pressure_diastolic = models.PositiveIntegerField(null=True, blank=True, help_text="Diastolic BP (mmHg)")
    weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="Weight (kg)")
    temperature = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True, help_text="Temperature (°C)")
    heart_rate = models.PositiveIntegerField(null=True, blank=True, help_text="Heart rate (bpm)")
    respiratory_rate = models.PositiveIntegerField(null=True, blank=True, help_text="Respiratory rate (breaths/min)")
    oxygen_saturation = models.PositiveIntegerField(null=True, blank=True, help_text="Oxygen saturation (%)")
    notes = models.TextField(blank=True, null=True, help_text="Additional vitals notes")
    recorded_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Vitals for {self.patient.fullname} - {self.patient.date}"
    
    @property
    def blood_pressure(self):
        if self.blood_pressure_systolic and self.blood_pressure_diastolic:
            return f"{self.blood_pressure_systolic}/{self.blood_pressure_diastolic}"
        return None

class LabTest(models.Model):
    CATEGORY_CHOICES = [
        ('hematology', 'Hematology'),
        ('biochemistry', 'Biochemistry'),
        ('microbiology', 'Microbiology'),
        ('immunology', 'Immunology'),
        ('toxicology', 'Toxicology'),
        ('endocrinology', 'Endocrinology'),
        ('cardiology', 'Cardiology & Cardiac Markers'),
        ('hormonal', 'Hormonal'),
        ('other', 'Other'),
    ]
    
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True, help_text="Test Code or LOINC")
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='biochemistry')
    specimen_type = models.CharField(max_length=100, default='Serum / Whole Blood')
    
    # Panel configuration
    is_panel = models.BooleanField(default=False, help_text="Check if this is a master panel containing sub-tests")
    parent_panel = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='sub_tests', help_text="Parent master panel if this is a sub-test")
    
    # Reference range configuration
    normal_range_min = models.FloatField(null=True, blank=True, help_text="Minimum normal numeric value")
    normal_range_max = models.FloatField(null=True, blank=True, help_text="Maximum normal numeric value")
    normal_range_text = models.CharField(max_length=200, blank=True, help_text="Text-based range (e.g. Negative, Non-reactive)")
    unit = models.CharField(max_length=50, blank=True, help_text="Measurement unit (e.g. mg/dL, g/dL, U/L)")
    
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    turnaround_time = models.IntegerField(default=24, help_text="Turnaround time in hours")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.code})"
    
    class Meta:
        ordering = ['category', 'name']
        verbose_name = "Lab Test / Master Panel"
        verbose_name_plural = "Lab Tests / Master Panels"
        
    def get_reference_range_display(self):
        if self.normal_range_min is not None and self.normal_range_max is not None:
            return f"{self.normal_range_min} - {self.normal_range_max} {self.unit}"
        return self.normal_range_text or "N/A"

class LabRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent_to_lab', 'Sent to Lab'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    SOURCE_CHOICES = [
        ('doctor', 'Doctor Order'),
        ('walkin', 'Walk-in Patient'),
    ]
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='lab_requests')
    doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    request_source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='doctor')
    test_types = models.TextField(help_text="List of lab tests requested")
    urgency = models.CharField(max_length=20, choices=[
        ('routine', 'Routine'),
        ('urgent', 'Urgent'),
        ('stat', 'STAT'),
    ], default='routine')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    clinical_notes = models.TextField(blank=True, null=True, help_text="Reason for lab tests")
    results_summary = models.TextField(blank=True, null=True, help_text="Lab findings and test results")
    specimen_barcode = models.CharField(max_length=50, blank=True, null=True, help_text="Specimen barcode for tracking")
    performed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='performed_lab_requests')
    sent_to_lab_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Lab Request for {self.patient.fullname} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
    
    @classmethod
    def generate_next_barcode(cls):
        from django.utils import timezone
        now = timezone.now()
        month_letter = now.strftime('%B')[0].upper()
        year_digits = now.strftime('%y')
        prefix = f"{month_letter}{year_digits}-"
        
        last_request = cls.objects.filter(specimen_barcode__startswith=prefix).order_by('-specimen_barcode').first()
        
        if last_request and last_request.specimen_barcode:
            try:
                last_number = int(last_request.specimen_barcode[len(prefix):])
                next_number = last_number + 1
            except ValueError:
                next_number = 1
        else:
            next_number = 1
            
        return f"{prefix}{next_number:04d}"

    class Meta:
        ordering = ['-created_at']

class DoctorNote(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='doctor_notes')
    doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    chief_complaint = models.TextField(help_text="Patient's chief complaint")
    history_of_present_illness = models.TextField(blank=True, null=True, help_text="HPI details")
    examination_findings = models.TextField(blank=True, null=True, help_text="Physical examination findings")
    assessment = models.TextField(help_text="Doctor's assessment/diagnosis")
    plan = models.TextField(help_text="Treatment plan")
    prescription = models.TextField(blank=True, null=True, help_text="Prescribed medications")
    follow_up_instructions = models.TextField(blank=True, null=True, help_text="Follow-up care instructions")
    is_confidential = models.BooleanField(default=False, help_text="Mark as confidential note")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Doctor Note for {self.patient.fullname} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
    
    class Meta:
        ordering = ['-created_at']

class Prescription(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='prescriptions')
    doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    medications = models.TextField(help_text="List of prescribed medications with dosage and instructions")
    diagnosis = models.TextField(help_text="Diagnosis for this prescription")
    instructions = models.TextField(blank=True, null=True, help_text="Special instructions for patient")
    is_active = models.BooleanField(default=True, help_text="Whether this prescription is currently active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Prescription for {self.patient.fullname} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
    
    class Meta:
        ordering = ['-created_at']

class CardiologyAction(models.Model):
    ACTION_CHOICES = [
        ('ecg', 'ECG'),
        ('echocardiogram', 'Echocardiogram'),
        ('both', 'ECG + Echocardiogram'),
    ]
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='cardiology_actions')
    doctor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    reason = models.TextField(help_text="Reason for this cardiology action")
    urgency = models.CharField(max_length=20, choices=[
        ('routine', 'Routine'),
        ('urgent', 'Urgent'),
        ('stat', 'STAT'),
    ], default='routine')
    status = models.CharField(max_length=20, choices=[
        ('requested', 'Requested'),
        ('scheduled', 'Scheduled'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ], default='requested')
    notes = models.TextField(blank=True, null=True, help_text="Additional notes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.get_action_type_display()} for {self.patient.fullname} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
    
    class Meta:
        ordering = ['-created_at']

class PatientReport(models.Model):
    """Stores medical report data for different specializations."""
    # Personal information
    patient_name = models.CharField(max_length=255)
    reg_no = models.CharField(max_length=50)
    phone = models.CharField(max_length=30, blank=True)
    GENDER_CHOICES = (
        ("M", "Male"),
        ("F", "Female"),
    )
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, default="M")
    ref_doctor = models.CharField(max_length=255, default="Dr. Hussein M. Mohamed")
    clinic_name = models.CharField(max_length=255, default="Fathul Khair Clinic")
    location = models.CharField(max_length=255, default="Hargeisa, Somaliland")
    specialization = models.ForeignKey(Specialization, on_delete=models.SET_NULL, null=True, blank=True, 
                                    help_text="Medical specialization for this report")
    patient = models.ForeignKey(Patient, on_delete=models.SET_NULL, null=True, blank=True, 
                               help_text="Link to patient record")

    # Table 1 - Dimensions (integers, UI shows mm)
    ivsdd = models.IntegerField("IVSDD")
    ivssd = models.IntegerField("IVSSD")
    lvdd = models.IntegerField("LVDD")
    lvsd = models.IntegerField("LVSD")
    lvpwdd = models.IntegerField("LVPWDD")
    lpwsd = models.IntegerField("LPWSD")

    # Table 2 - Functional / Chamber Measures (integers; ef_percent shows % in UI)
    ef_percent = models.IntegerField("EF%")
    aod = models.IntegerField("AOD")
    lad = models.IntegerField("LAD")
    rad = models.IntegerField("RAD")
    rvd = models.IntegerField("RVD")
    tapse = models.IntegerField("TAPSE")

    # Other fields
    comment = models.CharField(max_length=1000, blank=True)
    conclusion = models.TextField(blank=True, help_text="Use <hl>highlighted text</hl> to highlight important findings")
    # New: user-friendly highlighting without tags
    # Comma-separated 1-based line numbers from the conclusion to highlight, e.g., "1,3"
    conclusion_hl_lines = models.CharField(max_length=100, blank=True, default="", help_text="Comma-separated conclusion line numbers to highlight (1-based)")
    # Hex color string like #FFF59D for the highlight background
    conclusion_hl_color = models.CharField(max_length=7, blank=True, default="#FFF59D")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.patient_name} ({self.reg_no})"

    def generate_comment(self) -> str:
        """Generate a detailed, four-chamber narrative comment based on numbers.

        Ranges (simplified adults):
        - LVDD mm (sex-specific):
          Male: <42 small, 42-58 normal, >58 dilated
          Female: <38 small, 38-52 normal, >52 dilated
        - EF %: <30 severe , 30-44 moderate , 45-54 mild , 55 normal
        - LAD mm (sex-specific): Male >40 enlarged; Female >38 enlarged
        - RAD mm: >40 enlarged
        - RVD mm: >35 enlarged
        - TAPSE mm: <17 RV systolic dysfunction
        - AOD mm (sex-specific, simplified): Male >36 dilated; Female >34 dilated

        Output paragraphs:
        1) LV size and systolic function with measured values and thresholds
        2) LA, RA sizes
        3) RV size and function (TAPSE) with numbers
        4) Aortic root if abnormal; otherwise a brief normal note
        """
        parts = []

        # Helper safeguards
        def val(v):
            return None if v is None else int(v)

        ef = val(self.ef_percent)
        lvdd = val(self.lvdd)
        tapse = val(self.tapse)
        lad = val(self.lad)
        rad = val(self.rad)
        rvd = val(self.rvd)
        aod = val(self.aod)

        # Paragraph 1: Left ventricle size and systolic function
        lv_size_phrase = None
        if lvdd is not None:
            is_male = (self.gender == "M")
            # Sex-specific LVDD thresholds
            lv_dilated_thr = 58 if is_male else 52
            lv_small_thr = 42 if is_male else 38
            if lvdd > lv_dilated_thr:
                lv_size_phrase = "dilated"
            elif lvdd < lv_small_thr:
                lv_size_phrase = "small"
            else:
                lv_size_phrase = "normal"

        # Wall thickness and LV hypertrophy (IVS and posterior wall, diastolic)
        # ASE/EACVI typical cutoffs (mm):
        # Men: normal 11, mild 12-13, moderate 14-15, severe 16
        # Women: normal 10, mild 11-12, moderate 13-14, severe 15
        def wall_severity(th_mm: int, male: bool) -> str:
            if th_mm is None:
                return ""
            if male:
                if th_mm >= 16:
                    return "severe"
                if th_mm >= 14:
                    return "moderate"
                if th_mm >= 12:
                    return "mild"
                return "normal"
            else:
                if th_mm >= 15:
                    return "severe"
                if th_mm >= 13:
                    return "moderate"
                if th_mm >= 11:
                    return "mild"
                return "normal"

        is_male = (self.gender == "M")
        ivsdd_sev = wall_severity(val(self.ivsdd), is_male)
        lvpwdd_sev = wall_severity(val(self.lvpwdd), is_male)
        # Decide LV hypertrophy summary
        lv_hypertrophy = None
        if ivsdd_sev in ("mild", "moderate", "severe") or lvpwdd_sev in ("mild", "moderate", "severe"):
            # choose worst severity between septal and posterior wall
            order = {"normal": 0, "mild": 1, "moderate": 2, "severe": 3}
            worst = ivsdd_sev if order.get(ivsdd_sev, 0) >= order.get(lvpwdd_sev, 0) else lvpwdd_sev
            lv_hypertrophy = f"{worst} left ventricular hypertrophy"

        ef_phrase = None
        if ef is not None:
            is_male = (self.gender == "M")
            # ASE/EACVI sex-specific EF categories
            # Normal: men 52, women 54
            # Mildly reduced: men 41-51, women 41-53
            # Moderately reduced: 30-40 (both)
            # Severely reduced: <30 (both)
            normal_cut = 52 if is_male else 54
            if ef < 30:
                ef_phrase = "severely reduced systolic function"
            elif ef <= 40:
                ef_phrase = "moderately reduced systolic function"
            elif ef < normal_cut:
                ef_phrase = "mildly reduced systolic function"
            else:
                ef_phrase = "normal systolic function"

        # Build LV sentence closely matching professional narrative
        if ef_phrase:
            # Decide diastolic dysfunction phrase for reduced EF
            if ef is not None and ef < 55:
                diastolic_phrase = " and grade one diastolic dysfunction"
            else:
                diastolic_phrase = ""

            size_word = lv_size_phrase or "normal"
            # Normalize mild/moderate/severe wording to start the clause
            if "mildly" in ef_phrase:
                lv_sentence = (
                    f"Left ventricle is {size_word} in size with mildly reduced systolic function"
                    f"{diastolic_phrase}."
                )
            elif "moderately" in ef_phrase:
                lv_sentence = (
                    f"Left ventricle is {size_word} in size with moderately reduced systolic function"
                    f"{diastolic_phrase}."
                )
            elif "severely" in ef_phrase:
                lv_sentence = (
                    f"Left ventricle is {size_word} in size with severely reduced systolic function"
                    f"{diastolic_phrase}."
                )
            else:
                lv_sentence = (
                    f"Left ventricle is {size_word} in size with normal systolic function."
                )
            parts.append(lv_sentence)
            if lv_hypertrophy:
                parts.append(f"Wall thickness: {lv_hypertrophy}.")
        else:
            base = "Left ventricle is normal in size and systolic function."
            if lv_hypertrophy:
                base += f" Wall thickness: {lv_hypertrophy}."
            parts.append(base)

        # Paragraph 2: Left and right atrial sizes (concise statement)
        la_desc = "normal size"
        if lad is not None:
            is_male = (self.gender == "M")
            la_enlarged_thr = 40 if is_male else 38
            if lad > la_enlarged_thr:
                la_desc = "enlarged"
        ra_desc = "normal size"
        if rad is not None and rad > 40:
            ra_desc = "enlarged"
        parts.append(
            f"Aortic valve and left atrium are { 'normal' if la_desc == 'normal size' else 'abnormal' }."
        )

        # Paragraph 3: Right ventricle overview with TAPSE
        rv_size_desc = "normal size"
        # ASE/EACVI RV basal diameter abnormal if >41 mm
        if rvd is not None and rvd > 41:
            rv_size_desc = "enlarged"
        rv_fx_desc = "normal systolic function"
        if tapse is not None and tapse < 17:
            rv_fx_desc = "systolic dysfunction (TAPSE <17 mm)"
        # Remove explicit numbers; keep clinical explanation
        if "TAPSE" in rv_fx_desc:
            rv_fx_text = "reduced longitudinal systolic excursion at the tricuspid annulus"
        else:
            rv_fx_text = "preserved longitudinal systolic excursion"
        parts.append(
            f"Right ventricle: {rv_size_desc} with {rv_fx_text}."
        )

        # Paragraph 4: Aorta note
        if aod is not None:
            is_male = (self.gender == "M")
            aod_dilated_thr = 36 if is_male else 34
            if aod > aod_dilated_thr:
                parts.append("Aortic root is dilated relative to expected dimensions for adults.")

        # Paragraph 5: Regional wall motion and valvular regurgitation per sample style
        # Add apical hypokinesy line when systolic function is reduced; mirrors shared example
        if ef is not None and ef < 55:
            parts.append("There is an apical regions hypokinesy.")
        # Valvular statements as in sample
        parts.append("There is a mild mitral regurgitation")
        parts.append(
            "Right ventricle, pulmonic valve and right atrium are normal. "
            "There is a mild tricuspid regurgitation with moderate pulmonary hypertension."
        )

        return "\n".join(parts)

    def generate_conclusion(self) -> str:
        """Return a concise, bullet-like conclusion using sex-specific thresholds.

        Bullets order:
        - Left ventricle systolic function (by EF)
        - Left atrium size (by LAD)
        - Right ventricle size/function (by RVD/TAPSE)
        - Right atrium size (by RAD)
        - Aortic root (by AOD)

        Thresholds mirror generate_comment() and adapt by gender for LAD and AOD,
        and LVDD is not explicitly used here (kept for narrative in comment).
        """
        def val(v):
            return None if v is None else int(v)

        ef = val(self.ef_percent)
        lvdd = val(self.lvdd)
        lad = val(self.lad)
        rad = val(self.rad)
        rvd = val(self.rvd)
        tapse = val(self.tapse)
        aod = val(self.aod)

        is_male = (self.gender == "M")
        la_enlarged_thr = 40 if is_male else 38
        aod_dilated_thr = 36 if is_male else 34

        # Wall thickness severity helper (duplicate of comment logic for independence)
        def wall_severity(th_mm: int, male: bool) -> str:
            if th_mm is None:
                return ""
            if male:
                if th_mm >= 16:
                    return "severe"
                if th_mm >= 14:
                    return "moderate"
                if th_mm >= 12:
                    return "mild"
                return "normal"
            else:
                if th_mm >= 15:
                    return "severe"
                if th_mm >= 13:
                    return "moderate"
                if th_mm >= 11:
                    return "mild"
                return "normal"

        ivsdd_val = val(self.ivsdd)
        lvpwdd_val = val(self.lvpwdd)
        ivsdd_sev = wall_severity(ivsdd_val, is_male)
        lvpwdd_sev = wall_severity(lvpwdd_val, is_male)

        bullets = []

        # LV bullet using ASE/EACVI sex-specific EF bands
        if ef is not None:
            is_male = (self.gender == "M")
            normal_cut = 52 if is_male else 54
            if ef < 30:
                severity = "Severely "
            elif ef <= 40:
                severity = "Moderately "
            elif ef < normal_cut:
                severity = "Mildly "
            else:
                severity = None
        else:
            severity = None

        if severity is not None:
            bullets.append(severity + "Left ventricle reduced systolic function with grade one diastolic dysfunction")
        else:
            bullets.append("Left ventricle normal systolic function")

        # Regional wall motion
        if severity is not None:
            bullets.append("Apical regions hypokinesy")

        # Left atrium
        if lad is not None and lad > la_enlarged_thr:
            bullets.append("Left atrium enlarged")
        else:
            bullets.append("Left atrium normal size")

        # Right ventricle
        rv_size_abn = (rvd is not None and rvd > 41)
        rv_fx_abn = (tapse is not None and tapse < 17)
        if rv_size_abn and rv_fx_abn:
            bullets.append("Right ventricle enlarged with systolic dysfunction")
        elif rv_size_abn:
            bullets.append("Right ventricle enlarged with preserved systolic function")
        elif rv_fx_abn:
            bullets.append("Right ventricle normal size with systolic dysfunction")
        else:
            bullets.append("Right ventricle normal size and systolic function")

        # Right atrium
        if rad is not None and rad > 40:
            bullets.append("Right atrium enlarged")
        else:
            bullets.append("Right atrium normal size")

        # Tricuspid + pulmonary hypertension (sample style)
        bullets.append("Mild tricuspid regurgitation with moderate pulmonary hypertension")
        # Mitral regurgitation
        bullets.append("Mild mitral regurgitation")

        # Aortic root
        if aod is not None and aod > aod_dilated_thr:
            bullets.append("Dilated aortic root")
        else:
            bullets.append("Aortic root normal size")

        return "\n".join(bullets)

    def save(self, *args, **kwargs):
        # Only auto-generate when fields are blank AND all measurements are present
        def has_all_measurements(obj) -> bool:
            required = [
                obj.ivsdd, obj.ivssd, obj.lvdd, obj.lvsd, obj.lvpwdd, obj.lpwsd,
                obj.ef_percent, obj.aod, obj.lad, obj.rad, obj.rvd, obj.tapse,
                obj.gender,
            ]
            return all(v is not None and str(v) != "" for v in required)

        if (not self.comment or not self.conclusion) and has_all_measurements(self):
            if not self.comment:
                self.comment = (self.generate_comment() or "")[:1000]
            if not self.conclusion:
                self.conclusion = (self.generate_conclusion() or "")[:1000]
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-created_at']

class Inventory(models.Model):
    UNIT_TYPE_CHOICES = [
        ('box', 'Box Only'),
        ('unit', 'Individual Units (Tablets/Capsules)'),
        ('liquid', 'Liquid (ml/L)'),
        ('injection', 'Injection (Vials/Ampoules)'),
    ]
    
    name = models.CharField(max_length=200, help_text="Name of the inventory item")
    unit_type = models.CharField(max_length=20, choices=UNIT_TYPE_CHOICES, default='box', 
                                help_text="Type of inventory unit")
    quantity = models.PositiveIntegerField(default=0, help_text="Available quantity (for box/liquid/injection items)")
    units_per_box = models.PositiveIntegerField(null=True, blank=True, 
                                               help_text="Number of tablets/capsules per box (for unit-type items)")
    box_quantity = models.PositiveIntegerField(default=0, 
                                             help_text="Number of full boxes in stock (for unit-type items)")
    unit_quantity = models.PositiveIntegerField(default=0, 
                                               help_text="Number of individual units in stock (for unit-type items)")
    sell_by_unit = models.BooleanField(default=False, 
                                      help_text="Allow selling individual units (for unit-type items)")
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Cost price (optional)")
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Selling price")
    box_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, 
                                   help_text="Box price (for unit-type items when selling full boxes)")
    production_date = models.DateField(null=True, blank=True, help_text="Production date (optional)")
    expire_date = models.DateField(help_text="Expiration date (required)")
    thumbnail = models.ImageField(upload_to='inventory_thumbnails/', null=True, blank=True, help_text="Thumbnail image of the item (optional)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='inventory_items')
    
    def __str__(self):
        if self.unit_type == 'unit':
            return f"{self.name} ({self.box_quantity} boxes, {self.unit_quantity} units)"
        return f"{self.name} (Qty: {self.quantity})"
    
    class Meta:
        ordering = ['name']
        verbose_name = "Inventory Item"
        verbose_name_plural = "Inventory"
    
    @property
    def is_expired(self):
        """Check if item is expired"""
        from django.utils import timezone
        return timezone.now().date() > self.expire_date
    
    @property
    def days_until_expiry(self):
        """Days remaining until expiration"""
        from django.utils import timezone
        delta = self.expire_date - timezone.now().date()
        return delta.days if delta.days > 0 else 0
    
    @property
    def has_thumbnail(self):
        """Check if item has a thumbnail image"""
        return bool(self.thumbnail)
    
    @property
    def thumbnail_url(self):
        """Get thumbnail URL or default placeholder"""
        if self.thumbnail:
            return self.thumbnail.url
        return '/static/images/placeholder-drug.png'
    
    @property
    def unit_price_display(self):
        """Get the appropriate price display based on selling method"""
        if self.unit_type == 'unit' and self.sell_by_unit:
            return self.selling_price  # Price per individual unit
        elif self.unit_type == 'unit' and self.box_price:
            return self.box_price  # Price per box
        else:
            return self.selling_price  # Regular price
    
    @property
    def price_label(self):
        """Get the appropriate price label"""
        if self.unit_type == 'unit' and self.sell_by_unit:
            return "per unit"
        elif self.unit_type == 'unit' and self.box_price:
            return "per box"
        else:
            return "each"
    
    @property
    def box_total_value(self):
        """Calculate total value of all boxes"""
        if self.unit_type == 'unit' and self.box_price:
            return self.box_quantity * self.box_price
        elif self.unit_type == 'unit' and self.units_per_box:
            return self.box_quantity * (self.selling_price * self.units_per_box)
        else:
            return self.quantity * self.selling_price
    
    @property
    def loose_units_value(self):
        """Calculate total value of loose units"""
        if self.unit_type == 'unit' and self.sell_by_unit:
            return self.unit_quantity * self.selling_price
        return 0
    
    @property
    def total_units_available(self):
        """Calculate total individual units available (boxes + loose units)"""
        if self.unit_type == 'unit' and self.units_per_box:
            return (self.box_quantity * self.units_per_box) + self.unit_quantity
        return self.quantity
    
    @property
    def can_open_box(self):
        """Check if there are boxes available to open"""
        return self.unit_type == 'unit' and self.box_quantity > 0 and self.units_per_box
    
    @property
    def can_close_box(self):
        """Check if there are enough units to make a full box"""
        return self.unit_type == 'unit' and self.unit_quantity >= (self.units_per_box or 0)
    
    def open_box(self, boxes_to_open=1):
        """Convert boxes to individual units"""
        if not self.can_open_box or boxes_to_open > self.box_quantity:
            raise ValueError("Cannot open box: insufficient boxes available")
        
        self.box_quantity -= boxes_to_open
        self.unit_quantity += boxes_to_open * self.units_per_box
        self.save()
    
    def close_box(self, boxes_to_close=1):
        """Convert individual units back to boxes"""
        units_needed = boxes_to_close * self.units_per_box
        if not self.can_close_box or units_needed > self.unit_quantity:
            raise ValueError("Cannot close box: insufficient units available")
        
        self.unit_quantity -= units_needed
        self.box_quantity += boxes_to_close
        self.save()
    
    def sell_units(self, units_to_sell):
        """Sell individual units"""
        if self.unit_type != 'unit' or units_to_sell > self.unit_quantity:
            raise ValueError("Cannot sell units: insufficient units available")
        
        self.unit_quantity -= units_to_sell
        self.save()
    
    def sell_boxes(self, boxes_to_sell):
        """Sell full boxes"""
        if self.unit_type == 'unit':
            if boxes_to_sell > self.box_quantity:
                raise ValueError("Cannot sell boxes: insufficient boxes available")
            self.box_quantity -= boxes_to_sell
        else:
            if boxes_to_sell > self.quantity:
                raise ValueError("Cannot sell: insufficient quantity available")
            self.quantity -= boxes_to_sell
        self.save()

class Payment(models.Model):
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('zaad', 'Zaad'),
        ('edahab', 'Edahab'),
        ('hybrid', 'Hybrid'),
    ]
    
    invoice_number = models.CharField(max_length=50, unique=True, help_text="Auto-generated invoice number")
    date = models.DateField(auto_now_add=True, help_text="Payment date (automatically set to today)")
    customer_name = models.CharField(max_length=200, help_text="Customer name")
    phone_number = models.CharField(max_length=20, help_text="Customer phone number")
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS, help_text="Payment method")
    cash_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Cash amount (for hybrid payments)")
    zaad_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Zaad amount (for hybrid payments)")
    edahab_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text="Edahab amount (for hybrid payments)")
    promise_date = models.DateField(null=True, blank=True, help_text="Promise date (required if amount paid < total)")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, help_text="Subtotal before VAT and discount")
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Discount percentage")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Discount amount")
    vat_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="VAT percentage")
    vat_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="VAT amount")
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Total amount")
    usd_to_slsh_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Snapshot exchange rate used at save time: 1 USD = X SLSH",
    )
    total_amount_slsh = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Snapshot total in SLSH at save time",
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Amount paid")
    remaining_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Remaining amount")
    custom_services = models.JSONField(default=list, blank=True, help_text="List of custom services with names and prices")
    remarks = models.TextField(blank=True, help_text="Additional remarks (optional)")
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='payments')
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Invoice #{self.invoice_number} - {self.customer_name}"
    
    @property
    def total_paid_amount(self):
        """Calculate total amount paid across all payment methods"""
        total = 0
        if self.cash_amount:
            total += self.cash_amount
        if self.zaad_amount:
            total += self.zaad_amount
        if self.edahab_amount:
            total += self.edahab_amount
        return total
    
    def save(self, *args, **kwargs):
        # Auto-generate invoice number if not provided
        if not self.invoice_number:
            from django.utils import timezone
            today = timezone.now().date()
            # Format: INV-YYYYMMDD-XXX (where XXX is sequence number)
            prefix = f"INV-{today.strftime('%Y%m%d')}"
            
            # Get the last invoice with today's prefix
            last_payment = Payment.objects.filter(
                invoice_number__startswith=prefix
            ).order_by('-invoice_number').first()
            
            if last_payment:
                # Extract sequence number and increment
                last_seq = int(last_payment.invoice_number.split('-')[-1])
                seq = last_seq + 1
            else:
                seq = 1
            
            self.invoice_number = f"{prefix}-{seq:03d}"

        # Snapshot exchange rate at save-time so later rate edits don't change history
        if self.usd_to_slsh_rate in (None, ''):
            try:
                rate = ExchangeRate.get_rate_for_date(self.date)
                self.usd_to_slsh_rate = rate.usd_to_slsh if rate else None
            except Exception:
                self.usd_to_slsh_rate = None

        if self.usd_to_slsh_rate not in (None, '') and self.total_amount is not None:
            try:
                self.total_amount_slsh = self.total_amount * self.usd_to_slsh_rate
            except Exception:
                pass
        
        super().save(*args, **kwargs)

class PaymentItem(models.Model):
    """Individual items in a payment transaction"""
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='payment_items')
    inventory_item = models.ForeignKey(Inventory, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(help_text="Quantity sold")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price per unit at time of sale")
    total_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Total price for this item")
    
    def __str__(self):
        return f"{self.inventory_item.name} x{self.quantity} - {self.payment.invoice_number}"
    
    def save(self, *args, **kwargs):
        self.total_price = self.quantity * self.unit_price
        super().save(*args, **kwargs)

class ExchangeRate(models.Model):
    """Daily exchange rate for USD to SLSH (Somaliland Shilling)"""
    date = models.DateField(unique=True, help_text="Date for this exchange rate")
    usd_to_slsh = models.DecimalField(max_digits=10, decimal_places=2, help_text="Exchange rate: 1 USD = X SLSH")
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='exchange_rates')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-date', '-created_at']
        verbose_name = "Exchange Rate"
        verbose_name_plural = "Exchange Rates"
    
    def __str__(self):
        return f"1 USD = {self.usd_to_slsh} SLSH ({self.date})"
    
    @property
    def is_today(self):
        """Check if this is today's exchange rate"""
        from django.utils import timezone
        return self.date == timezone.now().date()
    
    @classmethod
    def get_today_rate(cls):
        """Get today's exchange rate or the latest one"""
        from django.utils import timezone
        today = timezone.now().date()
        
        try:
            return cls.objects.get(date=today)
        except cls.DoesNotExist:
            # Return the most recent exchange rate
            return cls.objects.order_by('-date').first()

    @classmethod
    def get_rate_for_date(cls, date_value):
        """Get an exchange rate appropriate for a specific date.

        Preference order:
        - exact match for `date_value`
        - latest rate before `date_value`
        - earliest available rate
        """
        if not date_value:
            return cls.get_today_rate()

        try:
            return cls.objects.get(date=date_value)
        except cls.DoesNotExist:
            pass

        prior = cls.objects.filter(date__lt=date_value).order_by('-date').first()
        if prior:
            return prior

        return cls.objects.order_by('date').first()
    
    def convert_usd_to_slsh(self, usd_amount):
        """Convert USD amount to SLSH"""
        return usd_amount * self.usd_to_slsh
    
    def convert_slsh_to_usd(self, slsh_amount):
        """Convert SLSH amount to USD"""
        return slsh_amount / self.usd_to_slsh

class Expense(models.Model):
    """Track daily business expenses"""
    CURRENCY_CHOICES = [
        ('USD', 'USD'),
        ('SLSH', 'SLSH'),
    ]
    expense_name = models.CharField(max_length=200, help_text="Name or description of the expense")
    currency = models.CharField(max_length=4, choices=CURRENCY_CHOICES, default='USD')
    amount = models.DecimalField(max_digits=18, decimal_places=2, help_text="Expense amount in selected currency")
    usd_to_slsh_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Snapshot exchange rate used at save time (if currency is SLSH)",
    )
    amount_usd = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Snapshot USD value at save time",
    )
    date = models.DateField(help_text="Date of the expense")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='expenses')
    
    class Meta:
        ordering = ['-date', '-created_at']
        verbose_name = "Expense"
        verbose_name_plural = "Expenses"
    
    def __str__(self):
        sym = '$' if self.currency == 'USD' else 'SLSH'
        return f"{self.expense_name} - {sym} {self.amount} on {self.date}"

    def save(self, *args, **kwargs):
        # Snapshot exchange rate + USD equivalent at save-time
        if self.currency == 'SLSH':
            if self.usd_to_slsh_rate in (None, ''):
                try:
                    rate = ExchangeRate.get_rate_for_date(self.date)
                    self.usd_to_slsh_rate = rate.usd_to_slsh if rate else None
                except Exception:
                    self.usd_to_slsh_rate = None

            if self.usd_to_slsh_rate not in (None, '') and self.amount is not None:
                try:
                    self.amount_usd = self.amount / self.usd_to_slsh_rate
                except Exception:
                    self.amount_usd = None
            else:
                self.amount_usd = None
        else:
            # USD
            self.usd_to_slsh_rate = None
            self.amount_usd = self.amount

        super().save(*args, **kwargs)
    
    @classmethod
    def get_total_by_date_range(cls, start_date, end_date):
        """Get total expenses for a date range"""
        from django.db.models import Sum
        return cls.objects.filter(date__range=[start_date, end_date]).aggregate(
            total=Sum('amount_usd')
        )['total'] or 0
