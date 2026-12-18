from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.http import JsonResponse
import datetime
from django.db import models
from django.urls import reverse
from .models import Clinic, Inventory, Patient, UserProfile, Payment, PaymentItem, ExchangeRate, Expense
from .forms import InventoryForm, PaymentForm, ExchangeRateForm, ExpenseForm

# Helper function to check if user is admin
def is_admin(user):
    try:
        return user.user_profile.role == 'admin'
    except UserProfile.DoesNotExist:
        return False

# Helper function to check if user is admin or cashier (for payment views)
def is_admin_or_cashier(user):
    try:
        return user.user_profile.role in ['admin', 'cashier']
    except UserProfile.DoesNotExist:
        return False

@login_required
@user_passes_test(is_admin)
def inventory_list(request):
    """Display inventory list with search and filters"""
    search_query = request.GET.get('search', '')
    stock_filter = request.GET.get('stock', 'all')
    
    # Build base queryset
    inventory_items = Inventory.objects.all()
    
    # Apply search filter
    if search_query:
        inventory_items = inventory_items.filter(
            Q(name__icontains=search_query)
        )
    
    # Apply stock filter
    if stock_filter == 'low':
        # For dual-unit items, check both box and unit quantities
        inventory_items = inventory_items.filter(
            models.Q(quantity__lte=10) | 
            models.Q(unit_type='unit', box_quantity__lte=2, unit_quantity__lte=10)
        ).distinct()
    elif stock_filter == 'out':
        # For dual-unit items, check both box and unit quantities
        inventory_items = inventory_items.filter(
            models.Q(quantity=0) | 
            models.Q(unit_type='unit', box_quantity=0, unit_quantity=0)
        ).distinct()
    elif stock_filter == 'expired':
        from django.utils import timezone
        inventory_items = inventory_items.filter(
            expire_date__lt=timezone.now().date()
        )
    elif stock_filter == 'expiring':
        from django.utils import timezone
        thirty_days_from_now = timezone.now().date() + timezone.timedelta(days=30)
        inventory_items = inventory_items.filter(
            expire_date__lte=thirty_days_from_now,
            expire_date__gte=timezone.now().date()
        )
    
    # Order by name
    inventory_items = inventory_items.order_by('name')
    
    # Pagination
    paginator = Paginator(inventory_items, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'inventory_items': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'current_stock_filter': stock_filter,
    }
    
    return render(request, 'admin/inventory_list.html', context)

@login_required
@user_passes_test(is_admin)
def inventory_add(request):
    """Add new inventory item"""
    if request.method == 'POST':
        form = InventoryForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                inventory_item = form.save(commit=False)
                inventory_item.created_by = request.user
                inventory_item.save()
                
                # Check if thumbnail was uploaded
                if inventory_item.thumbnail:
                    messages.success(request, f'Item "{inventory_item.name}" added successfully with image!')
                else:
                    messages.success(request, f'Item "{inventory_item.name}" added successfully!')
                
                return redirect('demo:inventory_list')
            except Exception as e:
                messages.error(request, f'Failed to add item: {str(e)}')
        else:
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field.replace('_', ' ').title()}: {error}")
            messages.error(request, f'Failed to add item. Please fix the following errors: {"; ".join(error_messages)}')
    else:
        form = InventoryForm()
    
    return render(request, 'admin/inventory_add.html', {'form': form})

@login_required
@user_passes_test(is_admin)
def inventory_edit(request, item_id):
    """Edit inventory item"""
    inventory_item = get_object_or_404(Inventory, id=item_id)
    
    if request.method == 'POST':
        form = InventoryForm(request.POST, request.FILES, instance=inventory_item)
        if form.is_valid():
            try:
                # Handle thumbnail properly
                if 'thumbnail' in request.FILES and request.FILES['thumbnail']:
                    # New file uploaded, let the form handle it
                    inventory_item = form.save()
                else:
                    # No new file uploaded, keep existing thumbnail
                    inventory_item = form.save(commit=False)
                    # Preserve existing thumbnail if it exists
                    if inventory_item.thumbnail:
                        pass  # Keep the existing thumbnail
                    inventory_item.save()
                
                messages.success(request, f'Item "{inventory_item.name}" updated successfully!')
                return redirect('demo:inventory_list')
            except Exception as e:
                messages.error(request, f'Failed to update item: {str(e)}')
        else:
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field.replace('_', ' ').title()}: {error}")
            messages.error(request, f'Failed to update item. Please fix the following errors: {"; ".join(error_messages)}')
    else:
        form = InventoryForm(instance=inventory_item)
    
    return render(request, 'admin/inventory_edit.html', {
        'form': form,
        'inventory_item': inventory_item
    })

