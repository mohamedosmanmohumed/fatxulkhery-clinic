from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib import messages
from django.urls import reverse_lazy
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.http import require_POST
import random
import string
import datetime
from .models import Clinic, Specialization, DoctorProfile, UserProfile, Patient, PatientVitals, LabRequest, DoctorNote, Prescription, CardiologyAction, ClinicPolicy, DoctorAssignment, Inventory, EmailVerification, PasswordReset
from .forms import CustomUserCreationForm, ClinicConfigForm, SpecializationForm, DoctorProfileForm, PatientVitalsForm, LabRequestForm, DoctorNoteForm, PrescriptionForm, CardiologyActionForm, ClinicPolicyForm, PatientRegistrationForm, UserProfileForm
from .email_utils import send_verification_email, send_password_reset_email

def login_view(request):
    if request.user.is_authenticated:
        return redirect('demo:dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        # Make username case-insensitive for login
        username = username.lower() if username else ''
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('demo:dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'login.html')

@login_required
def dashboard_view(request):
    # Get user role from UserProfile
    try:
        user_profile = request.user.user_profile
        role = user_profile.role
    except UserProfile.DoesNotExist:
        # Create a default profile if it doesn't exist
        user_profile = UserProfile.objects.create(user=request.user, role='admin')
        role = 'admin'
    
    if role == 'developer':
        return redirect('demo:developer_dashboard')
    elif role == 'doctor':
        return redirect('demo:doctor_dashboard')
    elif role == 'admin':
        return redirect('demo:admin_dashboard')
    elif role == 'cashier':
        return redirect('demo:cashier_dashboard')
    elif role == 'lab':
        return redirect('demo:lab_dashboard')
    else:
        return redirect('demo:reception_dashboard')

@login_required
@user_passes_test(lambda u: u.user_profile.role == 'admin')
def admin_dashboard(request):
    """Admin dashboard with real clinic statistics"""
    from django.utils import timezone
    from datetime import timedelta
    
    today = timezone.now().date()
    this_month_start = today.replace(day=1)
    last_month_start = (this_month_start - timedelta(days=1)).replace(day=1)
    
    # Real statistics from database (including all sources: lab, echo, reception)
    # Deduplicate patients based on fullname AND phone number, exclude cancelled patients
    all_patients = Patient.objects.exclude(is_cancelled=True).exclude(fullname__isnull=True).exclude(fullname='').exclude(phone__isnull=True).exclude(phone='')
    unique_patients = {}
    for patient in all_patients:
        # Normalize name and phone for comparison (strip whitespace, lowercase)
        normalized_name = patient.fullname.strip().lower()
        normalized_phone = patient.phone.strip().replace(' ', '').replace('-', '').replace('(', '').replace(')', '')
        key = (normalized_name, normalized_phone)
        if key not in unique_patients:
            unique_patients[key] = patient
    total_patients = len(unique_patients)
    
    today_patients = Patient.objects.filter(date=today).exclude(source='lab_walkin').count()
    total_appointments = today_patients  # Using today's patients as appointments
    
    # Pending prescriptions (prescriptions created today)
    today_prescriptions = Prescription.objects.filter(created_at__date=today).count()
    
    # Revenue calculations (based on consultation fees from today's patients)
    today_revenue = 0
    monthly_revenue = 0
    
    # Calculate revenue from patients with assigned doctors (excluding lab walk-ins)
    today_patient_revenue = Patient.objects.filter(
        date=today,
        paid_status='paid',
        assigned_doctor__doctor_profile__consultation_fee__isnull=False
    ).exclude(source='lab_walkin')
    
    for patient in today_patient_revenue:
        if patient.assigned_doctor and patient.assigned_doctor.doctor_profile.consultation_fee:
            today_revenue += patient.assigned_doctor.doctor_profile.consultation_fee
    
    # Monthly revenue (excluding lab walk-ins)
    monthly_patients = Patient.objects.filter(
        date__gte=this_month_start,
        date__lte=today,
        paid_status='paid',
        assigned_doctor__doctor_profile__consultation_fee__isnull=False
    ).exclude(source='lab_walkin')
    
    for patient in monthly_patients:
        if patient.assigned_doctor and patient.assigned_doctor.doctor_profile.consultation_fee:
            monthly_revenue += patient.assigned_doctor.doctor_profile.consultation_fee
    
    # Growth calculations (excluding lab walk-ins)
    last_month_patients = Patient.objects.filter(
        date__gte=last_month_start,
        date__lt=this_month_start
    ).exclude(source='lab_walkin').count()
    
    patient_growth = 0
    if last_month_patients > 0:
        patient_growth = round(((total_patients - last_month_patients) / last_month_patients) * 100, 1)
    
    revenue_growth = 0
    last_month_revenue = 0
    last_month_patients_revenue = Patient.objects.filter(
        date__gte=last_month_start,
        date__lt=this_month_start,
        paid_status='paid',
        assigned_doctor__doctor_profile__consultation_fee__isnull=False
    ).exclude(source='lab_walkin')
    
    for patient in last_month_patients_revenue:
        if patient.assigned_doctor and patient.assigned_doctor.doctor_profile.consultation_fee:
            last_month_revenue += patient.assigned_doctor.doctor_profile.consultation_fee
    
    if last_month_revenue > 0:
        revenue_growth = round(((monthly_revenue - last_month_revenue) / last_month_revenue) * 100, 1)
    
    # Recent patients (today's patients) - excluding lab walk-ins
    recent_patients = Patient.objects.filter(date=today).exclude(source='lab_walkin').order_by('-created_at')[:5]
    
    # Inventory status
    total_inventory_items = Inventory.objects.count()
    low_stock_items = Inventory.objects.filter(quantity__lte=10).count()
    expired_items = Inventory.objects.filter(expire_date__lt=today)
    
    # Expiring items for dashboard
    two_months_from_now = today + timedelta(days=60)
    expiring_items = Inventory.objects.filter(
        expire_date__gte=today,
        expire_date__lte=two_months_from_now
    )
    
    # Additional statistics
    total_doctors = User.objects.filter(user_profile__role='doctor').count()
    total_prescriptions = Prescription.objects.count()
    
    # Patient status breakdown (excluding lab walk-ins)
    waiting_patients = Patient.objects.filter(date=today, entered_status='waiting').exclude(source='lab_walkin').count()
    entered_patients = Patient.objects.filter(date=today, entered_status='entered').exclude(source='lab_walkin').count()
    
    # Payment status (excluding lab walk-ins)
    paid_patients_today = Patient.objects.filter(date=today, paid_status='paid').exclude(source='lab_walkin').count()
    unpaid_patients_today = Patient.objects.filter(date=today, paid_status='not_paid').exclude(source='lab_walkin').count()
    
    # Weekly patient trend (last 7 days) - excluding lab walk-ins
    weekly_patients = []
    for i in range(7):
        date = today - timedelta(days=i)
        count = Patient.objects.filter(date=date).exclude(source='lab_walkin').count()
        weekly_patients.append({'date': date, 'count': count})
    
    # Top performing doctors (by patient count this month) - excluding lab walk-ins
    top_doctors = User.objects.filter(
        user_profile__role='doctor',
        assigned_patients__date__gte=this_month_start,
        assigned_patients__date__lte=today
    ).exclude(assigned_patients__source='lab_walkin').annotate(
        patient_count=models.Count('assigned_patients')
    ).order_by('-patient_count')[:5]
    
    context = {
        'total_patients': total_patients,
        'today_patients': today_patients,
        'total_appointments': total_appointments,
        'today_prescriptions': today_prescriptions,
        'today_revenue': today_revenue,
        'monthly_revenue': monthly_revenue,
        'patient_growth': patient_growth,
        'revenue_growth': revenue_growth,
        'recent_patients': recent_patients,
        'total_inventory_items': total_inventory_items,
        'low_stock_items': low_stock_items,
        'expired_items': expired_items,
        'expiring_items': expiring_items,
        'date': today,
        'total_doctors': total_doctors,
        'total_prescriptions': total_prescriptions,
        'waiting_patients': waiting_patients,
        'entered_patients': entered_patients,
        'paid_patients_today': paid_patients_today,
        'unpaid_patients_today': unpaid_patients_today,
        'weekly_patients': weekly_patients,
        'top_doctors': top_doctors,
    }
    
    return render(request, 'admin/dashboard.html', context)

def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('demo:login')

def forgot_password(request):
    """Handle forgot password request - send verification code to verified email"""
    if request.method == 'POST':
        email = request.POST.get('email')
        
        if not email:
            messages.error(request, 'Please enter your email address.')
            return render(request, 'forgot_password.html')
        
        # Check if user exists with this email
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            messages.error(request, 'No account found with this email address.')
            return render(request, 'forgot_password.html')
        
        # Check if user's email is verified
        try:
            user_profile = user.user_profile
            if not user_profile.email_verified:
                messages.error(request, 'Your email is not verified. Please verify your email first.')
                return render(request, 'forgot_password.html')
        except UserProfile.DoesNotExist:
            messages.error(request, 'User profile not found. Please contact the administrator.')
            return render(request, 'forgot_password.html')
        
        # Delete any existing password reset codes for this user
        PasswordReset.objects.filter(user=user).delete()
        
        # Generate and save password reset code
        reset_code = PasswordReset.generate_code()
        password_reset = PasswordReset.objects.create(
            user=user,
            email=email,
            reset_code=reset_code,
            expires_at=timezone.now() + datetime.timedelta(hours=1)
        )
        
        # Debug: Print the reset code (remove in production)
        print(f"DEBUG: Password reset code for {email} is: {reset_code}")
        
        # Send password reset email
        email_sent = send_password_reset_email(email, reset_code)
        
        if email_sent:
            messages.info(request, f'A password reset code has been sent to {email}. Please check your email and enter the code below.')
            return render(request, 'password_reset.html', {
                'email': email,
                'user_id': user.id
            })
        else:
            messages.error(request, 'Failed to send password reset email. Please check clinic email configuration or contact the administrator.')
    
    return render(request, 'forgot_password.html')

def reset_password(request):
    """Handle password reset with verification code"""
    if request.method == 'POST':
        email = request.POST.get('email')
        reset_code = request.POST.get('reset_code')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        user_id = request.POST.get('user_id')
        
        # Validate input
        if not all([email, reset_code, new_password, confirm_password]):
            messages.error(request, 'All fields are required.')
            return render(request, 'password_reset.html', {
                'email': email,
                'user_id': user_id
            })
        
        # Validate passwords match
        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'password_reset.html', {
                'email': email,
                'user_id': user_id
            })
        
        # Validate password strength
        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'password_reset.html', {
                'email': email,
                'user_id': user_id
            })
        
        # Validate reset code
        try:
            password_reset = PasswordReset.objects.filter(
                user_id=user_id,
                email=email,
                reset_code=reset_code,
                is_used=False
            ).order_by('-created_at').first()
            
            if not password_reset:
                messages.error(request, 'Invalid reset code. Please request a new one.')
                return render(request, 'password_reset.html', {
                    'email': email,
                    'user_id': user_id
                })
            
            # Check if expired
            if password_reset.is_expired():
                messages.error(request, 'Reset code has expired. Please request a new one.')
                return render(request, 'password_reset.html', {
                    'email': email,
                    'user_id': user_id
                })
            
            # Reset the password
            user = password_reset.user
            user.set_password(new_password)
            user.save()
            
            # Mark the reset code as used
            password_reset.is_used = True
            password_reset.save()
            
            messages.success(request, 'Your password has been reset successfully. Please login with your new password.')
            return redirect('demo:login')
            
        except Exception as e:
            messages.error(request, f'An error occurred during password reset: {str(e)}')
            return render(request, 'password_reset.html', {
                'email': email,
                'user_id': user_id
            })
    
    return redirect('demo:login')

