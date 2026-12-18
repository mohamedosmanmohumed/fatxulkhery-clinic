from django.shortcuts import render
from django.http import HttpResponseNotFound


def custom_404(request, exception):
    """
    Custom 404 error handler.
    Shows a user-friendly error page with appropriate navigation options.
    """
    # Get the referring URL to help users get back to where they were
    referer = request.META.get('HTTP_REFERER', '')
    
    # Determine the appropriate redirect URL based on user role and referer
    redirect_url = None
    if request.user.is_authenticated:
        # If user has a referer, use that (unless it's the current 404 page)
        if referer and request.path not in referer:
            redirect_url = referer
        else:
            # Otherwise, redirect to appropriate dashboard based on role
            if hasattr(request.user, 'user_profile'):
                role = request.user.user_profile.role
                if role == 'doctor':
                    redirect_url = '/doctor/'
                elif role == 'admin':
                    redirect_url = '/admin-dashboard/'
                elif role == 'reception':
                    redirect_url = '/reception/'
                elif role == 'lab':
                    redirect_url = '/lab/'
                elif role == 'cashier':
                    redirect_url = '/cashier/'
                elif role == 'developer':
                    redirect_url = '/developer/'
                else:
                    redirect_url = '/dashboard/'
            else:
                redirect_url = '/dashboard/'
    
    context = {
        'redirect_url': redirect_url,
        'referer': referer,
    }
    
    return render(request, '404.html', context, status=404)


def custom_500(request):
    """
    Custom 500 error handler.
    Shows a user-friendly server error page.
    """
    return render(request, '500.html', status=500)