@login_required
@user_passes_test(is_admin)
def inventory_delete(request, item_id):
    """Delete inventory item"""
    inventory_item = get_object_or_404(Inventory, id=item_id)
    
    if request.method == 'POST':
        try:
            item_name = inventory_item.name
            inventory_item.delete()
            messages.success(request, f'Item "{item_name}" deleted successfully!')
        except Exception as e:
            messages.error(request, f'Failed to delete item: {str(e)}')
        
        return redirect('demo:inventory_list')
    
    return render(request, 'admin/inventory_delete.html', {'inventory_item': inventory_item})

@login_required
@user_passes_test(is_admin)
def admin_patient_register(request):
    """Admin patient registration - same as reception but for admin"""
    from django.utils import timezone
    from .forms import PatientRegistrationForm
    from .models import ClinicPolicy, Patient
    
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
    
    return render(request, 'admin/patient_register.html', {
        'form': form,
        'clinic_policy': clinic_policy,
        'today': timezone.now().date()
    })

@login_required
@user_passes_test(is_admin)
def inventory_expiry_report(request):
    """Show expired and expiring inventory items"""
    from django.utils import timezone
    
    today = timezone.now().date()
    two_months_from_now = today + timezone.timedelta(days=60)
    
    # Get expired items
    expired_items = Inventory.objects.filter(expire_date__lt=today).order_by('expire_date')
    
    # Get items expiring within 2 months
    expiring_items = Inventory.objects.filter(
        expire_date__gte=today,
        expire_date__lte=two_months_from_now
    ).order_by('expire_date')
    
    # Categorize expiring items by urgency
    critical_expiring = expiring_items.filter(expire_date__lte=today + timezone.timedelta(days=7))
    warning_expiring = expiring_items.filter(
        expire_date__gt=today + timezone.timedelta(days=7),
        expire_date__lte=today + timezone.timedelta(days=30)
    )
    notice_expiring = expiring_items.filter(
        expire_date__gt=today + timezone.timedelta(days=30),
        expire_date__lte=today + timezone.timedelta(days=60)
    )
    
    context = {
        'expired_items': expired_items,
        'expiring_items': expiring_items,
        'critical_expiring': critical_expiring,
        'warning_expiring': warning_expiring,
        'notice_expiring': notice_expiring,
        'today': today,
        'two_months_from_now': two_months_from_now,
    }
    
    return render(request, 'admin/inventory_expiry_report.html', context)

@login_required
@user_passes_test(is_admin)
def admin_patient_list(request):
    """Admin patient queue list - same as reception but for admin"""
    today = timezone.now().date()
    
    # Get filter parameters
    date_filter = request.GET.get('date', 'today')
    paid_filter = request.GET.get('paid', 'all')
    search_filter = request.GET.get('search', '')
    
    # Build base queryset for waiting patients only (exclude lab walk-ins and cancelled patients)
    waiting_patients = Patient.objects.filter(entered_status='waiting').exclude(source='lab_walkin').exclude(is_cancelled=True)
    entered_patients = Patient.objects.filter(entered_status='entered').exclude(source='lab_walkin').exclude(is_cancelled=True)
    
    # Apply search filter (searches both name and phone)
    if search_filter:
        waiting_patients = waiting_patients.filter(
            models.Q(fullname__icontains=search_filter) | models.Q(phone__icontains=search_filter)
        )
        entered_patients = entered_patients.filter(
            models.Q(fullname__icontains=search_filter) | models.Q(phone__icontains=search_filter)
        )
    
    # Apply date filter to both querysets
    if date_filter == 'today':
        waiting_patients = waiting_patients.filter(date=today)
        entered_patients = entered_patients.filter(date=today)
    elif date_filter == 'yesterday':
        yesterday = today - datetime.timedelta(days=1)
        waiting_patients = waiting_patients.filter(date=yesterday)
        entered_patients = entered_patients.filter(date=yesterday)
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
            except ValueError:
                pass  # Invalid date format, ignore filter
        if end_date:
            try:
                end_date_obj = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
                waiting_patients = waiting_patients.filter(date__lte=end_date_obj)
                entered_patients = entered_patients.filter(date__lte=end_date_obj)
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
    
    # Use the reception template
    return render(request, 'reception/patient_list.html', context)

@login_required
@user_passes_test(is_admin)
def edit_patient(request, patient_id):
    """Edit patient information - same as receptionist"""
    from .forms import PatientRegistrationForm
    from .models import ClinicPolicy
    
    patient = get_object_or_404(Patient, id=patient_id)
    
    # Get clinic policy for doctor assignment
    clinic_policy = ClinicPolicy.objects.first()
    
    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST, instance=patient, user=request.user, clinic_policy=clinic_policy)
        if form.is_valid():
            try:
                patient = form.save()
                messages.success(request, f'Patient {patient.fullname} updated successfully!')
                return redirect('demo:admin_patient_list')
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
@user_passes_test(is_admin)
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
    return redirect(request.META.get('HTTP_REFERER', 'demo:admin_patient_list'))

