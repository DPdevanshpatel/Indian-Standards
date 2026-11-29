/** Login Page Logic */

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('loginForm');
    const errorMessage = document.getElementById('errorMessage');
    const submitBtn = form.querySelector('button[type="submit"]');

    if (auth.isAuthenticated()) {
        window.location.href = 'dashboard.html';
        return;
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        errorMessage.classList.add('hidden');
        errorMessage.textContent = '';

        const email = form.email.value.trim();
        const password = form.password.value;

        if (!email || !password) {
            showError('Please enter both email and password');
            return;
        }

        setLoading(submitBtn, true);

        try {
            await api.login(email, password);
            const userData = await api.getCurrentUser();
            auth.setUser(userData);
            window.location.href = 'dashboard.html';
        } catch (error) {
            console.error('Login failed:', error);
            showError(error.data?.detail || error.message || 'Login failed. Please check your credentials.');
        } finally {
            setLoading(submitBtn, false);
        }
    });

    function showError(message) {
        errorMessage.textContent = message;
        errorMessage.classList.remove('hidden');
    }

    function setLoading(btn, loading) {
        const btnText = btn.querySelector('.btn-text');
        const btnLoading = btn.querySelector('.btn-loading');
        if (loading) {
            btn.disabled = true;
            if (btnText) btnText.classList.add('hidden');
            if (btnLoading) btnLoading.classList.remove('hidden');
        } else {
            btn.disabled = false;
            if (btnText) btnText.classList.remove('hidden');
            if (btnLoading) btnLoading.classList.add('hidden');
        }
    }
});