# Helper functions
def is_developer(user):
    if not user.is_authenticated:
        return False
    try:
        return user.user_profile.role == 'developer'
    except UserProfile.DoesNotExist:
        return False

def is_doctor(user):
    if not user.is_authenticated:
        return False
    try:
        return user.user_profile.role == 'doctor'
    except UserProfile.DoesNotExist:
        return False

def is_cashier(user):
    if not user.is_authenticated:
        return False
    try:
        return user.user_profile.role == 'cashier'
    except UserProfile.DoesNotExist:
        return False

# Developer Views
@user_passes_test(is_developer)
@login_required
def developer_dashboard(request):
    clinic = Clinic.objects.first()
    users_count = User.objects.count()
    doctors_count = User.objects.filter(user_profile__role='doctor').count()
    specializations_count = Specialization.objects.count()
    
    context = {
        'clinic': clinic,
        'users_count': users_count,
        'doctors_count': doctors_count,
        'specializations_count': specializations_count,
    }
    return render(request, 'developer/dashboard.html', context)

@user_passes_test(is_developer)
@login_required
def clinic_config(request):
    clinic = Clinic.objects.first()
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = ClinicConfigForm(request.POST, request.FILES, instance=clinic)
        policy_form = ClinicPolicyForm(request.POST, instance=clinic_policy)
        
        if form.is_valid() and policy_form.is_valid():
            # Save clinic configuration
            saved_clinic = form.save()
            
            # Save policy configuration including developer_email
            policy = policy_form.save(commit=False)
            policy.clinic = saved_clinic
            policy.save()
            
            messages.success(request, 'Clinic configuration updated successfully!')
            return redirect('demo:developer_dashboard')
    else:
        form = ClinicConfigForm(instance=clinic)
        policy_form = ClinicPolicyForm(instance=clinic_policy)
    
    return render(request, 'developer/clinic_config.html', {
        'form': form, 
        'clinic': clinic,
        'policy_form': policy_form
    })