@login_required
@user_passes_test(is_admin)
@require_POST
def mark_as_entered(request, patient_id):
    """Mark patient as entered"""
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
    return redirect(request.META.get('HTTP_REFERER', 'demo:admin_patient_list'))

@login_required
@user_passes_test(is_admin)
@require_POST
def cancel_patient(request, patient_id):
    """Cancel/refund a patient"""
    patient = get_object_or_404(Patient, id=patient_id)
    
    if patient.entered_status == 'entered':
        messages.error(request, f'Patient {patient.fullname} has already entered the doctor and cannot be cancelled.')
    else:
        patient.is_cancelled = True
        patient.cancelled_at = timezone.now()
        patient.cancelled_by = request.user
        patient.cancellation_reason = request.POST.get('cancellation_reason', 'Cancelled by admin')
        patient.save()
        messages.success(request, f'Patient {patient.fullname} has been cancelled/refunded.')
    
    # Redirect back to the referring page
    return redirect(request.META.get('HTTP_REFERER', 'demo:admin_patient_list'))

@login_required
@user_passes_test(is_admin)
def open_box(request, item_id):
    """Open a box and convert to individual units"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    
    inventory_item = get_object_or_404(Inventory, id=item_id)
    
    if inventory_item.unit_type != 'unit':
        return JsonResponse({'success': False, 'error': 'This item type does not support box operations'})
    
    try:
        inventory_item.open_box(boxes_to_open=1)
        return JsonResponse({
            'success': True, 
            'message': f'Opened 1 box of {inventory_item.name}. Added {inventory_item.units_per_box} individual units.'
        })
    except ValueError as e:
        return JsonResponse({'success': False, 'error': str(e)})
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'An error occurred: {str(e)}'})

@login_required
@user_passes_test(is_admin)
def close_box(request, item_id):
    """Close individual units back into a full box"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Invalid request method'})
    
    inventory_item = get_object_or_404(Inventory, id=item_id)
    
    if inventory_item.unit_type != 'unit':
        return JsonResponse({'success': False, 'error': 'This item type does not support box operations'})
    
    try:
        inventory_item.close_box(boxes_to_close=1)
        return JsonResponse({
            'success': True, 
            'message': f'Closed 1 box of {inventory_item.name}. Used {inventory_item.units_per_box} individual units.'
        })
    except ValueError as e:
        return JsonResponse({'success': False, 'error': str(e)})
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'An error occurred: {str(e)}'})

