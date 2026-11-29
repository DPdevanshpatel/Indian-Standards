/** Frontend Configuration */

// API Configuration - Update this for production
const CONFIG = {
    // Development
    API_BASE_URL: 'http://localhost:8000/api/v1',

    // Production - Update with your Render URL
    // API_BASE_URL: 'https://your-backend.onrender.com/api/v1',

    // App Settings
    APP_NAME: 'IS Recommendation Engine',
    APP_VERSION: '1.0.0',

    // File Upload Limits
    MAX_FILE_SIZE: 5 * 1024 * 1024, // 5MB
    ALLOWED_FILE_TYPES: ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'],

    // UI Settings
    TOAST_DURATION: 5000,
    DEBOUNCE_DELAY: 300,

    // Pagination
    DEFAULT_PAGE_SIZE: 20,
};

// Export for use in other modules
window.CONFIG = CONFIG;