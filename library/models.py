from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

User = get_user_model()


class LibrarySettings(models.Model):
    """Singleton configuration for library circulation policies and branding."""

    library_name = models.CharField(
        max_length=150,
        default='LibroFlow Academic Library',
    )
    tagline = models.CharField(
        max_length=250,
        default='Find. Lend. Organize. Watch. — Everything your library needs, all in one FLOW.',
    )
    default_loan_days = models.PositiveIntegerField(
        default=14,
        validators=[MinValueValidator(1)],
    )
    renewal_days = models.PositiveIntegerField(
        default=7,
        validators=[MinValueValidator(1)],
    )
    daily_fine_rate = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=Decimal('5.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    currency_symbol = models.CharField(max_length=5, default='₱')
    max_books_per_member = models.PositiveIntegerField(
        default=5,
        validators=[MinValueValidator(1)],
    )
    allow_overdue_borrowing = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Library Settings'
        verbose_name_plural = 'Library Settings'

    def __str__(self):
        return self.library_name

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Category(models.Model):
    """Book classification & shelf section."""

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    shelf_section = models.CharField(max_length=80, blank=True, default='')
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Book(models.Model):
    """Library catalog title with total and available copy tracking."""

    COVER_PALETTE = [
        ('#185c38', 'Forest Canopy'),
        ('#14532d', 'Deep Pine'),
        ('#287448', 'Academic Emerald'),
        ('#0f5132', 'Botanical Dark'),
        ('#1e6b45', 'Sage Leaf'),
        ('#2c5e3b', 'Classic Bindery'),
        ('#1b4332', 'Evergreen Slate'),
    ]

    book_id = models.CharField(max_length=50, unique=True)
    isbn = models.CharField(max_length=32, blank=True, null=True, unique=True)
    title = models.CharField(max_length=220)
    author = models.CharField(max_length=180)
    publisher = models.CharField(max_length=150, blank=True, default='')
    publication_year = models.PositiveIntegerField(blank=True, null=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='books',
    )
    shelf_location = models.CharField(max_length=80, blank=True, default='')
    description = models.TextField(blank=True, default='')
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    cover_image = models.ImageField(upload_to='book_covers/', blank=True, null=True)
    cover_color = models.CharField(
        max_length=10,
        choices=COVER_PALETTE,
        default='#185c38',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.book_id} — {self.title}'

    @property
    def borrowed_copies(self):
        return max(self.total_copies - self.available_copies, 0)

    @property
    def availability_status(self):
        if self.available_copies == 0:
            return 'Unavailable'
        if self.available_copies <= 2 and self.total_copies > 2:
            return 'Low Stock'
        return 'Available'

    @property
    def status_css(self):
        if self.available_copies == 0:
            return 'unavailable'
        if self.available_copies <= 2 and self.total_copies > 2:
            return 'low-stock'
        return 'available'

    def clean_isbn(self):
        if self.isbn is not None and not self.isbn.strip():
            self.isbn = None

    def save(self, *args, **kwargs):
        self.clean_isbn()
        if self.available_copies > self.total_copies:
            self.available_copies = self.total_copies
        super().save(*args, **kwargs)


class Member(models.Model):
    """Registered library patron (Student, Faculty, Staff, Guest)."""

    MEMBER_TYPES = [
        ('Student', 'Student'),
        ('Faculty', 'Faculty'),
        ('Staff', 'Staff'),
        ('Guest', 'Guest'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Suspended', 'Suspended'),
    ]

    member_id = models.CharField(max_length=50, unique=True)
    full_name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30)
    address = models.TextField()
    member_type = models.CharField(
        max_length=20,
        choices=MEMBER_TYPES,
        default='Student',
    )
    department = models.CharField(max_length=120, blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Active',
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-joined_at', '-id']

    def __str__(self):
        return f'{self.member_id} — {self.full_name}'

    @property
    def initials(self):
        parts = [p for p in self.full_name.strip().split() if p]
        if not parts:
            return 'LF'
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def active_loans_count(self):
        return self.borrow_records.filter(status='Borrowed').count()

    @property
    def overdue_loans_count(self):
        today = timezone.localdate()
        return self.borrow_records.filter(
            status='Borrowed',
            due_date__lt=today,
        ).count()

    @property
    def unpaid_fines_total(self):
        unpaid = self.borrow_records.filter(
            fine_amount__gt=0,
            fine_paid=False,
        ).aggregate(total=models.Sum('fine_amount'))['total']
        return unpaid or Decimal('0.00')


class BorrowRecord(models.Model):
    """Circulation record for borrowing, renewing, returning, and fine tracking."""

    STATUS_CHOICES = [
        ('Borrowed', 'Borrowed'),
        ('Returned', 'Returned'),
        ('Lost', 'Lost'),
    ]

    CONDITION_CHOICES = [
        ('Good', 'Good'),
        ('Fair', 'Fair'),
        ('Damaged', 'Damaged'),
        ('Lost', 'Lost'),
    ]

    transaction_code = models.CharField(max_length=40, unique=True, editable=False)
    book = models.ForeignKey(
        Book,
        on_delete=models.PROTECT,
        related_name='borrow_records',
    )
    member = models.ForeignKey(
        Member,
        on_delete=models.PROTECT,
        related_name='borrow_records',
    )
    issued_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issued_loans',
    )
    borrow_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    return_date = models.DateField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Borrowed',
    )
    condition_on_return = models.CharField(
        max_length=20,
        choices=CONDITION_CHOICES,
        blank=True,
        default='',
    )
    renewals_count = models.PositiveIntegerField(default=0)
    fine_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    fine_paid = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.transaction_code} | {self.book.title} -> {self.member.full_name}'

    @property
    def is_overdue(self):
        if self.status != 'Borrowed':
            return False
        return self.due_date < timezone.localdate()

    @property
    def is_due_soon(self):
        if self.status != 'Borrowed' or self.is_overdue:
            return False
        today = timezone.localdate()
        return today <= self.due_date <= (today + timedelta(days=3))

    @property
    def days_overdue(self):
        ref_date = self.return_date if self.status != 'Borrowed' and self.return_date else timezone.localdate()
        delta = (ref_date - self.due_date).days
        return max(delta, 0)

    @property
    def days_remaining(self):
        if self.status != 'Borrowed':
            return 0
        return (self.due_date - timezone.localdate()).days

    def calculate_current_fine(self, daily_rate=None):
        if daily_rate is None:
            daily_rate = LibrarySettings.get_solo().daily_fine_rate
        return Decimal(self.days_overdue) * Decimal(daily_rate)

    def save(self, *args, **kwargs):
        if not self.transaction_code:
            stamp = timezone.localdate().strftime('%Y%m%d')
            prefix = f'TXN-{stamp}-'
            last = (
                BorrowRecord.objects.filter(transaction_code__startswith=prefix)
                .order_by('-transaction_code')
                .first()
            )
            seq = 1
            if last:
                try:
                    seq = int(last.transaction_code.split('-')[-1]) + 1
                except (ValueError, IndexError):
                    seq = BorrowRecord.objects.count() + 1
            self.transaction_code = f'{prefix}{seq:03d}'
        super().save(*args, **kwargs)


class ActivityLog(models.Model):
    """Audit trail powering the Dashboard activity feed."""

    ACTION_TYPES = [
        ('BOOK_ADDED', 'Book Added'),
        ('BOOK_UPDATED', 'Book Updated'),
        ('BOOK_DELETED', 'Book Deleted'),
        ('MEMBER_ADDED', 'Member Registered'),
        ('MEMBER_UPDATED', 'Member Updated'),
        ('MEMBER_DELETED', 'Member Removed'),
        ('BORROWED', 'Book Issued'),
        ('RETURNED', 'Book Returned'),
        ('RENEWED', 'Loan Renewed'),
        ('FINE_PAID', 'Fine Settled'),
        ('SETTINGS_UPDATED', 'Settings Updated'),
    ]

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='library_activities',
    )
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES)
    description = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'[{self.action_type}] {self.description}'

    @classmethod
    def log(cls, user, action_type, description):
        return cls.objects.create(
            actor=user if user and user.is_authenticated else None,
            action_type=action_type,
            description=description[:300],
        )
