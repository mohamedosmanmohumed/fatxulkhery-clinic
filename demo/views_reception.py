from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Patient, UserProfile, ClinicPolicy
from .forms import PatientRegistrationForm
import datetime

# Helper function to check if user is reception
def is_reception(user):
    try:
        return user.user_profile.role == 'reception'
    except UserProfile.DoesNotExist:
        return False

@login_required
@user_passes_test(is_reception)
def patient_register(request):
    """Register a new patient"""
    # Get clinic policy for doctor assignment
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST, user=request.user, clinic_policy=clinic_policy)
        if form.is_valid():
            try:
                patient = form.save()
                messages.success(request, f'Patient {patient.fullname} registered successfully! Queue number: #{patient.queue_number}')
                # Create new empty form for next patient
                form = PatientRegistrationForm(user=request.user, clinic_policy=clinic_policy)
            except Exception as e:
                messages.error(request, f'Failed to save patient: {str(e)}')
        else:
            # Form is invalid - show validation errors
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field.replace('_', ' ').title()}: {error}")
            messages.error(request, f'Failed to register patient. Please fix the following errors: {"; ".join(error_messages)}')
    else:
        form = PatientRegistrationForm(user=request.user, clinic_policy=clinic_policy)
    
    return render(request, 'reception/patient_register.html', {
        'form': form, 
        'clinic_policy': clinic_policy
    })