@user_passes_test(is_developer)
@login_required
def user_register(request):
    # Get clinic policy for form validation
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST, clinic_policy=clinic_policy)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'{user.username} has been registered successfully!')
            return redirect('demo:user_list')
    else:
        form = CustomUserCreationForm(clinic_policy=clinic_policy)
    
    return render(request, 'developer/user_register.html', {
        'form': form, 
        'clinic_policy': clinic_policy
    })

@user_passes_test(is_developer)
@login_required
def user_list(request):
    users = User.objects.all().order_by('-date_joined')
    clinic_policy = ClinicPolicy.objects.first()
    
    # Group users by role for statistics
    users_by_role = {}
    for role, display_name in UserProfile.ROLE_CHOICES:
        users_by_role[role] = users.filter(user_profile__role=role).count()
    
    context = {
        'users': users,
        'users_by_role': users_by_role,
        'clinic_policy': clinic_policy,
    }
    return render(request, 'developer/user_list.html', context)

@user_passes_test(is_developer)
@login_required
def specialization_manage(request):
    specializations = Specialization.objects.all()
    
    if request.method == 'POST':
        form = SpecializationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Specialization added successfully!')
            return redirect('demo:specialization_manage')
    else:
        form = SpecializationForm()
    
    return render(request, 'developer/specialization_manage.html', {
        'form': form,
        'specializations': specializations
    })

