from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from .models import BorrowRecord, LibrarySettings


def library_context(request):
    """Provide global library settings and live sidebar counters to all templates."""
    try:
        lib_settings = LibrarySettings.get_solo()
        today = timezone.localdate()
        active_loans_count = BorrowRecord.objects.filter(status='Borrowed').count()
        overdue_loans_count = BorrowRecord.objects.filter(
            status='Borrowed',
            due_date__lt=today,
        ).count()
    except (OperationalError, ProgrammingError):
        lib_settings = None
        active_loans_count = 0
        overdue_loans_count = 0

    return {
        'lib_settings': lib_settings,
        'sidebar_active_loans': active_loans_count,
        'sidebar_overdue_loans': overdue_loans_count,
    }
