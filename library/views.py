import csv
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, ProtectedError, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    BookForm,
    BorrowForm,
    CategoryForm,
    LibrarySettingsForm,
    MemberForm,
    ProfileUpdateForm,
)
from .models import ActivityLog, Book, BorrowRecord, Category, LibrarySettings, Member


def _next_code(model, field_name, prefix):
    """Suggest the next sequential ID like BK-2026-015 or MEM-2026-011."""
    year = timezone.localdate().year
    full_prefix = f'{prefix}-{year}-'
    existing = model.objects.filter(**{f'{field_name}__startswith': full_prefix}).values_list(field_name, flat=True)
    highest = 0
    for val in existing:
        try:
            num = int(val.split('-')[-1])
            highest = max(highest, num)
        except (ValueError, IndexError):
            continue
    return f'{full_prefix}{highest + 1:03d}'


# ---------------------------------------------------------------------------
# Authentication & Public OPAC
# ---------------------------------------------------------------------------

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    error = None
    entered_username = ''

    if request.method == 'POST':
        school_id = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        entered_username = school_id

        user = authenticate(request, username=school_id, password=password)
        if user is not None:
            login(request, user)
            if request.POST.get('remember'):
                request.session.set_expiry(1209600)  # 14 days
            else:
                request.session.set_expiry(0)
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            next_url = request.GET.get('next')
            return redirect(next_url or 'dashboard')
        error = 'Invalid School ID or Password. Please try again.'

    catalog_stats = {
        'books': Book.objects.count(),
        'copies': Book.objects.aggregate(total=Sum('available_copies'))['total'] or 0,
        'categories': Category.objects.count(),
    }

    return render(
        request,
        'library/login.html',
        {
            'error': error,
            'entered_username': entered_username,
            'catalog_stats': catalog_stats,
        },
    )


@require_POST
@login_required
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been securely logged out of LIBRO FLOW.')
    return redirect('login')