@user_passes_test(is_developer)
@login_required
def doctor_profile_edit(request, user_id):
    doctor = get_object_or_404(User, id=user_id)
    profile = doctor.doctor_profile
    
    if request.method == 'POST':
        form = DoctorProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, f'Dr. {doctor.get_full_name() or doctor.username} profile updated!')
            return redirect('demo:user_list')
    else:
        form = DoctorProfileForm(instance=profile)
    
    return render(request, 'developer/doctor_profile_edit.html', {
        'form': form,
        'doctor': doctor
    })

@user_passes_test(is_developer)
@login_required
def edit_user_assignment(request, user_id):
    """Edit user assignment (primarily for receptionist doctor assignment)"""
    user = get_object_or_404(User, id=user_id)
    user_profile = user.user_profile
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user_profile)
        if form.is_valid():
            form.save()
            if user_profile.role == 'reception' and user_profile.assigned_doctor:
                messages.success(request, f'{user.get_full_name() or user.username} assigned to Dr. {user_profile.assigned_doctor.get_full_name() or user_profile.assigned_doctor.username}!')
            else:
                messages.success(request, f'{user.get_full_name() or user.username} assignment updated!')
            return redirect('demo:user_list')
    else:
        form = UserProfileForm(instance=user_profile)
    
    return render(request, 'developer/edit_user_assignment.html', {
        'form': form,
        'user': user,
        'clinic_policy': clinic_policy
    })

@user_passes_test(is_developer)
@login_required
def edit_user(request, user_id):
    """Edit user details"""
    user = get_object_or_404(User, id=user_id)
    user_profile = user.user_profile
    
    if request.method == 'POST':
        # Update user details
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()
        
        # Update user profile
        form = UserProfileForm(request.POST, instance=user_profile)
        if form.is_valid():
            form.save()
            messages.success(request, f'{user.get_full_name() or user.username} updated successfully!')
            return redirect('demo:user_list')
    else:
        form = UserProfileForm(instance=user_profile)
    
    return render(request, 'developer/edit_user.html', {
        'form': form,
        'user': user,
        'user_form_data': {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
        }
    })

