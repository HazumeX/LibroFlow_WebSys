from django.contrib import admin

from .models import ActivityLog, Book, BorrowRecord, Category, LibrarySettings, Member

admin.site.site_header = 'LIBRO FLOW Administration'
admin.site.site_title = 'LIBRO FLOW Admin'
admin.site.index_title = 'Library Management System'


@admin.register(LibrarySettings)
class LibrarySettingsAdmin(admin.ModelAdmin):
    list_display = (
        'library_name',
        'default_loan_days',
        'daily_fine_rate',
        'max_books_per_member',
        'allow_overdue_borrowing',
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'shelf_section')
    search_fields = ('name', 'code', 'shelf_section')


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'book_id',
        'title',
        'author',
        'category',
        'available_copies',
        'total_copies',
        'shelf_location',
    )
    list_filter = ('category', 'publication_year')
    search_fields = ('book_id', 'isbn', 'title', 'author', 'publisher')


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = (
        'member_id',
        'full_name',
        'member_type',
        'department',
        'email',
        'status',
    )
    list_filter = ('member_type', 'status')
    search_fields = ('member_id', 'full_name', 'email', 'phone', 'department')


@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display = (
        'transaction_code',
        'book',
        'member',
        'borrow_date',
        'due_date',
        'return_date',
        'status',
        'fine_amount',
        'fine_paid',
    )
    list_filter = ('status', 'fine_paid', 'condition_on_return')
    search_fields = ('transaction_code', 'book__title', 'book__book_id', 'member__full_name', 'member__member_id')


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'action_type', 'actor', 'description')
    list_filter = ('action_type',)
    search_fields = ('description',)