def public_catalog_view(request):
    """Public OPAC catalog allowing students/visitors to browse book availability."""
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    availability = request.GET.get('availability', '').strip()

    books = Book.objects.select_related('category').all()
    if query:
        books = books.filter(
            Q(title__icontains=query)
            | Q(author__icontains=query)
            | Q(book_id__icontains=query)
            | Q(isbn__icontains=query)
            | Q(category__name__icontains=query)
        )
    if category_id.isdigit():
        books = books.filter(category_id=int(category_id))
    if availability == 'available':
        books = books.filter(available_copies__gt=0)

    paginator = Paginator(books, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'library/public_catalog.html',
        {
            'page_obj': page_obj,
            'categories': Category.objects.annotate(book_count=Count('books')),
            'query': query,
            'selected_category': category_id,
            'selected_availability': availability,
            'total_titles': Book.objects.count(),
            'available_copies': Book.objects.aggregate(total=Sum('available_copies'))['total'] or 0,
        },
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard_view(request):
    today = timezone.localdate()
    lib_settings = LibrarySettings.get_solo()

    total_titles = Book.objects.count()
    copies_agg = Book.objects.aggregate(
        total_copies=Sum('total_copies'),
        available_copies=Sum('available_copies'),
    )
    total_copies = copies_agg['total_copies'] or 0
    available_copies = copies_agg['available_copies'] or 0

    total_members = Member.objects.count()
    active_members = Member.objects.filter(status='Active').count()

    active_loans_qs = BorrowRecord.objects.filter(status='Borrowed').select_related('book', 'member')
    borrowed_count = active_loans_qs.count()
    overdue_loans = active_loans_qs.filter(due_date__lt=today).order_by('due_date')
    overdue_count = overdue_loans.count()
    due_soon_loans = active_loans_qs.filter(
        due_date__gte=today,
        due_date__lte=today + timedelta(days=3),
    ).order_by('due_date')

    returned_qs = BorrowRecord.objects.filter(status='Returned')
    returned_count = returned_qs.count()
    fines_collected = (
        BorrowRecord.objects.filter(fine_paid=True).aggregate(total=Sum('fine_amount'))['total']
        or Decimal('0.00')
    )
    unpaid_fines = (
        BorrowRecord.objects.filter(fine_amount__gt=0, fine_paid=False).aggregate(total=Sum('fine_amount'))['total']
        or Decimal('0.00')
    )

    # Category distribution for visual bar chart
    categories_raw = (
        Category.objects.annotate(
            title_count=Count('books'),
            copy_sum=Sum('books__total_copies'),
        )
        .filter(title_count__gt=0)
        .order_by('-title_count', 'name')[:7]
    )
    max_cat = max((c.title_count for c in categories_raw), default=1)
    category_breakdown = [
        {
            'name': c.name,
            'code': c.code,
            'titles': c.title_count,
            'copies': c.copy_sum or 0,
            'percent': round((c.title_count / max_cat) * 100),
        }
        for c in categories_raw
    ]

    # 7-day circulation trend (Borrows vs Returns)
    trend_days = []
    max_day_val = 1
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        b_cnt = BorrowRecord.objects.filter(borrow_date=day).count()
        r_cnt = BorrowRecord.objects.filter(return_date=day).count()
        max_day_val = max(max_day_val, b_cnt, r_cnt)
        trend_days.append(
            {
                'label': day.strftime('%a'),
                'date_short': day.strftime('%b %d'),
                'borrows': b_cnt,
                'returns': r_cnt,
            }
        )
    for d in trend_days:
        d['borrow_pct'] = round((d['borrows'] / max_day_val) * 100) if d['borrows'] else 6
        d['return_pct'] = round((d['returns'] / max_day_val) * 100) if d['returns'] else 6

    # Watchlist: overdue first, then due soon
    watchlist = list(overdue_loans[:4]) + list(due_soon_loans[:4])
    watchlist = watchlist[:6]

    recent_activities = ActivityLog.objects.select_related('actor').all()[:8]
    recent_books = Book.objects.select_related('category').all()[:5]

    return render(
        request,
        'library/dashboard.html',
        {
            'total_titles': total_titles,
            'total_copies': total_copies,
            'available_copies': available_copies,
            'total_members': total_members,
            'active_members': active_members,
            'borrowed_count': borrowed_count,
            'overdue_count': overdue_count,
            'returned_count': returned_count,
            'fines_collected': fines_collected,
            'unpaid_fines': unpaid_fines,
            'category_breakdown': category_breakdown,
            'trend_days': trend_days,
            'watchlist': watchlist,
            'recent_activities': recent_activities,
            'recent_books': recent_books,
            'lib_settings': lib_settings,
            'today': today,
        },
    )


# ---------------------------------------------------------------------------
# Books Management
# ---------------------------------------------------------------------------

@login_required
def book_list_view(request):
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()
    sort = request.GET.get('sort', 'newest').strip()

    books = Book.objects.select_related('category').all()

    if query:
        books = books.filter(
            Q(book_id__icontains=query)
            | Q(isbn__icontains=query)
            | Q(title__icontains=query)
            | Q(author__icontains=query)
            | Q(publisher__icontains=query)
            | Q(shelf_location__icontains=query)
        )

    if category_id.isdigit():
        books = books.filter(category_id=int(category_id))

    if status_filter == 'available':
        books = books.filter(available_copies__gt=0)
    elif status_filter == 'low':
        books = books.filter(available_copies__gt=0, available_copies__lte=2, total_copies__gt=2)
    elif status_filter == 'unavailable':
        books = books.filter(available_copies=0)

    sort_map = {
        'newest': ('-created_at', '-id'),
        'title': ('title',),
        'author': ('author', 'title'),
        'available': ('-available_copies', 'title'),
        'book_id': ('book_id',),
    }
    books = books.order_by(*sort_map.get(sort, ('-created_at', '-id')))

    paginator = Paginator(books, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    summary = Book.objects.aggregate(
        total_titles=Count('id'),
        total_copies=Sum('total_copies'),
        available_copies=Sum('available_copies'),
    )

    return render(
        request,
        'library/book_list.html',
        {
            'page_obj': page_obj,
            'books': page_obj.object_list,
            'categories': Category.objects.all(),
            'query': query,
            'selected_category': category_id,
            'selected_status': status_filter,
            'selected_sort': sort,
            'summary': summary,
        },
    )


@login_required
def book_detail_view(request, pk):
    book = get_object_or_404(Book.objects.select_related('category'), pk=pk)
    loan_history = book.borrow_records.select_related('member', 'issued_by').all()[:20]
    active_loans = book.borrow_records.filter(status='Borrowed').select_related('member')

    return render(
        request,
        'library/book_detail.html',
        {
            'book': book,
            'loan_history': loan_history,
            'active_loans': active_loans,
        },
    )


@login_required
def book_create_view(request):
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save()
            ActivityLog.log(
                request.user,
                'BOOK_ADDED',
                f'Added book "{book.title}" ({book.book_id}) with {book.total_copies} copy/copies.',
            )
            messages.success(request, f'Book "{book.title}" has been added to the catalog.')
            return redirect('books')
    else:
        form = BookForm(initial={'book_id': _next_code(Book, 'book_id', 'BK')})

    return render(
        request,
        'library/book_form.html',
        {
            'form': form,
            'is_edit': False,
        },
    )


@login_required
def book_update_view(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            updated = form.save()
            ActivityLog.log(
                request.user,
                'BOOK_UPDATED',
                f'Updated book "{updated.title}" ({updated.book_id}).',
            )
            messages.success(request, f'Book "{updated.title}" was updated successfully.')
            return redirect('books')
    else:
        form = BookForm(instance=book)

    return render(
        request,
        'library/book_form.html',
        {
            'form': form,
            'book': book,
            'is_edit': True,
        },
    )


@require_POST
@login_required
def book_delete_view(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if book.borrow_records.filter(status='Borrowed').exists():
        messages.error(
            request,
            f'Cannot delete "{book.title}" because it has active borrowed copies. Return all loans first.',
        )
        return redirect('books')

    title = book.title
    code = book.book_id
    try:
        book.delete()
        ActivityLog.log(request.user, 'BOOK_DELETED', f'Deleted book "{title}" ({code}).')
        messages.success(request, f'Book "{title}" has been removed from the catalog.')
    except ProtectedError:
        messages.error(
            request,
            f'Cannot delete "{title}" because it is linked to historical circulation records.',
        )
    return redirect('books')


@login_required
def export_books_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="libroflow_books.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Book ID',
        'ISBN',
        'Title',
        'Author',
        'Category',
        'Publisher',
        'Year',
        'Shelf Location',
        'Available Copies',
        'Total Copies',
        'Status',
    ])
    for b in Book.objects.select_related('category').order_by('book_id'):
        writer.writerow([
            b.book_id,
            b.isbn or '',
            b.title,
            b.author,
            b.category.name,
            b.publisher,
            b.publication_year or '',
            b.shelf_location,
            b.available_copies,
            b.total_copies,
            b.availability_status,
        ])
    return response


# ---------------------------------------------------------------------------
# Categories Management
# ---------------------------------------------------------------------------

@login_required
def category_manage_view(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f'Category "{cat.name}" created.')
            return redirect('categories')
    else:
        form = CategoryForm()

    categories = Category.objects.annotate(
        book_count=Count('books'),
        copy_count=Sum('books__total_copies'),
    ).order_by('name')

    return render(
        request,
        'library/categories.html',
        {
            'form': form,
            'categories': categories,
        },
    )


@require_POST
@login_required
def category_delete_view(request, pk):
    category = get_object_or_404(Category, pk=pk)
    try:
        name = category.name
        category.delete()
        messages.success(request, f'Category "{name}" deleted.')
    except ProtectedError:
        messages.error(request, f'Cannot delete "{category.name}" while books are assigned to it.')
    return redirect('categories')


# ---------------------------------------------------------------------------
# Members Management
# ---------------------------------------------------------------------------

@login_required
def member_list_view(request):
    query = request.GET.get('q', '').strip()
    member_type = request.GET.get('type', '').strip()
    status_filter = request.GET.get('status', '').strip()

    members = Member.objects.all()
    if query:
        members = members.filter(
            Q(member_id__icontains=query)
            | Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(phone__icontains=query)
            | Q(department__icontains=query)
        )
    if member_type:
        members = members.filter(member_type=member_type)
    if status_filter:
        members = members.filter(status=status_filter)

    paginator = Paginator(members, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'library/member_list.html',
        {
            'page_obj': page_obj,
            'members': page_obj.object_list,
            'query': query,
            'selected_type': member_type,
            'selected_status': status_filter,
            'member_types': Member.MEMBER_TYPES,
            'total_members': Member.objects.count(),
            'active_count': Member.objects.filter(status='Active').count(),
            'suspended_count': Member.objects.filter(status='Suspended').count(),
        },
    )


@login_required
def member_detail_view(request, pk):
    member = get_object_or_404(Member, pk=pk)
    active_loans = member.borrow_records.filter(status='Borrowed').select_related('book')
    past_loans = member.borrow_records.exclude(status='Borrowed').select_related('book')[:20]

    return render(
        request,
        'library/member_detail.html',
        {
            'member': member,
            'active_loans': active_loans,
            'past_loans': past_loans,
        },
    )


@login_required
def member_create_view(request):
    if request.method == 'POST':
        form = MemberForm(request.POST)
        if form.is_valid():
            member = form.save()
            ActivityLog.log(
                request.user,
                'MEMBER_ADDED',
                f'Registered member {member.full_name} ({member.member_id}).',
            )
            messages.success(request, f'Member "{member.full_name}" has been registered.')
            return redirect('members')
    else:
        form = MemberForm(initial={'member_id': _next_code(Member, 'member_id', 'MEM')})

    return render(
        request,
        'library/member_form.html',
        {
            'form': form,
            'is_edit': False,
        },
    )


@login_required
def member_update_view(request, pk):
    member = get_object_or_404(Member, pk=pk)
    if request.method == 'POST':
        form = MemberForm(request.POST, instance=member)
        if form.is_valid():
            updated = form.save()
            ActivityLog.log(
                request.user,
                'MEMBER_UPDATED',
                f'Updated member profile for {updated.full_name} ({updated.member_id}).',
            )
            messages.success(request, f'Member "{updated.full_name}" updated successfully.')
            return redirect('members')
    else:
        form = MemberForm(instance=member)

    return render(
        request,
        'library/member_form.html',
        {
            'form': form,
            'member': member,
            'is_edit': True,
        },
    )


@require_POST
@login_required
def member_toggle_status_view(request, pk):
    member = get_object_or_404(Member, pk=pk)
    member.status = 'Suspended' if member.status == 'Active' else 'Active'
    member.save(update_fields=['status'])
    ActivityLog.log(
        request.user,
        'MEMBER_UPDATED',
        f'Changed status of {member.full_name} ({member.member_id}) to {member.status}.',
    )
    messages.info(request, f'{member.full_name} is now {member.status}.')
    return redirect(request.POST.get('next') or 'members')


@require_POST
@login_required
def member_delete_view(request, pk):
    member = get_object_or_404(Member, pk=pk)
    if member.active_loans_count > 0:
        messages.error(
            request,
            f'Cannot delete {member.full_name} while they have {member.active_loans_count} active loan(s).',
        )
        return redirect('members')

    name = member.full_name
    code = member.member_id
    try:
        member.delete()
        ActivityLog.log(request.user, 'MEMBER_DELETED', f'Removed member {name} ({code}).')
        messages.success(request, f'Member "{name}" removed.')
    except ProtectedError:
        messages.error(
            request,
            f'Cannot delete {name} because they have past borrowing history. Suspend the account instead.',
        )
    return redirect('members')


@login_required
def export_members_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="libroflow_members.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Member ID',
        'Full Name',
        'Type',
        'Department',
        'Email',
        'Phone',
        'Address',
        'Status',
        'Active Loans',
    ])
    for m in Member.objects.order_by('member_id'):
        writer.writerow([
            m.member_id,
            m.full_name,
            m.member_type,
            m.department,
            m.email,
            m.phone,
            m.address,
            m.status,
            m.active_loans_count,
        ])
    return response