@user_passes_test(is_developer)
@login_required
def toggle_user_status(request, user_id):
    """Toggle user active/inactive status"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        user.is_active = not user.is_active
        user.save()
        
        if user.is_active:
            messages.success(request, f'{user.get_full_name() or user.username} has been activated!')
        else:
            messages.success(request, f'{user.get_full_name() or user.username} has been deactivated!')
    
    return redirect('demo:user_list')


@user_passes_test(is_developer)
@login_required
def delete_user(request, user_id):
    """Delete a user (only for developers)"""
    user = get_object_or_404(User, id=user_id)
    
    # Prevent deletion of self
    if user.id == request.user.id:
        messages.error(request, 'You cannot delete your own account!')
        return redirect('demo:user_list')
    
    if request.method == 'POST':
        # Get user info for message
        user_name = user.get_full_name() or user.username
        
        # Delete the user (this will cascade delete related UserProfile)
        user.delete()
        
        messages.success(request, f'User "{user_name}" has been deleted successfully!')
    
    return redirect('demo:user_list')


# Doctor Views
@user_passes_test(is_doctor)
@login_required
def doctor_dashboard(request):
    profile = request.user.doctor_profile
    today = timezone.now().date()

    # Get clinic policy to determine patient filtering
    clinic_policy = ClinicPolicy.objects.first()
    
    # Filter patients based on policy (excluding lab walk-ins)
    if clinic_policy and clinic_policy.reception_policy == 'decentralized':
        # In decentralized policy, doctors only see their assigned patients
        today_patients = Patient.objects.filter(
            date=today,
            assigned_doctor=request.user
        ).exclude(source='lab_walkin').order_by('queue_number')
    else:
        # In centralized policy, doctors can see all patients (or those assigned to them)
        today_patients = Patient.objects.filter(
            date=today
        ).exclude(source='lab_walkin').filter(
            Q(assigned_doctor=request.user) | Q(assigned_doctor__isnull=True)
        ).order_by('queue_number')
    
    entered_patients = today_patients.filter(entered_status='entered')

    stats = {
        'total_today': today_patients.count(),
        'waiting_today': today_patients.filter(entered_status='waiting').count(),
        'entered_today': entered_patients.count(),
        'paid_today': today_patients.filter(paid_status='paid').count(),
        'not_paid_today': today_patients.filter(paid_status='not_paid').count(),
    }

    context = {
        'profile': profile,
        'stats': stats,
        'entered_patients': entered_patients,
        'today_patients': today_patients,
        'clinic_policy': clinic_policy,
    }
    return render(request, 'doctor/dashboard.html', context)

@user_passes_test(is_doctor)
@login_required
def doctor_lab_results(request):
    """View for doctors to see all lab results with search functionality"""
    profile = request.user.doctor_profile
    
    # Get search parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', 'all')
    date_filter = request.GET.get('date', 'all')
    
    # Base queryset - get all lab requests ordered by date
    lab_requests = LabRequest.objects.all().select_related('patient', 'doctor', 'performed_by').order_by('-created_at')
    
    # Apply search filter
    if search_query:
        lab_requests = lab_requests.filter(
            Q(patient__fullname__icontains=search_query) |
            Q(patient__phone__icontains=search_query) |
            Q(specimen_barcode__icontains=search_query) |
            Q(test_types__icontains=search_query)
        )
    
    # Apply status filter
    if status_filter != 'all':
        lab_requests = lab_requests.filter(status=status_filter)
    
    # Apply date filter
    if date_filter == 'today':
        lab_requests = lab_requests.filter(created_at__date=timezone.now().date())
    elif date_filter == 'week':
        week_ago = timezone.now() - timezone.timedelta(days=7)
        lab_requests = lab_requests.filter(created_at__gte=week_ago)
    elif date_filter == 'month':
        month_ago = timezone.now() - timezone.timedelta(days=30)
        lab_requests = lab_requests.filter(created_at__gte=month_ago)
    
    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(lab_requests, 20)  # 20 items per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Statistics
    total_results = lab_requests.count()
    completed_results = lab_requests.filter(status='completed').count()
    pending_results = lab_requests.filter(status='pending').count()
    
    context = {
        'profile': profile,
        'lab_requests': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
        'date_filter': date_filter,
        'total_results': total_results,
        'completed_results': completed_results,
        'pending_results': pending_results,
    }
    return render(request, 'doctor/lab_results.html', context)

# Doctor Patient Management Views
@user_passes_test(is_doctor)
@login_required
def doctor_entered_patients(request):
    """View for managing entered patients"""
    today = timezone.now().date()
    yesterday = today - timezone.timedelta(days=1)
    
    # Get clinic policy to determine patient filtering
    clinic_policy = ClinicPolicy.objects.first()
    profile = request.user.doctor_profile
    
    # Base filter for entered patients
    base_filter = {'entered_status': 'entered'}
    
    # Apply policy-based and specialization-based filtering
    if clinic_policy and clinic_policy.reception_policy == 'decentralized':
        # In decentralized policy, doctors only see their assigned patients
        base_filter['assigned_doctor'] = request.user
    else:
        # In centralized policy, apply specialization filtering
        if profile and profile.specialization:
            if profile.specialization.name.lower() == 'cardiology':
                # Cardiologists only see patients with echocardiogram reports
                patients_with_echo = Patient.objects.filter(
                    patientreport__specialization=profile.specialization,
                    patientreport__isnull=False
                ).distinct().values_list('id', flat=True)
                base_filter['id__in'] = patients_with_echo
            else:
                # Other specialists see patients with reports in their specialization
                patients_with_reports = Patient.objects.filter(
                    patientreport__specialization=profile.specialization,
                    patientreport__isnull=False
                ).distinct().values_list('id', flat=True)
                base_filter['id__in'] = patients_with_reports
    
    # Get today's entered patients with filtering (excluding lab walk-ins)
    base_filter['date'] = today
    today_entered = Patient.objects.filter(**base_filter).exclude(source='lab_walkin').order_by('queue_number')
    
    # Get yesterday's patients who were marked as entered today (with same filtering)
    # Build filter for yesterday patients with entered status today
    yesterday_filter = {
        'date': yesterday,
        'entered_status': 'entered',
        'updated_at__date': today,
    }
    
    # Add additional filters from base_filter (excluding conflicting ones)
    for k, v in base_filter.items():
        if k not in ['date', 'entered_status', 'updated_at__date']:
            yesterday_filter[k] = v
    
    yesterday_patients_entered_today = Patient.objects.filter(**yesterday_filter).exclude(source='lab_walkin').order_by('queue_number')
    
    # Combine both querysets
    all_patients = list(today_entered) + list(yesterday_patients_entered_today)
    
    # Get related data for each patient
    patients_data = []
    for patient in all_patients:
        try:
            vitals = patient.vitals
        except PatientVitals.DoesNotExist:
            vitals = None
        
        lab_requests = patient.lab_requests.all()
        doctor_notes = patient.doctor_notes.all()
        
        # Check if patient is from yesterday but entered today
        is_yesterday_patient = patient.date < today and patient.updated_at.date() == today
        
        patients_data.append({
            'patient': patient,
            'vitals': vitals,
            'lab_requests': lab_requests,
            'doctor_notes': doctor_notes,
            'is_yesterday_patient': is_yesterday_patient,
        })
    
    context = {
        'patients_data': patients_data,
        'total_patients': len(all_patients),
        'today_count': today_entered.count(),
        'yesterday_count': len(yesterday_patients_entered_today),
        'profile': profile,
        'clinic_policy': clinic_policy,
    }
    return render(request, 'doctor/entered_patients.html', context)

@user_passes_test(is_doctor)
@login_required
def doctor_patient_detail(request, patient_id):
    """Detailed view for a single patient"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    # Get or create vitals
    try:
        vitals = patient.vitals
    except PatientVitals.DoesNotExist:
        vitals = None
    
    # Get lab requests, notes, prescriptions, and cardiology actions
    lab_requests = patient.lab_requests.all().order_by('-created_at')
    doctor_notes = patient.doctor_notes.all().order_by('-created_at')
    prescriptions = patient.prescriptions.all().order_by('-created_at')
    cardiology_actions = patient.cardiology_actions.all().order_by('-created_at')
    
    # Check if doctor is cardiologist
    is_cardiologist = False
    try:
        doctor_profile = request.user.doctor_profile
        if doctor_profile.specialization and 'cardiology' in doctor_profile.specialization.name.lower():
            is_cardiologist = True
    except:
        pass
    
    # Initialize forms
    vitals_form = PatientVitalsForm(instance=vitals) if vitals else PatientVitalsForm()
    lab_form = LabRequestForm()
    note_form = DoctorNoteForm()
    prescription_form = PrescriptionForm()
    cardiology_form = CardiologyActionForm()
    
    context = {
        'patient': patient,
        'vitals': vitals,
        'lab_requests': lab_requests,
        'doctor_notes': doctor_notes,
        'prescriptions': prescriptions,
        'cardiology_actions': cardiology_actions,
        'is_cardiologist': is_cardiologist,
        'vitals_form': vitals_form,
        'lab_form': lab_form,
        'note_form': note_form,
        'prescription_form': prescription_form,
        'cardiology_form': cardiology_form,
    }
    return render(request, 'doctor/patient_detail.html', context)

