from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta, date
from demo.models import Patient, DoctorProfile, UserProfile, Prescription, Inventory
import random

class Command(BaseCommand):
    help = 'Populate the database with sample data for realistic dashboard'

    def handle(self, *args, **options):
        self.stdout.write('Creating sample data for admin dashboard...')
        
        # Get or create doctors with consultation fees
        doctors_data = [
            {'username': 'dr_smith', 'first_name': 'John', 'last_name': 'Smith', 'fee': 150.00},
            {'username': 'dr_johnson', 'first_name': 'Sarah', 'last_name': 'Johnson', 'fee': 200.00},
            {'username': 'dr_wilson', 'first_name': 'Michael', 'last_name': 'Wilson', 'fee': 175.00},
        ]
        
        doctors = []
        for doc_data in doctors_data:
            user, created = User.objects.get_or_create(
                username=doc_data['username'],
                defaults={
                    'first_name': doc_data['first_name'],
                    'last_name': doc_data['last_name'],
                    'email': f'{doc_data["username"]}@clinic.com'
                }
            )
            
            if created:
                user.set_password('password123')
                user.save()
                
                # Create user profile
                UserProfile.objects.get_or_create(
                    user=user,
                    defaults={'role': 'doctor'}
                )
                
                # Create doctor profile with consultation fee
                DoctorProfile.objects.get_or_create(
                    user=user,
                    defaults={'consultation_fee': doc_data['fee']}
                )
            
            doctors.append(user)
        
        # Create sample patients for today and past month
        patient_names = [
            'Ahmed Mohamed', 'Fatima Ali', 'Hassan Ibrahim', 'Aisha Hassan', 'Mohamed Ali',
            'Khadija Omar', 'Abdullah Yusuf', 'Mariam Ahmed', 'Ali Hassan', 'Zahra Mohamed',
            'Omar Ibrahim', 'Faatuma Ali', 'Yusuf Hassan', 'Sahra Mohamed', 'Ibrahim Ali'
        ]
        
        today = timezone.now().date()
        month_start = today.replace(day=1)
        
        created_patients = 0
        for i, name in enumerate(patient_names[:20]):  # Create 20 patients
            # Random date within the last month
            days_ago = random.randint(0, 30)
            patient_date = today - timedelta(days=days_ago)
            
            # Random queue number for that date
            queue_number = random.randint(1, 50)
            
            # Random doctor
            assigned_doctor = random.choice(doctors)
            
            # Random payment status (70% paid)
            paid_status = 'paid' if random.random() > 0.3 else 'not_paid'
            
            # Random entered status
            entered_status = random.choice(['waiting', 'entered'])
            
            patient, created = Patient.objects.get_or_create(
                fullname=name,
                date=patient_date,
                queue_number=queue_number,
                defaults={
                    'phone': f'+2526{random.randint(1000000, 9999999)}',
                    'age': random.randint(18, 80),
                    'paid_status': paid_status,
                    'entered_status': entered_status,
                    'assigned_doctor': assigned_doctor
                }
            )
            
            if created:
                created_patients += 1
                
                # Create some prescriptions for paid patients
                if paid_status == 'paid' and random.random() > 0.5:
                    Prescription.objects.create(
                        patient=patient,
                        doctor=assigned_doctor,
                        medications=random.choice([
                            'Amoxicillin 500mg - 1 tablet 3 times daily for 7 days',
                            'Paracetamol 500mg - 1 tablet every 6 hours as needed',
                            'Ibuprofen 400mg - 1 tablet twice daily with food',
                            'Ciprofloxacin 500mg - 1 tablet twice daily for 5 days'
                        ]),
                        diagnosis=random.choice([
                            'Upper respiratory infection',
                            'Hypertension',
                            'Type 2 Diabetes',
                            'Gastroenteritis'
                        ]),
                        instructions='Take as prescribed and complete full course'
                    )
        
        # Create sample inventory items
        inventory_items = [
            {'name': 'Amoxicillin 500mg', 'quantity': 150, 'cost_price': 2.50, 'selling_price': 5.00, 'expire_days': 365},
            {'name': 'Paracetamol 500mg', 'quantity': 500, 'cost_price': 0.50, 'selling_price': 2.00, 'expire_days': 730},
            {'name': 'Ibuprofen 400mg', 'quantity': 75, 'cost_price': 1.50, 'selling_price': 4.00, 'expire_days': 365},
            {'name': 'Ciprofloxacin 500mg', 'quantity': 30, 'cost_price': 3.00, 'selling_price': 8.00, 'expire_days': 365},
            {'name': 'Vitamin C 1000mg', 'quantity': 200, 'cost_price': 0.80, 'selling_price': 3.50, 'expire_days': 1095},
            {'name': 'Antacid Tablets', 'quantity': 8, 'cost_price': 1.00, 'selling_price': 3.00, 'expire_days': 180},  # Low stock
            {'name': 'Expired Medicine', 'quantity': 50, 'cost_price': 2.00, 'selling_price': 6.00, 'expire_days': -30},  # Expired
        ]
        
        created_inventory = 0
        for item_data in inventory_items:
            expire_date = today + timedelta(days=item_data['expire_days'])
            
            inventory, created = Inventory.objects.get_or_create(
                name=item_data['name'],
                defaults={
                    'quantity': item_data['quantity'],
                    'cost_price': item_data['cost_price'],
                    'selling_price': item_data['selling_price'],
                    'expire_date': expire_date,
                    'created_by': doctors[0]  # Use first doctor as creator
                }
            )
            
            if created:
                created_inventory += 1
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created sample data:\n'
                f'- {created_patients} new patients\n'
                f'- {created_inventory} new inventory items\n'
                f'- Total patients: {Patient.objects.count()}\n'
                f'- Total inventory: {Inventory.objects.count()}\n'
                f'- Today\'s patients: {Patient.objects.filter(date=today).count()}'
            )
        )