# ---------------------------------------------------------------------------
# Borrow Desk & Circulation
# ---------------------------------------------------------------------------

@login_required
def borrow_desk_view(request):
    today = timezone.localdate()
    lib_settings = LibrarySettings.get_solo()

    preselect_book = request.GET.get('book')
    preselect_member = request.GET.get('member')

    if request.method == 'POST':
        form = BorrowForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                book = Book.objects.select_for_update().get(pk=form.cleaned_data['book'].pk)
                if book.available_copies < 1:
                    messages.error(request, f'Sorry, "{book.title}" just ran out of available copies.')
                    return redirect('borrow_desk')

                record = form.save(commit=False)
                record.issued_by = request.user
                record.borrow_date = today
                record.status = 'Borrowed'
                record.save()

                Book.objects.filter(pk=book.pk).update(available_copies=F('available_copies') - 1)

                ActivityLog.log(
                    request.user,
                    'BORROWED',
                    f'Issued "{book.title}" to {record.member.full_name} (Due {record.due_date.strftime("%b %d, %Y")}).',
                )

            messages.success(
                request,
                f'Loan {record.transaction_code} created: "{record.book.title}" issued to {record.member.full_name}.',
            )
            return redirect('borrow_desk')
    else:
        initial = {}
        if preselect_book and preselect_book.isdigit():
            initial['book'] = int(preselect_book)
        if preselect_member and preselect_member.isdigit():
            initial['member'] = int(preselect_member)
        form = BorrowForm(initial=initial)

    query = request.GET.get('q', '').strip()
    loan_filter = request.GET.get('filter', 'all').strip()

    active_loans = BorrowRecord.objects.filter(status='Borrowed').select_related('book', 'member', 'issued_by')
    if query:
        active_loans = active_loans.filter(
            Q(transaction_code__icontains=query)
            | Q(book__title__icontains=query)
            | Q(book__book_id__icontains=query)
            | Q(member__full_name__icontains=query)
            | Q(member__member_id__icontains=query)
        )

    if loan_filter == 'overdue':
        active_loans = active_loans.filter(due_date__lt=today)
    elif loan_filter == 'due_soon':
        active_loans = active_loans.filter(due_date__gte=today, due_date__lte=today + timedelta(days=3))

    active_loans = active_loans.order_by('due_date', '-created_at')

    overdue_count = BorrowRecord.objects.filter(status='Borrowed', due_date__lt=today).count()
    due_soon_count = BorrowRecord.objects.filter(
        status='Borrowed',
        due_date__gte=today,
        due_date__lte=today + timedelta(days=3),
    ).count()

    return render(
        request,
        'library/borrow_desk.html',
        {
            'form': form,
            'active_loans': active_loans,
            'query': query,
            'loan_filter': loan_filter,
            'overdue_count': overdue_count,
            'due_soon_count': due_soon_count,
            'total_active': BorrowRecord.objects.filter(status='Borrowed').count(),
            'lib_settings': lib_settings,
            'today': today,
        },
    )


