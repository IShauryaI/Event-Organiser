from allauth.socialaccount.adapter import get_adapter


def google_login(request):
    """Show the Google button only when Google login is set up."""
    return {'google_login': bool(get_adapter(request).list_apps(request, provider='google'))}
