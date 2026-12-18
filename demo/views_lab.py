from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from django.http import JsonResponse
import json
import random
import string
import datetime
from .models import LabRequest, Patient, UserProfile, Clinic, LabTest, DoctorProfile

def is_lab(user):
    if not user.is_authenticated:
        return False
    try:
        return user.user_profile.role == 'lab'
    except UserProfile.DoesNotExist:
        return False

def is_lab_or_admin_or_doctor(user):
    if not user.is_authenticated:
        return False
    try:
        return user.user_profile.role in ['lab', 'admin', 'doctor', 'developer']
    except UserProfile.DoesNotExist:
        return False

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def lab_dashboard(request):
    """Lab technician main dashboard showing only today's patients"""
    today = timezone.now().date()
    
    # Auto-seed default panels if database catalog is completely empty
    if not LabTest.objects.exists():
        _auto_seed_catalog()
        
    status_filter = request.GET.get('status', 'all')
    source_filter = request.GET.get('source', 'all') # 'all', 'doctor', 'walkin'
    search_query = request.GET.get('q', '').strip()
    
    # Base queryset - only today's requests
    requests_qs = LabRequest.objects.filter(created_at__date=today).select_related('patient', 'doctor', 'performed_by')
    
    # Filter by source (Doctor Orders vs Walk-in Patients)
    if source_filter == 'doctor':
        requests_qs = requests_qs.filter(Q(doctor__isnull=False) | Q(request_source='doctor'))
    elif source_filter == 'walkin':
        requests_qs = requests_qs.filter(Q(doctor__isnull=True) | Q(request_source='walkin'))
        
    # Apply search query
    if search_query:
        requests_qs = requests_qs.filter(
            Q(patient__fullname__icontains=search_query) |
            Q(patient__phone__icontains=search_query) |
            Q(patient__reference_number__icontains=search_query) |
            Q(test_types__icontains=search_query) |
            Q(clinical_notes__icontains=search_query) |
            Q(specimen_barcode__icontains=search_query)
        )
        
    # Today's Stats calculations
    today_requests = LabRequest.objects.filter(created_at__date=today)
    total_count = today_requests.count()
    doctor_orders_count = today_requests.filter(Q(doctor__isnull=False) | Q(request_source='doctor')).count()
    walkin_count = today_requests.filter(Q(doctor__isnull=True) | Q(request_source='walkin')).count()
    
    pending_count = today_requests.filter(status__in=['pending', 'sent_to_lab']).count()
    in_progress_count = today_requests.filter(status='in_progress').count()
    completed_count = today_requests.filter(status='completed').count()
    urgent_count = today_requests.filter(urgency__in=['urgent', 'stat'], status__in=['pending', 'sent_to_lab', 'in_progress']).count()
    
    # Apply status filter for display list
    if status_filter == 'pending':
        display_requests = requests_qs.filter(status__in=['pending', 'sent_to_lab'])
    elif status_filter == 'in_progress':
        display_requests = requests_qs.filter(status='in_progress')
    elif status_filter == 'completed':
        display_requests = requests_qs.filter(status='completed')
    elif status_filter == 'urgent':
        display_requests = requests_qs.filter(urgency__in=['urgent', 'stat'])
    else:
        display_requests = requests_qs
        
    display_requests = display_requests.order_by('-created_at')[:50]
    clinic = Clinic.objects.first()
    
    context = {
        'display_requests': display_requests,
        'status_filter': status_filter,
        'source_filter': source_filter,
        'search_query': search_query,
        'total_count': total_count,
        'doctor_orders_count': doctor_orders_count,
        'walkin_count': walkin_count,
        'pending_count': pending_count,
        'in_progress_count': in_progress_count,
        'completed_count': completed_count,
        'urgent_count': urgent_count,
        'clinic': clinic,
        'today': today,
    }
    return render(request, 'lab/dashboard.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def search_patient_by_phone(request):
    """Search for patients by phone number (AJAX endpoint)"""
    phone = request.GET.get('phone', '').strip()
    
    if not phone:
        return JsonResponse({'success': False, 'error': 'Phone number is required'})
    
    # Search for today's patients first (most likely from doctor referrals)
    today = timezone.now().date()
    today_patients = Patient.objects.filter(
        phone__icontains=phone,
        date=today
    ).exclude(source='lab_walkin').exclude(is_cancelled=True).order_by('-created_at')
    
    # Also search recent patients (last 7 days) in case not found today
    week_ago = today - datetime.timedelta(days=7)
    recent_patients = Patient.objects.filter(
        phone__icontains=phone,
        date__gte=week_ago
    ).exclude(source='lab_walkin').exclude(date=today).exclude(is_cancelled=True).order_by('-created_at')
    
    patients = list(today_patients) + list(recent_patients)
    
    if not patients:
        return JsonResponse({'success': False, 'error': 'No patients found with this phone number'})
    
    patient_data = []
    for patient in patients:
        patient_data.append({
            'id': patient.id,
            'fullname': patient.fullname,
            'phone': patient.phone,
            'age': patient.age,
            'reference_number': patient.reference_number,
            'date': patient.date.strftime('%Y-%m-%d'),
            'is_today': patient.date == today,
            'queue_number': patient.queue_number,
            'entered_status': patient.entered_status,
            'paid_status': patient.paid_status,
        })
    
    return JsonResponse({
        'success': True,
        'patients': patient_data,
        'today_count': today_patients.count(),
        'recent_count': recent_patients.count()
    })

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def register_walkin_patient(request):
    """Register a direct walk-in lab patient and create lab test order"""
    clinic = Clinic.objects.first()
    master_panels = LabTest.objects.filter(is_panel=True, is_active=True).prefetch_related('sub_tests')
    individual_tests = LabTest.objects.filter(is_panel=False, is_active=True)
    
    if request.method == 'POST':
        patient_mode = request.POST.get('patient_mode', 'new') # 'new' or 'existing'
        
        if patient_mode == 'existing':
            patient_id = request.POST.get('existing_patient_id')
            if not patient_id:
                messages.error(request, 'Please select a patient from the search results.')
                return redirect('demo:register_walkin_patient')
            patient = get_object_or_404(Patient, id=patient_id)
            # If patient is from today's queue (doctor referral), keep their existing info
            # If patient is from previous days, treat as new lab walk-in but with existing data
        else:
            fullname = request.POST.get('fullname', '').strip()
            phone = request.POST.get('phone', '').strip()
            age = request.POST.get('age', None)
            ref_num = request.POST.get('reference_number', '').strip()
            
            if not fullname or not phone:
                messages.error(request, 'Patient name and phone number are required.')
                return redirect('demo:register_walkin_patient')
                
            today = timezone.now().date()
            queue_num = Patient.get_next_queue_number_for_all(today)
            
            patient = Patient.objects.create(
                fullname=fullname,
                phone=phone,
                age=int(age) if age and age.isdigit() else None,
                reference_number=ref_num or None,
                date=today,
                queue_number=queue_num,
                paid_status='paid',
                entered_status='waiting',
                source='lab_walkin'
            )
            
        # Extract selected tests/panels
        selected_tests = request.POST.getlist('selected_tests')
        custom_tests_text = request.POST.get('custom_tests_text', '').strip()
        urgency = request.POST.get('urgency', 'routine')
        clinical_notes = request.POST.get('clinical_notes', '').strip()
        
        test_names = selected_tests
        if custom_tests_text:
            test_names.append(custom_tests_text)
            
        if not test_names:
            messages.error(request, 'Please select or enter at least one laboratory test or panel.')
            return redirect('demo:register_walkin_patient')
            
        test_types_str = "\n".join(test_names)
        
        # Generate unique specimen barcode based on month/year logic
        specimen_barcode = LabRequest.generate_next_barcode()
        
        lab_request = LabRequest.objects.create(
            patient=patient,
            doctor=None,
            request_source='walkin',
            test_types=test_types_str,
            urgency=urgency,
            status='sent_to_lab',
            sent_to_lab_at=timezone.now(),
            clinical_notes=clinical_notes,
            performed_by=request.user,
            specimen_barcode=specimen_barcode
        )
        
        messages.success(request, f'Walk-in lab request registered successfully for {patient.fullname}.')
        return redirect('demo:lab_dashboard')
        
    context = {
        'clinic': clinic,
        'master_panels': master_panels,
        'individual_tests': individual_tests,
    }
    return render(request, 'lab/register_walkin.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def lab_catalog(request):
    """Catalog directory of all Master Panels & Sub-Tests"""
    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', 'all')
    
    tests_qs = LabTest.objects.all()
    
    if search_query:
        tests_qs = tests_qs.filter(
            Q(name__icontains=search_query) |
            Q(code__icontains=search_query) |
            Q(description__icontains=search_query)
        )
        
    if category_filter != 'all':
        tests_qs = tests_qs.filter(category=category_filter)
        
    panels = tests_qs.filter(is_panel=True).prefetch_related('sub_tests')
    standalone_tests = tests_qs.filter(is_panel=False, parent_panel__isnull=True)
    
    context = {
        'panels': panels,
        'standalone_tests': standalone_tests,
        'search_query': search_query,
        'category_filter': category_filter,
        'categories': LabTest.CATEGORY_CHOICES,
    }
    return render(request, 'lab/catalog.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def create_lab_test(request):
    """Create a new custom master panel or sub-test"""
    available_panels = LabTest.objects.filter(is_panel=True, is_active=True)
    
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        code = request.POST.get('code', '').strip()
        category = request.POST.get('category', 'biochemistry')
        specimen_type = request.POST.get('specimen_type', 'Serum')
        is_panel = request.POST.get('is_panel') == '1'
        parent_panel_id = request.POST.get('parent_panel')
        
        min_val = request.POST.get('normal_range_min')
        max_val = request.POST.get('normal_range_max')
        range_text = request.POST.get('normal_range_text', '').strip()
        unit = request.POST.get('unit', '').strip()
        price = request.POST.get('price', '0.00')
        turnaround = request.POST.get('turnaround_time', '24')
        description = request.POST.get('description', '').strip()
        
        if not name or not code:
            messages.error(request, 'Test/Panel name and unique code are required.')
            return redirect('demo:create_lab_test')
            
        if LabTest.objects.filter(code=code).exists():
            messages.error(request, f'A test with code "{code}" already exists. Please choose another code.')
            return redirect('demo:create_lab_test')
            
        parent_panel = None
        if parent_panel_id and not is_panel:
            parent_panel = LabTest.objects.filter(id=parent_panel_id).first()
            
        lab_test = LabTest.objects.create(
            name=name,
            code=code,
            category=category,
            specimen_type=specimen_type,
            is_panel=is_panel,
            parent_panel=parent_panel,
            normal_range_min=float(min_val) if min_val else None,
            normal_range_max=float(max_val) if max_val else None,
            normal_range_text=range_text,
            unit=unit,
            price=price if price else 0.00,
            turnaround_time=int(turnaround) if turnaround and turnaround.isdigit() else 24,
            description=description
        )
        
        # If panel, allow linking checked sub-tests
        if is_panel:
            sub_test_ids = request.POST.getlist('sub_tests')
            if sub_test_ids:
                LabTest.objects.filter(id__in=sub_test_ids).update(parent_panel=lab_test)
                
        messages.success(request, f'Lab catalog item "{lab_test.name}" created successfully!')
        return redirect('demo:lab_catalog')
        
    all_individual_tests = LabTest.objects.filter(is_panel=False)
    context = {
        'available_panels': available_panels,
        'all_individual_tests': all_individual_tests,
        'categories': LabTest.CATEGORY_CHOICES,
    }
    return render(request, 'lab/create_test.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def edit_lab_test(request, test_id):
    """Edit an existing master panel or sub-test"""
    lab_test = get_object_or_404(LabTest, id=test_id)
    available_panels = LabTest.objects.filter(is_panel=True, is_active=True).exclude(id=test_id)
    
    if request.method == 'POST':
        lab_test.name = request.POST.get('name', lab_test.name).strip()
        lab_test.category = request.POST.get('category', lab_test.category)
        lab_test.specimen_type = request.POST.get('specimen_type', lab_test.specimen_type)
        lab_test.is_panel = request.POST.get('is_panel') == '1'
        
        parent_panel_id = request.POST.get('parent_panel')
        if parent_panel_id and not lab_test.is_panel:
            lab_test.parent_panel = LabTest.objects.filter(id=parent_panel_id).first()
        else:
            lab_test.parent_panel = None
            
        min_val = request.POST.get('normal_range_min')
        max_val = request.POST.get('normal_range_max')
        lab_test.normal_range_min = float(min_val) if min_val else None
        lab_test.normal_range_max = float(max_val) if max_val else None
        lab_test.normal_range_text = request.POST.get('normal_range_text', '').strip()
        lab_test.unit = request.POST.get('unit', '').strip()
        lab_test.price = request.POST.get('price', lab_test.price)
        lab_test.description = request.POST.get('description', '').strip()
        lab_test.is_active = request.POST.get('is_active') == '1'
        lab_test.save()
        
        if lab_test.is_panel:
            sub_test_ids = request.POST.getlist('sub_tests')
            # Reset current sub tests
            LabTest.objects.filter(parent_panel=lab_test).update(parent_panel=None)
            if sub_test_ids:
                LabTest.objects.filter(id__in=sub_test_ids).update(parent_panel=lab_test)
                
        messages.success(request, f'Lab item "{lab_test.name}" updated successfully!')
        return redirect('demo:lab_catalog')
        
    all_individual_tests = LabTest.objects.filter(is_panel=False).exclude(id=test_id)
    context = {
        'lab_test': lab_test,
        'available_panels': available_panels,
        'all_individual_tests': all_individual_tests,
        'categories': LabTest.CATEGORY_CHOICES,
    }
    return render(request, 'lab/edit_test.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def update_lab_status(request, request_id):
    """Update status of a lab request"""
    lab_request = get_object_or_404(LabRequest, id=request_id)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(LabRequest.STATUS_CHOICES):
            lab_request.status = new_status
            if new_status == 'in_progress' and not lab_request.sent_to_lab_at:
                lab_request.sent_to_lab_at = timezone.now()
            elif new_status == 'completed':
                lab_request.completed_at = timezone.now()
                if not hasattr(lab_request, 'performed_by') or not lab_request.performed_by:
                    lab_request.performed_by = request.user
            lab_request.save()
            messages.success(request, f'Lab request status updated to "{lab_request.get_status_display()}".')
        else:
            messages.error(request, 'Invalid status choice.')
            
    return redirect('demo:lab_dashboard')

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def enter_lab_result(request, request_id):
    """Display the ordered test form and save individual test results"""
    lab_request = get_object_or_404(LabRequest, id=request_id)
    clinic = Clinic.objects.first()

    # ---- helper: match a line to a LabTest catalog entry ----
    def _find_catalog_test(line):
        clean = line.split('[PANEL]')[0].strip().rstrip(')')
        t = LabTest.objects.filter(name__iexact=clean).first()
        if not t:
            # try the first word as a code
            t = LabTest.objects.filter(code__iexact=clean).first()
        if not t:
            t = LabTest.objects.filter(name__icontains=clean[:20]).first()
        return t

    # ---- parse previously saved results into a lookup dict ----
    #  format saved by this view: "Sub-test Name: value unit [FLAG]"
    saved_values = {}
    if lab_request.results_summary:
        for saved_line in lab_request.results_summary.splitlines():
            if ':' in saved_line:
                key, val = saved_line.split(':', 1)
                saved_values[key.strip()] = val.strip().split(' [')[0].strip()  # strip flag suffix

    # ---- build ordered_tests ----
    raw_lines = [l.strip() for l in lab_request.test_types.splitlines() if l.strip()]
    ordered_tests = []
    for line in raw_lines:
        import re as _re
        slug = _re.sub(r'[^a-z0-9]', '_', line.lower())[:40]
        catalog_test = _find_catalog_test(line)
        sub_tests = []
        if catalog_test and catalog_test.is_panel:
            sub_tests = list(catalog_test.sub_tests.filter(is_active=True))

        # Build sub-test items with pre-filled values
        sub_test_items = []
        for st in sub_tests:
            sub_test_items.append({
                'test': st,
                'pre_filled': saved_values.get(st.name, ''),
            })

        ordered_tests.append({
            'line': line,
            'slug': slug,
            'catalog_test': catalog_test,
            'sub_test_items': sub_test_items,
            'pre_filled': saved_values.get(line, '') if (catalog_test and not catalog_test.is_panel) else '',
            'is_panel': bool(sub_test_items),
            'is_individual': bool(catalog_test and not catalog_test.is_panel and not sub_test_items),
            'is_freetext': not catalog_test,
        })

    # ---- POST: save results ----
    if request.method == 'POST':
        import re as _re
        result_lines = []

        for item in ordered_tests:
            catalog_test = item['catalog_test']

            if item['is_panel']:
                for sitem in item['sub_test_items']:
                    st = sitem['test']
                    value = request.POST.get(f"result_{st.id}", '').strip()
                    flag = ''
                    if value:
                        try:
                            v_float = float(value)
                            if st.normal_range_min is not None and st.normal_range_max is not None:
                                if v_float < st.normal_range_min:
                                    flag = ' [LOW ↓]'
                                elif v_float > st.normal_range_max:
                                    flag = ' [HIGH ↑]'
                                else:
                                    flag = ' [NORMAL]'
                        except (ValueError, TypeError):
                            pass
                        unit_str = f" {st.unit}" if st.unit else ''
                        result_lines.append(f"{st.name}: {value}{unit_str}{flag}")
                    else:
                        result_lines.append(f"{st.name}: --")

            elif item['is_individual']:
                value = request.POST.get(f"result_{catalog_test.id}", '').strip()
                flag = ''
                if value:
                    try:
                        v_float = float(value)
                        if catalog_test.normal_range_min is not None and catalog_test.normal_range_max is not None:
                            if v_float < catalog_test.normal_range_min:
                                flag = ' [LOW ↓]'
                            elif v_float > catalog_test.normal_range_max:
                                flag = ' [HIGH ↑]'
                            else:
                                flag = ' [NORMAL]'
                    except (ValueError, TypeError):
                        pass
                    unit_str = f" {catalog_test.unit}" if catalog_test.unit else ''
                    result_lines.append(f"{catalog_test.name}: {value}{unit_str}{flag}")
                else:
                    result_lines.append(f"{catalog_test.name}: --")

            else:
                # Free-text: field name uses the same slug computed above
                value = request.POST.get(f"result_custom_{item['slug']}", '').strip()
                result_lines.append(f"{item['line']}: {value if value else '--'}")

        # Technician remarks
        technician_remarks = request.POST.get('technician_remarks', '').strip()
        if technician_remarks:
            result_lines.append(f"\nTechnician Remarks: {technician_remarks}")

        mark_completed = request.POST.get('mark_completed') == '1'
        lab_request.results_summary = '\n'.join(result_lines)
        lab_request.performed_by = request.user

        if mark_completed:
            lab_request.status = 'completed'
            lab_request.completed_at = timezone.now()
        elif lab_request.status in ('pending', 'sent_to_lab'):
            lab_request.status = 'in_progress'
            if not lab_request.sent_to_lab_at:
                lab_request.sent_to_lab_at = timezone.now()

        lab_request.save()
        messages.success(request, f'Results saved for {lab_request.patient.fullname}.')
        return redirect('demo:lab_dashboard')

    context = {
        'lab_request': lab_request,
        'ordered_tests': ordered_tests,
        'clinic': clinic,
    }
    return render(request, 'lab/enter_result.html', context)


@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def lab_request_detail(request, request_id):
    """Detail view for lab request"""
    lab_request = get_object_or_404(LabRequest, id=request_id)
    clinic = Clinic.objects.first()
    
    # Get all doctors for the assignment dropdown
    from demo.models import UserProfile
    doctors = []
    try:
        doctors = list(UserProfile.objects.filter(role='doctor').select_related('user'))
    except:
        pass
    
    # Handle doctor assignment
    if request.method == 'POST' and 'assign_doctor' in request.POST:
        doctor_id = request.POST.get('doctor_id')
        if doctor_id:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            try:
                doctor = User.objects.get(id=doctor_id)
                lab_request.doctor = doctor
                lab_request.save()
                messages.success(request, f'Dr. {doctor.get_full_name() or doctor.username} assigned to this lab request.')
                return redirect('demo:lab_request_detail', request_id=request_id)
            except User.DoesNotExist:
                messages.error(request, 'Doctor not found.')
    
    context = {
        'lab_request': lab_request,
        'clinic': clinic,
        'doctors': doctors,
    }
    return render(request, 'lab/detail.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def search_by_barcode(request):
    """Search for lab request by specimen barcode"""
    barcode = request.GET.get('barcode', '').strip()
    
    if not barcode:
        messages.error(request, 'Please enter a specimen barcode to search.')
        return redirect('demo:lab_dashboard')
    
    # Search for lab request by barcode
    lab_request = LabRequest.objects.filter(specimen_barcode__icontains=barcode).first()
    
    if lab_request:
        messages.success(request, f'Found lab request for barcode: {barcode}')
        return redirect('demo:enter_lab_result', request_id=lab_request.id)
    else:
        messages.error(request, f'No lab request found with barcode: {barcode}')
        return redirect('demo:lab_dashboard')


@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def edit_lab_tests(request, request_id):
    """Edit the tests/panels for an existing lab request"""
    lab_request = get_object_or_404(LabRequest, id=request_id)
    clinic = Clinic.objects.first()
    
    # Parse current tests from lab_request.test_types
    current_tests = [line.strip() for line in lab_request.test_types.splitlines() if line.strip()]
    
    if request.method == 'POST':
        selected_tests = request.POST.getlist('selected_tests')
        custom_tests_text = request.POST.get('custom_tests_text', '').strip()
        
        if not selected_tests and not custom_tests_text:
            messages.error(request, 'Please select at least one laboratory test or panel.')
            return redirect('demo:edit_lab_tests', request_id=request_id)
        
        test_names = list(selected_tests)
        if custom_tests_text:
            test_names.append(custom_tests_text)
            
        test_types_str = "\n".join(test_names)
        
        # Preserve existing results for tests that are still selected
        preserved_results = []
        if lab_request.results_summary:
            # Parse existing results
            existing_results = {}
            for line in lab_request.results_summary.splitlines():
                if ':' in line and not line.strip().startswith('Technician'):
                    parts = line.split(':', 1)
                    test_name = parts[0].strip()
                    existing_results[test_name] = line.strip()
            
            # Preserve results for tests that are still in the selection
            for test in test_names:
                # Normalize test name for matching
                test_normalized = test.replace(' [PANEL]', '').strip()
                for existing_name, result_line in existing_results.items():
                    existing_normalized = existing_name.replace(' [PANEL]', '').strip()
                    if test_normalized.lower() in existing_normalized.lower() or existing_normalized.lower() in test_normalized.lower():
                        preserved_results.append(result_line)
                        break
            
            # Preserve technician remarks if they exist
            for line in lab_request.results_summary.splitlines():
                if line.strip().startswith('Technician Remarks:'):
                    preserved_results.append(line.strip())
        
        # Update the lab request with new tests
        lab_request.test_types = test_types_str
        
        # Update results_summary with preserved results
        if preserved_results:
            lab_request.results_summary = '\n'.join(preserved_results)
        else:
            # If no results were preserved, clear the results_summary
            lab_request.results_summary = ''
        
        lab_request.save()
        messages.success(request, f'Tests updated successfully for {lab_request.patient.fullname}. Existing results have been preserved for matching tests.')
        return redirect('demo:lab_request_detail', request_id=request_id)
    
    # Get available tests and panels
    master_panels = LabTest.objects.filter(is_panel=True, is_active=True).prefetch_related('sub_tests')
    individual_tests = LabTest.objects.filter(is_panel=False, is_active=True)

    def _normalize_test_label(label):
        text = (label or '').replace('[PANEL]', '').strip()
        if '(' in text and text.endswith(')'):
            text = text[:text.rfind('(')].strip()
        return text.lower()

    current_by_name = {_normalize_test_label(t): t for t in current_tests}
    selected_values = set()
    matched_originals = set()

    for panel in master_panels:
        value = f'{panel.name} [PANEL]'
        panel.checkbox_value = value
        original = current_by_name.get(_normalize_test_label(panel.name))
        if original or value in current_tests:
            selected_values.add(value)
            matched_originals.add(original or value)

    for test in individual_tests:
        value = f'{test.name} ({test.code})'
        test.checkbox_value = value
        original = current_by_name.get(_normalize_test_label(test.name))
        if original or value in current_tests:
            selected_values.add(value)
            matched_originals.add(original or value)

    custom_tests_text = ', '.join(t for t in current_tests if t not in matched_originals)

    context = {
        'lab_request': lab_request,
        'clinic': clinic,
        'master_panels': master_panels,
        'individual_tests': individual_tests,
        'current_tests': current_tests,
        'selected_values': selected_values,
        'custom_tests_text': custom_tests_text,
    }
    return render(request, 'lab/edit_tests.html', context)


@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def print_lab_report(request, request_id):
    """Printable laboratory report view with structured results parsing"""
    lab_request = get_object_or_404(
        LabRequest.objects.select_related('doctor').prefetch_related('doctor__doctor_profile'),
        id=request_id
    )
    clinic = Clinic.objects.first()
    
    # Parse results_summary into structured data for the table
    parsed_results = []
    if lab_request.results_summary:
        for line in lab_request.results_summary.splitlines():
            if ':' in line and not line.strip().startswith('Technician'):
                # Parse format: "Test Name: value unit [FLAG]"
                parts = line.split(':', 1)
                test_name = parts[0].strip()
                value_part = parts[1].strip()
                
                # Extract value, unit, and flag
                flag = 'normal'
                unit = ''
                value = value_part
                
                # Check for flags
                if '[HIGH ↑]' in value_part:
                    flag = 'high'
                    value = value_part.replace('[HIGH ↑]', '').strip()
                elif '[LOW ↓]' in value_part:
                    flag = 'low'
                    value = value_part.replace('[LOW ↓]', '').strip()
                elif '[NORMAL]' in value_part:
                    flag = 'normal'
                    value = value_part.replace('[NORMAL]', '').strip()
                
                # Try to separate value from unit
                value_parts = value.split()
                if value_parts:
                    try:
                        # First part is numeric value
                        numeric_value = float(value_parts[0])
                        value = str(numeric_value)
                        # Rest is unit
                        if len(value_parts) > 1:
                            unit = ' '.join(value_parts[1:])
                    except ValueError:
                        # Not a numeric value, keep as is
                        pass
                
                # Find matching lab test for reference range
                lab_test = LabTest.objects.filter(name__icontains=test_name.split('(')[0].strip()).first()
                reference_range = lab_test.get_reference_range_display() if lab_test else 'N/A'
                unit = lab_test.unit if lab_test and not unit else unit
                
                # Determine package name (parent panel)
                package_name = ''
                if lab_test and lab_test.parent_panel:
                    package_name = lab_test.parent_panel.name
                elif lab_test and lab_test.is_panel:
                    package_name = lab_test.name
                
                parsed_results.append({
                    'test_name': test_name,
                    'value': value,
                    'unit': unit,
                    'reference_range': reference_range,
                    'flag': flag,
                    'package': package_name
                })
    
    # Generate order reference number
    order_ref = f"REQ-{lab_request.created_at.strftime('%Y')}-{str(lab_request.id).zfill(4)}"
    
    # Generate specimen barcode if not set
    specimen_barcode = getattr(lab_request, 'specimen_barcode', None) or LabRequest.generate_next_barcode()
    
    # Add request_id to lab_request for template compatibility
    lab_request.request_id = order_ref
    
    # Ensure patient has necessary attributes for template
    if not hasattr(lab_request.patient, 'patient_id'):
        lab_request.patient.patient_id = f"PAT-{str(lab_request.patient.id).zfill(4)}"
    
    if not hasattr(lab_request.patient, 'specimen_barcode'):
        lab_request.patient.specimen_barcode = specimen_barcode
    
    # Ensure doctor has name attribute and profile information
    if lab_request.doctor:
        if hasattr(lab_request.doctor, 'get_full_name'):
            lab_request.doctor.name = lab_request.doctor.get_full_name()
        else:
            lab_request.doctor.name = lab_request.doctor.username
        
        # Load doctor profile if not already loaded
        try:
            if not hasattr(lab_request.doctor, 'doctor_profile'):
                lab_request.doctor.doctor_profile = DoctorProfile.objects.filter(user=lab_request.doctor).first()
            
            if lab_request.doctor.doctor_profile:
                lab_request.doctor.profile = lab_request.doctor.doctor_profile
            else:
                lab_request.doctor.profile = None
        except:
            lab_request.doctor.profile = None
    
    # Set specimen attributes if needed
    if not hasattr(lab_request, 'specimen'):
        lab_request.specimen = type('Specimen', (), {
            'barcode': specimen_barcode,
            'collected_at': lab_request.sent_to_lab_at or lab_request.created_at
        })()
    
    context = {
        'lab_request': lab_request,
        'clinic': clinic,
        'parsed_results': parsed_results,
        'order_ref': order_ref,
        'specimen_barcode': specimen_barcode,
    }
    return render(request, 'lab/print_report.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def lab_patient_history(request):
    """View all historical lab patients with filtering and search"""
    from django.core.paginator import Paginator
    
    status_filter = request.GET.get('status', 'all')
    source_filter = request.GET.get('source', 'all') # 'all', 'doctor', 'walkin'
    date_filter = request.GET.get('date', 'all') # 'all', 'today', 'week', 'month'
    search_query = request.GET.get('q', '').strip()
    
    # Base queryset - all lab requests
    requests_qs = LabRequest.objects.all().select_related('patient', 'doctor', 'performed_by')
    
    # Filter by date
    today = timezone.now().date()
    if date_filter == 'today':
        requests_qs = requests_qs.filter(created_at__date=today)
    elif date_filter == 'week':
        week_ago = today - timezone.timedelta(days=7)
        requests_qs = requests_qs.filter(created_at__date__gte=week_ago)
    elif date_filter == 'month':
        month_ago = today - timezone.timedelta(days=30)
        requests_qs = requests_qs.filter(created_at__date__gte=month_ago)
    
    # Filter by source (Doctor Orders vs Walk-in Patients)
    if source_filter == 'doctor':
        requests_qs = requests_qs.filter(Q(doctor__isnull=False) | Q(request_source='doctor'))
    elif source_filter == 'walkin':
        requests_qs = requests_qs.filter(Q(doctor__isnull=True) | Q(request_source='walkin'))
        
    # Apply search query
    if search_query:
        requests_qs = requests_qs.filter(
            Q(patient__fullname__icontains=search_query) |
            Q(patient__phone__icontains=search_query) |
            Q(patient__reference_number__icontains=search_query) |
            Q(test_types__icontains=search_query) |
            Q(clinical_notes__icontains=search_query) |
            Q(specimen_barcode__icontains=search_query)
        )
        
    # Apply status filter
    if status_filter == 'pending':
        requests_qs = requests_qs.filter(status__in=['pending', 'sent_to_lab'])
    elif status_filter == 'in_progress':
        requests_qs = requests_qs.filter(status='in_progress')
    elif status_filter == 'completed':
        requests_qs = requests_qs.filter(status='completed')
    elif status_filter == 'urgent':
        requests_qs = requests_qs.filter(urgency__in=['urgent', 'stat'])
    
    # Order by most recent first
    requests_qs = requests_qs.order_by('-created_at')
    
    # Pagination
    paginator = Paginator(requests_qs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    clinic = Clinic.objects.first()
    
    context = {
        'display_requests': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'source_filter': source_filter,
        'date_filter': date_filter,
        'search_query': search_query,
        'clinic': clinic,
        'today': today,
    }
    return render(request, 'lab/patient_history.html', context)

@login_required
@user_passes_test(is_lab_or_admin_or_doctor)
def seed_default_panels(request):
    """Manual trigger to populate default medical panels"""
    _auto_seed_catalog()
    messages.success(request, 'Master Laboratory Catalog seeded with standard panels (Cardiac Profile, Lipid Panel, RFT, LFT, CBC, Thyroid).')
    return redirect('demo:lab_catalog')

def _auto_seed_catalog():
    """Populates standard medical diagnostic panels into LabTest model"""
    panels_data = [
        {
            'name': 'Cardiac Profile',
            'code': 'CP-PANEL',
            'category': 'cardiology',
            'specimen_type': 'Serum',
            'price': 45.00,
            'sub_tests': [
                {'name': 'Troponin I (hs-cTnI)', 'code': 'TROP-I', 'unit': 'ng/mL', 'min': 0.0, 'max': 0.04},
                {'name': 'CK-MB (Creatine Kinase-MB)', 'code': 'CKMB', 'unit': 'U/L', 'min': 0.0, 'max': 25.0},
                {'name': 'Myoglobin', 'code': 'MYO', 'unit': 'ng/mL', 'min': 25.0, 'max': 72.0},
                {'name': 'NT-proBNP', 'code': 'BNP', 'unit': 'pg/mL', 'min': 0.0, 'max': 125.0},
                {'name': 'Lactate Dehydrogenase (LDH)', 'code': 'LDH', 'unit': 'U/L', 'min': 140.0, 'max': 280.0},
            ]
        },
        {
            'name': 'Lipid Profile',
            'code': 'LIPID-PANEL',
            'category': 'biochemistry',
            'specimen_type': 'Serum (Fasting)',
            'price': 25.00,
            'sub_tests': [
                {'name': 'Total Cholesterol', 'code': 'CHOL-TOT', 'unit': 'mg/dL', 'min': 120.0, 'max': 200.0},
                {'name': 'Triglycerides', 'code': 'TRIG', 'unit': 'mg/dL', 'min': 35.0, 'max': 150.0},
                {'name': 'HDL Cholesterol (High Density)', 'code': 'HDL-C', 'unit': 'mg/dL', 'min': 40.0, 'max': 60.0},
                {'name': 'LDL Cholesterol (Low Density)', 'code': 'LDL-C', 'unit': 'mg/dL', 'min': 50.0, 'max': 100.0},
                {'name': 'VLDL Cholesterol', 'code': 'VLDL-C', 'unit': 'mg/dL', 'min': 5.0, 'max': 30.0},
            ]
        },
        {
            'name': 'Renal Function Test (RFT)',
            'code': 'RFT-PANEL',
            'category': 'biochemistry',
            'specimen_type': 'Serum',
            'price': 30.00,
            'sub_tests': [
                {'name': 'Serum Creatinine', 'code': 'CREAT', 'unit': 'mg/dL', 'min': 0.6, 'max': 1.2},
                {'name': 'Blood Urea Nitrogen (BUN)', 'code': 'BUN', 'unit': 'mg/dL', 'min': 7.0, 'max': 20.0},
                {'name': 'Uric Acid', 'code': 'URIC', 'unit': 'mg/dL', 'min': 3.5, 'max': 7.2},
                {'name': 'Sodium (Na+)', 'code': 'NA', 'unit': 'mmol/L', 'min': 135.0, 'max': 145.0},
                {'name': 'Potassium (K+)', 'code': 'K', 'unit': 'mmol/L', 'min': 3.5, 'max': 5.1},
            ]
        },
        {
            'name': 'Liver Function Test (LFT)',
            'code': 'LFT-PANEL',
            'category': 'biochemistry',
            'specimen_type': 'Serum',
            'price': 35.00,
            'sub_tests': [
                {'name': 'ALT (SGPT)', 'code': 'ALT', 'unit': 'U/L', 'min': 7.0, 'max': 56.0},
                {'name': 'AST (SGOT)', 'code': 'AST', 'unit': 'U/L', 'min': 10.0, 'max': 40.0},
                {'name': 'Alkaline Phosphatase (ALP)', 'code': 'ALP', 'unit': 'U/L', 'min': 44.0, 'max': 147.0},
                {'name': 'Total Bilirubin', 'code': 'BIL-TOT', 'unit': 'mg/dL', 'min': 0.1, 'max': 1.2},
                {'name': 'Direct Bilirubin', 'code': 'BIL-DIR', 'unit': 'mg/dL', 'min': 0.0, 'max': 0.3},
                {'name': 'Serum Albumin', 'code': 'ALB', 'unit': 'g/dL', 'min': 3.5, 'max': 5.5},
            ]
        },
        {
            'name': 'Complete Blood Count (CBC)',
            'code': 'CBC-PANEL',
            'category': 'hematology',
            'specimen_type': 'EDTA Whole Blood',
            'price': 20.00,
            'sub_tests': [
                {'name': 'Hemoglobin (Hb)', 'code': 'HB', 'unit': 'g/dL', 'min': 13.0, 'max': 17.5},
                {'name': 'White Blood Cell Count (WBC)', 'code': 'WBC', 'unit': '10^3/uL', 'min': 4.5, 'max': 11.0},
                {'name': 'Red Blood Cell Count (RBC)', 'code': 'RBC', 'unit': '10^6/uL', 'min': 4.3, 'max': 5.9},
                {'name': 'Platelet Count', 'code': 'PLT', 'unit': '10^3/uL', 'min': 150.0, 'max': 450.0},
                {'name': 'Hematocrit (HCT)', 'code': 'HCT', 'unit': '%', 'min': 38.8, 'max': 50.0},
            ]
        },
        {
            'name': 'Thyroid Profile',
            'code': 'THYROID-PANEL',
            'category': 'endocrinology',
            'specimen_type': 'Serum',
            'price': 40.00,
            'sub_tests': [
                {'name': 'Thyroid Stimulating Hormone (TSH)', 'code': 'TSH', 'unit': 'uIU/mL', 'min': 0.4, 'max': 4.0},
                {'name': 'Free T3 (Triiodothyronine)', 'code': 'FT3', 'unit': 'pg/mL', 'min': 2.0, 'max': 4.4},
                {'name': 'Free T4 (Thyroxine)', 'code': 'FT4', 'unit': 'ng/dL', 'min': 0.9, 'max': 1.7},
            ]
        }
    ]
    
    for pdata in panels_data:
        panel_obj, created = LabTest.objects.get_or_create(
            code=pdata['code'],
            defaults={
                'name': pdata['name'],
                'category': pdata['category'],
                'specimen_type': pdata['specimen_type'],
                'is_panel': True,
                'price': pdata['price']
            }
        )
        for st in pdata['sub_tests']:
            LabTest.objects.get_or_create(
                code=st['code'],
                defaults={
                    'name': st['name'],
                    'category': pdata['category'],
                    'specimen_type': pdata['specimen_type'],
                    'is_panel': False,
                    'parent_panel': panel_obj,
                    'unit': st['unit'],
                    'normal_range_min': st['min'],
                    'normal_range_max': st['max'],
                    'price': 0.00
                }
            )
