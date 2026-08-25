// ========================================
// УПРАВЛЕНИЕ ТЁМНОЙ ТЕМОЙ
// ========================================

document.addEventListener('DOMContentLoaded', function() {
    const toggle = document.getElementById('themeToggle');
    const currentTheme = localStorage.getItem('theme') || 'light';

    if (currentTheme === 'dark') {
        document.body.classList.add('dark-mode');
    }

    if (toggle) {
        toggle.addEventListener('click', function() {
            document.body.classList.toggle('dark-mode');
            const theme = document.body.classList.contains('dark-mode') ? 'dark' : 'light';
            localStorage.setItem('theme', theme);
            window.location.reload();
        });
    }
});