@require_POST
@login_required
def return_loan_view(request, pk):
    record = get_object_or_404(BorrowRecord.objects.select_related('book', 'member'), pk=pk)
    if record.status != 'Borrowed':
        messages.warning(request, f'Loan {record.transaction_code} has already been closed.')
        return redirect('borrow_desk')

    condition = request.POST.get('condition', 'Good')
    if condition not in dict(BorrowRecord.CONDITION_CHOICES):
        condition = 'Good'
    mark_paid = request.POST.get('fine_paid') == 'on'
    return_notes = request.POST.get('notes', '').strip()

    lib_settings = LibrarySettings.get_solo()
    today = timezone.localdate()

    with transaction.atomic():
        record.return_date = today
        record.condition_on_return = condition
        record.status = 'Lost' if condition == 'Lost' else 'Returned'
        fine = record.calculate_current_fine(lib_settings.daily_fine_rate)
        record.fine_amount = fine
        record.fine_paid = mark_paid if fine > 0 else True
        if return_notes:
            record.notes = f'{record.notes}\nReturn note: {return_notes}'.strip()
        record.save()

        book = Book.objects.select_for_update().get(pk=record.book_id)
        if condition == 'Lost':
            # Lost copy reduces total inventory permanently
            if book.total_copies > 0:
                book.total_copies = max(book.total_copies - 1, book.available_copies)
                book.save(update_fields=['total_copies'])
        else:
            if book.available_copies < book.total_copies:
                Book.objects.filter(pk=book.pk).update(available_copies=F('available_copies') + 1)

        fine_msg = (
            f' (Fine: {lib_settings.currency_symbol}{fine:.2f} - {"Paid" if record.fine_paid else "Unpaid"})'
            if fine > 0
            else ''
        )
        ActivityLog.log(
            request.user,
            'RETURNED',
            f'Returned "{record.book.title}" from {record.member.full_name} [{condition}]{fine_msg}.',
        )

    messages.success(
        request,
        f'"{record.book.title}" marked as {record.status} ({condition}).'
        + (f' Overdue fine: {lib_settings.currency_symbol}{fine:.2f}.' if fine > 0 else ''),
    )
    return redirect(request.POST.get('next') or 'borrow_desk')


