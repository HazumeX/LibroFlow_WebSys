/* LIBRO FLOW WebSys — Interactive UI Helpers */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Mobile sidebar toggle
    const menuBtn = document.getElementById('mobileMenuBtn');
    const sidebar = document.getElementById('appSidebar');
    const backdrop = document.getElementById('sidebarBackdrop');

    const closeSidebar = () => {
        if (sidebar) sidebar.classList.remove('open');
        if (backdrop) backdrop.classList.remove('open');
    };

    if (menuBtn && sidebar && backdrop) {
        menuBtn.addEventListener('click', () => {
            sidebar.classList.toggle('open');
            backdrop.classList.toggle('open');
        });
        backdrop.addEventListener('click', closeSidebar);
    }

    // 2. Dismissible alert banners + auto-fade info/success alerts after 6s
    document.querySelectorAll('.alert-banner').forEach((banner) => {
        const closeBtn = banner.querySelector('.alert-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => banner.remove());
        }
        if (!banner.classList.contains('error')) {
            setTimeout(() => {
                banner.style.transition = 'opacity 0.4s ease';
                banner.style.opacity = '0';
                setTimeout(() => banner.remove(), 400);
            }, 6000);
        }
    });

    // 3. Generic modal open / close
    document.querySelectorAll('[data-modal-close]').forEach((btn) => {
        btn.addEventListener('click', () => {
            const modal = btn.closest('.modal-overlay');
            if (modal) modal.classList.remove('open');
        });
    });

    document.querySelectorAll('.modal-overlay').forEach((overlay) => {
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) overlay.classList.remove('open');
        });
    });

    // 4. Delete confirmation modal wiring
    const deleteModal = document.getElementById('deleteConfirmModal');
    const deleteForm = document.getElementById('deleteConfirmForm');
    const deleteTitle = document.getElementById('deleteConfirmTitle');
    const deleteMessage = document.getElementById('deleteConfirmMessage');

    if (deleteModal && deleteForm) {
        document.querySelectorAll('[data-delete-url]').forEach((btn) => {
            btn.addEventListener('click', () => {
                deleteForm.setAttribute('action', btn.getAttribute('data-delete-url'));
                if (deleteTitle) {
                    deleteTitle.textContent = btn.getAttribute('data-delete-title') || 'Confirm Deletion';
                }
                if (deleteMessage) {
                    deleteMessage.textContent =
                        btn.getAttribute('data-delete-message') ||
                        'Are you sure you want to permanently remove this record?';
                }
                deleteModal.classList.add('open');
            });
        });
    }

    // 5. Return book modal wiring
    const returnModal = document.getElementById('returnBookModal');
    const returnForm = document.getElementById('returnBookForm');
    const returnSummary = document.getElementById('returnBookSummary');
    const returnFineNotice = document.getElementById('returnFineNotice');
    const returnFineRow = document.getElementById('returnFinePaidRow');
    const returnNextInput = document.getElementById('returnNextInput');

    if (returnModal && returnForm) {
        document.querySelectorAll('[data-return-url]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const url = btn.getAttribute('data-return-url');
                const bookTitle = btn.getAttribute('data-book-title') || 'Book';
                const memberName = btn.getAttribute('data-member-name') || 'Member';
                const fineText = btn.getAttribute('data-fine-amount') || '0.00';
                const currency = btn.getAttribute('data-currency') || '₱';
                const nextUrl = btn.getAttribute('data-next-url') || '';

                returnForm.setAttribute('action', url);
                if (returnNextInput) returnNextInput.value = nextUrl;
                if (returnSummary) {
                    returnSummary.textContent = `Returning "${bookTitle}" borrowed by ${memberName}.`;
                }
                const numericFine = parseFloat(fineText) || 0;
                if (returnFineNotice && returnFineRow) {
                    if (numericFine > 0) {
                        returnFineNotice.style.display = 'block';
                        returnFineNotice.textContent = `Overdue fine calculated: ${currency}${numericFine.toFixed(2)}`;
                        returnFineRow.style.display = 'flex';
                    } else {
                        returnFineNotice.style.display = 'none';
                        returnFineRow.style.display = 'none';
                    }
                }
                returnModal.classList.add('open');
            });
        });
    }
});
