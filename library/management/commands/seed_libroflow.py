from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from library.models import ActivityLog, Book, BorrowRecord, Category, LibrarySettings, Member

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed LibroFlow_WebSys with realistic academic library demo data.'

    def handle(self, *args, **options):
        today = timezone.localdate()

        # 1. Library Settings
        settings_obj = LibrarySettings.get_solo()
        settings_obj.library_name = 'LibroFlow Academic Library'
        settings_obj.default_loan_days = 14
        settings_obj.renewal_days = 7
        settings_obj.daily_fine_rate = Decimal('5.00')
        settings_obj.currency_symbol = '₱'
        settings_obj.max_books_per_member = 5
        settings_obj.save()

        # 2. Librarian & Admin accounts
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'first_name': 'Maria',
                'last_name': 'Santos',
                'email': 'admin@libroflow.edu',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()

        librarian_user, lib_created = User.objects.get_or_create(
            username='LIB-2026-001',
            defaults={
                'first_name': 'Elena',
                'last_name': 'Reyes',
                'email': 'elena.reyes@libroflow.edu',
                'is_staff': True,
            },
        )
        if lib_created:
            librarian_user.set_password('libroflow123')
            librarian_user.save()

        # 3. Categories
        categories_data = [
            ('Technology', 'TECH', 'Wing A · Floor 2', 'Software engineering, web systems, AI, and networking.'),
            ('Science', 'SCI', 'Wing A · Floor 1', 'Physics, biology, chemistry, and natural sciences.'),
            ('Fiction', 'FIC', 'Wing B · Floor 1', 'Classic literature, contemporary novels, and anthologies.'),
            ('History', 'HIS', 'Wing B · Floor 2', 'World history, Philippine history, and archival studies.'),
            ('Education', 'EDU', 'Wing C · Floor 1', 'Pedagogy, research methods, and academic writing.'),
            ('Non-Fiction', 'NFIC', 'Wing C · Floor 2', 'Biographies, essays, philosophy, and psychology.'),
            ('Business', 'BUS', 'Wing D · Floor 1', 'Management, economics, entrepreneurship, and finance.'),
        ]
        categories = {}
        for name, code, shelf, desc in categories_data:
            cat, _ = Category.objects.get_or_create(
                code=code,
                defaults={'name': name, 'shelf_section': shelf, 'description': desc},
            )
            categories[code] = cat

        # 4. Books
        books_data = [
            ('BK-2026-001', '978-0132350884', 'Clean Code: A Handbook of Agile Software Craftsmanship', 'Robert C. Martin', 'Prentice Hall', 2008, 'TECH', 'Aisle A2 · Shelf 1', 5, '#185c38', 'Essential principles, patterns, and practices for writing readable and maintainable code.'),
            ('BK-2026-002', '978-1491950357', 'Designing Data-Intensive Applications', 'Martin Kleppmann', "O'Reilly Media", 2017, 'TECH', 'Aisle A2 · Shelf 2', 4, '#14532d', 'Deep dive into distributed systems, databases, streaming, and reliability at scale.'),
            ('BK-2026-003', '978-1718502703', 'Django for Professionals', 'William S. Vincent', 'WelcomeToCode', 2024, 'TECH', 'Aisle A2 · Shelf 3', 6, '#287448', 'Production-ready web application development with Python and Django.'),
            ('BK-2026-004', '978-0201633610', 'Design Patterns: Elements of Reusable Object-Oriented Software', 'Erich Gamma et al.', 'Addison-Wesley', 1994, 'TECH', 'Aisle A2 · Shelf 1', 3, '#0f5132', 'The foundational Gang of Four catalog of software design patterns.'),
            ('BK-2026-005', '978-0553380163', 'A Brief History of Time', 'Stephen Hawking', 'Bantam Books', 1998, 'SCI', 'Aisle A1 · Shelf 4', 4, '#1e6b45', 'Landmark exploration of cosmology, black holes, and the origins of the universe.'),
            ('BK-2026-006', '978-0345539434', 'Cosmos', 'Carl Sagan', 'Ballantine Books', 2013, 'SCI', 'Aisle A1 · Shelf 2', 3, '#2c5e3b', 'A journey across space, science, and human civilization.'),
            ('BK-2026-007', '978-0061120084', 'To Kill a Mockingbird', 'Harper Lee', 'Harper Perennial', 2006, 'FIC', 'Aisle B1 · Shelf 1', 5, '#1b4332', 'Pulitzer Prize-winning coming-of-age classic set in the American South.'),
            ('BK-2026-008', '978-0451524935', '1984', 'George Orwell', 'Signet Classics', 1961, 'FIC', 'Aisle B1 · Shelf 2', 2, '#185c38', 'Dystopian masterwork examining surveillance, truth, and freedom.'),
            ('BK-2026-009', '978-0142437247', 'Noli Me Tangere', 'Jose Rizal', 'Penguin Classics', 2006, 'FIC', 'Aisle B1 · Shelf 3', 6, '#14532d', 'Seminal Philippine novel chronicling colonial society and reform.'),
            ('BK-2026-010', '978-0062316097', 'Sapiens: A Brief History of Humankind', 'Yuval Noah Harari', 'Harper', 2015, 'HIS', 'Aisle B2 · Shelf 1', 4, '#287448', 'Sweeping narrative of human evolution, culture, and modern society.'),
            ('BK-2026-011', '978-9715422970', 'History of the Filipino People', 'Teodoro A. Agoncillo', 'Garotech Publishing', 2012, 'HIS', 'Aisle B2 · Shelf 2', 5, '#0f5132', 'Comprehensive scholarly textbook on Philippine historical milestones.'),
            ('BK-2026-012', '978-1544309835', 'Research Design: Qualitative, Quantitative, and Mixed Methods', 'John W. Creswell', 'SAGE Publications', 2022, 'EDU', 'Aisle C1 · Shelf 1', 4, '#1e6b45', 'Practical guide to structuring rigorous academic theses and capstone studies.'),
            ('BK-2026-013', '978-0735211292', 'Atomic Habits', 'James Clear', 'Avery', 2018, 'NFIC', 'Aisle C2 · Shelf 3', 5, '#2c5e3b', 'Evidence-based framework for building good habits and breaking bad ones.'),
            ('BK-2026-014', '978-0307887894', 'The Lean Startup', 'Eric Ries', 'Currency', 2011, 'BUS', 'Aisle D1 · Shelf 1', 3, '#1b4332', 'Iterative product development and validated learning for modern ventures.'),
        ]
        books = {}
        for bid, isbn, title, author, pub, year, cat_code, shelf, copies, color, desc in books_data:
            book, _ = Book.objects.get_or_create(
                book_id=bid,
                defaults={
                    'isbn': isbn,
                    'title': title,
                    'author': author,
                    'publisher': pub,
                    'publication_year': year,
                    'category': categories[cat_code],
                    'shelf_location': shelf,
                    'total_copies': copies,
                    'available_copies': copies,
                    'cover_color': color,
                    'description': desc,
                },
            )
            books[bid] = book

        # 5. Members
        members_data = [
            ('MEM-2026-001', 'Carlo Mendoza', 'carlo.mendoza@school.edu', '+63 917 412 8801', 'Student', 'BS Information Technology', 'Active', '142 Acacia St., Quezon City'),
            ('MEM-2026-002', 'Sofia Villanueva', 'sofia.villanueva@school.edu', '+63 918 523 9912', 'Student', 'BS Computer Science', 'Active', '88 Mahogany Ave., Pasig City'),
            ('MEM-2026-003', 'Dr. Rafael Bautista', 'r.bautista@school.edu', '+63 917 889 1023', 'Faculty', 'College of Computing', 'Active', '15 Faculty Village, Marikina'),
            ('MEM-2026-004', 'Bianca Dela Cruz', 'bianca.delacruz@school.edu', '+63 927 331 4450', 'Student', 'BS Education', 'Active', '204 Rizal Blvd., Makati City'),
            ('MEM-2026-005', 'Miguel Tan', 'miguel.tan@school.edu', '+63 915 764 2109', 'Student', 'BS Accountancy', 'Active', '51 Kamagong St., Manila'),
            ('MEM-2026-006', 'Prof. Clarissa Gomez', 'c.gomez@school.edu', '+63 919 600 7781', 'Faculty', 'Department of History', 'Active', '9 Narra Road, Quezon City'),
            ('MEM-2026-007', 'Jhon Lloyd Ramirez', 'jl.ramirez@school.edu', '+63 906 918 3320', 'Student', 'BS Information Technology', 'Active', '310 Katipunan Ext., Quezon City'),
            ('MEM-2026-008', 'Hannah Lim', 'hannah.lim@school.edu', '+63 917 204 5518', 'Student', 'BS Biology', 'Active', '77 Molave St., San Juan'),
            ('MEM-2026-009', 'Daniel Aquino', 'daniel.aquino@school.edu', '+63 928 450 1192', 'Staff', 'Registrar Office', 'Active', '18 Sampaguita St., Mandaluyong'),
            ('MEM-2026-010', 'Trisha Morales', 'trisha.morales@school.edu', '+63 916 832 6401', 'Student', 'BS Psychology', 'Suspended', '64 Yakal St., Taguig City'),
        ]
        members = {}
        for mid, name, email, phone, mtype, dept, status, addr in members_data:
            member, _ = Member.objects.get_or_create(
                member_id=mid,
                defaults={
                    'full_name': name,
                    'email': email,
                    'phone': phone,
                    'member_type': mtype,
                    'department': dept,
                    'status': status,
                    'address': addr,
                },
            )
            members[mid] = member

        # 6. Borrow Records (only seed if table is empty so reruns are idempotent)
        if BorrowRecord.objects.count() == 0:
            loans = [
                # Active overdue loans
                ('BK-2026-008', 'MEM-2026-001', today - timedelta(days=19), today - timedelta(days=5), None, 'Borrowed', '', Decimal('0.00'), False, 'Research paper reference'),
                ('BK-2026-002', 'MEM-2026-005', today - timedelta(days=16), today - timedelta(days=2), None, 'Borrowed', '', Decimal('0.00'), False, 'Capstone backend study'),
                # Active due soon loans
                ('BK-2026-001', 'MEM-2026-002', today - timedelta(days=12), today + timedelta(days=2), None, 'Borrowed', '', Decimal('0.00'), False, ''),
                ('BK-2026-008', 'MEM-2026-004', today - timedelta(days=13), today + timedelta(days=1), None, 'Borrowed', '', Decimal('0.00'), False, 'Literature review'),
                # Active healthy loans
                ('BK-2026-003', 'MEM-2026-007', today - timedelta(days=3), today + timedelta(days=11), None, 'Borrowed', '', Decimal('0.00'), False, 'Web Systems project'),
                ('BK-2026-010', 'MEM-2026-006', today - timedelta(days=1), today + timedelta(days=13), None, 'Borrowed', '', Decimal('0.00'), False, 'Lecture preparation'),
                ('BK-2026-012', 'MEM-2026-003', today, today + timedelta(days=14), None, 'Borrowed', '', Decimal('0.00'), False, 'Thesis advising'),
                # Returned loans (mix of on-time, late paid, late unpaid)
                ('BK-2026-005', 'MEM-2026-008', today - timedelta(days=18), today - timedelta(days=4), today - timedelta(days=5), 'Returned', 'Good', Decimal('0.00'), True, 'Returned on time'),
                ('BK-2026-009', 'MEM-2026-004', today - timedelta(days=17), today - timedelta(days=3), today - timedelta(days=3), 'Returned', 'Good', Decimal('0.00'), True, ''),
                ('BK-2026-013', 'MEM-2026-009', today - timedelta(days=20), today - timedelta(days=6), today - timedelta(days=2), 'Returned', 'Good', Decimal('20.00'), True, '4 days late - fine settled at desk'),
                ('BK-2026-014', 'MEM-2026-005', today - timedelta(days=22), today - timedelta(days=8), today - timedelta(days=1), 'Returned', 'Fair', Decimal('35.00'), False, '7 days late - fine pending'),
                ('BK-2026-004', 'MEM-2026-002', today - timedelta(days=10), today + timedelta(days=4), today, 'Returned', 'Good', Decimal('0.00'), True, 'Early return'),
            ]

            for bid, mid, bdate, ddate, rdate, status, cond, fine, paid, notes in loans:
                book = books[bid]
                member = members[mid]
                BorrowRecord.objects.create(
                    book=book,
                    member=member,
                    issued_by=librarian_user,
                    borrow_date=bdate,
                    due_date=ddate,
                    return_date=rdate,
                    status=status,
                    condition_on_return=cond,
                    fine_amount=fine,
                    fine_paid=paid,
                    notes=notes,
                )

            # Sync book available_copies accurately with active Borrowed records
            for book in Book.objects.all():
                active = book.borrow_records.filter(status='Borrowed').count()
                book.available_copies = max(book.total_copies - active, 0)
                book.save(update_fields=['available_copies'])

        # 7. Activity Log entries
        if ActivityLog.objects.count() == 0:
            entries = [
                ('BOOK_ADDED', 'Cataloged "Django for Professionals" (BK-2026-003) — 6 copies.'),
                ('MEMBER_ADDED', 'Registered member Jhon Lloyd Ramirez (MEM-2026-007).'),
                ('BORROWED', 'Issued "Django for Professionals" to Jhon Lloyd Ramirez.'),
                ('RETURNED', 'Returned "Atomic Habits" from Daniel Aquino [Good] (Fine: ₱20.00 - Paid).'),
                ('FINE_PAID', 'Collected ₱20.00 fine from Daniel Aquino.'),
                ('BORROWED', 'Issued "Research Design" to Dr. Rafael Bautista.'),
                ('RETURNED', 'Returned "Design Patterns" from Sofia Villanueva [Good].'),
            ]
            for action, desc in entries:
                ActivityLog.objects.create(actor=librarian_user, action_type=action, description=desc)

        self.stdout.write(self.style.SUCCESS('LibroFlow_WebSys demo data seeded successfully!'))
        self.stdout.write('  Admin login:     admin / admin123')
        self.stdout.write('  Librarian login: LIB-2026-001 / libroflow123')