@require_POST
@login_required
def renew_loan_view(request, pk):
    record = get_object_or_404(BorrowRecord.objects.select_related('book', 'member'), pk=pk)
    if record.status != 'Borrowed':
        messages.warning(request, 'Only active loans can be renewed.')
        return redirect('borrow_desk')

    lib_settings = LibrarySettings.get_solo()
    base_date = max(record.due_date, timezone.localdate())
    record.due_date = base_date + timedelta(days=lib_settings.renewal_days)
    record.renewals_count += 1
    record.save(update_fields=['due_date', 'renewals_count'])

    ActivityLog.log(
        request.user,
        'RENEWED',
        f'Renewed "{record.book.title}" for {record.member.full_name} until {record.due_date.strftime("%b %d, %Y")}.',
    )
    messages.success(
        request,
        f'Renewed "{record.book.title}" — new due date is {record.due_date.strftime("%b %d, %Y")}.',
    )
    return redirect(request.POST.get('next') or 'borrow_desk')


@require_POST
@login_required
def pay_fine_view(request, pk):
    record = get_object_or_404(BorrowRecord.objects.select_related('book', 'member'), pk=pk)
    if record.fine_amount > 0 and not record.fine_paid:
        record.fine_paid = True
        record.save(update_fields=['fine_paid'])
        lib_settings = LibrarySettings.get_solo()
        ActivityLog.log(
            request.user,
            'FINE_PAID',
            f'Collected {lib_settings.currency_symbol}{record.fine_amount:.2f} fine from {record.member.full_name} ({record.transaction_code}).',
        )
        messages.success(
            request,
            f'Fine of {lib_settings.currency_symbol}{record.fine_amount:.2f} marked as paid.',
        )
    return redirect(request.POST.get('next') or 'returned_books')


