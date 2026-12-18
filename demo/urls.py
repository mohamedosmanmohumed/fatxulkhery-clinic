from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views, views_reception, views_echo, views_admin, views_lab

app_name = 'demo'

urlpatterns = [
    path('', views.login_view, name='login'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.user_profile, name='user_profile'),
    path('verify-email/', views.verify_email, name='verify_email'),
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/', views.reset_password, name='reset_password'),
    
    # Lab URLs
    path('lab/', views_lab.lab_dashboard, name='lab_dashboard'),
    path('lab/patient-history/', views_lab.lab_patient_history, name='lab_patient_history'),
    path('lab/search-patient/', views_lab.search_patient_by_phone, name='search_patient_by_phone'),
    path('lab/register-walkin/', views_lab.register_walkin_patient, name='register_walkin_patient'),
    path('lab/catalog/', views_lab.lab_catalog, name='lab_catalog'),
    path('lab/catalog/add/', views_lab.create_lab_test, name='create_lab_test'),
    path('lab/catalog/<int:test_id>/edit/', views_lab.edit_lab_test, name='edit_lab_test'),
    path('lab/catalog/seed/', views_lab.seed_default_panels, name='seed_default_panels'),
    path('lab/requests/<int:request_id>/update-status/', views_lab.update_lab_status, name='update_lab_status'),
    path('lab/requests/<int:request_id>/enter-result/', views_lab.enter_lab_result, name='enter_lab_result'),
    path('lab/requests/<int:request_id>/edit-tests/', views_lab.edit_lab_tests, name='edit_lab_tests'),
    path('lab/requests/<int:request_id>/detail/', views_lab.lab_request_detail, name='lab_request_detail'),
    path('lab/requests/<int:request_id>/print/', views_lab.print_lab_report, name='print_lab_report'),
    path('lab/search-barcode/', views_lab.search_by_barcode, name='search_by_barcode'),
    
    # Developer URLs
    path('developer/', views.developer_dashboard, name='developer_dashboard'),
    path('developer/clinic-config/', views.clinic_config, name='clinic_config'),
    path('developer/user-register/', views.user_register, name='user_register'),
    path('developer/users/', views.user_list, name='user_list'),
    path('developer/specializations/', views.specialization_manage, name='specialization_manage'),
    path('developer/doctor-profile/<int:user_id>/', views.doctor_profile_edit, name='doctor_profile_edit'),
    path('developer/edit-user/<int:user_id>/', views.edit_user, name='edit_user'),
    path('developer/toggle-user-status/<int:user_id>/', views.toggle_user_status, name='toggle_user_status'),
    path('developer/edit-user-assignment/<int:user_id>/', views.edit_user_assignment, name='edit_user_assignment'),
    path('developer/delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    
    # Cashier URLs
    path('cashier/', views.cashier_dashboard, name='cashier_dashboard'),
    
    # Doctor URLs
    path('doctor/', views.doctor_dashboard, name='doctor_dashboard'),
    path('doctor/lab-results/', views.doctor_lab_results, name='doctor_lab_results'),
    path('doctor/entered-patients/', views.doctor_entered_patients, name='doctor_entered_patients'),
    path('doctor/patient/<int:patient_id>/', views.doctor_patient_detail, name='doctor_patient_detail'),
    path('doctor/patient/<int:patient_id>/vitals/', views.save_patient_vitals, name='save_patient_vitals'),
    path('doctor/patient/<int:patient_id>/lab-request/', views.create_lab_request, name='create_lab_request'),
    path('doctor/patient/<int:patient_id>/note/', views.create_doctor_note, name='create_doctor_note'),
    path('doctor/patient/<int:patient_id>/prescription/', views.create_prescription, name='create_prescription'),
    path('doctor/patient/<int:patient_id>/cardiology-action/', views.create_cardiology_action, name='create_cardiology_action'),
    path('doctor/lab-request/<int:lab_request_id>/send/', views.send_to_lab, name='send_to_lab'),
    
    # Echocardiogram URLs
    path('echo/', views_echo.index, name='echo_index'),
    path('echo/reports/', views_echo.report_list, name='report_list'),
    path('echo/create/', views_echo.report_create, name='report_create'),
    path('echo/report/<int:pk>/', views_echo.report_detail, name='report_detail'),
    path('echo/report/<int:pk>/update/', views_echo.report_update, name='report_update'),
    path('echo/report/<int:pk>/delete/', views_echo.report_delete, name='report_delete'),
    path('echo/report/<int:pk>/print/', views_echo.report_print_page, name='report_print_page'),
    path('echo/reports/delete-all/', views_echo.delete_all_reports, name='delete_all_reports'),
    path('echo/patient/<path:reg_no>/', views_echo.patient_reports, name='patient_reports'),
    path('echo/report/<int:pk>/pdf/', views_echo.report_pdf, name='report_pdf'),
    path('echo/backup/export/', views_echo.backup_export, name='backup_export'),
    path('echo/backup/import/', views_echo.backup_import, name='backup_import'),
    
    # Admin URLs
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-dashboard/inventory/', views_admin.inventory_list, name='inventory_list'),
    path('admin-dashboard/inventory/expiry-report/', views_admin.inventory_expiry_report, name='inventory_expiry_report'),
    path('admin-dashboard/inventory/add/', views_admin.inventory_add, name='inventory_add'),
    path('admin-dashboard/inventory/edit/<int:item_id>/', views_admin.inventory_edit, name='inventory_edit'),
    path('admin-dashboard/inventory/delete/<int:item_id>/', views_admin.inventory_delete, name='inventory_delete'),
    path('admin-dashboard/inventory/<int:item_id>/open-box/', views_admin.open_box, name='open_box'),
    path('admin-dashboard/inventory/<int:item_id>/close-box/', views_admin.close_box, name='close_box'),
    path('admin-dashboard/payment/create/', views_admin.payment_create, name='payment_create'),
    path('admin-dashboard/payment/update/<int:payment_id>/', views_admin.payment_update, name='payment_update'),
    path('admin-dashboard/payment/invoice/<int:payment_id>/', views_admin.payment_invoice, name='payment_invoice'),
    path('admin-dashboard/payment/delete/<int:payment_id>/', views_admin.payment_delete, name='payment_delete'),
    path('admin-dashboard/payments/', views_admin.payment_list, name='payment_list'),
    path('admin-dashboard/api/inventory/<int:item_id>/', views_admin.get_inventory_item, name='get_inventory_item'),
    path('admin-dashboard/exchange-rates/', views_admin.exchange_rate_list, name='exchange_rate_list'),
    path('admin-dashboard/exchange-rates/add/', views_admin.exchange_rate_create, name='exchange_rate_create'),
    path('admin-dashboard/exchange-rates/edit/<int:rate_id>/', views_admin.exchange_rate_edit, name='exchange_rate_edit'),
    path('admin-dashboard/exchange-rates/delete/<int:rate_id>/', views_admin.exchange_rate_delete, name='exchange_rate_delete'),
    
    # Expense Tracking URLs
    path('admin-dashboard/expenses/', views_admin.expense_list, name='expense_list'),
    path('admin-dashboard/expenses/add/', views_admin.expense_create, name='expense_create'),
    path('admin-dashboard/expenses/delete/<int:expense_id>/', views_admin.expense_delete, name='expense_delete'),
    path('admin-dashboard/income-statement/', views_admin.income_statement, name='income_statement'),
    
    path('admin-dashboard/patient-register/', views_admin.admin_patient_register, name='admin_patient_register'),
    path('admin-dashboard/patient-list/', views_admin.admin_patient_list, name='admin_patient_list'),
    path('admin-dashboard/edit-patient/<int:patient_id>/', views_admin.edit_patient, name='admin_edit_patient'),
    path('admin-dashboard/mark-as-paid/<int:patient_id>/', views_admin.mark_as_paid, name='admin_mark_as_paid'),
    path('admin-dashboard/mark-as-entered/<int:patient_id>/', views_admin.mark_as_entered, name='admin_mark_as_entered'),
    path('admin-dashboard/cancel-patient/<int:patient_id>/', views_admin.cancel_patient, name='admin_cancel_patient'),
    
    # Reception URLs
    path('reception/', views_reception.dashboard, name='reception_dashboard'),
    path('reception/patient-register/', views_reception.patient_register, name='patient_register'),
    path('reception/patient-list/', views_reception.patient_list, name='patient_list'),
    path('reception/mark-as-paid/<int:patient_id>/', views_reception.mark_as_paid, name='mark_as_paid'),
    path('reception/mark-as-entered/<int:patient_id>/', views_reception.mark_as_entered, name='mark_as_entered'),
    path('reception/cancel-patient/<int:patient_id>/', views_reception.cancel_patient, name='cancel_patient'),
    path('reception/edit-patient/<int:patient_id>/', views_reception.edit_patient, name='edit_patient'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