@user_passes_test(is_doctor)
@login_required
@require_POST
def save_patient_vitals(request, patient_id):
    """Save or update patient vitals"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    try:
        vitals = patient.vitals
    except PatientVitals.DoesNotExist:
        vitals = None
    
    form = PatientVitalsForm(request.POST, instance=vitals)
    if form.is_valid():
        vitals = form.save(commit=False)
        vitals.patient = patient
        vitals.recorded_by = request.user
        vitals.save()
        messages.success(request, f'Vitals saved for {patient.fullname}')
    else:
        messages.error(request, 'Please correct the errors in the vitals form.')
    
    return redirect('demo:doctor_patient_detail', patient_id=patient_id)

@user_passes_test(is_doctor)
@login_required
@require_POST
def create_lab_request(request, patient_id):
    """Create a new lab request"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    form = LabRequestForm(request.POST)
    if form.is_valid():
        lab_request = form.save(commit=False)
        lab_request.patient = patient
        lab_request.doctor = request.user
        
        # Generate unique specimen barcode based on month/year logic
        lab_request.specimen_barcode = LabRequest.generate_next_barcode()
        
        lab_request.save()
        messages.success(request, f'Lab request created for {patient.fullname}')
    else:
        messages.error(request, 'Please correct the errors in the lab request form.')
    
    return redirect('demo:doctor_patient_detail', patient_id=patient_id)