@login_required
def loan_receipt_view(request, pk):
    record = get_object_or_404(
        BorrowRecord.objects.select_related('book', 'book__category', 'member', 'issued_by'),
        pk=pk,
    )
    return render(
        request,
        'library/loan_receipt.html',
        {
            'record': record,
            'lib_settings': LibrarySettings.get_solo(),
        },
    )


# ---------------------------------------------------------------------------
# Returned Books & Fines History
# ---------------------------------------------------------------------------

@login_required
def returned_books_view(request):
    query = request.GET.get('q', '').strip()
    fine_filter = request.GET.get('fine', 'all').strip()

    records = BorrowRecord.objects.exclude(status='Borrowed').select_related('book', 'member', 'issued_by')
    if query:
        records = records.filter(
            Q(transaction_code__icontains=query)
            | Q(book__title__icontains=query)
            | Q(book__book_id__icontains=query)
            | Q(member__full_name__icontains=query)
            | Q(member__member_id__icontains=query)
        )

    if fine_filter == 'unpaid':
        records = records.filter(fine_amount__gt=0, fine_paid=False)
    elif fine_filter == 'paid':
        records = records.filter(fine_amount__gt=0, fine_paid=True)
    elif fine_filter == 'on_time':
        records = records.filter(fine_amount=0)

    records = records.order_by('-return_date', '-id')

    paginator = Paginator(records, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    all_closed = BorrowRecord.objects.exclude(status='Borrowed')
    total_closed = all_closed.count()
    on_time_count = all_closed.filter(fine_amount=0, status='Returned').count()
    on_time_rate = round((on_time_count / total_closed) * 100) if total_closed else 100
    fines_collected = (
        all_closed.filter(fine_paid=True).aggregate(total=Sum('fine_amount'))['total']
        or Decimal('0.00')
    )
    fines_pending = (
        all_closed.filter(fine_amount__gt=0, fine_paid=False).aggregate(total=Sum('fine_amount'))['total']
        or Decimal('0.00')
    )

    return render(
        request,
        'library/returned_books.html',
        {
            'page_obj': page_obj,
            'records': page_obj.object_list,
            'query': query,
            'fine_filter': fine_filter,
            'total_closed': total_closed,
            'on_time_rate': on_time_rate,
            'fines_collected': fines_collected,
            'fines_pending': fines_pending,
            'lib_settings': LibrarySettings.get_solo(),
        },
    )


@login_required
def export_circulation_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="libroflow_circulation_report.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Transaction Code',
        'Book ID',
        'Book Title',
        'Member ID',
        'Member Name',
        'Borrow Date',
        'Due Date',
        'Return Date',
        'Status',
        'Condition',
        'Fine Amount',
        'Fine Paid',
    ])
    for r in BorrowRecord.objects.select_related('book', 'member').order_by('-created_at'):
        writer.writerow([
            r.transaction_code,
            r.book.book_id,
            r.book.title,
            r.member.member_id,
            r.member.full_name,
            r.borrow_date,
            r.due_date,
            r.return_date or '',
            r.status,
            r.condition_on_return,
            f'{r.fine_amount:.2f}',
            'Yes' if r.fine_paid else 'No',
        ])
    return response


