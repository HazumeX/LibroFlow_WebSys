from datetime import timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Book, BorrowRecord, Category, LibrarySettings, Member

User = get_user_model()


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = [
            'book_id',
            'isbn',
            'title',
            'author',
            'category',
            'publisher',
            'publication_year',
            'shelf_location',
            'total_copies',
            'cover_color',
            'cover_image',
            'description',
        ]
        widgets = {
            'book_id': forms.TextInput(attrs={'placeholder': 'e.g., BK-2026-015'}),
            'isbn': forms.TextInput(attrs={'placeholder': 'Optional ISBN-13 (e.g., 978-0132350884)'}),
            'title': forms.TextInput(attrs={'placeholder': 'Enter full book title'}),
            'author': forms.TextInput(attrs={'placeholder': 'Enter author name(s)'}),
            'publisher': forms.TextInput(attrs={'placeholder': 'Publisher name'}),
            'publication_year': forms.NumberInput(attrs={'placeholder': 'e.g., 2024', 'min': 1450, 'max': 2100}),
            'shelf_location': forms.TextInput(attrs={'placeholder': 'e.g., Aisle A · Shelf 2'}),
            'total_copies': forms.NumberInput(attrs={'min': 1, 'placeholder': 'Number of copies'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Brief synopsis or cataloging notes...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].empty_label = 'Select Category'
        if self.instance and self.instance.pk:
            min_total = self.instance.borrowed_copies
            self.fields['total_copies'].widget.attrs['min'] = max(min_total, 0)
            if min_total > 0:
                self.fields['total_copies'].help_text = (
                    f'{min_total} copy/copies are currently borrowed. Total copies cannot be lower than {min_total}.'
                )

    def clean_isbn(self):
        isbn = self.cleaned_data.get('isbn')
        if isbn is not None:
            isbn = isbn.strip()
        return isbn or None

    def clean_total_copies(self):
        total = self.cleaned_data['total_copies']
        if self.instance and self.instance.pk:
            borrowed = self.instance.borrowed_copies
            if total < borrowed:
                raise forms.ValidationError(
                    f'Cannot set total copies below currently borrowed copies ({borrowed}).'
                )
        return total

    def save(self, commit=True):
        book = super().save(commit=False)
        if book.pk:
            old_book = Book.objects.get(pk=book.pk)
            borrowed = old_book.borrowed_copies
            book.available_copies = max(book.total_copies - borrowed, 0)
        else:
            book.available_copies = book.total_copies
        if commit:
            book.save()
        return book


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'code', 'shelf_section', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g., Computer Science'}),
            'code': forms.TextInput(attrs={'placeholder': 'e.g., CS'}),
            'shelf_section': forms.TextInput(attrs={'placeholder': 'e.g., Wing B · Floor 2'}),
            'description': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional classification notes'}),
        }


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = [
            'member_id',
            'full_name',
            'email',
            'phone',
            'member_type',
            'department',
            'status',
            'address',
        ]
        widgets = {
            'member_id': forms.TextInput(attrs={'placeholder': 'e.g., MEM-2026-011'}),
            'full_name': forms.TextInput(attrs={'placeholder': 'Enter full name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'student@school.edu'}),
            'phone': forms.TextInput(attrs={'placeholder': '+63 912 345 6789'}),
            'department': forms.TextInput(attrs={'placeholder': 'e.g., BS Information Technology'}),
            'address': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Enter complete residential address'}),
        }


class BorrowForm(forms.ModelForm):
    class Meta:
        model = BorrowRecord
        fields = ['member', 'book', 'due_date', 'notes']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional circulation notes...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        settings_obj = LibrarySettings.get_solo()
        self.fields['member'].queryset = Member.objects.filter(status='Active').order_by('full_name')
        self.fields['member'].empty_label = 'Select active member...'
        self.fields['book'].queryset = Book.objects.filter(available_copies__gt=0).select_related('category').order_by('title')
        self.fields['book'].empty_label = 'Select available book...'
        if not self.is_bound:
            self.fields['due_date'].initial = timezone.localdate() + timedelta(days=settings_obj.default_loan_days)

    def clean(self):
        cleaned = super().clean()
        member = cleaned.get('member')
        book = cleaned.get('book')
        due_date = cleaned.get('due_date')
        today = timezone.localdate()
        settings_obj = LibrarySettings.get_solo()

        if due_date and due_date < today:
            self.add_error('due_date', 'Due date cannot be in the past.')

        if member and book:
            if member.status != 'Active':
                self.add_error('member', 'Suspended members cannot borrow books.')

            if book.available_copies < 1:
                self.add_error('book', 'No available copies left for this title.')

            if member.active_loans_count >= settings_obj.max_books_per_member:
                self.add_error(
                    'member',
                    f'{member.full_name} has reached the maximum borrowing limit ({settings_obj.max_books_per_member} active loans).',
                )

            if not settings_obj.allow_overdue_borrowing and member.overdue_loans_count > 0:
                self.add_error(
                    'member',
                    f'{member.full_name} has {member.overdue_loans_count} overdue book(s). Return overdue items first.',
                )

            duplicate = BorrowRecord.objects.filter(
                member=member,
                book=book,
                status='Borrowed',
            ).exists()
            if duplicate:
                self.add_error(
                    'book',
                    f'{member.full_name} already has an active loan for "{book.title}".',
                )

        return cleaned


class LibrarySettingsForm(forms.ModelForm):
    class Meta:
        model = LibrarySettings
        fields = [
            'library_name',
            'tagline',
            'default_loan_days',
            'renewal_days',
            'daily_fine_rate',
            'currency_symbol',
            'max_books_per_member',
            'allow_overdue_borrowing',
        ]
        widgets = {
            'library_name': forms.TextInput(attrs={'placeholder': 'Library name'}),
            'tagline': forms.TextInput(attrs={'placeholder': 'Tagline shown on login page'}),
            'default_loan_days': forms.NumberInput(attrs={'min': 1, 'max': 180}),
            'renewal_days': forms.NumberInput(attrs={'min': 1, 'max': 60}),
            'daily_fine_rate': forms.NumberInput(attrs={'min': 0, 'step': '0.50'}),
            'currency_symbol': forms.TextInput(attrs={'maxlength': 5}),
            'max_books_per_member': forms.NumberInput(attrs={'min': 1, 'max': 50}),
        }


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'placeholder': 'Last name'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Email address'}),
        }
