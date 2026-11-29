/** Authentication Module */

class AuthManager {
    constructor() {
        this.user = null;
        this.init();
    }

    init() {
        const storedUser = localStorage.getItem('user');
        const storedToken = localStorage.getItem('accessToken');
        if (storedUser && storedToken) {
            this.user = JSON.parse(storedUser);
            api.setToken(storedToken);
        }
        this.updateUI();
    }

    setUser(user) {
        this.user = user;
        localStorage.setItem('user', JSON.stringify(user));
        this.updateUI();
    }

    clearUser() {
        this.user = null;
        localStorage.removeItem('user');
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        api.clearToken();
        this.updateUI();
    }

    isAuthenticated() {
        return !!this.user && !!api.token;
    }

    isAdmin() {
        return this.user?.role === 'admin';
    }

    updateUI() {
        const userNameEl = document.getElementById('userName');
        const userDisplayNameEl = document.getElementById('userDisplayName');
        const userInitialEl = document.getElementById('userInitial');
        const dropdownNameEl = document.getElementById('dropdownUserName');
        const dropdownEmailEl = document.getElementById('dropdownUserEmail');
        const userAvatarBtn = document.getElementById('userAvatar');
        const userDropdownEl = document.getElementById('userDropdown');
        const adminLink = document.getElementById('adminLink');
        const logoutBtn = document.getElementById('logoutBtn');

        if (this.isAuthenticated()) {
            const displayName = this.user.full_name || this.user.email || 'User';
            const initialSource = (this.user.full_name || this.user.email || 'U').trim();
            const initial = initialSource ? initialSource[0].toUpperCase() : 'U';

            if (userNameEl) userNameEl.textContent = this.user.email;
            if (userDisplayNameEl) userDisplayNameEl.textContent = displayName;
            if (userInitialEl) userInitialEl.textContent = initial;
            if (dropdownNameEl) dropdownNameEl.textContent = displayName;
            if (dropdownEmailEl) dropdownEmailEl.textContent = this.user.email || '';
            if (adminLink) adminLink.style.display = this.isAdmin() ? 'block' : 'none';
        } else {
            if (userNameEl) userNameEl.textContent = '';
            if (userDisplayNameEl) userDisplayNameEl.textContent = '';
            if (userInitialEl) userInitialEl.textContent = '';
            if (dropdownNameEl) dropdownNameEl.textContent = '';
            if (dropdownEmailEl) dropdownEmailEl.textContent = '';
            if (adminLink) adminLink.style.display = 'none';
        }

        if (userAvatarBtn && userDropdownEl && !userAvatarBtn.dataset.bound) {
            userAvatarBtn.dataset.bound = 'true';
            userAvatarBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                userDropdownEl.classList.toggle('hidden');
            });
            document.addEventListener('click', (e) => {
                if (!userDropdownEl.contains(e.target) && !userAvatarBtn.contains(e.target)) {
                    userDropdownEl.classList.add('hidden');
                }
            });
        }

        if (logoutBtn && !logoutBtn.dataset.bound) {
            logoutBtn.dataset.bound = 'true';
            logoutBtn.addEventListener('click', () => this.logout());
        }
    }

    async logout() {
        this.clearUser();
        window.location.href = 'index.html';
    }

    requireAuth() {
        if (!this.isAuthenticated()) {
            window.location.href = 'index.html';
            return false;
        }
        return true;
    }

    requireAdmin() {
        if (!this.requireAuth()) return false;
        if (!this.isAdmin()) {
            showToast('Administrator access required', 'error');
            window.location.href = 'dashboard.html';
            return false;
        }
        return true;
    }
}

window.auth = new AuthManager();

// Toast notification system
function showToast(message, type = 'info', duration = CONFIG.TOAST_DURATION) {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

window.showToast = showToast;