@login_required
@user_passes_test(is_admin_or_cashier)
def payment_create(request):
    """Create a new payment transaction"""
    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            try:
                from decimal import Decimal

                def d0(v):
                    """Coerce None/empty to Decimal(0)."""
                    if v in (None, ''):
                        return Decimal('0')
                    return v if isinstance(v, Decimal) else Decimal(str(v))

                # Get form data
                customer_name = form.cleaned_data['customer_name']
                phone_number = form.cleaned_data['phone_number']
                payment_method = form.cleaned_data['payment_method']
                cash_amount = d0(form.cleaned_data.get('cash_amount'))
                zaad_amount = d0(form.cleaned_data.get('zaad_amount'))
                edahab_amount = d0(form.cleaned_data.get('edahab_amount'))
                promise_date = form.cleaned_data.get('promise_date')
                discount_percentage = d0(form.cleaned_data.get('discount_percentage'))
                discount_amount = d0(form.cleaned_data.get('discount_amount'))
                vat_percentage = d0(form.cleaned_data.get('vat_percentage'))
                amount_paid = d0(form.cleaned_data.get('amount_paid'))
                remarks = form.cleaned_data.get('remarks', '')
                
                # Get inventory items from POST data
                items_data = request.POST.get('items_data', '[]')
                custom_services_data = request.POST.get('custom_services_data', '[]')
                import json
                items = json.loads(items_data)
                custom_services = json.loads(custom_services_data)
                
                if not items and not custom_services:
                    return JsonResponse({'success': False, 'error': 'No items or services selected'})
                
                # Calculate subtotal from inventory items
                subtotal = Decimal('0')
                for item_data in items:
                    subtotal += d0(item_data.get('total_price'))
                
                # Add custom services to subtotal
                for service_data in custom_services:
                    subtotal += d0(service_data.get('price'))
                
                # Calculate VAT first, then discount (as requested in payment page flow)
                vat_amount = subtotal * (vat_percentage / 100)
                total_before_discount = subtotal + vat_amount

                total_discount = 0
                if discount_amount > 0:
                    # Fixed amount discount
                    total_discount = discount_amount
                elif discount_percentage > 0:
                    # Percentage discount on total before discount
                    total_discount = total_before_discount * (discount_percentage / 100)

                # Calculate total after discount
                total_amount = total_before_discount - total_discount
                
                # Calculate amount paid based on payment method
                if payment_method == 'hybrid':
                    total_paid = cash_amount + zaad_amount + edahab_amount
                else:
                    total_paid = amount_paid
                
                # Calculate remaining
                remaining_amount = total_amount - total_paid
                
                # Create payment
                payment = Payment.objects.create(
                    customer_name=customer_name,
                    phone_number=phone_number,
                    payment_method=payment_method,
                    cash_amount=cash_amount if payment_method == 'hybrid' else (amount_paid if payment_method == 'cash' else Decimal('0')),
                    zaad_amount=zaad_amount if payment_method == 'hybrid' else (amount_paid if payment_method == 'zaad' else Decimal('0')),
                    edahab_amount=edahab_amount if payment_method == 'hybrid' else (amount_paid if payment_method == 'edahab' else Decimal('0')),
                    promise_date=promise_date,
                    subtotal=subtotal,
                    discount_percentage=discount_percentage,
                    discount_amount=total_discount,
                    vat_percentage=vat_percentage,
                    vat_amount=vat_amount,
                    total_amount=total_amount,
                    amount_paid=total_paid,
                    remaining_amount=remaining_amount,
                    custom_services=custom_services,
                    remarks=remarks,
                    created_by=request.user
                )
                
                # Create payment items and update inventory
                for item_data in items:
                    inventory_item = Inventory.objects.get(id=item_data['inventory_id'])
                    quantity = item_data['quantity']
                    unit_price = item_data['unit_price']

                    # Stock validation (server-side, cannot be bypassed)
                    if inventory_item.unit_type == 'unit':
                        available_qty = inventory_item.total_units_available
                    else:
                        available_qty = inventory_item.quantity

                    if quantity > available_qty:
                        payment.delete()
                        return JsonResponse({
                            'success': False,
                            'error': f'Stock not available for "{inventory_item.name}". Max available is {available_qty}.'
                        })
                    
                    # Create payment item
                    PaymentItem.objects.create(
                        payment=payment,
                        inventory_item=inventory_item,
                        quantity=quantity,
                        unit_price=unit_price
                    )
                    
                    # Update inventory based on unit type
                    if inventory_item.unit_type == 'unit':
                        if inventory_item.sell_by_unit:
                            # Sell individual units
                            inventory_item.sell_units(quantity)
                        else:
                            # Sell full boxes
                            boxes_to_sell = quantity // inventory_item.units_per_box
                            if quantity % inventory_item.units_per_box > 0:
                                boxes_to_sell += 1  # Partial box counts as full
                            inventory_item.sell_boxes(boxes_to_sell)
                    else:
                        # Regular quantity
                        inventory_item.sell_boxes(quantity)
                
                return JsonResponse({
                    'success': True,
                    'message': f'Payment #{payment.invoice_number} created successfully!',
                    'invoice_number': payment.invoice_number,
                    'invoice_url': reverse('demo:payment_invoice', args=[payment.id])
                })
                
            except Exception as e:
                return JsonResponse({'success': False, 'error': f'Failed to create payment: {str(e)}'})
        else:
            errors = []
            for field, field_errors in form.errors.items():
                for error in field_errors:
                    errors.append(f"{field}: {error}")
            return JsonResponse({'success': False, 'error': '; '.join(errors)})
    
    # GET request - show the payment form
    inventory_items = Inventory.objects.all().order_by('name')
    
    # Prepare inventory items with calculated values for template
    inventory_items_with_data = []
    for item in inventory_items:
        available_quantity = item.total_units_available if item.unit_type == 'unit' else item.quantity
        sell_by_unit = item.sell_by_unit if item.unit_type == 'unit' else False
        units_per_box = item.units_per_box if item.unit_type == 'unit' else 1
        
        inventory_items_with_data.append({
            'id': item.id,
            'name': item.name,
            'unit_price_display': item.unit_price_display,
            'unit_type': item.unit_type,
            'price_label': item.price_label,
            'thumbnail_url': item.thumbnail_url,
            'available_quantity': available_quantity,
            'sell_by_unit': sell_by_unit,
            'units_per_box': units_per_box,
        })
    
    form = PaymentForm()
    
    context = {
        'form': form,
        'inventory_items': inventory_items_with_data,
        'today': timezone.now().date(),
        'exchange_rate': ExchangeRate.get_today_rate()
    }
    
    return render(request, 'admin/payment_create.html', context)