@user_passes_test(is_doctor)
@login_required
@require_POST
def create_doctor_note(request, patient_id):
    """Create a new doctor note"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    form = DoctorNoteForm(request.POST)
    if form.is_valid():
        note = form.save(commit=False)
        note.patient = patient
        note.doctor = request.user
        note.save()
        messages.success(request, f'Doctor note created for {patient.fullname}')
    else:
        messages.error(request, 'Please correct the errors in the doctor note form.')
    
    return redirect('demo:doctor_patient_detail', patient_id=patient_id)

@user_passes_test(is_doctor)
@login_required
@require_POST
def send_to_lab(request, lab_request_id):
    """Send lab request to lab"""
    lab_request = get_object_or_404(LabRequest, id=lab_request_id)
    
    if lab_request.status == 'pending':
        lab_request.status = 'sent_to_lab'
        lab_request.sent_to_lab_at = timezone.now()
        lab_request.save()
        messages.success(request, f'Lab request for {lab_request.patient.fullname} sent to lab')
    else:
        messages.warning(request, 'This lab request has already been processed')
    
    return redirect('demo:doctor_patient_detail', patient_id=lab_request.patient.id)

@user_passes_test(is_doctor)
@login_required
@require_POST
def create_prescription(request, patient_id):
    """Create a new prescription"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    form = PrescriptionForm(request.POST)
    if form.is_valid():
        prescription = form.save(commit=False)
        prescription.patient = patient
        prescription.doctor = request.user
        prescription.save()
        messages.success(request, f'Prescription created for {patient.fullname}')
    else:
        messages.error(request, 'Please correct the errors in the prescription form.')
    
    return redirect('demo:doctor_patient_detail', patient_id=patient_id)

