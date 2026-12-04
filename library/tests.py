from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Book, BorrowRecord, Category, LibrarySettings, Member

User = get_user_model()


class LibroFlowWebSysTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='LIB-TEST-01',
            password='password123',
            first_name='Test',
            last_name='Librarian',
        )
        self.settings_obj = LibrarySettings.get_solo()
        self.settings_obj.daily_fine_rate = Decimal('5.00')
        self.settings_obj.max_books_per_member = 2
        self.settings_obj.default_loan_days = 14
        self.settings_obj.renewal_days = 7
        self.settings_obj.save()

        self.category = Category.objects.create(
            name='Technology',
            code='TECH',
            shelf_section='Wing A',
        )
        self.book = Book.objects.create(
            book_id='BK-2026-101',
            isbn='978-0000000001',
            title='Django Web Systems',
            author='Ada Lovelace',
            category=self.category,
            total_copies=2,
            available_copies=2,
        )
        self.member = Member.objects.create(
            member_id='MEM-2026-101',
            full_name='Juan Dela Cruz',
            email='juan@school.edu',
            phone='09171234567',
            address='Quezon City',
            member_type='Student',
            status='Active',
        )

    def test_auth_protection_and_login_logout(self):
        resp = self.client.get(reverse('dashboard'))
        self.assertEqual(resp.status_code, 302)

        login_resp = self.client.post(
            reverse('login'),
            {'username': 'LIB-TEST-01', 'password': 'password123'},
        )
        self.assertRedirects(login_resp, reverse('dashboard'))

        dash = self.client.get(reverse('dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, 'Django Web Systems', count=0)  # Dashboard shows counts, not necessarily every title

        logout_resp = self.client.post(reverse('logout'))
        self.assertRedirects(logout_resp, reverse('login'))

    def test_public_catalog_accessible_without_login(self):
        resp = self.client.get(reverse('public_catalog'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Django Web Systems')

    def test_book_crud_and_search(self):
        self.client.force_login(self.user)

        create_resp = self.client.post(
            reverse('add_book'),
            {
                'book_id': 'BK-2026-102',
                'isbn': '978-0000000002',
                'title': 'Clean Architecture',
                'author': 'Robert Martin',
                'category': self.category.id,
                'publisher': 'Prentice Hall',
                'publication_year': 2017,
                'shelf_location': 'Aisle A1',
                'total_copies': 3,
                'cover_color': '#185c38',
                'description': 'Architecture guide',
            },
        )
        self.assertRedirects(create_resp, reverse('books'))
        created = Book.objects.get(book_id='BK-2026-102')
        self.assertEqual(created.available_copies, 3)

        search_resp = self.client.get(reverse('books'), {'q': 'Architecture'})
        self.assertContains(search_resp, 'Clean Architecture')
        self.assertNotContains(search_resp, 'Django Web Systems')

        edit_resp = self.client.post(
            reverse('edit_book', args=[created.id]),
            {
                'book_id': 'BK-2026-102',
                'isbn': '978-0000000002',
                'title': 'Clean Architecture (2nd Ed)',
                'author': 'Robert Martin',
                'category': self.category.id,
                'publisher': 'Prentice Hall',
                'publication_year': 2020,
                'shelf_location': 'Aisle A1',
                'total_copies': 5,
                'cover_color': '#185c38',
                'description': 'Updated',
            },
        )
        self.assertRedirects(edit_resp, reverse('books'))
        created.refresh_from_db()
        self.assertEqual(created.total_copies, 5)
        self.assertEqual(created.available_copies, 5)

        del_resp = self.client.post(reverse('delete_book', args=[created.id]))
        self.assertRedirects(del_resp, reverse('books'))
        self.assertFalse(Book.objects.filter(pk=created.id).exists())

    def test_member_crud_and_status_toggle(self):
        self.client.force_login(self.user)

        resp = self.client.post(
            reverse('add_member'),
            {
                'member_id': 'MEM-2026-102',
                'full_name': 'Ana Reyes',
                'email': 'ana@school.edu',
                'phone': '09180001111',
                'member_type': 'Faculty',
                'department': 'CS',
                'status': 'Active',
                'address': 'Manila',
            },
        )
        self.assertRedirects(resp, reverse('members'))
        member = Member.objects.get(member_id='MEM-2026-102')

        toggle_resp = self.client.post(reverse('toggle_member_status', args=[member.id]))
        self.assertRedirects(toggle_resp, reverse('members'))
        member.refresh_from_db()
        self.assertEqual(member.status, 'Suspended')

    def test_borrow_renew_return_and_fine_calculation(self):
        self.client.force_login(self.user)
        today = timezone.localdate()

        # Issue book
        resp = self.client.post(
            reverse('borrow_desk'),
            {
                'member': self.member.id,
                'book': self.book.id,
                'due_date': (today + timedelta(days=14)).isoformat(),
                'notes': 'Project reference',
            },
        )
        self.assertRedirects(resp, reverse('borrow_desk'))
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

        record = BorrowRecord.objects.get(book=self.book, member=self.member)

        # Renew loan
        old_due = record.due_date
        renew_resp = self.client.post(reverse('renew_loan', args=[record.id]))
        self.assertRedirects(renew_resp, reverse('borrow_desk'))
        record.refresh_from_db()
        self.assertEqual(record.due_date, old_due + timedelta(days=7))
        self.assertEqual(record.renewals_count, 1)

        # Simulate 4 days overdue and return unpaid
        record.due_date = today - timedelta(days=4)
        record.save(update_fields=['due_date'])

        return_resp = self.client.post(
            reverse('return_loan', args=[record.id]),
            {'condition': 'Good', 'notes': 'Returned late'},
        )
        self.assertRedirects(return_resp, reverse('borrow_desk'))
        record.refresh_from_db()
        self.book.refresh_from_db()

        self.assertEqual(record.status, 'Returned')
        self.assertEqual(record.fine_amount, Decimal('20.00'))
        self.assertFalse(record.fine_paid)
        self.assertEqual(self.book.available_copies, 2)

        # Mark fine paid
        pay_resp = self.client.post(reverse('pay_fine', args=[record.id]))
        self.assertRedirects(pay_resp, reverse('returned_books'))
        record.refresh_from_db()
        self.assertTrue(record.fine_paid)

    def test_csv_exports_and_receipt(self):
        self.client.force_login(self.user)

        for route in ('export_books_csv', 'export_members_csv', 'export_circulation_csv'):
            resp = self.client.get(reverse(route))
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'text/csv')

        rec = BorrowRecord.objects.create(
            book=self.book,
            member=self.member,
            issued_by=self.user,
            due_date=timezone.localdate() + timedelta(days=7),
        )
        receipt = self.client.get(reverse('loan_receipt', args=[rec.id]))
        self.assertEqual(receipt.status_code, 200)
        self.assertContains(receipt, rec.transaction_code)
