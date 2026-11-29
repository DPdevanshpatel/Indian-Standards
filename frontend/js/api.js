/** API Client Module */

class ApiClient {
    constructor() {
        this.baseUrl = CONFIG.API_BASE_URL;
        this.token = null;
    }

    setToken(token) {
        this.token = token;
    }

    clearToken() {
        this.token = null;
    }

    getHeaders(includeAuth = true, isMultipart = false) {
        const headers = {};
        if (!isMultipart) {
            headers['Content-Type'] = 'application/json';
        }
        if (includeAuth && this.token) {
            headers['Authorization'] = `Bearer ${this.token}`;
        }
        return headers;
    }

    async parseResponse(response) {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            const error = new Error(data.detail || data.message || `HTTP ${response.status}`);
            error.status = response.status;
            error.data = data;
            throw error;
        }
        return data;
    }

    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        const isMultipart = options.body instanceof FormData;
        const baseHeaders = this.getHeaders(options.auth !== false, isMultipart);
        const config = {
            method: options.method || 'GET',
            ...options,
            headers: {
                ...baseHeaders,
                ...(options.headers || {}),
            },
        };

        if (isMultipart && config.headers['Content-Type']) {
            delete config.headers['Content-Type'];
        }

        if (config.body && typeof config.body === 'object' && !isMultipart) {
            config.body = JSON.stringify(config.body);
        }

        try {
            let response = await fetch(url, config);

            // Handle token refresh on 401
            if (response.status === 401 && this.token && !options._retry) {
                const refreshed = await this.refreshToken();
                if (refreshed) {
                    const retryHeaders = this.getHeaders(true, isMultipart);
                    config.headers = {
                        ...retryHeaders,
                        ...(options.headers || {}),
                    };
                    if (isMultipart && config.headers['Content-Type']) {
                        delete config.headers['Content-Type'];
                    }
                    response = await fetch(url, config);
                } else {
                    this.handleAuthError();
                    throw new Error('Authentication expired');
                }
            }

            return await this.parseResponse(response);
        } catch (error) {
            if (error.status || error.message === 'Authentication expired') throw error;
            throw new Error('Network error. Please check your connection.');
        }
    }

    async refreshToken() {
        const refreshToken = localStorage.getItem('refreshToken');
        if (!refreshToken) return false;

        try {
            const response = await fetch(`${this.baseUrl}/auth/refresh`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh_token: refreshToken }),
            });

            if (response.ok) {
                const data = await response.json();
                this.setToken(data.access_token);
                localStorage.setItem('accessToken', data.access_token);
                if (data.refresh_token) {
                    localStorage.setItem('refreshToken', data.refresh_token);
                }
                return true;
            }
        } catch (e) {
            console.error('Token refresh failed:', e);
        }
        return false;
    }

    handleAuthError() {
        this.clearToken();
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
        localStorage.removeItem('user');
        window.location.href = 'index.html';
    }

    // Auth endpoints
    async login(email, password) {
        const data = await this.request('/auth/login', {
            method: 'POST',
            body: { email, password },
            auth: false,
        });
        this.setToken(data.access_token);
        localStorage.setItem('accessToken', data.access_token);
        if (data.refresh_token) {
            localStorage.setItem('refreshToken', data.refresh_token);
        }
        return data;
    }

    async register(email, password, fullName) {
        return this.request('/auth/register', {
            method: 'POST',
            body: { email, password, full_name: fullName },
            auth: false,
        });
    }

    async getCurrentUser() {
        return this.request('/auth/me');
    }

    // Recommendation endpoints
    async recommendFromText(requirement) {
        return this.request('/recommendations/text', {
            method: 'POST',
            body: { requirement },
        });
    }

    async recommendFromDocument(file) {
        const formData = new FormData();
        formData.append('file', file);
        return this.request('/recommendations/document', {
            method: 'POST',
            body: formData,
        });
    }

    async getHistory(page = 1, pageSize = 20) {
        return this.request(`/recommendations/history?page=${page}&page_size=${pageSize}`);
    }

    async getRecentHistory(limit = 10) {
        return this.request(`/recommendations/history/recent?limit=${limit}`);
    }

    // Standards endpoints
    async getStandards(params = {}) {
        const query = new URLSearchParams(params).toString();
        return this.request(`/standards?${query}`);
    }

    async getStandard(id) {
        return this.request(`/standards/${id}`);
    }

    // Admin endpoints
    async createStandard(data) {
        return this.request('/admin/standards', {
            method: 'POST',
            body: data,
        });
    }

    async updateStandard(id, data) {
        return this.request(`/admin/standards/${id}`, {
            method: 'PUT',
            body: data,
        });
    }

    async deleteStandard(id) {
        return this.request(`/admin/standards/${id}`, {
            method: 'DELETE',
        });
    }

    async getMetrics() {
        return this.request('/admin/metrics');
    }
}

window.api = new ApiClient();