# ---------------------------------------------------------------------------
# Settings & Account Security
# ---------------------------------------------------------------------------

@login_required
def settings_view(request):
    lib_settings = LibrarySettings.get_solo()
    settings_form = LibrarySettingsForm(instance=lib_settings)
    profile_form = ProfileUpdateForm(instance=request.user)
    password_form = PasswordChangeForm(request.user)

    if request.method == 'POST':
        form_type = request.POST.get('form_type')

        if form_type == 'library_settings':
            settings_form = LibrarySettingsForm(request.POST, instance=lib_settings)
            if settings_form.is_valid():
                settings_form.save()
                ActivityLog.log(request.user, 'SETTINGS_UPDATED', 'Updated library circulation policies.')
                messages.success(request, 'Library policy settings saved successfully.')
                return redirect('settings')

        elif form_type == 'profile':
            profile_form = ProfileUpdateForm(request.POST, instance=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Account profile updated successfully.')
                return redirect('settings')

        elif form_type == 'password':
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Your password has been updated.')
                return redirect('settings')

    return render(
        request,
        'library/settings.html',
        {
            'settings_form': settings_form,
            'profile_form': profile_form,
            'password_form': password_form,
            'stats': {
                'books': Book.objects.count(),
                'categories': Category.objects.count(),
                'members': Member.objects.count(),
                'transactions': BorrowRecord.objects.count(),
            },
        },
    )
