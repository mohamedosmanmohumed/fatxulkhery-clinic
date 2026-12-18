from .models import Clinic

def clinic_context(request):
    """
    Makes clinic data available in all templates for favicon and other uses
    """
    return {
        'clinic': Clinic.objects.first()
    }
