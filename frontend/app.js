/* ============================================
   Code du Travail — Assistant Juridique IA
   Application Logic (Vanilla JS)
   ============================================ */

(function () {
  'use strict';

  // ── DOM References ──────────────────────────

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => document.querySelectorAll(sel);

  const dom = {
    searchInput:     $('#search-input'),
    searchButton:    $('#search-button'),
    searchBar:       $('#search-bar'),
    results:         $('#results'),
    loader:          $('#loader'),
    questionDisplay: $('#question-display'),
    questionText:    $('#question-text'),
    responseCard:    $('#response-card'),
    responseBody:    $('#response-body'),
    responseCursor:  $('#response-cursor'),
    sourcesSection:  $('#sources-section'),
    sourcesGrid:     $('#sources-grid'),
    themeToggle:     $('#theme-toggle'),
    themeIcon:       $('#theme-icon'),
    suggestions:     $$('.suggestion-pill'),
    navbar:          $('#navbar'),
  };


  // ── State ───────────────────────────────────

  let isLoading = false;


  // ── Theme Management ────────────────────────

  function initTheme() {
    const saved = localStorage.getItem('theme') || 'dark';
    applyTheme(saved);
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    dom.themeIcon.textContent = theme === 'dark' ? '☀️' : '🌙';
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    localStorage.setItem('theme', next);
    applyTheme(next);
  }


  // ── Navbar Scroll Effect ────────────────────

  function initScrollWatcher() {
    let ticking = false;
    window.addEventListener('scroll', () => {
      if (!ticking) {
        requestAnimationFrame(() => {
          dom.navbar.classList.toggle('scrolled', window.scrollY > 40);
          ticking = false;
        });
        ticking = true;
      }
    }, { passive: true });
  }


  // ── Search ──────────────────────────────────

  async function handleSearch() {
    const question = dom.searchInput.value.trim();
    if (!question || isLoading) return;

    isLoading = true;
    setSearchEnabled(false);
    showLoader(question);

    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || `Erreur serveur (${response.status})`);
      }

      const data = await response.json();
      hideLoader();
      showQuestionDisplay(question);
      await displayResponse(data.answer);
      displaySources(data.sources);
    } catch (error) {
      hideLoader();
      showQuestionDisplay(question);
      displayError(error.message);
    } finally {
      isLoading = false;
      setSearchEnabled(true);
      dom.searchInput.focus();
    }
  }

  function setSearchEnabled(enabled) {
    dom.searchButton.disabled = !enabled;
    dom.searchInput.disabled = !enabled;
  }


  // ── UI State Helpers ────────────────────────

  function showLoader(question) {
    dom.results.hidden = false;
    dom.loader.hidden = false;
    dom.questionDisplay.hidden = true;
    dom.responseCard.hidden = true;
    dom.sourcesSection.hidden = true;

    // Smooth scroll to results
    setTimeout(() => {
      dom.results.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
  }

  function hideLoader() {
    dom.loader.hidden = true;
  }

  function showQuestionDisplay(question) {
    dom.questionDisplay.hidden = false;
    dom.questionText.textContent = question;
  }


  // ── Response Display ────────────────────────

  async function displayResponse(text) {
    dom.responseCard.hidden = false;
    dom.responseBody.textContent = '';
    dom.responseCursor.style.display = 'inline-block';

    // Typing effect — batch characters for smooth rendering
    const batchSize = 2;
    const delay = 12;

    for (let i = 0; i < text.length; i += batchSize) {
      const chunk = text.substring(i, Math.min(i + batchSize, text.length));
      dom.responseBody.textContent += chunk;
      await sleep(delay);
    }

    dom.responseCursor.style.display = 'none';

    // Post-process: highlight article references
    highlightArticleRefs();
  }

  function highlightArticleRefs() {
    let html = escapeHtml(dom.responseBody.textContent);
    // Match article references like L3121-27, R1234-5, D1234-5
    html = html.replace(
      /([LRD]\d{3,4}-\d+(?:-\d+)?)/g,
      '<mark class="article-ref">$1</mark>'
    );
    dom.responseBody.innerHTML = html;
  }

  function displayError(message) {
    dom.responseCard.hidden = false;
    dom.responseBody.innerHTML = '';

    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';

    const icon = document.createElement('span');
    icon.className = 'error-icon';
    icon.textContent = '⚠️';

    const msg = document.createElement('p');
    msg.textContent = message;

    const hint = document.createElement('p');
    hint.textContent = 'Veuillez réessayer ou reformuler votre question.';

    errorDiv.append(icon, msg, hint);
    dom.responseBody.appendChild(errorDiv);
  }


  // ── Sources Display ─────────────────────────

  function displaySources(sources) {
    if (!sources || sources.length === 0) return;

    dom.sourcesSection.hidden = false;
    dom.sourcesGrid.innerHTML = '';

    sources.forEach((source, index) => {
      const card = createSourceCard(source);
      card.style.animationDelay = `${0.3 + index * 0.1}s`;
      dom.sourcesGrid.appendChild(card);
    });
  }

  function createSourceCard(source) {
    const meta = source.metadata || {};
    const isVigueur = meta.status === 'VIGUEUR';
    const docText = source.document || '';

    const card = document.createElement('div');
    card.className = 'source-card';

    // Header
    const header = document.createElement('div');
    header.className = 'source-header';

    const number = document.createElement('span');
    number.className = 'source-number';
    number.textContent = `Art. ${meta.number || '—'}`;

    const status = document.createElement('span');
    status.className = `source-status ${isVigueur ? 'status-active' : 'status-other'}`;
    status.textContent = isVigueur ? 'En vigueur' : (meta.status || '—');

    header.append(number, status);

    // Title
    const title = document.createElement('p');
    title.className = 'source-title';
    title.textContent = meta.title || '';

    // Excerpt
    const excerpt = document.createElement('p');
    excerpt.className = 'source-excerpt';
    const maxLen = 200;
    excerpt.textContent = docText.length > maxLen
      ? `« ${docText.substring(0, maxLen)}… »`
      : `« ${docText} »`;

    // Expand button
    const expandBtn = document.createElement('button');
    expandBtn.className = 'source-expand';
    expandBtn.innerHTML = '<span class="expand-text">Voir plus</span> <span class="expand-icon">↓</span>';
    expandBtn.addEventListener('click', () => {
      const isExpanded = card.classList.toggle('expanded');
      expandBtn.querySelector('.expand-text').textContent = isExpanded ? 'Voir moins' : 'Voir plus';
    });

    // Full text (hidden by default)
    const fullTextDiv = document.createElement('div');
    fullTextDiv.className = 'source-full-text';
    fullTextDiv.textContent = meta.text || docText;

    card.append(header, title, excerpt, expandBtn, fullTextDiv);

    return card;
  }


  // ── Utilities ───────────────────────────────

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }


  // ── Event Listeners ─────────────────────────

  function initEventListeners() {
    // Search
    dom.searchButton.addEventListener('click', handleSearch);
    dom.searchInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSearch();
      }
    });

    // Theme
    dom.themeToggle.addEventListener('click', toggleTheme);

    // Suggestion pills
    dom.suggestions.forEach((pill) => {
      pill.addEventListener('click', () => {
        dom.searchInput.value = pill.dataset.question;
        dom.searchInput.focus();
        handleSearch();
      });
    });
  }


  // ── Init ────────────────────────────────────

  function init() {
    initTheme();
    initScrollWatcher();
    initEventListeners();
    dom.searchInput.focus();
  }

  // Run when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
