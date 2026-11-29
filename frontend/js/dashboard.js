/** Dashboard Page Logic */

document.addEventListener('DOMContentLoaded', async () => {
    if (!auth.requireAuth()) return;

    const tabText = document.getElementById('tabText');
    const tabDocument = document.getElementById('tabDocument');
    const textPane = document.getElementById('textPane');
    const documentPane = document.getElementById('documentPane');

    const requirementInput = document.getElementById('requirement');
    const currentCharsEl = document.getElementById('currentChars');
    const clearBtn = document.getElementById('clearBtn');
    const searchBtn = document.getElementById('searchBtn');
    const textForm = document.getElementById('textForm');

    const fileUpload = document.getElementById('fileUpload');
    const fileInput = document.getElementById('document');
    const fileSelected = document.getElementById('fileSelected');
    const fileNameEl = document.getElementById('fileName');
    const removeFileBtn = document.getElementById('removeFile');
    const uploadBtn = document.getElementById('uploadBtn');
    const documentForm = document.getElementById('documentForm');

    const recentSearchesList = document.getElementById('recentSearchesList');
    const exportBtn = document.getElementById('exportBtn');
    const initialState = document.getElementById('initialState');
    const loadingState = document.getElementById('loadingState');
    const resultsContainer = document.getElementById('resultsContainer');

    let stepTimer = null;
    let lastResultData = null;

    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function switchTab(tabName) {
        const isText = tabName === 'text';

        tabText?.classList.toggle('active', isText);
        tabText?.setAttribute('aria-selected', String(isText));

        tabDocument?.classList.toggle('active', !isText);
        tabDocument?.setAttribute('aria-selected', String(!isText));

        textPane?.classList.toggle('active', isText);
        textPane?.classList.toggle('hidden', !isText);
        if (textPane) textPane.hidden = !isText;

        documentPane?.classList.toggle('active', !isText);
        documentPane?.classList.toggle('hidden', isText);
        if (documentPane) documentPane.hidden = isText;
    }

    tabText?.addEventListener('click', () => switchTab('text'));
    tabDocument?.addEventListener('click', () => switchTab('document'));

    // Character counter
    if (requirementInput && currentCharsEl) {
        const updateCount = () => {
            currentCharsEl.textContent = String(requirementInput.value.length);
        };
        requirementInput.addEventListener('input', updateCount);
        updateCount();
    }

    // Ctrl/Cmd + Enter shortcut inside textarea
    requirementInput?.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            textForm?.requestSubmit();
        }
    });

    // Clear button
    clearBtn?.addEventListener('click', () => {
        if (requirementInput) {
            requirementInput.value = '';
            requirementInput.dispatchEvent(new Event('input'));
            requirementInput.focus();
        }
    });

    // Example tags autofill
    document.querySelectorAll('.example-tag').forEach((tag) => {
        tag.addEventListener('click', () => {
            switchTab('text');
            if (requirementInput) {
                requirementInput.value = tag.dataset.example || tag.textContent.trim();
                requirementInput.dispatchEvent(new Event('input'));
                requirementInput.focus();
            }
        });
    });

    // File upload selection & drag-and-drop
    function handleFileSelection(file) {
        if (!file) return;
        if (file.size > CONFIG.MAX_FILE_SIZE) {
            showToast('File size exceeds 5MB limit', 'error');
            if (fileInput) fileInput.value = '';
            return;
        }
        if (fileNameEl) fileNameEl.textContent = file.name;
        fileSelected?.classList.remove('hidden');
    }

    fileUpload?.addEventListener('click', () => fileInput?.click());
    fileUpload?.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            fileInput?.click();
        }
    });

    fileInput?.addEventListener('change', () => {
        if (fileInput.files && fileInput.files[0]) {
            handleFileSelection(fileInput.files[0]);
        }
    });

    fileUpload?.addEventListener('dragover', (e) => {
        e.preventDefault();
        fileUpload.classList.add('drag-over');
    });

    fileUpload?.addEventListener('dragleave', () => {
        fileUpload.classList.remove('drag-over');
    });

    fileUpload?.addEventListener('drop', (e) => {
        e.preventDefault();
        fileUpload.classList.remove('drag-over');
        const droppedFile = e.dataTransfer?.files?.[0];
        if (droppedFile && fileInput) {
            const dt = new DataTransfer();
            dt.items.add(droppedFile);
            fileInput.files = dt.files;
            handleFileSelection(droppedFile);
        }
    });

    removeFileBtn?.addEventListener('click', () => {
        if (fileInput) fileInput.value = '';
        if (fileNameEl) fileNameEl.textContent = '';
        fileSelected?.classList.add('hidden');
    });

    function setActiveStep(stepNumber) {
        document.querySelectorAll('#loadingState .step').forEach((stepEl) => {
            const num = Number(stepEl.dataset.step);
            stepEl.classList.toggle('active', num <= stepNumber);
        });
    }

    function showLoading() {
        initialState?.classList.add('hidden');
        resultsContainer?.classList.add('hidden');
        loadingState?.classList.remove('hidden');
        if (exportBtn) exportBtn.disabled = true;

        let currentStep = 1;
        setActiveStep(currentStep);
        clearInterval(stepTimer);
        stepTimer = setInterval(() => {
            currentStep = currentStep < 4 ? currentStep + 1 : 4;
            setActiveStep(currentStep);
        }, 650);
    }

    function hideLoading() {
        clearInterval(stepTimer);
        loadingState?.classList.add('hidden');
    }

    function formatScoreClass(score) {
        const pct = score <= 1 ? score * 100 : score;
        if (pct >= 75) return 'high';
        if (pct >= 50) return 'medium';
        return 'low';
    }

    function formatScoreLabel(score) {
        if (typeof score !== 'number' || Number.isNaN(score)) return '';
        const pct = score <= 1 ? (score * 100).toFixed(1) : score.toFixed(1);
        return `${pct}% match`;
    }

    function renderRecommendations(data) {
        if (!resultsContainer) return;
        lastResultData = data;

        const items = Array.isArray(data)
            ? data
            : data?.recommendations || data?.results || data?.matches || [];

        const decision = data?.decision || data?.guardrail_decision || '';
        const extracted = data?.extracted_requirements || data?.requirements || [];

        let html = '';

        if (decision) {
            const normalizedDecision = String(decision).toLowerCase().replace(/\s+/g, '_');
            html += `
                <div class="recommendation-header" style="margin-bottom: 1.25rem;">
                    <span class="decision-badge ${escapeHtml(normalizedDecision)}">${escapeHtml(String(decision).replace(/_/g, ' '))}</span>
                    <span class="recommendation-meta">${items.length} standard${items.length === 1 ? '' : 's'} returned</span>
                </div>
            `;
        }

        if (Array.isArray(extracted) && extracted.length > 0) {
            html += `
                <div class="extracted-requirements" style="margin-top: 0; margin-bottom: 1.25rem;">
                    <h3>Extracted Requirements</h3>
                    <div class="extracted-list">
                        ${extracted.map((req) => {
                            const text = typeof req === 'string' ? req : (req.requirement || req.text || JSON.stringify(req));
                            const kws = Array.isArray(req?.keywords) ? req.keywords : [];
                            return `
                                <div class="extracted-item">
                                    <div>${escapeHtml(text)}</div>
                                    ${kws.length ? `<div class="keywords">${kws.map((k) => `<span class="keyword-tag">${escapeHtml(k)}</span>`).join('')}</div>` : ''}
                                </div>
                            `;
                        }).join('')}
                    </div>
                </div>
            `;
        }

        if (!items.length) {
            html += `
                <div class="recommendation-card">
                    <div class="recommendation-code">No Matching Standards Found</div>
                    <p class="recommendation-description" style="margin-bottom: 0;">Try adding more technical details such as material grade, dimensions, or intended application.</p>
                </div>
            `;
        } else {
            html += items.map((item) => {
                const code = item.is_code || item.code || item.standard_code || 'Standard';
                const title = item.title || item.name || item.standard_title || '';
                const status = String(item.status || 'active').toLowerCase();
                const category = item.category || '';
                const edition = item.edition || item.year || '';
                const score = item.similarity_score ?? item.score ?? item.confidence;
                const description = item.description || item.summary || '';
                const explanation = item.explanation || item.reason || item.rationale || '';
                const keywords = Array.isArray(item.technical_keywords)
                    ? item.technical_keywords
                    : (Array.isArray(item.keywords) ? item.keywords : []);
                const sourceUrl = item.source_url || item.url || '';

                return `
                    <article class="recommendation-card">
                        <div class="recommendation-header">
                            <div class="recommendation-title">
                                <div class="recommendation-code">${escapeHtml(code)}</div>
                                ${title ? `<div class="recommendation-name">${escapeHtml(title)}</div>` : ''}
                            </div>
                            <div class="recommendation-meta">
                                ${score !== undefined ? `<span class="similarity-score ${formatScoreClass(Number(score))}">${escapeHtml(formatScoreLabel(Number(score)))}</span>` : ''}
                                <span class="status-badge ${escapeHtml(status)}">${escapeHtml(status.replace(/_/g, ' '))}</span>
                            </div>
                        </div>

                        ${(category || edition) ? `
                            <div class="recommendation-meta" style="margin-bottom: 0.75rem;">
                                ${category ? `<span>Category: ${escapeHtml(category)}</span>` : ''}
                                ${edition ? `<span>Edition: ${escapeHtml(edition)}</span>` : ''}
                            </div>
                        ` : ''}

                        ${description ? `<p class="recommendation-description">${escapeHtml(description)}</p>` : ''}
                        ${explanation ? `<div class="recommendation-explanation"><strong>Why this matches:</strong> ${escapeHtml(explanation)}</div>` : ''}

                        ${keywords.length ? `
                            <div class="recommendation-keywords">
                                ${keywords.map((kw) => `<span class="keyword-tag">${escapeHtml(kw)}</span>`).join('')}
                            </div>
                        ` : ''}

                        ${sourceUrl ? `
                            <div class="recommendation-source">
                                <a href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener noreferrer">View Official Source</a>
                            </div>
                        ` : ''}
                    </article>
                `;
            }).join('');
        }

        resultsContainer.innerHTML = html;
        resultsContainer.classList.remove('hidden');
        if (exportBtn) exportBtn.disabled = false;
    }

    exportBtn?.addEventListener('click', () => {
        if (!lastResultData) return;
        const blob = new Blob([JSON.stringify(lastResultData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'is-recommendations.json';
        link.click();
        URL.revokeObjectURL(url);
    });

    async function loadRecentSearches() {
        if (!recentSearchesList || typeof api.getRecentHistory !== 'function') return;
        try {
            const data = await api.getRecentHistory(5);
            const entries = Array.isArray(data) ? data : (data?.items || data?.history || []);
            if (!entries.length) {
                recentSearchesList.innerHTML = '<div class="empty-recent"><p>No recent searches</p></div>';
                return;
            }

            recentSearchesList.innerHTML = entries.map((entry) => {
                const queryText = entry.query || entry.requirement || entry.filename || 'Search query';
                const createdAt = entry.created_at ? new Date(entry.created_at).toLocaleDateString() : '';
                return `
                    <div class="search-item" data-query="${escapeHtml(queryText)}">
                        <div class="search-item-info">
                            <div class="search-item-query">${escapeHtml(queryText)}</div>
                            ${createdAt ? `<div class="search-item-meta"><span>${escapeHtml(createdAt)}</span></div>` : ''}
                        </div>
                    </div>
                `;
            }).join('');

            recentSearchesList.querySelectorAll('.search-item').forEach((item) => {
                item.addEventListener('click', () => {
                    switchTab('text');
                    if (requirementInput) {
                        requirementInput.value = item.dataset.query || '';
                        requirementInput.dispatchEvent(new Event('input'));
                        requirementInput.focus();
                    }
                });
            });
        } catch (err) {
            // Keep empty state quiet if history endpoint isn't seeded yet
            console.warn('Recent history load skipped:', err.message);
        }
    }

    textForm?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const query = requirementInput?.value.trim();
        if (!query) return;

        if (searchBtn) searchBtn.disabled = true;
        showLoading();

        try {
            const data = await api.recommendFromText(query);
            hideLoading();
            renderRecommendations(data);
            loadRecentSearches();
        } catch (err) {
            hideLoading();
            initialState?.classList.remove('hidden');
            showToast(err.data?.detail || err.message || 'Failed to fetch recommendations', 'error');
        } finally {
            if (searchBtn) searchBtn.disabled = false;
        }
    });

    documentForm?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const file = fileInput?.files?.[0];
        if (!file) {
            showToast('Please select a PDF or DOCX file first', 'error');
            fileUpload?.focus();
            return;
        }

        if (uploadBtn) uploadBtn.disabled = true;
        showLoading();

        try {
            const data = await api.recommendFromDocument(file);
            hideLoading();
            renderRecommendations(data);
            loadRecentSearches();
        } catch (err) {
            hideLoading();
            initialState?.classList.remove('hidden');
            showToast(err.data?.detail || err.message || 'Document analysis failed', 'error');
        } finally {
            if (uploadBtn) uploadBtn.disabled = false;
        }
    });

    loadRecentSearches();
});