@user_passes_test(is_doctor)
@login_required
@require_POST
def create_cardiology_action(request, patient_id):
    """Create a new cardiology action (ECG/Echocardiogram)"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    form = CardiologyActionForm(request.POST)
    if form.is_valid():
        action = form.save(commit=False)
        action.patient = patient
        action.doctor = request.user
        action.save()
        messages.success(request, f'{action.get_action_type_display()} requested for {patient.fullname}')
    else:
        messages.error(request, 'Please correct the errors in the cardiology action form.')
    
    return redirect('demo:doctor_patient_detail', patient_id=patient_id)


@login_required
def user_profile(request):
    """User profile management - allows users to update their profile information"""
    try:
        profile = request.user.user_profile
    except UserProfile.DoesNotExist:
        # Create profile if it doesn't exist
        profile = UserProfile.objects.create(user=request.user)
    
    if request.method == 'POST':
        # Check if this is an email change request
        new_email = request.POST.get('new_email')
        
        if new_email:
            # User wants to change email - redirect to verification process
            from .models import EmailVerification
            import datetime
            
            # Delete any existing verification codes for this user
            EmailVerification.objects.filter(user=request.user).delete()
            
            # Create new verification code
            verification_code = EmailVerification.generate_code()
            verification = EmailVerification.objects.create(
                user=request.user,
                email=new_email,
                verification_code=verification_code,
                expires_at=timezone.now() + datetime.timedelta(hours=1)
            )
            
            # Debug: Print the verification code (remove in production)
            print(f"DEBUG: Verification code for {new_email} is: {verification_code}")
            
            # Send verification email using clinic's email configuration
            email_sent = send_verification_email(new_email, verification_code)
            
            if email_sent:
                messages.info(request, f'A verification code has been sent to {new_email}. Please check your email and enter the code below.')
                return render(request, 'email_verification.html', {
                    'email': new_email,
                    'profile': request.user.user_profile
                })
            else:
                messages.error(request, 'Failed to send verification email. Please check clinic email configuration or contact the administrator.')
        else:
            # Regular profile update (phone, address, photo) - not changing email
            form = UserProfileForm(request.POST, request.FILES, instance=profile)
            if form.is_valid():
                # Save form data
                form.save()
                messages.success(request, 'Your profile has been updated successfully!')
                return redirect('demo:user_profile')
            else:
                messages.error(request, 'Please correct the errors in the form.')
    
    # Create form for GET request
    form = UserProfileForm(instance=profile)
    
    return render(request, 'user_profile.html', {
        'form': form,
        'profile': profile
    })


@login_required
def verify_email(request):
    """Handle email verification code submission"""
    print(f"DEBUG: verify_email view called with method: {request.method}")
    
    if request.method == 'POST':
        code = request.POST.get('verification_code')
        email = request.POST.get('email')
        
        print(f"DEBUG: POST data - code: {code}, email: {email}")
        
        # Validate the code format
        if not code or len(code) != 6 or not code.isdigit():
            print("DEBUG: Invalid code format")
            messages.error(request, 'Please enter a valid 6-digit verification code.')
            return render(request, 'email_verification.html', {
                'email': email,
                'profile': request.user.user_profile
            })
        
        try:
            # Get the most recent verification for this user and email
            verification = EmailVerification.objects.filter(
                user=request.user,
                email=email,
                is_verified=False
            ).order_by('-created_at').first()
            
            # Debug: Print verification details
            if verification:
                print(f"DEBUG: Found verification code: {verification.verification_code} for email: {email}")
                print(f"DEBUG: User entered code: {code}")
                print(f"DEBUG: Codes match: {verification.verification_code == code}")
            else:
                print(f"DEBUG: No verification found for email: {email}")
            
            if not verification:
                messages.error(request, 'No verification request found for this email. Please request a new code.')
                return render(request, 'email_verification.html', {
                    'email': email,
                    'profile': request.user.user_profile
                })
            
            # Check if the code matches
            if verification.verification_code != code:
                messages.error(request, 'Invalid verification code. Please try again.')
                return render(request, 'email_verification.html', {
                    'email': email,
                    'profile': request.user.user_profile
                })
            
            # Check if expired
            if verification.is_expired():
                messages.error(request, 'Verification code has expired. Please request a new one.')
                return render(request, 'email_verification.html', {
                    'email': email,
                    'profile': request.user.user_profile
                })
            
            # Mark email as verified and update profile
            print("DEBUG: Marking verification as successful")
            verification.is_verified = True
            verification.save()
            
            # Update user profile with new email and mark as verified
            profile = request.user.user_profile
            profile.email = email
            profile.email_verified = True
            profile.save()
            
            # Also update the Django User model email for consistency
            request.user.email = email
            request.user.save()
            
            print(f"DEBUG: Updated profile.email to: {profile.email}")
            print(f"DEBUG: Updated user.email to: {request.user.email}")
            
            print("DEBUG: Profile updated successfully")
            messages.success(request, 'Email verified successfully! Your profile has been updated.')
            return redirect('demo:user_profile')
                
        except Exception as e:
            messages.error(request, f'An error occurred during verification: {str(e)}')
            return render(request, 'email_verification.html', {
                'email': email,
                'profile': request.user.user_profile
            })
    
    return redirect('demo:user_profile')


# Cashier Views
@user_passes_test(is_cashier)
@login_required
def cashier_dashboard(request):
    """Cashier dashboard with payment statistics and quick access to payment functions"""
    from django.utils import timezone
    from datetime import timedelta
    from .models import Payment, Expense
    
    today = timezone.now().date()
    yesterday = today - timedelta(days=1)
    this_week_start = today - timedelta(days=today.weekday())
    
    # Payment statistics
    today_payments = Payment.objects.filter(date=today)
    week_payments = Payment.objects.filter(date__gte=this_week_start)
    all_payments = Payment.objects.all()
    
    # Calculate totals
    today_revenue = sum(payment.total_amount for payment in today_payments)
    week_revenue = sum(payment.total_amount for payment in week_payments)
    total_revenue = sum(payment.total_amount for payment in all_payments)
    
    # Recent payments
    recent_payments = Payment.objects.order_by('-created_at')[:10]
    
    # Payment method breakdown
    payment_breakdown = {
        'cash': sum(p.total_amount for p in today_payments if p.payment_method == 'cash'),
        'zaad': sum(p.total_amount for p in today_payments if p.payment_method == 'zaad'),
        'edahab': sum(p.total_amount for p in today_payments if p.payment_method == 'edahab'),
    }
    
    context = {
        'today_revenue': today_revenue,
        'week_revenue': week_revenue,
        'total_revenue': total_revenue,
        'today_payments': today_payments,
        'week_payments': week_payments,
        'recent_payments': recent_payments,
        'payment_breakdown': payment_breakdown,
        'today_count': today_payments.count(),
        'week_count': week_payments.count(),
        'total_count': all_payments.count(),
    }
    return render(request, 'cashier/dashboard.html', context)
