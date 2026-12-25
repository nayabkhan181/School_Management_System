from .models import SchoolSettings


def school_context(request):
    try:
        school_settings = SchoolSettings.get_solo()
    except Exception:
        school_settings = None
    return {'school': school_settings}