@login_required
@user_passes_test(is_admin_or_cashier)
def payment_invoice(request, payment_id):
    """Printable invoice page for a saved payment."""
    payment = get_object_or_404(Payment, id=payment_id)
    items = payment.payment_items.select_related('inventory_item').all()

    # Use the snapshot rate stored on the invoice (do not use today's rate).
    # For legacy invoices missing a snapshot, use the best available rate for that invoice date.
    rate_value = payment.usd_to_slsh_rate
    if not rate_value:
        fallback_rate = ExchangeRate.get_rate_for_date(payment.date)
        rate_value = fallback_rate.usd_to_slsh if fallback_rate else 11000
    total_slsh = payment.total_amount * rate_value
    total_slsh_rounded = ((int(total_slsh) + 999) // 1000) * 1000
    total_slsh_formatted = f"{total_slsh_rounded:,}"

    clinic = Clinic.objects.first()
    company_address = clinic.address if clinic and clinic.address else "Clinic Address"
    clinic_logo_url = clinic.logo.url if clinic and clinic.logo else None

    context = {
        'invoice': payment,
        'items': items,
        'subtotal': payment.subtotal,
        'vat_amount': payment.vat_amount,
        'discount_amount': payment.discount_amount,
        'company_address': company_address,
        'clinic_logo_url': clinic_logo_url,
        'total_slsh_formatted': total_slsh_formatted,
        'admin_contacts': [],
    }
    return render(request, 'admin/payment_invoice.html', context)

@login_required
@user_passes_test(is_admin)
def get_inventory_item(request, item_id):
    """Get inventory item details for POS selection"""
    try:
        item = get_object_or_404(Inventory, id=item_id)
        
        data = {
            'id': item.id,
            'name': item.name,
            'unit_type': item.unit_type,
            'price': float(item.unit_price_display),
            'price_label': item.price_label,
            'thumbnail_url': item.thumbnail_url,
            'available_quantity': item.total_units_available if item.unit_type == 'unit' else item.quantity,
            'sell_by_unit': item.sell_by_unit if item.unit_type == 'unit' else False,
            'units_per_box': item.units_per_box if item.unit_type == 'unit' else 1,
        }
        
        return JsonResponse({'success': True, 'data': data})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
@user_passes_test(is_admin)
def payment_update(request, payment_id):
    """Update an existing payment"""
    payment = get_object_or_404(Payment, id=payment_id)
    
    if request.method == 'POST':
        form = PaymentForm(request.POST, instance=payment)
        if form.is_valid():
            try:
                # Get current items data
                items_data = request.POST.get('items_data', '{}')
                import json
                items = json.loads(items_data) if items_data else []
                
                # Clear existing payment items
                payment.payment_items.all().delete()
                
                # Recreate payment items with updated data
                for item_data in items:
                    inventory_item = Inventory.objects.get(id=item_data['inventory_id'])
                    quantity = item_data['quantity']
                    unit_price = item_data['unit_price']
                    
                    # Create payment item
                    PaymentItem.objects.create(
                        payment=payment,
                        inventory_item=inventory_item,
                        quantity=quantity,
                        unit_price=unit_price
                    )
                    
                    # Update inventory based on unit type
                    if inventory_item.unit_type == 'unit':
                        if inventory_item.sell_by_unit:
                            # Sell individual units
                            inventory_item.sell_units(quantity)
                        else:
                            # Sell full boxes
                            boxes_to_sell = quantity // inventory_item.units_per_box
                            if quantity % inventory_item.units_per_box > 0:
                                boxes_to_sell += 1  # Partial box counts as full
                            inventory_item.sell_boxes(boxes_to_sell)
                    else:
                        # Regular quantity
                        inventory_item.sell_boxes(quantity)
                
                # Save the updated payment form data
                form.save()
                messages.success(request, f'Payment #{payment.invoice_number} updated successfully!')
                return redirect('demo:payment_list')
            except Exception as e:
                messages.error(request, f'Failed to update payment: {str(e)}')
        else:
            error_messages = []
            for field, errors in form.errors.items():
                for error in errors:
                    error_messages.append(f"{field.replace('_', ' ').title()}: {error}")
            messages.error(request, f'Failed to update payment. Please fix the following errors: {"; ".join(error_messages)}')
    else:
        form = PaymentForm(instance=payment)
    
    # Get current payment items for display
    payment_items = payment.payment_items.all()
    
    return render(request, 'admin/payment_update.html', {
        'form': form,
        'payment': payment,
        'payment_items': payment_items
    })

@login_required
@user_passes_test(is_admin)
def payment_delete(request, payment_id):
    """Delete a payment"""
    payment = get_object_or_404(Payment, id=payment_id)
    
    if request.method == 'POST':
        try:
            # Get payment details for confirmation message
            invoice_number = payment.invoice_number
            customer_name = payment.customer_name
            
            # Delete the payment (this will also delete related payment_items due to CASCADE)
            payment.delete()
            
            messages.success(request, f'Payment #{invoice_number} for {customer_name} deleted successfully!')
        except Exception as e:
            messages.error(request, f'Failed to delete payment: {str(e)}')
        
        return redirect('demo:payment_list')
    
    return render(request, 'admin/payment_delete.html', {'payment': payment})

@login_required
@user_passes_test(is_admin_or_cashier)
def payment_list(request):
    """Display list of all payments with search and filters"""
    search_query = request.GET.get('search', '')
    payment_method_filter = request.GET.get('payment_method', 'all')
    date_filter = request.GET.get('date', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    
    # Build base queryset
    payments = Payment.objects.all().order_by('-created_at')
    
    # Apply search filter
    if search_query:
        payments = payments.filter(
            Q(invoice_number__icontains=search_query) |
            Q(customer_name__icontains=search_query) |
            Q(phone_number__icontains=search_query)
        )
    
    # Apply payment method filter
    if payment_method_filter != 'all':
        if payment_method_filter == 'cash':
            # Include both cash payments and hybrid payments with cash amounts
            payments = payments.filter(
                models.Q(payment_method='cash') | 
                models.Q(payment_method='hybrid', cash_amount__gt=0)
            )
        elif payment_method_filter == 'zaad':
            # Include both zaad payments and hybrid payments with zaad amounts
            payments = payments.filter(
                models.Q(payment_method='zaad') | 
                models.Q(payment_method='hybrid', zaad_amount__gt=0)
            )
        elif payment_method_filter == 'edahab':
            # Include both edahab payments and hybrid payments with edahab amounts
            payments = payments.filter(
                models.Q(payment_method='edahab') | 
                models.Q(payment_method='hybrid', edahab_amount__gt=0)
            )
        else:
            # For hybrid filter, show only hybrid payments
            payments = payments.filter(payment_method=payment_method_filter)
    
    # Apply date filter
    if date_filter == 'today':
        payments = payments.filter(created_at__date=timezone.now().date())
    elif date_filter == 'week':
        week_ago = timezone.now() - timezone.timedelta(days=7)
        payments = payments.filter(created_at__gte=week_ago)
    elif date_filter == 'month':
        month_ago = timezone.now() - timezone.timedelta(days=30)
        payments = payments.filter(created_at__gte=month_ago)
    elif date_filter == 'custom':
        # Validate custom date range
        if start_date and end_date:
            try:
                from datetime import datetime
                start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
                end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
                
                if start_date_obj <= end_date_obj:
                    payments = payments.filter(
                        created_at__date__gte=start_date_obj,
                        created_at__date__lte=end_date_obj
                    )
                else:
                    # Invalid date range, show all
                    messages.warning(request, 'Invalid date range: start date must be before end date')
            except ValueError:
                messages.error(request, 'Invalid date format')
    
    # Pagination
    paginator = Paginator(payments, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Calculate totals with hybrid segmentation
    if payment_method_filter == 'cash':
        # When filtering by cash, only sum cash portions from hybrid payments
        total_sales = sum(
            payment.total_amount if payment.payment_method == 'cash' 
            else payment.cash_amount 
            for payment in page_obj
        )
        total_paid = sum(
            payment.amount_paid if payment.payment_method == 'cash' 
            else payment.cash_amount 
            for payment in page_obj
        )
        total_remaining = sum(
            payment.remaining_amount if payment.payment_method == 'cash' 
            else 0 
            for payment in page_obj
        )
    elif payment_method_filter == 'zaad':
        # When filtering by zaad, only sum zaad portions from hybrid payments
        total_sales = sum(
            payment.total_amount if payment.payment_method == 'zaad' 
            else payment.zaad_amount 
            for payment in page_obj
        )
        total_paid = sum(
            payment.amount_paid if payment.payment_method == 'zaad' 
            else payment.zaad_amount 
            for payment in page_obj
        )
        total_remaining = sum(
            payment.remaining_amount if payment.payment_method == 'zaad' 
            else 0 
            for payment in page_obj
        )
    elif payment_method_filter == 'edahab':
        # When filtering by edahab, only sum edahab portions from hybrid payments
        total_sales = sum(
            payment.total_amount if payment.payment_method == 'edahab' 
            else payment.edahab_amount 
            for payment in page_obj
        )
        total_paid = sum(
            payment.amount_paid if payment.payment_method == 'edahab' 
            else payment.edahab_amount 
            for payment in page_obj
        )
        total_remaining = sum(
            payment.remaining_amount if payment.payment_method == 'edahab' 
            else 0 
            for payment in page_obj
        )
    else:
        # For 'all' and 'hybrid' filters, use full totals
        total_sales = sum(payment.total_amount for payment in page_obj)
        total_paid = sum(payment.amount_paid for payment in page_obj)
        total_remaining = sum(payment.remaining_amount for payment in page_obj)
    
    # Calculate segmented payment method totals based on current filter
    if payment_method_filter == 'cash':
        # When filtering by cash, show cash amounts from both cash and hybrid payments
        total_cash = sum(payment.cash_amount for payment in page_obj)
        total_zaad = 0  # Hide other payment method totals
        total_edahab = 0  # Hide other payment method totals
    elif payment_method_filter == 'zaad':
        # When filtering by zaad, show zaad amounts from both zaad and hybrid payments
        total_zaad = sum(payment.zaad_amount for payment in page_obj)
        total_cash = 0  # Hide other payment method totals
        total_edahab = 0  # Hide other payment method totals
    elif payment_method_filter == 'edahab':
        # When filtering by edahab, show edahab amounts from both edahab and hybrid payments
        total_edahab = sum(payment.edahab_amount for payment in page_obj)
        total_cash = 0  # Hide other payment method totals
        total_zaad = 0  # Hide other payment method totals
    elif payment_method_filter == 'hybrid':
        # When filtering by hybrid, show only hybrid amounts (no regular payments)
        total_cash = sum(payment.cash_amount for payment in page_obj if payment.payment_method == 'hybrid' and payment.cash_amount > 0)
        total_zaad = sum(payment.zaad_amount for payment in page_obj if payment.payment_method == 'hybrid' and payment.zaad_amount > 0)
        total_edahab = sum(payment.edahab_amount for payment in page_obj if payment.payment_method == 'hybrid' and payment.edahab_amount > 0)
    else:
        # When showing all payments, calculate totals for all payment methods
        total_cash = sum(payment.cash_amount for payment in page_obj if payment.payment_method == 'cash')
        total_zaad = sum(payment.zaad_amount for payment in page_obj if payment.payment_method == 'zaad')
        total_edahab = sum(payment.edahab_amount for payment in page_obj if payment.payment_method == 'edahab')
        
        # Add hybrid amounts to respective method totals
        total_cash += sum(payment.cash_amount for payment in page_obj if payment.payment_method == 'hybrid')
        total_zaad += sum(payment.zaad_amount for payment in page_obj if payment.payment_method == 'hybrid')
        total_edahab += sum(payment.edahab_amount for payment in page_obj if payment.payment_method == 'hybrid')
    
    context = {
        'payments': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'current_payment_method_filter': payment_method_filter,
        'current_date_filter': date_filter,
        'start_date': start_date,
        'end_date': end_date,
        'total_sales': total_sales,
        'total_paid': total_paid,
        'total_remaining': total_remaining,
        'total_cash': total_cash,
        'total_zaad': total_zaad,
        'total_edahab': total_edahab,
    }
    
    return render(request, 'admin/payment_list.html', context)

@login_required
@user_passes_test(is_admin)
def exchange_rate_list(request):
    """List all exchange rates"""
    exchange_rates = ExchangeRate.objects.all().order_by('-date')
    
    # Pagination
    paginator = Paginator(exchange_rates, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Calculate conversion examples
    today_rate = ExchangeRate.get_today_rate()
    conversion_examples = {}
    if today_rate:
        conversion_examples = {
            '1_usd': today_rate.convert_usd_to_slsh(1),
            '10_usd': today_rate.convert_usd_to_slsh(10),
            '100_usd': today_rate.convert_usd_to_slsh(100),
        }
    
    context = {
        'exchange_rates': page_obj,
        'today_rate': today_rate,
        'page_obj': page_obj,
        'conversion_examples': conversion_examples,
    }
    
    return render(request, 'admin/exchange_rate_list.html', context)

@login_required
@user_passes_test(is_admin)
def exchange_rate_create(request):
    """Create or update today's exchange rate"""
    today = timezone.now().date()
    today_rate = ExchangeRate.objects.filter(date=today).first()
    
    # If today's rate exists, redirect to edit
    if today_rate:
        return redirect('demo:exchange_rate_edit', today_rate.id)
    
    # Otherwise create new rate
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST)
        if form.is_valid():
            try:
                exchange_rate = form.save(commit=False)
                exchange_rate.created_by = request.user
                exchange_rate.save()
                
                messages.success(request, f'Exchange rate for {exchange_rate.date} created successfully!')
                return redirect('demo:exchange_rate_list')
            except Exception as e:
                messages.error(request, f'Error creating exchange rate: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ExchangeRateForm(initial={'date': today})
    
    context = {
        'form': form,
        'title': 'Set Today\'s Exchange Rate',
        'today_rate': today_rate,
    }
    
    return render(request, 'admin/exchange_rate_form.html', context)

@login_required
@user_passes_test(is_admin)
def exchange_rate_edit(request, rate_id):
    """Edit an existing exchange rate"""
    exchange_rate = get_object_or_404(ExchangeRate, id=rate_id)
    
    if request.method == 'POST':
        form = ExchangeRateForm(request.POST, instance=exchange_rate)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, f'Exchange rate for {exchange_rate.date} updated successfully!')
                return redirect('demo:exchange_rate_list')
            except Exception as e:
                messages.error(request, f'Error updating exchange rate: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ExchangeRateForm(instance=exchange_rate)
    
    context = {
        'form': form,
        'exchange_rate': exchange_rate,
        'title': 'Edit Exchange Rate',
        'today_rate': ExchangeRate.get_today_rate(),
    }
    
    return render(request, 'admin/exchange_rate_form.html', context)

@login_required
@user_passes_test(is_admin)
def exchange_rate_delete(request, rate_id):
    """Delete an exchange rate"""
    exchange_rate = get_object_or_404(ExchangeRate, id=rate_id)
    
    if request.method == 'POST':
        try:
            date = exchange_rate.date
            exchange_rate.delete()
            messages.success(request, f'Exchange rate for {date} deleted successfully!')
        except Exception as e:
            messages.error(request, f'Error deleting exchange rate: {str(e)}')
    
    return redirect('demo:exchange_rate_list')

# Expense Tracking Views
@login_required
@user_passes_test(is_admin_or_cashier)
def expense_list(request):
    """List all expenses with filtering"""
    date_filter = request.GET.get('date', 'today')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    expenses = Expense.objects.all()
    
    # Apply date filters
    if date_filter == 'today':
        today = timezone.now().date()
        expenses = expenses.filter(date=today)
    elif date_filter == 'week':
        week_ago = timezone.now().date() - datetime.timedelta(days=7)
        expenses = expenses.filter(date__gte=week_ago)
    elif date_filter == 'month':
        month_ago = timezone.now().date() - datetime.timedelta(days=30)
        expenses = expenses.filter(date__gte=month_ago)
    elif date_filter == 'custom' and start_date and end_date:
        try:
            start = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
            expenses = expenses.filter(date__range=[start, end])
        except ValueError:
            messages.error(request, 'Invalid date format')
    
    # Order by date (newest first)
    expenses = expenses.order_by('-date', '-created_at')
    
    # Calculate totals (always show totals in USD using snapshot conversions)
    total_expenses = sum((expense.amount_usd or 0) for expense in expenses)
    
    context = {
        'expenses': expenses,
        'total_expenses': total_expenses,
        'current_date_filter': date_filter,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render(request, 'admin/expense_list.html', context)

@login_required
@user_passes_test(is_admin_or_cashier)
def expense_create(request):
    """Add a new expense"""
    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.created_by = request.user
            # Set default date if not provided
            if not expense.date:
                expense.date = timezone.now().date()
            expense.save()
            messages.success(request, f'Expense "{expense.expense_name}" added successfully!')
            return redirect('demo:expense_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ExpenseForm()
    
    return render(request, 'admin/expense_form.html', {'form': form})

@login_required
@user_passes_test(is_admin_or_cashier)
def expense_delete(request, expense_id):
    """Delete an expense"""
    expense = get_object_or_404(Expense, id=expense_id)
    
    if request.method == 'POST':
        try:
            expense_name = expense.expense_name
            expense.delete()
            messages.success(request, f'Expense "{expense_name}" deleted successfully!')
        except Exception as e:
            messages.error(request, f'Error deleting expense: {str(e)}')
    
    return redirect('demo:expense_list')

@login_required
@user_passes_test(is_admin_or_cashier)
def income_statement(request):
    """Display income statement with revenue and expenses"""
    date_filter = request.GET.get('date', 'today')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    # Determine date range
    if date_filter == 'today':
        start = end = timezone.now().date()
    elif date_filter == 'week':
        end = timezone.now().date()
        start = end - datetime.timedelta(days=7)
    elif date_filter == 'month':
        end = timezone.now().date()
        start = end - datetime.timedelta(days=30)
    elif date_filter == 'custom' and start_date and end_date:
        try:
            start = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Invalid date format')
            start = end = timezone.now().date()
    else:
        start = end = timezone.now().date()
    
    # Revenue from payments is stored in USD in `total_amount`
    payments = Payment.objects.filter(date__range=[start, end])
    total_revenue = sum(payment.total_amount for payment in payments)
    
    # Expenses (convert SLSH->USD using snapshot saved at expense save-time)
    expenses = Expense.objects.filter(date__range=[start, end])
    total_expenses = Expense.get_total_by_date_range(start, end)
    
    # Calculate net income
    net_income = total_revenue - total_expenses
    
    # Get breakdown by category
    payment_breakdown = {
        'cash': sum(p.cash_amount or 0 for p in payments),
        'zaad': sum(p.zaad_amount or 0 for p in payments),
        'edahab': sum(p.edahab_amount or 0 for p in payments),
    }
    
    context = {
        'total_revenue': total_revenue,
        'total_expenses': total_expenses,
        'net_income': net_income,
        'payments': payments.order_by('-date')[:10],  # Recent payments
        'expenses': expenses.order_by('-date')[:10],   # Recent expenses
        'payment_breakdown': payment_breakdown,
        'current_date_filter': date_filter,
        'start_date': start_date,
        'end_date': end_date,
        'period_start': start,
        'period_end': end,
    }
    
    return render(request, 'admin/income_statement.html', context)
