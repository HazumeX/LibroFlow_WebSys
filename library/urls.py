from django.urls import path

from . import views

urlpatterns = [
    # Authentication & Public OPAC
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('catalog/', views.public_catalog_view, name='public_catalog'),

    # Dashboard
    path('dashboard/', views.dashboard_view, name='dashboard'),

    # Books Management
    path('books/', views.book_list_view, name='books'),
    path('books/add/', views.book_create_view, name='add_book'),
    path('books/export/', views.export_books_csv, name='export_books_csv'),
    path('books/<int:pk>/', views.book_detail_view, name='book_detail'),
    path('books/<int:pk>/edit/', views.book_update_view, name='edit_book'),
    path('books/<int:pk>/delete/', views.book_delete_view, name='delete_book'),

    # Categories
    path('categories/', views.category_manage_view, name='categories'),
    path('categories/<int:pk>/delete/', views.category_delete_view, name='delete_category'),

    # Members Management
    path('members/', views.member_list_view, name='members'),
    path('members/add/', views.member_create_view, name='add_member'),
    path('members/export/', views.export_members_csv, name='export_members_csv'),
    path('members/<int:pk>/', views.member_detail_view, name='member_detail'),
    path('members/<int:pk>/edit/', views.member_update_view, name='edit_member'),
    path('members/<int:pk>/toggle-status/', views.member_toggle_status_view, name='toggle_member_status'),
    path('members/<int:pk>/delete/', views.member_delete_view, name='delete_member'),

    # Borrow Desk & Circulation
    path('borrow/', views.borrow_desk_view, name='borrow_desk'),
    path('loans/<int:pk>/return/', views.return_loan_view, name='return_loan'),
    path('loans/<int:pk>/renew/', views.renew_loan_view, name='renew_loan'),
    path('loans/<int:pk>/pay-fine/', views.pay_fine_view, name='pay_fine'),
    path('loans/<int:pk>/receipt/', views.loan_receipt_view, name='loan_receipt'),

    # Returned Books & Reports
    path('returns/', views.returned_books_view, name='returned_books'),
    path('returns/export/', views.export_circulation_csv, name='export_circulation_csv'),

    # Settings
    path('settings/', views.settings_view, name='settings'),
]