@login_required
@user_passes_test(is_reception)
def patient_list(request):
    """Display patient list with FIFO ordering and filters"""
    today = timezone.now().date()
    
    # Get filter parameters
    date_filter = request.GET.get('date', 'today')
    paid_filter = request.GET.get('paid', 'all')
    search_filter = request.GET.get('search', '')
    
    # Build base queryset for waiting patients only (exclude lab walk-ins and cancelled patients)
    waiting_patients = Patient.objects.filter(entered_status='waiting').exclude(source='lab_walkin').exclude(is_cancelled=True)
    entered_patients = Patient.objects.filter(entered_status='entered').exclude(source='lab_walkin').exclude(is_cancelled=True)
    refund_patients = Patient.objects.filter(is_cancelled=True).exclude(source='lab_walkin')
    
    # Apply search filter (searches both name and phone)
    if search_filter:
        waiting_patients = waiting_patients.filter(
            Q(fullname__icontains=search_filter) | Q(phone__icontains=search_filter)
        )
        entered_patients = entered_patients.filter(
            Q(fullname__icontains=search_filter) | Q(phone__icontains=search_filter)
        )
        refund_patients = refund_patients.filter(
            Q(fullname__icontains=search_filter) | Q(phone__icontains=search_filter)
        )
    
    # Apply date filter to both querysets
    if date_filter == 'today':
        waiting_patients = waiting_patients.filter(date=today)
        entered_patients = entered_patients.filter(date=today)
        refund_patients = refund_patients.filter(date=today)
    elif date_filter == 'yesterday':
        yesterday = today - datetime.timedelta(days=1)
        waiting_patients = waiting_patients.filter(date=yesterday)
        entered_patients = entered_patients.filter(date=yesterday)
        refund_patients = refund_patients.filter(date=yesterday)
    elif date_filter == 'all_time':
        # No date filter - show all patients
        pass
    elif date_filter == 'custom':
        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')
        if start_date:
            try:
                start_date_obj = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
                waiting_patients = waiting_patients.filter(date__gte=start_date_obj)
                entered_patients = entered_patients.filter(date__gte=start_date_obj)
                refund_patients = refund_patients.filter(date__gte=start_date_obj)
            except ValueError:
                pass  # Invalid date format, ignore filter
        if end_date:
            try:
                end_date_obj = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
                waiting_patients = waiting_patients.filter(date__lte=end_date_obj)
                entered_patients = entered_patients.filter(date__lte=end_date_obj)
                refund_patients = refund_patients.filter(date__lte=end_date_obj)
            except ValueError:
                pass  # Invalid date format, ignore filter
    
    # Apply payment filter to both querysets
    if paid_filter == 'paid':
        waiting_patients = waiting_patients.filter(paid_status='paid')
        entered_patients = entered_patients.filter(paid_status='paid')
    elif paid_filter == 'not_paid':
        waiting_patients = waiting_patients.filter(paid_status='not_paid')
        entered_patients = entered_patients.filter(paid_status='not_paid')
    elif paid_filter == 'jawaab':
        waiting_patients = waiting_patients.filter(paid_status='jawaab')
        entered_patients = entered_patients.filter(paid_status='jawaab')
    
    # Order both by date and creation time (FIFO) - queue numbers are for display only
    waiting_patients = waiting_patients.order_by('date', 'created_at')
    entered_patients = entered_patients.order_by('date', 'created_at')
    
    # Calculate sequence numbers for waiting patients (including all payment types)
    waiting_patients_with_seq = []
    for idx, patient in enumerate(waiting_patients, 1):
        patient.sequence_number = idx
        waiting_patients_with_seq.append(patient)
    
    # Calculate sequence numbers for entered patients (including all payment types)
    entered_patients_with_seq = []
    for idx, patient in enumerate(entered_patients, 1):
        patient.sequence_number = idx
        entered_patients_with_seq.append(patient)
    
    # Pagination for waiting patients only
    paginator = Paginator(waiting_patients_with_seq, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Calculate statistics based on filtered patients (excluding lab walk-ins)
    stats = {
        'total_today': waiting_patients.count() + entered_patients.count(),  # All filtered patients (waiting + entered)
        'waiting_today': waiting_patients.count(),  # Filtered waiting patients
        'entered_today': entered_patients.count(),  # Filtered entered patients
        'paid_today': waiting_patients.filter(paid_status='paid').count() + entered_patients.filter(paid_status='paid').count(),  # All filtered paid patients
        'not_paid_today': waiting_patients.filter(paid_status='not_paid').count() + entered_patients.filter(paid_status='not_paid').count(),  # All filtered unpaid patients
        'jawaab_today': waiting_patients.filter(paid_status='jawaab').count() + entered_patients.filter(paid_status='jawaab').count(),  # All filtered jawaab patients
    }
    
    context = {
        'patients': page_obj,
        'entered_patients': entered_patients_with_seq,  # All entered patients (not paginated)
        'page_obj': page_obj,
        'stats': stats,
        'current_date_filter': date_filter,
        'current_paid_filter': paid_filter,
        'current_search_filter': search_filter,
        'today': today,
    }
    
    return render(request, 'reception/patient_list.html', context)

@login_required
@user_passes_test(is_reception)
@require_POST
def mark_as_paid(request, patient_id):
    """Mark patient as paid"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    if patient.paid_status == 'paid':
        messages.warning(request, f'Patient {patient.fullname} is already marked as paid.')
    else:
        patient.paid_status = 'paid'
        patient.save()
        messages.success(request, f'Patient {patient.fullname} marked as paid.')
    
    # Redirect back to the referring page
    return redirect(request.META.get('HTTP_REFERER', 'demo:patient_list'))

@login_required
@user_passes_test(is_reception)
@require_POST
def mark_as_entered(request, patient_id):
    """Mark patient as entered to doctor"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    if patient.entered_status == 'entered':
        messages.warning(request, f'Patient {patient.fullname} is already marked as entered.')
    elif patient.paid_status == 'not_paid':
        messages.error(request, f'Patient {patient.fullname} must be marked as paid before entering to doctor.')
    else:
        # Allow paid and jawaab patients to enter
        patient.entered_status = 'entered'
        patient.save()
        status_text = "Jawaab (follow-up)" if patient.paid_status == 'jawaab' else "paid"
        messages.success(request, f'Patient {patient.fullname} marked as entered to doctor ({status_text}).')
    
    # Redirect back to the referring page
    return redirect(request.META.get('HTTP_REFERER', 'demo:patient_list'))

@login_required
@user_passes_test(is_reception)
def dashboard(request):
    """Reception dashboard with statistics"""
    today = timezone.now().date()
    
    # Today's statistics (excluding lab walk-ins)
    stats = {
        'total_today': Patient.objects.filter(date=today).exclude(source='lab_walkin').count(),
        'waiting_today': Patient.objects.filter(date=today, entered_status='waiting').exclude(source='lab_walkin').count(),
        'entered_today': Patient.objects.filter(date=today, entered_status='entered').exclude(source='lab_walkin').count(),
        'paid_today': Patient.objects.filter(date=today, paid_status='paid').exclude(source='lab_walkin').count(),
        'not_paid_today': Patient.objects.filter(date=today, paid_status='not_paid').exclude(source='lab_walkin').count(),
        'jawaab_today': Patient.objects.filter(date=today, paid_status='jawaab').exclude(source='lab_walkin').count(),
    }
    
    # Recent patients (last 10) - excluding lab walk-ins
    recent_patients = Patient.objects.filter(
        date__gte=today - datetime.timedelta(days=7)
    ).exclude(source='lab_walkin').order_by('-created_at')[:10]
    
    # Today's queue (first 10) - excluding lab walk-ins
    today_queue = Patient.objects.filter(
        date=today,
        entered_status='waiting'
    ).exclude(source='lab_walkin').order_by('queue_number')[:10]
    
    context = {
        'stats': stats,
        'recent_patients': recent_patients,
        'today_queue': today_queue,
        'today': today,
    }
    
    return render(request, 'reception/dashboard.html', context)

@login_required
@user_passes_test(is_reception)
def edit_patient(request, patient_id):
    """Edit an existing patient"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    # Get clinic policy for doctor assignment
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST, instance=patient, user=request.user, clinic_policy=clinic_policy)
        if form.is_valid():
            try:
                patient = form.save()
                messages.success(request, f'Patient {patient.fullname} updated successfully!')
                return redirect('demo:patient_list')
            except Exception as e:
                messages.error(request, f'Failed to update patient: {str(e)}')
        else:
            # Form is invalid - show validation errors
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field.replace('_', ' ').title()}: {error}")
            messages.error(request, f'Failed to update patient. Please fix the following errors: {"; ".join(error_messages)}')
    else:
        form = PatientRegistrationForm(instance=patient, user=request.user, clinic_policy=clinic_policy)
    
    return render(request, 'reception/edit_patient.html', {
        'form': form, 
        'patient': patient,
        'clinic_policy': clinic_policy
    })

@login_required
@user_passes_test(is_reception)
@require_POST
def cancel_patient(request, patient_id):
    """Cancel a patient (for refund)"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    if patient.is_cancelled:
        messages.warning(request, f'Patient {patient.fullname} is already cancelled.')
    elif patient.entered_status == 'entered':
        messages.error(request, f'Cannot cancel patient {patient.fullname} who has already entered to see the doctor.')
    else:
        # Get cancellation reason from form
        reason = request.POST.get('cancellation_reason', '')
        
        # Cancel the patient
        patient.cancel_patient(cancelled_by=request.user, reason=reason)
        messages.success(request, f'Patient {patient.fullname} has been cancelled and marked for refund.')
    
    # Redirect back to the referring page
    return redirect(request.META.get('HTTP_REFERER', 'demo:patient_list'))
