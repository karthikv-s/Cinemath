document.addEventListener('DOMContentLoaded', () => {
  // Elements
  const tabHome = document.getElementById('tabHome');
  const tabReviews = document.getElementById('tabReviews');
  const tabRecs = document.getElementById('tabRecs');
  const tabCommunity = document.getElementById('tabCommunity');

  const viewHome = document.getElementById('viewHome');
  const viewReviews = document.getElementById('viewReviews');
  const viewRecs = document.getElementById('viewRecs');
  const viewCommunity = document.getElementById('viewCommunity');
  const viewProfile = document.getElementById('viewProfile');

  const btnProfileNav = document.getElementById('btnProfileNav');
  const navAvatarWrap = document.getElementById('navAvatarWrap');
  const navProfileName = document.getElementById('navProfileName');
  const themeToggleBtn = document.getElementById('themeToggleBtn');
  const btnNotifNav = document.getElementById('btnNotifNav');
  const notifBadge = document.getElementById('notifBadge');
  const inboxModal = document.getElementById('inboxModal');
  const closeInboxModal = document.getElementById('closeInboxModal');
  const inboxConversationsList = document.getElementById('inboxConversationsList');
  let notifPollTimer = null;
  let lastKnownUnread = null;
  let cachedConversations = [];
  const btnEnablePush = document.getElementById('btnEnablePush');
  let swRegistration = null;

  function isRunningInApk() {
    const cap = window.Capacitor;
    const isCapNative = !!(cap && (typeof cap.isNativePlatform !== 'function' || cap.isNativePlatform()));
    const isAndroidWebView = /Android/i.test(navigator.userAgent) && /\bwv\b/i.test(navigator.userAgent);
    return isCapNative || isAndroidWebView;
  }

  if (isRunningInApk()) {
    document.querySelectorAll('.apk-download-only').forEach(el => {
      el.style.display = 'none';
    });
  }

  function syncThemeUI() {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    if (themeToggleBtn) {
      themeToggleBtn.textContent = isDark ? '☀️' : '🌙';
      themeToggleBtn.title = isDark ? 'Switch to light theme' : 'Switch to dark theme';
    }
  }
  syncThemeUI();

  if (themeToggleBtn) {
    themeToggleBtn.addEventListener('click', () => {
      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      if (isDark) {
        document.documentElement.removeAttribute('data-theme');
        localStorage.setItem('cinematch_theme', 'light');
      } else {
        document.documentElement.setAttribute('data-theme', 'dark');
        localStorage.setItem('cinematch_theme', 'dark');
      }
      syncThemeUI();
    });
  }

  const searchInput = document.getElementById('searchInput');
  const searchBtn = document.getElementById('searchBtn');
  const movieGrid = document.getElementById('movieGrid');
  const resultsSection = document.getElementById('resultsSection');
  const userReviewsGrid = document.getElementById('userReviewsGrid');
  const userRecsGrid = document.getElementById('userRecsGrid');
  const filmsLoggedCount = document.getElementById('filmsLoggedCount');
  const filterChipsContainer = document.getElementById('filterChipsContainer');

  // Modal Elements
  const movieModal = document.getElementById('movieModal');
  const closeModalBtn = document.getElementById('closeModal');
  const modalPoster = document.getElementById('modalPoster');
  const modalTitle = document.getElementById('modalTitle');
  const modalGenre = document.getElementById('modalGenre');
  const modalSynopsis = document.getElementById('modalSynopsis');

  const reviewText = document.getElementById('reviewText');
  const analyzeBtn = document.getElementById('analyzeReviewBtn');
  const sentimentResult = document.getElementById('sentimentResult');
  const sentimentLabel = document.getElementById('sentimentLabel');
  const sentimentTags = document.getElementById('sentimentTags');
  const sentimentScoreBar = document.getElementById('sentimentScoreBar');
  const sentimentRecommendations = document.getElementById('sentimentRecommendations');
  const starRatingValue = document.getElementById('starRatingValue');

  // Auth Elements
  const loginModal = document.getElementById('loginModal');
  const closeLoginModal = document.getElementById('closeLoginModal');
  const btnLoginNav = document.getElementById('btnLoginNav');
  const loginError = document.getElementById('loginError');

  const authViewMain = document.getElementById('authViewMain');
  const authViewForgot = document.getElementById('authViewForgot');
  const authViewReset = document.getElementById('authViewReset');

  const authTitle = document.getElementById('authTitle');
  const emailInput = document.getElementById('emailInput');
  const usernameInput = document.getElementById('usernameInput');
  const passwordInput = document.getElementById('passwordInput');
  const submitAuthBtn = document.getElementById('submitAuthBtn');
  const authToggleText = document.getElementById('authToggleText');
  const linkToggleAuth = document.getElementById('linkToggleAuth');
  const linkForgotPassword = document.getElementById('linkForgotPassword');

  const forgotEmailInput = document.getElementById('forgotEmailInput');
  const submitForgotBtn = document.getElementById('submitForgotBtn');
  const linkBackToLogin = document.getElementById('linkBackToLogin');

  const resetCodeInput = document.getElementById('resetCodeInput');
  const newPasswordInput = document.getElementById('newPasswordInput');
  const submitResetBtn = document.getElementById('submitResetBtn');

  // State
  let currentUser = localStorage.getItem('currentUser') || null;
  let currentMovieId = null;
  let currentMovieLanguage = '';
  let currentMovieYear = '';
  let currentRating = 0;
  let allReviewsCache = [];
  let currentFilter = 'all';
  let isRegistering = false;
  let resetEmailTarget = '';
  let profileData = {
    username: currentUser || '',
    email: '',
    avatar_data: '',
    top_movies: [],
    top_series: [],
    top_directors: []
  };

  // Initialize Auth Button
  updateAuthNavButton();

  // Color palettes for Criterion book-jacket artistic covers
  const coverPalettes = [
    'linear-gradient(180deg, #57784d 0%, #3d5836 40%, #1e2c1e 100%)', // Forest green (Naran style)
    'linear-gradient(180deg, #d49886 0%, #b25841 40%, #592318 100%)', // Terracotta rose (Laila Majnu style)
    'linear-gradient(180deg, #bc863a 0%, #855319 45%, #2a1906 100%)', // Golden amber (Shawshank style)
    'linear-gradient(180deg, #6c819a 0%, #3d5068 45%, #182230 100%)', // Slate Indigo
    'linear-gradient(180deg, #9a6c81 0%, #683d50 45%, #301822 100%)', // Plum Wine
    'linear-gradient(180deg, #7a8264 0%, #4f573b 45%, #242918 100%)'  // Olive Moss
  ];

  function getCoverStyle(movie) {
    const title = (movie.title || '').toLowerCase();
    const lang = (movie.language || '').toLowerCase();

    if (title.includes('naran')) {
      return {
        bg: 'linear-gradient(180deg, #537549 0%, #3e5a37 35%, #1d2d1d 100%)',
        langTag: 'MALAYALAM',
        nativeHtml: '<div class="native-title">നരൻ</div><div class="cover-subtitle">NARAN</div>'
      };
    }
    if (title.includes('laila majnu')) {
      return {
        bg: 'linear-gradient(180deg, #d39785 0%, #b25841 40%, #562319 100%)',
        langTag: 'HINDI',
        nativeHtml: '<div class="cover-title">Laila<br>Majnu</div>'
      };
    }
    if (title.includes('shawshank')) {
      return {
        bg: 'linear-gradient(180deg, #bd8539 0%, #855319 45%, #2a1906 100%)',
        langTag: 'ENGLISH',
        nativeHtml: '<div class="cover-title">The Shawshank<br>Redemption</div>'
      };
    }

    // Dynamic gradient generation
    let hash = 0;
    for (let i = 0; i < title.length; i++) hash = title.charCodeAt(i) + ((hash << 5) - hash);
    const paletteIndex = Math.abs(hash) % coverPalettes.length;

    const langTag = (movie.language || movie.genre || 'FILM').toUpperCase();

    // Format multi-line title
    const words = movie.title.split(' ');
    let formattedTitle = movie.title;
    if (words.length >= 2 && words.length <= 4) {
      const mid = Math.ceil(words.length / 2);
      formattedTitle = words.slice(0, mid).join(' ') + '<br>' + words.slice(mid).join(' ');
    }

    return {
      bg: coverPalettes[paletteIndex],
      langTag: langTag,
      nativeHtml: `<div class="cover-title">${formattedTitle}</div>`
    };
  }

  // --- Render Film / Series Diary Cards ---
  let reviewsMediaMode = 'movies';
  const reviewsMediaToggle = document.getElementById('reviewsMediaToggle');
  if (reviewsMediaToggle) {
    reviewsMediaToggle.addEventListener('click', (e) => {
      const btn = e.target.closest('.mode-btn');
      if (!btn) return;
      reviewsMediaToggle.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      reviewsMediaMode = btn.getAttribute('data-media');
      const modeReviews = allReviewsCache.filter(r =>
        reviewsMediaMode === 'series' ? r.media_type === 'series' : r.media_type !== 'series'
      );
      renderFilterChips(modeReviews);
      renderDiaryCards(allReviewsCache);
    });
  }

  function renderDiaryCards(reviews) {
    userReviewsGrid.innerHTML = '';

    // Filter by Movies vs Web Series first
    let filtered = reviews.filter(r =>
      reviewsMediaMode === 'series' ? r.media_type === 'series' : r.media_type !== 'series'
    );

    if (currentFilter !== 'all') {
      filtered = filtered.filter(r => (r.language || 'English').toLowerCase() === currentFilter.toLowerCase());
    }

    // Update Counter
    const count = filtered.length;
    const noun = reviewsMediaMode === 'series' ? 'series' : (count === 1 ? 'film' : 'films');
    filmsLoggedCount.textContent = `${count} ${noun} logged`;

    if (filtered.length === 0) {
      userReviewsGrid.innerHTML = `<p style="color: var(--text-muted); grid-column: 1/-1; padding: 30px 0;">No ${reviewsMediaMode === 'series' ? 'web series' : 'movie'} reviews found in this category.</p>`;
      return;
    }

    filtered.forEach(movie => {
      const card = document.createElement('div');
      card.className = 'film-card';

      const coverInfo = getCoverStyle(movie);
      const rating = parseFloat(movie.rating) || 0;
      const year = movie.year || (movie.release_date ? movie.release_date.slice(0, 4) : '');
      const loggedDate = movie.logged_date || 'Sep 2026';
      const snippet = movie.review_text && movie.review_text.trim().length > 0 
        ? movie.review_text 
        : 'Your review text appears here.';

      let scopeBadgeHtml = '';
      if (movie.media_type === 'series') {
        if (movie.review_scope === 'episode' && movie.season_num && movie.episode_num) {
          const epPart = movie.episode_title ? ` · ${movie.episode_title}` : '';
          scopeBadgeHtml = `<span class="scope-badge">S${String(movie.season_num).padStart(2, '0')} E${String(movie.episode_num).padStart(2, '0')}${epPart}</span>`;
        } else if (movie.review_scope === 'season' && movie.season_num) {
          scopeBadgeHtml = `<span class="scope-badge">Season ${movie.season_num}</span>`;
        } else {
          scopeBadgeHtml = `<span class="scope-badge">Whole Series</span>`;
        }
      }

      // Generate 5-bar dash rating indicator
      let dashBarsHtml = '';
      for (let i = 1; i <= 5; i++) {
        if (rating >= i) {
          dashBarsHtml += '<span class="dash-segment filled"></span>';
        } else if (rating >= i - 0.5) {
          dashBarsHtml += '<span class="dash-segment half"></span>';
        } else {
          dashBarsHtml += '<span class="dash-segment"></span>';
        }
      }

      const rewatchBadgeHtml = movie.is_rewatch
        ? `<span class="rewatch-badge">🔄 ${movie.rewatch_label || 'Rewatch'}</span>`
        : '';

      card.innerHTML = `
        <div class="card-cover" style="background: ${coverInfo.bg};">
          ${movie.poster_url ? `<img class="cover-poster-img" src="${movie.poster_url}" alt="${movie.title}" onerror="this.style.display='none'">` : ''}
          <div class="cover-poster-overlay"></div>
          <div class="cover-lang-tag">${coverInfo.langTag}</div>
          <div class="cover-bottom">
            ${coverInfo.nativeHtml}
          </div>
        </div>
        <div class="card-details">
          <div class="card-title-row">
            <h3 class="card-film-title">${movie.title}</h3>
            <span class="card-year">${year}</span>
          </div>
          ${rewatchBadgeHtml}${scopeBadgeHtml}
          <div class="dash-rating-bar">
            ${dashBarsHtml}
          </div>
          <p class="card-review-snippet">${snippet}</p>
          <div class="card-dotted-divider">
            <div class="card-footer-row">
              <span class="card-logged-date">Logged ${loggedDate}</span>
              <span style="display:flex;align-items:center;gap:8px;">
                <span class="card-rating-number">${rating} / 5</span>
                ${movie.review_id ? `<button type="button" class="card-delete-btn" title="Delete review">Delete</button>` : ''}
              </span>
            </div>
          </div>
        </div>
      `;

      const delBtn = card.querySelector('.card-delete-btn');
      if (delBtn) {
        delBtn.addEventListener('click', async (e) => {
          e.stopPropagation();
          await deleteUserReview(movie.review_id);
        });
      }
      card.addEventListener('click', () => openModal(movie));
      userReviewsGrid.appendChild(card);
    });
  }

  // --- Dynamic Filter Chips Logic (supports all languages in diary) ---
  function renderFilterChips(reviews) {
    const langs = [];
    const seen = new Set();
    reviews.forEach(r => {
      const lang = (r.language || '').trim();
      if (lang && lang.toLowerCase() !== 'unknown' && !seen.has(lang.toLowerCase())) {
        seen.add(lang.toLowerCase());
        langs.push(lang);
      }
    });
    langs.sort((a, b) => a.localeCompare(b));

    if (currentFilter !== 'all' && !seen.has(currentFilter.toLowerCase())) {
      currentFilter = 'all';
    }

    filterChipsContainer.innerHTML = `<button class="chip ${currentFilter === 'all' ? 'active' : ''}" data-filter="all">All</button>` +
      langs.map(lang => {
        const key = lang.toLowerCase();
        return `<button class="chip ${currentFilter === key ? 'active' : ''}" data-filter="${key}">${lang}</button>`;
      }).join('');
  }

  filterChipsContainer.addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    filterChipsContainer.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
    chip.classList.add('active');
    currentFilter = chip.getAttribute('data-filter');
    renderDiaryCards(allReviewsCache);
  });

  // --- Fetch Reviews ---
  async function fetchUserReviews() {
    if (!currentUser) {
      userReviewsGrid.innerHTML = '<p style="color:var(--text-muted); grid-column: 1/-1;">Sign in to view your film diary.</p>';
      filmsLoggedCount.textContent = '0 films logged';
      renderFilterChips([]);
      return;
    }

    try {
      const res = await fetch(`/api/user/reviews?username=${encodeURIComponent(currentUser)}`);
      const data = await res.json();
      allReviewsCache = data.results || [];
      const modeReviews = allReviewsCache.filter(r =>
        reviewsMediaMode === 'series' ? r.media_type === 'series' : r.media_type !== 'series'
      );
      renderFilterChips(modeReviews);
      renderDiaryCards(allReviewsCache);
    } catch (err) {
      console.error(err);
      userReviewsGrid.innerHTML = '<p style="color: var(--accent-terracotta);">Unable to load review diary.</p>';
    }
  }

  // --- Tab Navigation ---
  function switchTab(activeTab, activeView) {
    [tabHome, tabReviews, tabRecs, tabCommunity, btnProfileNav].forEach(t => { if (t) t.classList.remove('active'); });
    [viewHome, viewReviews, viewRecs, viewCommunity, viewProfile].forEach(v => { if (v) v.style.display = 'none'; });
    if (activeTab) activeTab.classList.add('active');
    if (activeView) activeView.style.display = 'block';
  }

  tabHome.addEventListener('click', (e) => {
    e.preventDefault();
    switchTab(tabHome, viewHome);
    fetchHomeDiscoveries();
  });

  tabReviews.addEventListener('click', (e) => {
    e.preventDefault();
    switchTab(tabReviews, viewReviews);
    fetchUserReviews();
  });

  tabRecs.addEventListener('click', (e) => {
    e.preventDefault();
    switchTab(tabRecs, viewRecs);
    fetchRecommendations();
  });

  if (tabCommunity) {
    tabCommunity.addEventListener('click', (e) => {
      e.preventDefault();
      switchTab(tabCommunity, viewCommunity);
      loadMyConnections();
      loadCommunityUsers();
      loadFriendsFeed();
    });
  }

  document.getElementById('logoLink').addEventListener('click', (e) => {
    e.preventDefault();
    switchTab(tabHome, viewHome);
    fetchHomeDiscoveries();
  });

  // --- Home Discoveries & Search ---
  async function fetchHomeDiscoveries() {
    movieGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1; padding:20px 0;">✦ Loading featured discoveries…</p>';
    try {
      let results = [];
      if (currentUser) {
        // Try smart recommendations first
        const sr = await fetch(`/api/smart_recommend?username=${encodeURIComponent(currentUser)}&limit=12`);
        const sd = await sr.json();
        results = sd.results || [];
      }
      if (!results.length) {
        const res  = await fetch('/api/recommend');
        const data = await res.json();
        results = data.results || [];
      }
      renderGenericGrid(results, movieGrid);
    } catch (err) {
      console.error(err);
      movieGrid.innerHTML = '<p style="color:var(--accent-terracotta); grid-column:1/-1;">Unable to load featured discoveries.</p>';
    }
  }

  async function fetchRecommendations() {
    const recsGrid = document.getElementById('userRecsGrid');
    const seriesRecsGrid = document.getElementById('userSeriesRecsGrid');
    const profileBanner = document.getElementById('tasteProfileBanner');

    recsGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1; padding:20px 0;">✦ Curating movies from your directors, top picks &amp; reviews…</p>';
    if (seriesRecsGrid) {
      seriesRecsGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1; padding:20px 0;">✦ Curating web series tailored to your taste…</p>';
    }
    if (profileBanner) profileBanner.style.display = 'none';

    try {
      if (currentUser) {
        const res  = await fetch(`/api/smart_recommend?username=${encodeURIComponent(currentUser)}&limit=12`);
        const data = await res.json();

        const p = data.profile;
        if (profileBanner && p && (p.review_count > 0 || p.fav_movies_count > 0 || p.fav_series_count > 0 || (p.top_directors && p.top_directors.length > 0))) {
          const parts = [];
          if (p.review_count > 0) parts.push(`${p.review_count} review${p.review_count !== 1 ? 's' : ''}`);
          if (p.fav_movies_count > 0) parts.push(`${p.fav_movies_count} fav movie${p.fav_movies_count !== 1 ? 's' : ''}`);
          if (p.fav_series_count > 0) parts.push(`${p.fav_series_count} fav series`);
          if (p.top_directors && p.top_directors.length > 0) parts.push(`${p.top_directors.length} director${p.top_directors.length !== 1 ? 's' : ''}`);

          profileBanner.innerHTML = `
            <div class="profile-banner-inner">
              <span class="profile-icon">◈</span>
              <div class="profile-text">
                <strong>Your Taste Profile</strong>
                <span>Based on ${parts.join(' · ')}</span>
              </div>
              <div class="profile-genres">
                ${(p.top_genres || []).slice(0, 4).map(g => `<span class="genre-chip">${g}</span>`).join('')}
                ${(p.top_directors || []).slice(0, 2).map(d => `<span class="genre-chip">🎬 ${d}</span>`).join('')}
              </div>
            </div>
          `;
          profileBanner.style.display = 'block';
        }

        renderSmartRecsGrid(data.results || [], recsGrid, 'Log reviews or add Top 5 Movies/Directors in your Profile to unlock personalised movie picks!');
        if (seriesRecsGrid) {
          renderSmartRecsGrid(data.series_results || [], seriesRecsGrid, 'Add Top 5 Web Series in your Profile or log films to unlock personalised series picks!');
        }
      } else {
        const res  = await fetch('/api/recommend');
        const data = await res.json();
        renderSmartRecsGrid(data.results || [], recsGrid, 'Sign in to get personalised movie picks.');
        if (seriesRecsGrid) {
          renderSmartRecsGrid([], seriesRecsGrid, 'Sign in & add your Top 5 Web Series in Profile to get personalised series picks.');
        }
      }
    } catch (err) {
      console.error(err);
      recsGrid.innerHTML = '<p style="color:var(--accent-terracotta); grid-column:1/-1;">Unable to load recommendations.</p>';
    }
  }

  function renderSmartRecsGrid(movies, container, emptyMsg) {
    container.innerHTML = '';
    if (!movies || movies.length === 0) {
      container.innerHTML = `<p style="color:var(--text-muted); grid-column:1/-1;">${emptyMsg || 'No picks available yet.'}</p>`;
      return;
    }
    movies.forEach(movie => {
      const card = document.createElement('div');
      card.className = 'film-card rec-card';
      const coverInfo = getCoverStyle(movie);
      const year = movie.year || '';
      const imdbRating = movie.rating ? parseFloat(movie.rating).toFixed(1) : null;
      const matchPct   = movie.match_score ? Math.round(movie.match_score * 100) : null;

      card.innerHTML = `
        <div class="card-cover" style="background: ${coverInfo.bg};">
          ${movie.poster_url ? `<img class="cover-poster-img" src="${movie.poster_url}" alt="${movie.title}" onerror="this.style.display='none'">` : ''}
          <div class="cover-poster-overlay"></div>
          <div class="cover-lang-tag">${coverInfo.langTag}</div>
          ${imdbRating ? `<div class="imdb-badge">★ ${imdbRating}</div>` : ''}
          <div class="cover-bottom">
            ${coverInfo.nativeHtml}
          </div>
        </div>
        <div class="card-details">
          <div class="card-title-row">
            <h3 class="card-film-title">${movie.title}</h3>
            <span class="card-year">${year}</span>
          </div>
          <p class="card-review-snippet" style="font-style:normal; color:var(--text-muted);">
            ${movie.reason ? `<strong style="color:var(--accent-terracotta);">${movie.reason}</strong>` : (movie.synopsis ? movie.synopsis.slice(0, 80) + '…' : (movie.genre || 'Film'))}
          </p>
          ${matchPct ? `<div class="match-indicator"><span class="match-bar" style="width:${Math.min(matchPct,100)}%"></span><span class="match-label">${matchPct}% match</span></div>` : ''}
        </div>
      `;
      card.addEventListener('click', () => openModal(movie));
      container.appendChild(card);
    });
  }

  function renderGenericGrid(movies, container) {
    container.innerHTML = '';
    if (!movies || movies.length === 0) {
      container.innerHTML = '<p style="color: var(--text-muted); grid-column: 1/-1;">No films found.</p>';
      return;
    }

    movies.forEach(movie => {
      const card = document.createElement('div');
      card.className = 'film-card';
      const coverInfo = getCoverStyle(movie);
      const year = movie.year || (movie.release_date ? movie.release_date.slice(0, 4) : '');

      card.innerHTML = `
        <div class="card-cover" style="background: ${coverInfo.bg};">
          ${movie.poster_url ? `<img class="cover-poster-img" src="${movie.poster_url}" alt="${movie.title}" onerror="this.style.display='none'">` : ''}
          <div class="cover-poster-overlay"></div>
          <div class="cover-lang-tag">${coverInfo.langTag}</div>
          <div class="cover-bottom">
            ${coverInfo.nativeHtml}
          </div>
        </div>
        <div class="card-details">
          <div class="card-title-row">
            <h3 class="card-film-title">${movie.title}</h3>
            <span class="card-year">${year}</span>
          </div>
          <p class="card-review-snippet" style="font-style: normal; color: var(--text-muted);">
            ${movie.synopsis ? movie.synopsis.slice(0, 85) + '...' : (movie.genre || 'Film')}
          </p>
        </div>
      `;
      card.addEventListener('click', () => openModal(movie));
      container.appendChild(card);
    });
  }

  // Search logic (Movies vs Web Series)
  let searchMode = 'movies';
  const searchModeToggle = document.getElementById('searchModeToggle');

  if (searchModeToggle) {
    searchModeToggle.addEventListener('click', (e) => {
      const btn = e.target.closest('.mode-btn');
      if (!btn) return;
      const newMode = btn.getAttribute('data-mode');
      if (newMode === searchMode) return;

      searchModeToggle.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      searchMode = newMode;

      // Clear previous search query and cancel any in-flight search
      clearTimeout(liveSearchTimer);
      searchRequestSeq++;
      searchInput.value = '';

      if (searchMode === 'series') {
        searchInput.placeholder = 'Search a web series you love (e.g. Breaking Bad, Dark, Mirzapur)...';
        fetchSeriesDiscoveries();
      } else {
        searchInput.placeholder = 'Search a film you love (e.g. Naran, Shawshank, Inception)...';
        fetchHomeDiscoveries();
      }
    });
  }

  async function fetchSeriesDiscoveries() {
    movieGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1; padding:20px 0;">✦ Loading web series discoveries…</p>';
    try {
      let results = [];
      if (currentUser) {
        const sr = await fetch(`/api/smart_recommend?username=${encodeURIComponent(currentUser)}&limit=12`);
        const sd = await sr.json();
        results = sd.series_results || [];
      }
      if (!results.length) {
        const res = await fetch('/api/search/series?q=the');
        const data = await res.json();
        results = data.results || [];
      }
      renderGenericGrid(results, movieGrid);
    } catch (err) {
      console.error(err);
      movieGrid.innerHTML = '<p style="color:var(--accent-terracotta); grid-column:1/-1;">Unable to load web series.</p>';
    }
  }

  let liveSearchTimer = null;
  let searchRequestSeq = 0;

  function performSearch() {
    const q = searchInput.value.trim();
    if (q.length < 2) return;
    switchTab(tabHome, viewHome);
    const seq = ++searchRequestSeq;
    const endpoint = searchMode === 'series' ? '/api/search/series' : '/api/search';
    movieGrid.innerHTML = `<p style="color:var(--text-muted); grid-column:1/-1; padding:20px 0;">✦ Searching ${searchMode === 'series' ? 'web series' : 'movies'}…</p>`;
    fetch(`${endpoint}?q=${encodeURIComponent(q)}`)
      .then(res => res.json())
      .then(data => {
        if (seq !== searchRequestSeq) return; // Ignore stale response
        renderGenericGrid(data.results || [], movieGrid);
      })
      .catch(console.error);
  }

  searchBtn.addEventListener('click', performSearch);
  searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      clearTimeout(liveSearchTimer);
      performSearch();
    }
  });
  searchInput.addEventListener('input', () => {
    clearTimeout(liveSearchTimer);
    const q = searchInput.value.trim();
    if (q.length === 0) {
      searchRequestSeq++;
      if (searchMode === 'series') fetchSeriesDiscoveries();
      else fetchHomeDiscoveries();
      return;
    }
    if (q.length < 2) return;
    liveSearchTimer = setTimeout(performSearch, 260);
  });

  // --- Modal Logic (Movies & Web Series with Season/Episode Scope) ---
  const seriesMetaBar = document.getElementById('seriesMetaBar');
  const seriesScopeSection = document.getElementById('seriesScopeSection');
  const seriesScopePills = document.getElementById('seriesScopePills');
  const seriesScopeSelectors = document.getElementById('seriesScopeSelectors');
  const seriesSeasonSelect = document.getElementById('seriesSeasonSelect');
  const seriesEpisodeSelect = document.getElementById('seriesEpisodeSelect');

  let currentMediaType = 'movie';
  let currentReviewScope = 'whole';
  let currentSeriesTmdbId = null;
  let currentReviewId = null;
  let currentReleaseDate = '';
  let currentWatchCount = 1;
  let currentIsRewatch = false;

  const rewatchNotice = document.getElementById('rewatchNotice');
  const unreleasedNotice = document.getElementById('unreleasedNotice');
  const reviewFormInputs = document.getElementById('reviewFormInputs');
  const deleteReviewBtn = document.getElementById('deleteReviewBtn');

  async function deleteUserReview(reviewId, closeOnSuccess = false) {
    if (!reviewId || !currentUser) return;
    try {
      const res = await fetch(`/api/review/${reviewId}?username=${encodeURIComponent(currentUser)}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        showToast('Review deleted.');
        if (closeOnSuccess) movieModal.style.display = 'none';
        fetchUserReviews();
      } else {
        const d = await res.json().catch(() => ({}));
        showToast(d.error || 'Restart server (start.bat) and try again.');
      }
    } catch (err) {
      console.error(err);
      showToast('Failed to delete review.');
    }
  }

  if (deleteReviewBtn) {
    deleteReviewBtn.addEventListener('click', () => {
      deleteUserReview(currentReviewId, true);
    });
  }

  async function loadSeasonEpisodes(tvId, seasonNum, preselectEp = null) {
    if (!seriesEpisodeSelect) return;
    const selectedOpt = seriesSeasonSelect ? seriesSeasonSelect.options[seriesSeasonSelect.selectedIndex] : null;
    const fallbackEpCount = parseInt((selectedOpt && selectedOpt.getAttribute('data-epcount')) || '12', 10) || 12;

    seriesEpisodeSelect.innerHTML = '<option value="">Loading episodes…</option>';
    if (!tvId) {
      seriesEpisodeSelect.innerHTML = Array.from({ length: fallbackEpCount }, (_, idx) => `<option value="${idx + 1}" data-title="">Episode ${idx + 1}</option>`).join('');
      if (preselectEp) seriesEpisodeSelect.value = String(preselectEp);
      return;
    }
    try {
      const res = await fetch(`/api/series/season?id=${encodeURIComponent(tvId)}&season=${encodeURIComponent(seasonNum)}`);
      const data = await res.json();
      const eps = data.episodes || [];
      if (!eps.length) {
        seriesEpisodeSelect.innerHTML = Array.from({ length: fallbackEpCount }, (_, idx) => `<option value="${idx + 1}" data-title="">Episode ${idx + 1}</option>`).join('');
      } else {
        seriesEpisodeSelect.innerHTML = eps.map(ep =>
          `<option value="${ep.episode_number}" data-title="${(ep.name || '').replace(/"/g, '&quot;')}">E${String(ep.episode_number).padStart(2, '0')} — ${ep.name}</option>`
        ).join('');
      }
      if (preselectEp) seriesEpisodeSelect.value = String(preselectEp);
    } catch (err) {
      console.error(err);
      seriesEpisodeSelect.innerHTML = Array.from({ length: fallbackEpCount }, (_, idx) => `<option value="${idx + 1}" data-title="">Episode ${idx + 1}</option>`).join('');
    }
  }

  function setSeriesScope(scope) {
    currentReviewScope = scope;
    if (seriesScopePills) {
      seriesScopePills.querySelectorAll('.scope-pill').forEach(p => {
        p.classList.toggle('active', p.getAttribute('data-scope') === scope);
      });
    }
    if (seriesScopeSelectors) {
      seriesScopeSelectors.style.display = scope === 'whole' ? 'none' : 'flex';
    }
    if (seriesEpisodeSelect) {
      seriesEpisodeSelect.style.display = scope === 'episode' ? 'block' : 'none';
    }
    if (scope === 'episode' && seriesSeasonSelect && seriesSeasonSelect.value) {
      loadSeasonEpisodes(currentSeriesTmdbId, seriesSeasonSelect.value);
    }
  }

  if (seriesScopePills) {
    seriesScopePills.addEventListener('click', (e) => {
      const pill = e.target.closest('.scope-pill');
      if (!pill) return;
      setSeriesScope(pill.getAttribute('data-scope'));
    });
  }

  if (seriesSeasonSelect) {
    seriesSeasonSelect.addEventListener('change', () => {
      if (currentReviewScope === 'episode') {
        loadSeasonEpisodes(currentSeriesTmdbId, seriesSeasonSelect.value);
      }
    });
  }

  async function loadSeriesDetails(movie) {
    if (!seriesMetaBar) return;
    seriesMetaBar.style.display = 'inline-flex';
    seriesMetaBar.textContent = '✦ Loading seasons & episodes…';
    seriesSeasonSelect.innerHTML = '<option value="1">Season 1</option>';

    try {
      const params = new URLSearchParams({
        id: String(movie.id || movie.movie_id || ''),
        title: movie.title || movie.movie_title || '',
        year: currentMovieYear || ''
      });
      const res = await fetch(`/api/series/details?${params.toString()}`);
      if (!res.ok) {
        seriesMetaBar.textContent = 'Web Series';
        return;
      }
      const details = await res.json();
      currentSeriesTmdbId = details.tmdb_id;

      const sCount = details.number_of_seasons || 0;
      const eCount = details.number_of_episodes || 0;
      const statusPart = details.status ? ` • ${details.status}` : '';
      seriesMetaBar.textContent = `${sCount} Season${sCount === 1 ? '' : 's'} • ${eCount} Episode${eCount === 1 ? '' : 's'}${statusPart}`;

      if (details.overview && (!movie.synopsis || movie.synopsis === 'Logged in your film diary.')) {
        modalSynopsis.textContent = details.overview;
      }

      if (details.seasons && details.seasons.length) {
        seriesSeasonSelect.innerHTML = details.seasons.map(s =>
          `<option value="${s.season_number}" data-epcount="${s.episode_count}">Season ${s.season_number} (${s.episode_count} eps)</option>`
        ).join('');
        if (movie.season_num) {
          seriesSeasonSelect.value = String(movie.season_num);
        }
        if (currentReviewScope === 'episode') {
          loadSeasonEpisodes(currentSeriesTmdbId, seriesSeasonSelect.value, movie.episode_num || null);
        }
      }
    } catch (err) {
      console.error(err);
      seriesMetaBar.textContent = 'Web Series';
    }
  }

  function openModal(movie) {
    currentMovieId = movie.id || movie.movie_id;
    currentMovieLanguage = movie.language || '';
    currentMovieYear = movie.year || (movie.release_date ? movie.release_date.slice(0, 4) : '');
    currentReleaseDate = movie.release_date || '';
    currentMediaType = movie.media_type || (String(currentMovieId).startsWith('tv_') ? 'series' : 'movie');
    currentSeriesTmdbId = String(currentMovieId).startsWith('tv_') ? String(currentMovieId).replace('tv_', '') : null;

    modalTitle.textContent = movie.title || movie.movie_title;
    const metaParts = [movie.language, movie.genre, currentMovieYear].filter(Boolean);
    modalGenre.textContent = metaParts.join(' • ') || (currentMediaType === 'series' ? 'Web Series' : 'Film');
    modalSynopsis.textContent = movie.synopsis || movie.overview || "Logged in your diary.";
    
    // If movie has a poster image, use it, else fallback to a nice placeholder
    modalPoster.src = movie.poster_url || "https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=500";
    modalPoster.onerror = () => {
      modalPoster.src = "https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=500";
    };

    // Show or hide Series Info & Scope Picker
    if (currentMediaType === 'series') {
      if (seriesScopeSection) seriesScopeSection.style.display = 'block';
      setSeriesScope(movie.review_scope || 'whole');
      loadSeriesDetails(movie);
    } else {
      if (seriesMetaBar) seriesMetaBar.style.display = 'none';
      if (seriesScopeSection) seriesScopeSection.style.display = 'none';
      currentReviewScope = 'whole';
    }

    // Reset Review State — only pre-fill rating if opening an already-logged diary review
    const isLoggedReview = Boolean(movie.logged_date || movie.sentiment || movie.review_text !== undefined);
    currentReviewId = movie.review_id || null;
    reviewText.value = movie.review_text || '';
    currentRating = (isLoggedReview && movie.rating)
      ? Math.min(5, Math.max(0, parseFloat(movie.rating)))
      : 0;
    updateStars(currentRating);
    analyzeBtn.textContent = isLoggedReview ? 'Update Review' : 'Analyse & Log Review';
    if (deleteReviewBtn) deleteReviewBtn.style.display = currentReviewId ? 'inline-block' : 'none';
    sentimentResult.style.display = 'none';
    document.getElementById('modalSuggestions').style.display = 'none';

    const formatOrdinal = (n) => {
      const mod100 = n % 100;
      if (mod100 >= 11 && mod100 <= 13) return `${n}th`;
      return `${n}${ { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th' }`;
    };
    if (isLoggedReview) {
      currentWatchCount = movie.watch_count || 1;
      currentIsRewatch = Boolean(movie.is_rewatch || currentWatchCount >= 2);
      if (rewatchNotice) {
        if (currentIsRewatch) {
          rewatchNotice.textContent = `🔄 ${movie.rewatch_label || `Rewatch (${formatOrdinal(currentWatchCount)} Watch)`}`;
          rewatchNotice.style.display = 'block';
        } else {
          rewatchNotice.style.display = 'none';
        }
      }
    } else {
      const prevLogs = (allReviewsCache || []).filter(r => String(r.id) === String(currentMovieId));
      const nextWatch = prevLogs.length + 1;
      currentWatchCount = nextWatch;
      currentIsRewatch = nextWatch >= 2;
      if (rewatchNotice) {
        if (currentIsRewatch) {
          rewatchNotice.textContent = `🔄 Rewatch — You've logged this ${prevLogs.length} time${prevLogs.length > 1 ? 's' : ''} before (Logging ${formatOrdinal(nextWatch)} Watch)`;
          rewatchNotice.style.display = 'block';
        } else {
          rewatchNotice.style.display = 'none';
        }
      }
    }

    // Check if movie/series is unreleased
    const todayIso = new Date().toISOString().slice(0, 10);
    const todayYear = new Date().getFullYear();
    const isFutureDate = Boolean(currentReleaseDate && currentReleaseDate.length === 10 && currentReleaseDate > todayIso);
    const isFutureYear = Boolean(!currentReleaseDate && currentMovieYear && /^\d{4}$/.test(currentMovieYear) && parseInt(currentMovieYear, 10) > todayYear);
    const isUnreleased = !isLoggedReview && (isFutureDate || isFutureYear);

    if (unreleasedNotice && reviewFormInputs) {
      if (isUnreleased) {
        unreleasedNotice.textContent = `⏳ Upcoming Release (${currentReleaseDate || currentMovieYear}) — You can rate and review this once it releases!`;
        unreleasedNotice.style.display = 'block';
        reviewFormInputs.style.display = 'none';
      } else {
        unreleasedNotice.style.display = 'none';
        reviewFormInputs.style.display = 'block';
      }
    }

    if (movie.sentiment) {
      sentimentResult.style.display = 'block';
      sentimentLabel.textContent = (movie.sentiment || 'POSITIVE').toUpperCase();
      sentimentTags.textContent = movie.sentiment_score ? `${Math.round(movie.sentiment_score * 100)}% Match` : 'Logged Review';
      sentimentScoreBar.style.width = `${(movie.sentiment_score || 0.8) * 100}%`;
    }

    movieModal.style.display = 'flex';
  }

  closeModalBtn.addEventListener('click', () => movieModal.style.display = 'none');
  movieModal.querySelector('.modal-backdrop').addEventListener('click', () => movieModal.style.display = 'none');

  // --- Star Picker in Modal (supports half-stars: 0.5 to 5.0) ---
  const starRatingContainer = document.getElementById('starRating');
  const starEls = document.querySelectorAll('#starRating span');

  function getStarValueFromEvent(star, e) {
    const baseVal = parseInt(star.getAttribute('data-value'), 10);
    const rect = star.getBoundingClientRect();
    const isLeftHalf = (e.clientX - rect.left) < (rect.width / 2);
    return isLeftHalf ? baseVal - 0.5 : baseVal;
  }

  starEls.forEach(star => {
    star.addEventListener('mousemove', (e) => {
      updateStars(getStarValueFromEvent(star, e));
    });

    star.addEventListener('click', (e) => {
      currentRating = getStarValueFromEvent(star, e);
      updateStars(currentRating);
    });
  });

  if (starRatingContainer) {
    starRatingContainer.addEventListener('mouseleave', () => {
      updateStars(currentRating);
    });
  }

  function updateStars(rating) {
    starEls.forEach(s => {
      const val = parseInt(s.getAttribute('data-value'), 10);
      s.classList.remove('filled', 'half');
      s.style.color = '';
      if (rating >= val) {
        s.classList.add('filled');
      } else if (rating >= val - 0.5) {
        s.classList.add('half');
      }
    });
    starRatingValue.textContent = `${rating} / 5`;
  }

  // --- On-screen Toast Notification (replaces browser alert) ---
  function showToast(message) {
    let toast = document.getElementById('cinematchToast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'cinematchToast';
      toast.className = 'cinematch-toast';
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add('visible');
    clearTimeout(toast._hideTimer);
    toast._hideTimer = setTimeout(() => {
      toast.classList.remove('visible');
    }, 3200);
  }

  // --- Review Submission ---
  analyzeBtn.addEventListener('click', async () => {
    if (!currentUser) {
      resetAuthModal();
      loginError.textContent = 'Please sign in to log your review.';
      loginError.style.display = 'block';
      loginModal.style.display = 'flex';
      showToast('Please sign in to log your review.');
      return;
    }

    const text = reviewText.value.trim();
    if (!text && currentRating === 0) {
      showToast('Please provide a rating or write a few words.');
      return;
    }

    analyzeBtn.textContent = 'Analysing...';
    analyzeBtn.disabled = true;

    try {
      const selectedSeason = (currentMediaType === 'series' && currentReviewScope !== 'whole' && seriesSeasonSelect)
        ? parseInt(seriesSeasonSelect.value, 10)
        : null;
      const selectedEp = (currentMediaType === 'series' && currentReviewScope === 'episode' && seriesEpisodeSelect)
        ? parseInt(seriesEpisodeSelect.value, 10)
        : null;
      const selectedEpOpt = (selectedEp && seriesEpisodeSelect)
        ? seriesEpisodeSelect.options[seriesEpisodeSelect.selectedIndex]
        : null;
      const selectedEpTitle = selectedEpOpt ? (selectedEpOpt.getAttribute('data-title') || '') : '';

      const wasUpdating = Boolean(currentReviewId);
      const res = await fetch('/api/review', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          review_id: currentReviewId,
          review_text: text,
          movie_id: currentMovieId,
          rating: currentRating,
          username: currentUser,
          movie_title: modalTitle.textContent,
          poster_url: modalPoster.src,
          language: currentMovieLanguage || 'Unknown',
          year: currentMovieYear,
          release_date: currentReleaseDate,
          genre: (modalGenre ? modalGenre.textContent : ''),
          synopsis: (modalSynopsis ? modalSynopsis.textContent : ''),
          media_type: currentMediaType,
          review_scope: currentMediaType === 'series' ? currentReviewScope : 'whole',
          season_num: selectedSeason,
          episode_num: selectedEp,
          episode_title: selectedEpTitle
        })
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(data.error || 'Could not log review.');
        analyzeBtn.textContent = currentReviewId ? 'Update Review' : 'Analyse & Log Review';
        return;
      }
      if (data.review_id) currentReviewId = data.review_id;
      if (data.watch_count) currentWatchCount = data.watch_count;
      currentIsRewatch = Boolean(data.is_rewatch);
      if (rewatchNotice) {
        if (currentIsRewatch) {
          rewatchNotice.textContent = `🔄 ${data.rewatch_label || 'Rewatch'}`;
          rewatchNotice.style.display = 'block';
        } else {
          rewatchNotice.style.display = 'none';
        }
      }
      if (deleteReviewBtn) deleteReviewBtn.style.display = currentReviewId ? 'inline-block' : 'none';

      sentimentResult.style.display = 'block';
      sentimentLabel.textContent = `${data.sentiment.toUpperCase()}`;
      sentimentTags.textContent = data.tone_tags ? data.tone_tags.join(', ') : '';
      sentimentScoreBar.style.width = `${data.sentiment_score * 100}%`;
      sentimentRecommendations.textContent = wasUpdating
        ? (currentIsRewatch ? `Your ${data.rewatch_label.toLowerCase()} has been updated!` : 'Your review has been updated!')
        : (currentIsRewatch ? `🔄 Logged as ${data.rewatch_label}!` : 'Your review has been successfully logged to your diary!');

      // Render similar movie/series recommendations below the review
      const modalSuggestions = document.getElementById('modalSuggestions');
      const modalSuggestionsGrid = document.getElementById('modalSuggestionsGrid');
      if (modalSuggestions && modalSuggestionsGrid) {
        const recs = data.recommendations || [];
        if (recs.length > 0) {
          modalSuggestionsGrid.innerHTML = '';
          recs.forEach(rec => {
            const sCard = document.createElement('div');
            sCard.className = 'modal-sugg-card';
            sCard.innerHTML = `
              <img class="modal-sugg-poster" src="${rec.poster_url || 'https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=300'}" alt="${rec.title}" onerror="this.src='https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=300'">
              <div class="modal-sugg-title">${rec.title}</div>
              <div class="modal-sugg-meta">${[rec.language, rec.year].filter(Boolean).join(' • ')}</div>
            `;
            sCard.addEventListener('click', () => openModal(rec));
            modalSuggestionsGrid.appendChild(sCard);
          });
          modalSuggestions.style.display = 'block';
        } else {
          modalSuggestions.style.display = 'none';
        }
      }

      analyzeBtn.textContent = '✓ Logged — Update Review';
      fetchUserReviews(); // Refresh diary cards
    } catch (err) {
      console.error(err);
      showToast('Failed to log review. Please try again.');
      analyzeBtn.textContent = currentReviewId ? 'Update Review' : 'Analyse & Log Review';
    } finally {
      analyzeBtn.disabled = false;
    }
  });

  // --- Auth & Profile Management ---
  function updateNavAvatar() {
    if (!navAvatarWrap) return;
    if (profileData.avatar_data) {
      navAvatarWrap.innerHTML = `<img src="${profileData.avatar_data}" alt="${currentUser || ''}">`;
    } else {
      navAvatarWrap.textContent = (currentUser || '?').charAt(0).toUpperCase();
    }
  }

  function updateAuthNavButton() {
    const btnNotif = document.getElementById('btnNotifNav');
    if (currentUser) {
      if (btnLoginNav) btnLoginNav.style.display = 'none';
      if (btnNotif) btnNotif.style.display = 'inline-flex';
      if (btnProfileNav) {
        btnProfileNav.style.display = 'inline-flex';
        navProfileName.textContent = currentUser;
        updateNavAvatar();
      }
      if (typeof startNotifPolling === 'function') startNotifPolling();
    } else {
      if (btnNotif) btnNotif.style.display = 'none';
      if (btnProfileNav) btnProfileNav.style.display = 'none';
      if (btnLoginNav) {
        btnLoginNav.style.display = 'inline-block';
        btnLoginNav.textContent = 'Sign In';
      }
      if (typeof stopNotifPolling === 'function') stopNotifPolling();
    }
  }

  async function signOutUser() {
    try { await fetch('/api/user/logout', { method: 'POST' }); } catch (_) {}
    currentUser = null;
    localStorage.removeItem('currentUser');
    profileData = { username: '', email: '', avatar_data: '', top_movies: [], top_series: [], top_directors: [] };
    updateAuthNavButton();
    switchTab(tabHome, viewHome);
    fetchHomeDiscoveries();
    fetchUserReviews();
    showToast('Signed out.');
  }

  btnLoginNav.addEventListener('click', (e) => {
    e.preventDefault();
    resetAuthModal();
    loginModal.style.display = 'flex';
  });

  if (btnProfileNav) {
    btnProfileNav.addEventListener('click', (e) => {
      e.preventDefault();
      if (!currentUser) {
        resetAuthModal();
        loginModal.style.display = 'flex';
        return;
      }
      switchTab(btnProfileNav, viewProfile);
      setProfileEditMode(false);
      loadUserProfile();
    });
  }

  const btnSignOutProfile = document.getElementById('btnSignOutProfile');
  if (btnSignOutProfile) {
    btnSignOutProfile.addEventListener('click', signOutUser);
  }

  // --- Profile Page Logic (Avatar, Username/Email, Top 5 Movies/Series/Directors) ---
  const profileAvatarPreview = document.getElementById('profileAvatarPreview');
  const avatarFileInput = document.getElementById('avatarFileInput');
  const btnUploadAvatar = document.getElementById('btnUploadAvatar');
  const profileUsernameInput = document.getElementById('profileUsernameInput');
  const profileEmailInput = document.getElementById('profileEmailInput');
  const saveProfileBtn = document.getElementById('saveProfileBtn');
  const profileSaveStatus = document.getElementById('profileSaveStatus');

  const profileDisplayUsername = document.getElementById('profileDisplayUsername');
  const profileDisplayEmail = document.getElementById('profileDisplayEmail');
  const profileUsernameError = document.getElementById('profileUsernameError');
  const profileEmailError = document.getElementById('profileEmailError');
  const btnProfileFollowers = document.getElementById('btnProfileFollowers');
  const btnProfileFollowing = document.getElementById('btnProfileFollowing');
  const btnEditProfile = document.getElementById('btnEditProfile');
  const cancelEditProfileBtn = document.getElementById('cancelEditProfileBtn');
  let isEditingProfile = false;

  function clearProfileFieldErrors() {
    if (profileUsernameError) { profileUsernameError.textContent = ''; profileUsernameError.style.display = 'none'; }
    if (profileEmailError) { profileEmailError.textContent = ''; profileEmailError.style.display = 'none'; }
  }

  if (profileUsernameInput) profileUsernameInput.addEventListener('input', clearProfileFieldErrors);
  if (profileEmailInput) profileEmailInput.addEventListener('input', clearProfileFieldErrors);

  function setProfileEditMode(editing) {
    isEditingProfile = Boolean(editing);
    if (!isEditingProfile) clearProfileFieldErrors();
    if (viewProfile) viewProfile.classList.toggle('is-editing', isEditingProfile);
    renderTopFiveGrid(profileData.top_movies, 'topMoviesGrid', 'topMoviesCounter', 'movies');
    renderTopFiveGrid(profileData.top_series, 'topSeriesGrid', 'topSeriesCounter', 'series');
    renderTopFiveGrid(profileData.top_directors, 'topDirectorsGrid', 'topDirectorsCounter', 'directors');
  }

  if (btnEditProfile) {
    btnEditProfile.addEventListener('click', () => setProfileEditMode(true));
  }
  if (cancelEditProfileBtn) {
    cancelEditProfileBtn.addEventListener('click', () => {
      setProfileEditMode(false);
      loadUserProfile();
    });
  }

  function renderProfileAvatar() {
    if (!profileAvatarPreview) return;
    if (profileData.avatar_data) {
      profileAvatarPreview.innerHTML = `<img src="${profileData.avatar_data}" alt="Profile Picture">`;
    } else {
      const initial = (profileData.username || currentUser || '?').charAt(0).toUpperCase();
      profileAvatarPreview.innerHTML = `<span id="profileAvatarInitial">${initial}</span>`;
    }
    updateNavAvatar();
  }

  if (btnUploadAvatar && avatarFileInput) {
    btnUploadAvatar.addEventListener('click', () => avatarFileInput.click());
    profileAvatarPreview.addEventListener('click', () => {
      if (isEditingProfile) avatarFileInput.click();
    });

    avatarFileInput.addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = (ev) => {
        const img = new Image();
        img.onload = () => {
          const maxDim = 300;
          let w = img.width, h = img.height;
          if (w > h && w > maxDim) { h = Math.round(h * maxDim / w); w = maxDim; }
          else if (h > maxDim) { w = Math.round(w * maxDim / h); h = maxDim; }
          const canvas = document.createElement('canvas');
          canvas.width = w;
          canvas.height = h;
          canvas.getContext('2d').drawImage(img, 0, 0, w, h);
          profileData.avatar_data = canvas.toDataURL('image/jpeg', 0.85);
          renderProfileAvatar();
          saveUserProfile(true);
        };
        img.src = ev.target.result;
      };
      reader.readAsDataURL(file);
    });
  }

  let dragState = { type: null, fromIndex: null };

  function renderTopFiveGrid(items, gridId, counterId, type) {
    const grid = document.getElementById(gridId);
    const counter = document.getElementById(counterId);
    if (!grid) return;
    if (counter) counter.textContent = isEditingProfile ? `${items.length} / 5 selected · Drag cards to reorder` : `${items.length} / 5 selected`;

    grid.innerHTML = '';
    for (let i = 0; i < 5; i++) {
      const item = items[i];
      if (!item) {
        const empty = document.createElement('div');
        empty.className = 'fav-slot-empty';
        empty.innerHTML = `<span style="font-size:20px;opacity:0.5;">#${i + 1}</span><span>Empty slot</span>`;

        empty.addEventListener('dragover', (e) => {
          if (dragState.type !== type) return;
          e.preventDefault();
          empty.classList.add('drag-over');
        });
        empty.addEventListener('dragleave', () => empty.classList.remove('drag-over'));
        empty.addEventListener('drop', (e) => {
          e.preventDefault();
          empty.classList.remove('drag-over');
          if (dragState.type !== type || dragState.fromIndex === null) return;
          const [moved] = items.splice(dragState.fromIndex, 1);
          items.push(moved);
          dragState = { type: null, fromIndex: null };
          renderTopFiveGrid(items, gridId, counterId, type);
          saveUserProfile(true);
        });

        grid.appendChild(empty);
        continue;
      }

      const card = document.createElement('div');
      card.className = 'fav-slot-card';
      card.setAttribute('draggable', isEditingProfile ? 'true' : 'false');
      const isDir = type === 'directors';
      const titleText = isDir ? item.name : item.title;
      const metaText = isDir
        ? (item.known_for || 'Director')
        : [item.language, item.year].filter(Boolean).join(' • ');

      let mediaHtml = '';
      if (isDir) {
        if (item.photo_url) {
          mediaHtml = `<img class="fav-slot-poster" src="${item.photo_url}" alt="${titleText}" onerror="this.style.display='none';this.nextElementSibling.style.display='flex';"><div class="fav-slot-director-fallback" style="display:none;">${titleText.charAt(0).toUpperCase()}</div>`;
        } else {
          mediaHtml = `<div class="fav-slot-director-fallback">${titleText.charAt(0).toUpperCase()}</div>`;
        }
      } else {
        mediaHtml = `<img class="fav-slot-poster" src="${item.poster_url || ''}" alt="${titleText}" onerror="this.src='https://images.unsplash.com/photo-1542204165-65bf26472b9b?auto=format&fit=crop&q=80&w=300'">`;
      }

      card.innerHTML = `
        <span class="fav-slot-rank">#${i + 1}</span>
        <button type="button" class="fav-slot-remove" title="Remove">&times;</button>
        ${mediaHtml}
        <div class="fav-slot-title">${titleText}</div>
        <div class="fav-slot-meta">${metaText}</div>
      `;

      card.addEventListener('dragstart', (e) => {
        if (e.target.closest('.fav-slot-remove')) {
          e.preventDefault();
          return;
        }
        dragState = { type, fromIndex: i };
        card.classList.add('dragging');
        e.dataTransfer.effectAllowed = 'move';
        e.dataTransfer.setData('text/plain', String(i));
      });

      card.addEventListener('dragend', () => {
        card.classList.remove('dragging');
        grid.querySelectorAll('.drag-over').forEach(el => el.classList.remove('drag-over'));
        dragState = { type: null, fromIndex: null };
      });

      card.addEventListener('dragover', (e) => {
        if (dragState.type !== type || dragState.fromIndex === i) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        card.classList.add('drag-over');
      });

      card.addEventListener('dragleave', () => {
        card.classList.remove('drag-over');
      });

      card.addEventListener('drop', (e) => {
        e.preventDefault();
        card.classList.remove('drag-over');
        if (dragState.type !== type || dragState.fromIndex === null || dragState.fromIndex === i) return;
        const [moved] = items.splice(dragState.fromIndex, 1);
        items.splice(i, 0, moved);
        dragState = { type: null, fromIndex: null };
        renderTopFiveGrid(items, gridId, counterId, type);
        saveUserProfile(true);
      });

      card.querySelector('.fav-slot-remove').addEventListener('click', (e) => {
        e.stopPropagation();
        items.splice(i, 1);
        renderTopFiveGrid(items, gridId, counterId, type);
        saveUserProfile(true);
      });
      grid.appendChild(card);
    }
  }

  function setupFavSearch(inputId, dropdownId, apiEndpoint, listKey, gridId, counterId, type) {
    const input = document.getElementById(inputId);
    const dropdown = document.getElementById(dropdownId);
    if (!input || !dropdown) return;

    let timer = null;
    input.addEventListener('input', () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) {
        dropdown.style.display = 'none';
        return;
      }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`${apiEndpoint}?q=${encodeURIComponent(q)}`);
          const data = await res.json();
          const items = data.results || [];
          if (!items.length) {
            dropdown.innerHTML = '<div class="fav-dropdown-item"><div class="fav-dropdown-info"><div class="fav-dropdown-meta">No results found</div></div></div>';
            dropdown.style.display = 'block';
            return;
          }
          dropdown.innerHTML = '';
          items.slice(0, 8).forEach(item => {
            const row = document.createElement('div');
            row.className = 'fav-dropdown-item';
            const isDir = type === 'directors';
            const label = isDir ? item.name : item.title;
            const sub = isDir
              ? (item.known_for || 'Director')
              : [item.language, item.genre, item.year].filter(Boolean).join(' • ');
            const imgSrc = isDir ? item.photo_url : item.poster_url;
            row.innerHTML = `
              ${imgSrc ? `<img class="fav-dropdown-thumb ${isDir ? 'round' : ''}" src="${imgSrc}" alt="${label}" onerror="this.style.display='none'">` : ''}
              <div class="fav-dropdown-info">
                <div class="fav-dropdown-title">${label}</div>
                <div class="fav-dropdown-meta">${sub}</div>
              </div>
            `;
            row.addEventListener('click', () => {
              const targetList = profileData[listKey];
              if (targetList.length >= 5) {
                showToast(`You already have 5 ${type}. Remove one first.`);
                dropdown.style.display = 'none';
                return;
              }
              if (targetList.some(x => String(x.id) === String(item.id) || (x.title || x.name) === label)) {
                showToast(`${label} is already in your Top 5.`);
                dropdown.style.display = 'none';
                return;
              }
              targetList.push(item);
              renderTopFiveGrid(targetList, gridId, counterId, type);
              input.value = '';
              dropdown.style.display = 'none';
              saveUserProfile(true);
            });
            dropdown.appendChild(row);
          });
          dropdown.style.display = 'block';
        } catch (err) {
          console.error(err);
        }
      }, 280);
    });

    document.addEventListener('click', (e) => {
      if (!input.contains(e.target) && !dropdown.contains(e.target)) {
        dropdown.style.display = 'none';
      }
    });
  }

  setupFavSearch('favMovieSearchInput', 'favMovieResults', '/api/search', 'top_movies', 'topMoviesGrid', 'topMoviesCounter', 'movies');
  setupFavSearch('favSeriesSearchInput', 'favSeriesResults', '/api/search/series', 'top_series', 'topSeriesGrid', 'topSeriesCounter', 'series');
  setupFavSearch('favDirectorSearchInput', 'favDirectorResults', '/api/search/directors', 'top_directors', 'topDirectorsGrid', 'topDirectorsCounter', 'directors');

  async function loadUserProfile() {
    if (!currentUser) return;
    try {
      const res = await fetch(`/api/profile?username=${encodeURIComponent(currentUser)}`);
      if (!res.ok) return;
      const data = await res.json();
      profileData = {
        username: data.username || currentUser,
        email: data.email || '',
        avatar_data: data.avatar_data || '',
        top_movies: data.top_movies || [],
        top_series: data.top_series || [],
        top_directors: data.top_directors || []
      };
      if (profileUsernameInput) profileUsernameInput.value = profileData.username;
      if (profileEmailInput) profileEmailInput.value = profileData.email;
      if (profileDisplayUsername) profileDisplayUsername.textContent = `@${profileData.username}`;
      if (profileDisplayEmail) profileDisplayEmail.textContent = profileData.email;
      if (btnProfileFollowers) btnProfileFollowers.textContent = `${data.followers_count || 0} Followers`;
      if (btnProfileFollowing) btnProfileFollowing.textContent = `${data.following_count || 0} Following`;
      renderProfileAvatar();
      renderTopFiveGrid(profileData.top_movies, 'topMoviesGrid', 'topMoviesCounter', 'movies');
      renderTopFiveGrid(profileData.top_series, 'topSeriesGrid', 'topSeriesCounter', 'series');
      renderTopFiveGrid(profileData.top_directors, 'topDirectorsGrid', 'topDirectorsCounter', 'directors');
    } catch (err) {
      console.error(err);
    }
  }

  async function saveUserProfile(silent = false) {
    if (!currentUser) return;
    clearProfileFieldErrors();
    const newUsername = (profileUsernameInput ? profileUsernameInput.value.trim() : '') || currentUser;
    const newEmail = (profileEmailInput ? profileEmailInput.value.trim() : '') || profileData.email;
    if (!newUsername) {
      if (profileUsernameError) { profileUsernameError.textContent = 'Username cannot be empty.'; profileUsernameError.style.display = 'block'; }
      return;
    }
    if (!newEmail) {
      if (profileEmailError) { profileEmailError.textContent = 'Email cannot be empty.'; profileEmailError.style.display = 'block'; }
      return;
    }

    try {
      const res = await fetch('/api/profile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_username: currentUser,
          username: newUsername,
          email: newEmail,
          avatar_data: profileData.avatar_data,
          top_movies: profileData.top_movies,
          top_series: profileData.top_series,
          top_directors: profileData.top_directors
        })
      });
      const data = await res.json();
      if (res.ok) {
        clearProfileFieldErrors();
        currentUser = data.username;
        profileData.username = data.username;
        profileData.email = data.email;
        localStorage.setItem('currentUser', currentUser);
        if (profileDisplayUsername) profileDisplayUsername.textContent = `@${profileData.username}`;
        if (profileDisplayEmail) profileDisplayEmail.textContent = profileData.email;
        updateAuthNavButton();
        if (profileSaveStatus) {
          profileSaveStatus.textContent = '✓ Saved';
          setTimeout(() => { profileSaveStatus.textContent = ''; }, 2500);
        }
        if (!silent) {
          showToast('Profile saved!');
          setProfileEditMode(false);
        }
      } else {
        const errMsg = data.error || 'Failed to save profile.';
        if (errMsg.toLowerCase().includes('username') && profileUsernameError) {
          profileUsernameError.textContent = errMsg;
          profileUsernameError.style.display = 'block';
        } else if (errMsg.toLowerCase().includes('email') && profileEmailError) {
          profileEmailError.textContent = errMsg;
          profileEmailError.style.display = 'block';
        } else {
          showToast(errMsg);
        }
      }
    } catch (err) {
      console.error(err);
      showToast('Server error saving profile.');
    }
  }

  if (saveProfileBtn) {
    saveProfileBtn.addEventListener('click', () => saveUserProfile(false));
  }

  closeLoginModal.addEventListener('click', () => loginModal.style.display = 'none');
  loginModal.querySelector('.modal-backdrop').addEventListener('click', () => loginModal.style.display = 'none');

  function resetAuthModal() {
    authViewMain.style.display = 'block';
    authViewForgot.style.display = 'none';
    authViewReset.style.display = 'none';
    loginError.style.display = 'none';
    isRegistering = false;
    authTitle.textContent = "Sign In";
    emailInput.style.display = 'none';
    submitAuthBtn.textContent = "Sign In";
    authToggleText.textContent = "Need an account?";
    linkToggleAuth.textContent = "Create one";
    linkForgotPassword.style.display = 'block';
  }

  linkToggleAuth.addEventListener('click', (e) => {
    e.preventDefault();
    isRegistering = !isRegistering;
    loginError.style.display = 'none';
    if (isRegistering) {
      authTitle.textContent = "Create Account";
      emailInput.style.display = 'block';
      submitAuthBtn.textContent = "Create Account";
      authToggleText.textContent = "Already have an account?";
      linkToggleAuth.textContent = "Sign In";
      linkForgotPassword.style.display = 'none';
    } else {
      resetAuthModal();
    }
  });

  linkForgotPassword.addEventListener('click', (e) => {
    e.preventDefault();
    authViewMain.style.display = 'none';
    authViewForgot.style.display = 'block';
  });

  linkBackToLogin.addEventListener('click', (e) => {
    e.preventDefault();
    resetAuthModal();
  });

  submitAuthBtn.addEventListener('click', async () => {
    const username = usernameInput.value.trim();
    const password = passwordInput.value.trim();
    const email = emailInput.value.trim();

    if (!username || !password || (isRegistering && !email)) {
      loginError.textContent = "Please complete all fields.";
      loginError.style.display = 'block';
      return;
    }

    const endpoint = isRegistering ? 'register' : 'login';
    const payload = isRegistering ? { username, email, password } : { username, password };

    submitAuthBtn.textContent = "Verifying...";
    try {
      const res = await fetch(`/api/user/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        currentUser = data.username;
        localStorage.setItem('currentUser', currentUser);
        updateAuthNavButton();
        loginModal.style.display = 'none';
        fetchUserReviews();
        loadUserProfile();
      } else {
        loginError.textContent = data.error || 'Authentication failed.';
        loginError.style.display = 'block';
      }
    } catch (err) {
      console.error(err);
      loginError.textContent = 'Server communication error.';
      loginError.style.display = 'block';
    } finally {
      submitAuthBtn.textContent = isRegistering ? "Create Account" : "Sign In";
    }
  });

  submitForgotBtn.addEventListener('click', async () => {
    const email = forgotEmailInput.value.trim();
    if (!email) {
      loginError.textContent = 'Please enter your email address.';
      loginError.style.display = 'block';
      return;
    }
    resetEmailTarget = email;
    submitForgotBtn.textContent = 'Sending...';
    try {
      const res = await fetch('/api/user/forgot_password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });
      const data = await res.json();
      authViewForgot.style.display = 'none';
      authViewReset.style.display = 'block';
      loginError.textContent = data.message || 'Code sent — check your inbox.';
      loginError.style.display = 'block';
    } catch (err) {
      loginError.textContent = 'Failed to send reset code.';
      loginError.style.display = 'block';
    } finally {
      submitForgotBtn.textContent = 'Send Verification Code';
    }
  });

  submitResetBtn.addEventListener('click', async () => {
    const code = resetCodeInput.value.trim();
    const newPassword = newPasswordInput.value.trim();
    if (!code || !newPassword) {
      loginError.textContent = 'Please enter the code and your new password.';
      loginError.style.display = 'block';
      return;
    }
    submitResetBtn.textContent = 'Updating...';
    try {
      const res = await fetch('/api/user/reset_password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: resetEmailTarget, code, new_password: newPassword })
      });
      const data = await res.json();
      if (res.ok) {
        loginError.textContent = 'Password updated! Please sign in.';
        loginError.style.display = 'block';
        setTimeout(() => resetAuthModal(), 1500);
      } else {
        loginError.textContent = data.error || 'Invalid or expired code.';
        loginError.style.display = 'block';
      }
    } catch (err) {
      loginError.textContent = 'Server error. Please try again.';
      loginError.style.display = 'block';
    } finally {
      submitResetBtn.textContent = 'Update Password';
    }
  });

  // --- Community, Follow & Public Profiles ---
  const userSearchInput = document.getElementById('userSearchInput');
  const userSearchBtn = document.getElementById('userSearchBtn');
  const communityUsersGrid = document.getElementById('communityUsersGrid');
  const friendsFeedGrid = document.getElementById('friendsFeedGrid');
  const publicProfileModal = document.getElementById('publicProfileModal');
  const closePublicProfileModal = document.getElementById('closePublicProfileModal');
  const publicProfileContent = document.getElementById('publicProfileContent');
  const profileFollowStats = document.getElementById('profileFollowStats');
  const btnCopyMyLink = document.getElementById('btnCopyMyLink');

  if (btnCopyMyLink) {
    btnCopyMyLink.addEventListener('click', () => {
      if (!currentUser) return;
      const url = `${window.location.origin}/u/${encodeURIComponent(currentUser)}`;
      navigator.clipboard.writeText(url).then(() => showToast('Profile link copied!')).catch(() => showToast(url));
    });
  }

  if (closePublicProfileModal && publicProfileModal) {
    closePublicProfileModal.addEventListener('click', () => publicProfileModal.style.display = 'none');
    publicProfileModal.querySelector('.modal-backdrop').addEventListener('click', () => publicProfileModal.style.display = 'none');
  }

  async function toggleFollowUser(targetUsername, btnEl, onUpdated) {
    if (!currentUser) {
      resetAuthModal();
      loginError.textContent = 'Please sign in to follow users.';
      loginError.style.display = 'block';
      loginModal.style.display = 'flex';
      return;
    }
    try {
      const res = await fetch('/api/users/follow', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ follower: currentUser, following: targetUsername })
      });
      const data = await res.json();
      if (res.ok) {
        if (btnEl) {
          btnEl.classList.toggle('following', data.is_following);
          btnEl.textContent = data.is_following ? 'Following' : 'Follow';
        }
        if (onUpdated) onUpdated(data);
        loadMyConnections();
        loadFriendsFeed();
      }
    } catch (err) {
      console.error(err);
      showToast('Could not update follow status.');
    }
  }

  async function loadCommunityUsers(query = '') {
    if (!communityUsersGrid) return;
    communityUsersGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">✦ Finding cinephiles…</p>';
    try {
      const res = await fetch(`/api/users/search?q=${encodeURIComponent(query)}&current_user=${encodeURIComponent(currentUser || '')}`);
      const data = await res.json();
      const users = data.results || [];
      communityUsersGrid.innerHTML = '';
      if (!users.length) {
        communityUsersGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">No matching users found yet.</p>';
        return;
      }
      users.forEach(u => {
        const card = document.createElement('div');
        card.className = 'user-card';
        const avatarInner = u.avatar_data
          ? `<img src="${u.avatar_data}" alt="@${u.username}">`
          : u.username.charAt(0).toUpperCase();
        card.innerHTML = `
          <div class="user-card-avatar">${avatarInner}</div>
          <div class="user-card-info">
            <div class="user-card-name">@${u.username}</div>
            <div class="user-card-stats">${u.review_count} review${u.review_count === 1 ? '' : 's'} · <span class="fol-cnt">${u.followers_count}</span> follower${u.followers_count === 1 ? '' : 's'}</div>
          </div>
          <button type="button" class="btn-msg-pill" title="Send Message">Message</button>
          <button type="button" class="btn-follow ${u.is_following ? 'following' : ''}">${u.is_following ? 'Following' : 'Follow'}</button>
        `;
        card.querySelector('.user-card-avatar').addEventListener('click', () => openPublicProfile(u.username));
        card.querySelector('.user-card-info').addEventListener('click', () => openPublicProfile(u.username));
        card.querySelector('.btn-msg-pill').addEventListener('click', () => openChatModal(u.username, u.avatar_data));
        const fBtn = card.querySelector('.btn-follow');
        fBtn.addEventListener('click', () => {
          toggleFollowUser(u.username, fBtn, (d) => {
            const cntSpan = card.querySelector('.fol-cnt');
            if (cntSpan) cntSpan.textContent = d.followers_count;
          });
        });
        communityUsersGrid.appendChild(card);
      });
    } catch (err) {
      console.error(err);
      communityUsersGrid.innerHTML = '<p style="color:var(--accent-terracotta); grid-column:1/-1;">Unable to load users.</p>';
    }
  }

  async function loadFriendsFeed() {
    if (!friendsFeedGrid) return;
    if (!currentUser) {
      friendsFeedGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">Sign in and follow friends to see their latest reviews here.</p>';
      return;
    }
    friendsFeedGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">✦ Loading friends activity…</p>';
    try {
      const res = await fetch(`/api/feed?username=${encodeURIComponent(currentUser)}`);
      const data = await res.json();
      const items = data.results || [];
      friendsFeedGrid.innerHTML = '';
      if (!items.length) {
        friendsFeedGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">Follow other users above to see what they are watching and rating!</p>';
        return;
      }
      items.forEach(item => {
        const card = document.createElement('div');
        card.className = 'film-card';
        const coverInfo = getCoverStyle(item);
        const rating = parseFloat(item.rating) || 0;
        const avatarInner = item.avatar_data
          ? `<img src="${item.avatar_data}" alt="@${item.username}">`
          : item.username.charAt(0).toUpperCase();
        card.innerHTML = `
          <div class="feed-author-bar">
            <span class="feed-author-avatar">${avatarInner}</span>
            <span class="feed-author-name">@${item.username}</span>
            <span style="margin-left:auto;font-size:11px;color:var(--text-subtle);">${item.logged_date || ''}</span>
          </div>
          <div class="card-cover" style="background: ${coverInfo.bg}; height: 300px;">
            ${item.poster_url ? `<img class="cover-poster-img" src="${item.poster_url}" alt="${item.title}" onerror="this.style.display='none'">` : ''}
            <div class="cover-poster-overlay"></div>
            <div class="cover-lang-tag">${coverInfo.langTag}</div>
            <div class="cover-bottom">${coverInfo.nativeHtml}</div>
          </div>
          <div class="card-details">
            <div class="card-title-row">
              <h3 class="card-film-title">${item.title}</h3>
              <span class="card-year">${item.year || ''}</span>
            </div>
            <p class="card-review-snippet">${item.review_text || 'Rated this title.'}</p>
            <div class="card-dotted-divider">
              <div class="card-footer-row">
                <span class="card-logged-date">${item.sentiment || ''}</span>
                <span class="card-rating-number">★ ${rating} / 5</span>
              </div>
            </div>
          </div>
        `;
        card.querySelector('.feed-author-bar').addEventListener('click', (e) => {
          e.stopPropagation();
          openPublicProfile(item.username);
        });
        card.addEventListener('click', () => openModal(item));
        friendsFeedGrid.appendChild(card);
      });
    } catch (err) {
      console.error(err);
      friendsFeedGrid.innerHTML = '<p style="color:var(--accent-terracotta); grid-column:1/-1;">Unable to load feed.</p>';
    }
  }

  async function openPublicProfile(username) {
    if (!publicProfileModal || !publicProfileContent) return;
    publicProfileContent.innerHTML = '<p style="color:var(--text-muted); padding:20px 0;">✦ Loading profile…</p>';
    publicProfileModal.style.display = 'flex';
    try {
      const res = await fetch(`/api/users/public?username=${encodeURIComponent(username)}&viewer=${encodeURIComponent(currentUser || '')}`);
      if (!res.ok) {
        publicProfileContent.innerHTML = `<p style="color:var(--accent-terracotta); padding:20px 0;">User @${username} not found.</p>`;
        return;
      }
      const p = await res.json();
      const avatarHtml = p.avatar_data
        ? `<img src="${p.avatar_data}" alt="@${p.username}">`
        : `<span>${p.username.charAt(0).toUpperCase()}</span>`;

      const renderMiniList = (list, emptyText, isDir = false) => {
        if (!list || !list.length) return `<p style="color:var(--text-muted);font-size:13px;">${emptyText}</p>`;
        return `<div class="fav-five-grid">${list.map((it, idx) => {
          const title = isDir ? it.name : it.title;
          const img = isDir ? it.photo_url : it.poster_url;
          return `
            <div class="fav-slot-card">
              <span class="fav-slot-rank">#${idx + 1}</span>
              ${img ? `<img class="fav-slot-poster" src="${img}" alt="${title}" onerror="this.style.display='none'">` : `<div class="fav-slot-director-fallback">${title.charAt(0)}</div>`}
              <div class="fav-slot-title">${title}</div>
            </div>
          `;
        }).join('')}</div>`;
      };

      const isOwn = currentUser && currentUser.toLowerCase() === p.username.toLowerCase();
      publicProfileContent.innerHTML = `
        <div style="display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin-bottom:18px;">
          <div class="profile-avatar-circle" style="width:80px;height:80px;font-size:30px;cursor:default;">${avatarHtml}</div>
          <div style="flex:1;min-width:180px;">
            <h2 class="modal-film-title" style="margin-bottom:4px;">@${p.username}</h2>
            <div style="font-size:13px;color:var(--text-muted);">
              <strong id="pubFolCount">${p.followers_count}</strong> Followers · <strong>${p.following_count}</strong> Following · <strong>${p.reviews.length}</strong> Reviews
            </div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            ${!isOwn ? `<button type="button" id="pubFollowBtn" class="btn-follow ${p.is_following ? 'following' : ''}">${p.is_following ? 'Following' : 'Follow'}</button>` : ''}
            ${!isOwn ? `<button type="button" id="pubMessageBtn" class="btn-msg-pill">Message</button>` : ''}
            <button type="button" id="pubCopyLinkBtn" class="btn-secondary-outline">Copy Link</button>
          </div>
        </div>
        <h3 class="pub-section-title">Top 5 Movies</h3>
        ${renderMiniList(p.top_movies, 'No favourite movies added yet.')}
        <h3 class="pub-section-title">Top 5 Web Series</h3>
        ${renderMiniList(p.top_series, 'No favourite web series added yet.')}
        <h3 class="pub-section-title">Top 5 Directors</h3>
        ${renderMiniList(p.top_directors, 'No favourite directors added yet.', true)}
        <h3 class="pub-section-title">Recent Reviews</h3>
        ${p.reviews.length ? p.reviews.slice(0, 6).map(r => `
          <div style="padding:10px 0;border-bottom:1px dotted var(--border-dotted);display:flex;justify-content:space-between;gap:12px;">
            <div><strong>${r.title}</strong> <span style="color:var(--text-subtle);font-size:12px;">${r.year || ''}</span><div style="font-size:13px;color:var(--text-body);">${r.review_text || ''}</div></div>
            <div style="font-weight:600;color:var(--accent-terracotta);white-space:nowrap;">★ ${r.rating} / 5</div>
          </div>
        `).join('') : '<p style="color:var(--text-muted);font-size:13px;">No reviews logged yet.</p>'}
      `;

      const pubFollowBtn = document.getElementById('pubFollowBtn');
      if (pubFollowBtn) {
        pubFollowBtn.addEventListener('click', () => {
          toggleFollowUser(p.username, pubFollowBtn, (d) => {
            const c = document.getElementById('pubFolCount');
            if (c) c.textContent = d.followers_count;
          });
        });
      }
      const pubMessageBtn = document.getElementById('pubMessageBtn');
      if (pubMessageBtn) {
        pubMessageBtn.addEventListener('click', () => {
          openChatModal(p.username, p.avatar_data);
        });
      }
      const pubCopyBtn = document.getElementById('pubCopyLinkBtn');
      if (pubCopyBtn) {
        pubCopyBtn.addEventListener('click', () => {
          const url = `${window.location.origin}/u/${encodeURIComponent(p.username)}`;
          navigator.clipboard.writeText(url).then(() => showToast('Profile link copied!')).catch(() => showToast(url));
        });
      }
    } catch (err) {
      console.error(err);
      publicProfileContent.innerHTML = '<p style="color:var(--accent-terracotta);">Failed to load profile.</p>';
    }
  }

  if (userSearchInput) {
    let userSearchTimer = null;
    userSearchInput.addEventListener('input', () => {
      clearTimeout(userSearchTimer);
      userSearchTimer = setTimeout(() => loadCommunityUsers(userSearchInput.value.trim()), 260);
    });
  }
  if (userSearchBtn) {
    userSearchBtn.addEventListener('click', () => loadCommunityUsers(userSearchInput ? userSearchInput.value.trim() : ''));
  }

  // --- Following / Followers Lists + Direct Messaging ---
  const myConnectionsGrid = document.getElementById('myConnectionsGrid');
  const connectionsToggle = document.getElementById('connectionsToggle');
  const btnShowFollowing = document.getElementById('btnShowFollowing');
  const btnShowFollowers = document.getElementById('btnShowFollowers');
  let connectionsCache = { following: [], followers: [] };
  let activeConnectionTab = 'following';

  function renderConnectionsList() {
    if (!myConnectionsGrid) return;
    if (!currentUser) {
      myConnectionsGrid.innerHTML = '<p style="color:var(--text-muted); grid-column:1/-1;">Sign in to see your Following and Followers lists.</p>';
      return;
    }
    const list = connectionsCache[activeConnectionTab] || [];
    myConnectionsGrid.innerHTML = '';
    if (!list.length) {
      myConnectionsGrid.innerHTML = `<p style="color:var(--text-muted); grid-column:1/-1;">${activeConnectionTab === 'following' ? 'You are not following anyone yet.' : 'No followers yet.'}</p>`;
      return;
    }
    list.forEach(u => {
      const card = document.createElement('div');
      card.className = 'user-card';
      const avatarInner = u.avatar_data
        ? `<img src="${u.avatar_data}" alt="@${u.username}">`
        : u.username.charAt(0).toUpperCase();
      const unreadHtml = u.unread_count ? `<span class="unread-dot">${u.unread_count}</span>` : '';
      card.innerHTML = `
        <div class="user-card-avatar">${avatarInner}</div>
        <div class="user-card-info">
          <div class="user-card-name">@${u.username}${unreadHtml}</div>
          <div class="user-card-stats">${u.review_count} review${u.review_count === 1 ? '' : 's'}</div>
        </div>
        <button type="button" class="btn-msg-pill" title="Send Message">Message</button>
        <button type="button" class="btn-follow ${u.is_following ? 'following' : ''}">${u.is_following ? 'Following' : 'Follow'}</button>
      `;
      card.querySelector('.user-card-avatar').addEventListener('click', () => openPublicProfile(u.username));
      card.querySelector('.user-card-info').addEventListener('click', () => openPublicProfile(u.username));
      card.querySelector('.btn-msg-pill').addEventListener('click', () => openChatModal(u.username, u.avatar_data));
      const fBtn = card.querySelector('.btn-follow');
      fBtn.addEventListener('click', () => toggleFollowUser(u.username, fBtn));
      myConnectionsGrid.appendChild(card);
    });
  }

  if (connectionsToggle) {
    connectionsToggle.addEventListener('click', (e) => {
      const btn = e.target.closest('.mode-btn');
      if (!btn) return;
      connectionsToggle.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeConnectionTab = btn.getAttribute('data-conn');
      renderConnectionsList();
    });
  }

  async function loadMyConnections() {
    if (!myConnectionsGrid) return;
    if (!currentUser) {
      if (btnShowFollowing) btnShowFollowing.textContent = 'Following (0)';
      if (btnShowFollowers) btnShowFollowers.textContent = 'Followers (0)';
      renderConnectionsList();
      return;
    }
    try {
      const res = await fetch(`/api/users/connections?username=${encodeURIComponent(currentUser)}`);
      const data = await res.json();
      connectionsCache = {
        following: data.following || [],
        followers: data.followers || []
      };
      if (btnShowFollowing) btnShowFollowing.textContent = `Following (${connectionsCache.following.length})`;
      if (btnShowFollowers) btnShowFollowers.textContent = `Followers (${connectionsCache.followers.length})`;
      renderConnectionsList();
    } catch (err) {
      console.error(err);
    }
  }

  // Chat Modal
  const chatModal = document.getElementById('chatModal');
  const closeChatModal = document.getElementById('closeChatModal');
  const chatPartnerAvatar = document.getElementById('chatPartnerAvatar');
  const chatPartnerName = document.getElementById('chatPartnerName');
  const chatMessagesList = document.getElementById('chatMessagesList');
  const chatMessageInput = document.getElementById('chatMessageInput');
  const sendChatBtn = document.getElementById('sendChatBtn');
  let activeChatPartner = null;
  let chatPollTimer = null;

  function closeChat() {
    if (chatModal) chatModal.style.display = 'none';
    activeChatPartner = null;
    clearInterval(chatPollTimer);
  }

  if (closeChatModal && chatModal) {
    closeChatModal.addEventListener('click', closeChat);
    chatModal.querySelector('.modal-backdrop').addEventListener('click', closeChat);
  }

  function formatMsgTime(ts) {
    if (!ts) return '';
    const d = new Date(ts * 1000);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  async function refreshChatMessages() {
    if (!activeChatPartner || !currentUser || !chatMessagesList) return;
    try {
      const res = await fetch(`/api/messages?user1=${encodeURIComponent(currentUser)}&user2=${encodeURIComponent(activeChatPartner)}`);
      const data = await res.json();
      const msgs = data.messages || [];
      if (!msgs.length) {
        chatMessagesList.innerHTML = `<p style="color:var(--text-muted);text-align:center;margin:auto;font-size:13px;">Say hello to @${activeChatPartner}!</p>`;
        return;
      }
      const wasAtBottom = (chatMessagesList.scrollHeight - chatMessagesList.scrollTop - chatMessagesList.clientHeight) < 60;
      chatMessagesList.innerHTML = msgs.map(m => {
        const isMine = m.sender === currentUser;
        const safeBody = String(m.body || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        return `
          <div class="chat-bubble ${isMine ? 'mine' : 'theirs'}">
            ${safeBody}
            <span class="chat-bubble-time">${formatMsgTime(m.created_at)}</span>
          </div>
        `;
      }).join('');
      if (wasAtBottom || msgs.length <= 15) {
        chatMessagesList.scrollTop = chatMessagesList.scrollHeight;
      }
    } catch (err) {
      console.error(err);
    }
  }

  function openChatModal(partnerUsername, avatarData = '') {
    if (!currentUser) {
      resetAuthModal();
      loginError.textContent = 'Please sign in to send messages.';
      loginError.style.display = 'block';
      loginModal.style.display = 'flex';
      return;
    }
    activeChatPartner = partnerUsername;
    if (chatPartnerName) chatPartnerName.textContent = `@${partnerUsername}`;
    if (chatPartnerAvatar) {
      chatPartnerAvatar.innerHTML = avatarData
        ? `<img src="${avatarData}" alt="@${partnerUsername}">`
        : partnerUsername.charAt(0).toUpperCase();
    }
    if (chatMessagesList) chatMessagesList.innerHTML = '<p style="color:var(--text-muted);text-align:center;margin:auto;">✦ Loading conversation…</p>';
    if (chatModal) chatModal.style.display = 'flex';
    refreshChatMessages().then(() => {
      if (chatMessagesList) chatMessagesList.scrollTop = chatMessagesList.scrollHeight;
      loadMyConnections();
      pollUnreadMessages(true);
    });
    clearInterval(chatPollTimer);
    chatPollTimer = setInterval(refreshChatMessages, 4000);
    if (chatMessageInput) chatMessageInput.focus();
  }

  async function sendChatMessage() {
    if (!activeChatPartner || !currentUser || !chatMessageInput) return;
    const body = chatMessageInput.value.trim();
    if (!body) return;
    chatMessageInput.value = '';
    try {
      const res = await fetch('/api/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sender: currentUser, recipient: activeChatPartner, body })
      });
      if (res.ok) {
        await refreshChatMessages();
        if (chatMessagesList) chatMessagesList.scrollTop = chatMessagesList.scrollHeight;
      } else {
        showToast('Failed to send message.');
      }
    } catch (err) {
      console.error(err);
      showToast('Failed to send message.');
    }
  }

  if (sendChatBtn) sendChatBtn.addEventListener('click', sendChatMessage);
  if (chatMessageInput) {
    chatMessageInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') sendChatMessage();
    });
  }

  // Initial Load — verify server session matches localStorage
  async function initSessionAndLoad() {
    try {
      const res = await fetch('/api/user/me');
      if (res.ok) {
        const data = await res.json();
        if (data.username) {
          currentUser = data.username;
          localStorage.setItem('currentUser', currentUser);
        } else if (currentUser) {
          currentUser = null;
          localStorage.removeItem('currentUser');
        }
        updateAuthNavButton();
      }
    } catch (_) {}
    fetchUserReviews();
    fetchHomeDiscoveries();
    if (currentUser) loadUserProfile();
  }
  initSessionAndLoad();

  // Handle shareable /u/<username> URL directly
  const pathMatch = window.location.pathname.match(/^\/u\/([^/]+)/);
  if (pathMatch && pathMatch[1]) {
    openPublicProfile(decodeURIComponent(pathMatch[1]));
  }

  // --- Profile Followers / Following Modal ---
  const connectionsModal = document.getElementById('connectionsModal');
  const closeConnectionsModal = document.getElementById('closeConnectionsModal');
  const profileModalConnToggle = document.getElementById('profileModalConnToggle');
  const modalTabFollowers = document.getElementById('modalTabFollowers');
  const modalTabFollowing = document.getElementById('modalTabFollowing');
  const profileConnectionsModalList = document.getElementById('profileConnectionsModalList');
  let modalConnTab = 'followers';

  function renderProfileConnectionsModal() {
    if (!profileConnectionsModalList) return;
    const list = connectionsCache[modalConnTab] || [];
    profileConnectionsModalList.innerHTML = '';
    if (!list.length) {
      profileConnectionsModalList.innerHTML = `<p style="color:var(--text-muted);padding:16px 0;">${modalConnTab === 'followers' ? 'No followers yet.' : 'You are not following anyone yet.'}</p>`;
      return;
    }
    list.forEach(u => {
      const card = document.createElement('div');
      card.className = 'user-card';
      const avatarInner = u.avatar_data
        ? `<img src="${u.avatar_data}" alt="@${u.username}">`
        : u.username.charAt(0).toUpperCase();
      card.innerHTML = `
        <div class="user-card-avatar">${avatarInner}</div>
        <div class="user-card-info">
          <div class="user-card-name">@${u.username}</div>
          <div class="user-card-stats">${u.review_count} review${u.review_count === 1 ? '' : 's'}</div>
        </div>
        <button type="button" class="btn-msg-pill">Message</button>
        <button type="button" class="btn-follow ${u.is_following ? 'following' : ''}">${u.is_following ? 'Following' : 'Follow'}</button>
      `;
      card.querySelector('.user-card-avatar').addEventListener('click', () => {
        connectionsModal.style.display = 'none';
        openPublicProfile(u.username);
      });
      card.querySelector('.user-card-info').addEventListener('click', () => {
        connectionsModal.style.display = 'none';
        openPublicProfile(u.username);
      });
      card.querySelector('.btn-msg-pill').addEventListener('click', () => openChatModal(u.username, u.avatar_data));
      const fBtn = card.querySelector('.btn-follow');
      fBtn.addEventListener('click', async () => {
        await toggleFollowUser(u.username, fBtn);
        await loadMyConnections();
        if (btnProfileFollowers) btnProfileFollowers.textContent = `${connectionsCache.followers.length} Followers`;
        if (btnProfileFollowing) btnProfileFollowing.textContent = `${connectionsCache.following.length} Following`;
        renderProfileConnectionsModal();
      });
      profileConnectionsModalList.appendChild(card);
    });
  }

  async function openProfileConnectionsModal(initialTab = 'followers') {
    if (!connectionsModal || !currentUser) return;
    modalConnTab = initialTab;
    if (profileModalConnToggle) {
      profileModalConnToggle.querySelectorAll('.mode-btn').forEach(b => {
        b.classList.toggle('active', b.getAttribute('data-conn') === initialTab);
      });
    }
    profileConnectionsModalList.innerHTML = '<p style="color:var(--text-muted);padding:16px 0;">✦ Loading…</p>';
    connectionsModal.style.display = 'flex';
    await loadMyConnections();
    if (modalTabFollowers) modalTabFollowers.textContent = `Followers (${connectionsCache.followers.length})`;
    if (modalTabFollowing) modalTabFollowing.textContent = `Following (${connectionsCache.following.length})`;
    renderProfileConnectionsModal();
  }

  if (btnProfileFollowers) btnProfileFollowers.addEventListener('click', () => openProfileConnectionsModal('followers'));
  if (btnProfileFollowing) btnProfileFollowing.addEventListener('click', () => openProfileConnectionsModal('following'));
  if (closeConnectionsModal && connectionsModal) {
    closeConnectionsModal.addEventListener('click', () => connectionsModal.style.display = 'none');
    connectionsModal.querySelector('.modal-backdrop').addEventListener('click', () => connectionsModal.style.display = 'none');
  }
  if (profileModalConnToggle) {
    profileModalConnToggle.addEventListener('click', (e) => {
      const btn = e.target.closest('.mode-btn');
      if (!btn) return;
      profileModalConnToggle.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      modalConnTab = btn.getAttribute('data-conn');
      renderProfileConnectionsModal();
    });
  }

  // --- Letterboxd-style Story Card Generator (9:16 PNG for IG Story / WhatsApp Status) ---
  const shareStoryBtn = document.getElementById('shareStoryBtn');
  const storyShareModal = document.getElementById('storyShareModal');
  const closeStoryShareModal = document.getElementById('closeStoryShareModal');
  const storyPreviewImg = document.getElementById('storyPreviewImg');
  const btnNativeShareStory = document.getElementById('btnNativeShareStory');
  const btnDownloadStory = document.getElementById('btnDownloadStory');
  const btnCopyStoryProfileLink = document.getElementById('btnCopyStoryProfileLink');
  const storyShareHint = document.getElementById('storyShareHint');
  let latestStoryBlob = null;
  let latestStoryFilename = 'cinematch-story.png';

  function getMyProfileShareUrl() {
    if (!currentUser) return window.location.origin;
    return `${window.location.origin}/u/${encodeURIComponent(currentUser)}`;
  }

  if (closeStoryShareModal && storyShareModal) {
    closeStoryShareModal.addEventListener('click', () => storyShareModal.style.display = 'none');
    storyShareModal.querySelector('.modal-backdrop').addEventListener('click', () => storyShareModal.style.display = 'none');
  }

  function loadCorsSafeImage(url) {
    return new Promise((resolve) => {
      if (!url) { resolve(null); return; }
      const img = new Image();
      img.crossOrigin = 'anonymous';
      const proxied = url.startsWith('http') && !url.startsWith(window.location.origin)
        ? `/api/poster-proxy?url=${encodeURIComponent(url)}`
        : url;
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = proxied;
    });
  }

  function wrapCanvasText(ctx, text, maxWidth, maxLines = 4) {
    const words = String(text || '').split(/\s+/);
    const lines = [];
    let current = '';
    for (const w of words) {
      const test = current ? `${current} ${w}` : w;
      if (ctx.measureText(test).width > maxWidth && current) {
        lines.push(current);
        current = w;
        if (lines.length >= maxLines) break;
      } else {
        current = test;
      }
    }
    if (current && lines.length < maxLines) lines.push(current);
    if (words.length && lines.length === maxLines && words.join(' ').length > lines.join(' ').length) {
      lines[maxLines - 1] = lines[maxLines - 1].replace(/\s+\S*$/, '') + '…';
    }
    return lines;
  }

  async function generateAndOpenStoryCard() {
    const title = modalTitle ? modalTitle.textContent : 'Film';
    const meta = modalGenre ? modalGenre.textContent : '';
    const ratingVal = currentRating || 0;
    const revTxt = reviewText ? reviewText.value.trim() : '';
    const sentLbl = sentimentLabel ? sentimentLabel.textContent : 'LOGGED';
    const posterSrc = modalPoster ? modalPoster.src : '';

    showToast('Creating your story card…');
    const posterImg = await loadCorsSafeImage(posterSrc);

    const W = 1080, H = 1920;
    const canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext('2d');

    // 1. Background (blurred poster ambiance + dark vignette)
    ctx.fillStyle = '#121110';
    ctx.fillRect(0, 0, W, H);
    if (posterImg) {
      ctx.save();
      ctx.filter = 'blur(42px) brightness(0.42)';
      const scale = Math.max(W / posterImg.width, H / posterImg.height) * 1.15;
      const bw = posterImg.width * scale, bh = posterImg.height * scale;
      ctx.drawImage(posterImg, (W - bw) / 2, (H - bh) / 2, bw, bh);
      ctx.restore();
    }
    const grad = ctx.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, 'rgba(18,17,16,0.45)');
    grad.addColorStop(0.5, 'rgba(18,17,16,0.25)');
    grad.addColorStop(1, 'rgba(18,17,16,0.88)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, W, H);

    // 2. Editorial top tag
    ctx.fillStyle = '#d96446';
    ctx.font = '700 26px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('C I N E M A T C H   D I A R Y', W / 2, 175);

    // 3. Sharp Centered Poster Card
    const pw = 560, ph = 840;
    const px = (W - pw) / 2, py = 235;
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.65)';
    ctx.shadowBlur = 45;
    ctx.shadowOffsetY = 22;
    ctx.fillStyle = '#1c1a17';
    ctx.beginPath();
    ctx.roundRect(px, py, pw, ph, 18);
    ctx.fill();
    ctx.restore();

    if (posterImg) {
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(px, py, pw, ph, 18);
      ctx.clip();
      const s = Math.max(pw / posterImg.width, ph / posterImg.height);
      const dw = posterImg.width * s, dh = posterImg.height * s;
      ctx.drawImage(posterImg, px + (pw - dw) / 2, py + (ph - dh) / 2, dw, dh);
      ctx.restore();
    }

    // 4. Title & Meta
    ctx.fillStyle = '#f2ede4';
    ctx.font = '700 54px Georgia, serif';
    const titleLines = wrapCanvasText(ctx, title, 860, 2);
    let curY = py + ph + 90;
    titleLines.forEach(line => {
      ctx.fillText(line, W / 2, curY);
      curY += 64;
    });

    ctx.fillStyle = '#aba498';
    ctx.font = '500 28px Inter, sans-serif';
    ctx.fillText(meta, W / 2, curY + 8);
    curY += 68;

    // 5. Star Rating (vector-drawn so half-stars never render as missing glyphs) + Sentiment Pill
    const drawVectorStar = (cx, cy, outerR, innerR, mode) => {
      const traceStar = () => {
        ctx.beginPath();
        for (let p = 0; p < 10; p++) {
          const r = p % 2 === 0 ? outerR : innerR;
          const angle = -Math.PI / 2 + (p * Math.PI) / 5;
          const sx = cx + Math.cos(angle) * r;
          const sy = cy + Math.sin(angle) * r;
          if (p === 0) ctx.moveTo(sx, sy);
          else ctx.lineTo(sx, sy);
        }
        ctx.closePath();
      };
      // Empty outline
      traceStar();
      ctx.strokeStyle = '#d96446';
      ctx.lineWidth = 3;
      ctx.stroke();
      if (mode === 'full') {
        traceStar();
        ctx.fillStyle = '#d96446';
        ctx.fill();
      } else if (mode === 'half') {
        ctx.save();
        ctx.beginPath();
        ctx.rect(cx - outerR - 4, cy - outerR - 4, outerR + 4, (outerR + 4) * 2);
        ctx.clip();
        traceStar();
        ctx.fillStyle = '#d96446';
        ctx.fill();
        ctx.restore();
      }
    };

    const fullStars = Math.floor(ratingVal);
    const hasHalf = (ratingVal - fullStars) >= 0.5;
    const outerR = 24;
    const innerR = 10.5;
    const starStep = 56;
    const starsWidth = 4 * starStep + outerR * 2;
    const ratingLabel = `${ratingVal} / 5`;
    ctx.font = '700 54px Inter, sans-serif';
    const labelWidth = ctx.measureText(ratingLabel).width;
    const gap = 24;
    const totalRowW = starsWidth + gap + labelWidth;
    const firstStarCx = (W - totalRowW) / 2 + outerR;
    const starCy = curY - 6;

    for (let i = 0; i < 5; i++) {
      let mode = 'empty';
      if (i < fullStars) mode = 'full';
      else if (i === fullStars && hasHalf) mode = 'half';
      drawVectorStar(firstStarCx + i * starStep, starCy, outerR, innerR, mode);
    }
    ctx.save();
    ctx.fillStyle = '#d96446';
    ctx.textAlign = 'left';
    ctx.fillText(ratingLabel, firstStarCx + 4 * starStep + outerR + gap, curY + 12);
    ctx.restore();
    curY += 62;

    if (sentLbl || currentIsRewatch) {
      const ord = (n) => {
        const m = n % 100;
        if (m >= 11 && m <= 13) return `${n}th`;
        return `${n}${ { 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th' }`;
      };
      const pillLabel = currentIsRewatch
        ? (sentLbl ? `${sentLbl}  •  REWATCH (${ord(currentWatchCount)})` : `REWATCH (${ord(currentWatchCount)} WATCH)`)
        : sentLbl;
      ctx.fillStyle = 'rgba(217, 100, 70, 0.22)';
      const pillW = currentIsRewatch ? 440 : 240, pillH = 44;
      ctx.beginPath();
      ctx.roundRect((W - pillW) / 2, curY, pillW, pillH, 22);
      ctx.fill();
      ctx.fillStyle = '#f2ede4';
      ctx.font = '700 22px Inter, sans-serif';
      ctx.fillText(pillLabel, W / 2, curY + 30);
      curY += 78;
    }

    // 6. Review Quote (if written)
    if (revTxt) {
      ctx.fillStyle = '#d4cdc2';
      ctx.font = 'italic 32px Georgia, serif';
      const quoteLines = wrapCanvasText(ctx, `“${revTxt}”`, 820, 3);
      quoteLines.forEach(line => {
        ctx.fillText(line, W / 2, curY + 10);
        curY += 44;
      });
    }

    // 7. Footer Branding + @username + profile link
    const profileUrlDisplay = currentUser ? `${window.location.host}/u/${currentUser}` : window.location.host;
    ctx.fillStyle = '#aba498';
    ctx.font = '600 28px Inter, sans-serif';
    ctx.fillText(`Logged by @${currentUser || 'cinephile'}  •  CineMatch`, W / 2, H - 125);
    ctx.fillStyle = '#d96446';
    ctx.font = '600 23px Inter, sans-serif';
    ctx.fillText(profileUrlDisplay, W / 2, H - 82);

    if (storyShareHint) {
      storyShareHint.textContent = currentUser
        ? `Profile link auto-copied on share: ${getMyProfileShareUrl()}`
        : '';
    }

    canvas.toBlob((blob) => {
      latestStoryBlob = blob;
      latestStoryFilename = `cinematch-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-story.png`;
      if (storyPreviewImg) storyPreviewImg.src = URL.createObjectURL(blob);
      if (storyShareModal) storyShareModal.style.display = 'flex';
    }, 'image/png');
  }

  if (shareStoryBtn) {
    shareStoryBtn.addEventListener('click', generateAndOpenStoryCard);
  }

  function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => {
        const res = String(reader.result || '');
        const comma = res.indexOf(',');
        resolve(comma >= 0 ? res.slice(comma + 1) : res);
      };
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }

  async function writeStoryToCapacitor(blob, filename, directory = 'CACHE') {
    const fs = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.Filesystem;
    if (!fs) return null;
    const base64Data = await blobToBase64(blob);
    const result = await fs.writeFile({
      path: filename,
      data: base64Data,
      directory
    });
    return result && result.uri ? result.uri : null;
  }

  if (btnDownloadStory) {
    btnDownloadStory.addEventListener('click', async () => {
      if (!latestStoryBlob) return;
      const capShare = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.Share;
      if (isRunningInApk()) {
        try {
          await writeStoryToCapacitor(latestStoryBlob, latestStoryFilename, 'DOCUMENTS');
          showToast('Story card saved to Documents!');
          return;
        } catch (_) {
          try {
            const cacheUri = await writeStoryToCapacitor(latestStoryBlob, latestStoryFilename, 'CACHE');
            if (cacheUri && capShare) {
              await capShare.share({
                title: 'Save Story Card',
                url: cacheUri,
                dialogTitle: 'Save or Share Story Card'
              });
              return;
            }
          } catch (err) {
            console.error('Native download error:', err);
          }
        }
      }
      const a = document.createElement('a');
      a.href = URL.createObjectURL(latestStoryBlob);
      a.download = latestStoryFilename;
      a.click();
      showToast('Story card downloaded!');
    });
  }

  if (btnCopyStoryProfileLink) {
    btnCopyStoryProfileLink.addEventListener('click', () => {
      const url = getMyProfileShareUrl();
      navigator.clipboard.writeText(url)
        .then(() => showToast('Profile link copied — paste it in your IG Story Link Sticker!'))
        .catch(() => showToast(url));
    });
  }

  if (btnNativeShareStory) {
    btnNativeShareStory.addEventListener('click', async () => {
      if (!latestStoryBlob) return;
      const profileUrl = getMyProfileShareUrl();
      try { await navigator.clipboard.writeText(profileUrl); } catch (_) {}

      const titleText = modalTitle ? modalTitle.textContent : 'CineMatch Review';
      const shareCaption = `Just rated ${titleText} ${currentRating}/5 on CineMatch! View my profile: ${profileUrl}`;

      // Native Capacitor Android APK share sheet (WebView lacks navigator.share({ files }))
      const capShare = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.Share;
      if (capShare) {
        try {
          const uri = await writeStoryToCapacitor(latestStoryBlob, latestStoryFilename, 'CACHE');
          if (uri) {
            await capShare.share({
              title: titleText,
              text: shareCaption,
              url: uri,
              dialogTitle: 'Share Story Card'
            });
            return;
          }
        } catch (err) {
          if (err && /cancel/i.test(String(err.message || err))) return;
          console.error('Capacitor Share error:', err);
        }
      }

      const file = new File([latestStoryBlob], latestStoryFilename, { type: 'image/png' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        try {
          await navigator.share({
            files: [file],
            title: titleText,
            text: shareCaption,
            url: profileUrl
          });
          return;
        } catch (err) {
          if (err.name === 'AbortError') return;
        }
      }
      // Desktop fallback: download PNG + open WhatsApp with clickable profile link
      const a = document.createElement('a');
      a.href = URL.createObjectURL(latestStoryBlob);
      a.download = latestStoryFilename;
      a.click();
      window.open(`https://wa.me/?text=${encodeURIComponent(shareCaption)}`, '_blank');
      showToast('Story PNG downloaded & profile link copied for IG Sticker!');
    });
  }

  // --- Live Message Notification System (Bell Badge, Inbox Modal & Toast) ---

  function renderNotifBadge(count) {
    if (!notifBadge) return;
    if (count > 0) {
      notifBadge.textContent = count > 99 ? '99+' : String(count);
      notifBadge.style.display = 'inline-flex';
    } else {
      notifBadge.style.display = 'none';
    }
  }

  function renderInboxModal() {
    if (!inboxConversationsList) return;
    inboxConversationsList.innerHTML = '';
    if (!cachedConversations.length) {
      inboxConversationsList.innerHTML = '<p style="color:var(--text-muted);padding:16px 0;">No messages yet. Visit Community to message someone!</p>';
      return;
    }
    cachedConversations.forEach(c => {
      const row = document.createElement('div');
      row.className = `inbox-conv-row ${c.unread_count > 0 ? 'unread' : ''}`;
      const avatarInner = c.avatar_data
        ? `<img src="${c.avatar_data}" alt="@${c.sender}">`
        : c.sender.charAt(0).toUpperCase();
      const safeBody = String(c.latest_body || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      const unreadPill = c.unread_count > 0 ? `<span class="unread-dot">${c.unread_count} new</span>` : '';
      row.innerHTML = `
        <div class="user-card-avatar" style="width:42px;height:42px;font-size:16px;">${avatarInner}</div>
        <div style="flex:1;min-width:0;">
          <div style="font-weight:700;font-size:14px;color:var(--text-main);">@${c.sender}${unreadPill}</div>
          <div class="inbox-conv-preview">${safeBody}</div>
        </div>
        <span style="font-size:11px;color:var(--text-subtle);white-space:nowrap;">${formatMsgTime(c.latest_at)}</span>
      `;
      row.addEventListener('click', () => {
        if (inboxModal) inboxModal.style.display = 'none';
        openChatModal(c.sender, c.avatar_data);
      });
      inboxConversationsList.appendChild(row);
    });
  }

  async function pollUnreadMessages(silent = false) {
    if (!currentUser) return;
    try {
      const res = await fetch('/api/messages/unread');
      if (!res.ok) return;
      const data = await res.json();
      const total = data.total_unread || 0;
      cachedConversations = data.conversations || [];
      renderNotifBadge(total);

      if (!silent && lastKnownUnread !== null && total > lastKnownUnread) {
        const newestUnread = cachedConversations.find(c => c.unread_count > 0);
        if (newestUnread && newestUnread.sender !== activeChatPartner) {
          const preview = String(newestUnread.latest_body || '').slice(0, 45);
          showToast(`💬 @${newestUnread.sender}: "${preview}"`);
        }
        if (viewCommunity && viewCommunity.style.display !== 'none') {
          loadMyConnections();
        }
      }
      lastKnownUnread = total;
      if (inboxModal && inboxModal.style.display === 'flex') {
        renderInboxModal();
      }
    } catch (_) {}
  }

  function startNotifPolling() {
    pollUnreadMessages(true);
    clearInterval(notifPollTimer);
    notifPollTimer = setInterval(() => pollUnreadMessages(false), 8000);
  }

  function stopNotifPolling() {
    clearInterval(notifPollTimer);
    lastKnownUnread = null;
    cachedConversations = [];
    renderNotifBadge(0);
  }

  if (btnNotifNav && inboxModal) {
    btnNotifNav.addEventListener('click', async () => {
      if (!currentUser) return;
      inboxModal.style.display = 'flex';
      inboxConversationsList.innerHTML = '<p style="color:var(--text-muted);padding:16px 0;">✦ Loading messages…</p>';
      await pollUnreadMessages(true);
      renderInboxModal();
    });
  }
  if (closeInboxModal && inboxModal) {
    closeInboxModal.addEventListener('click', () => inboxModal.style.display = 'none');
    inboxModal.querySelector('.modal-backdrop').addEventListener('click', () => inboxModal.style.display = 'none');
  }
  if (currentUser) startNotifPolling();

  // --- Service Worker & Background Web Push (Works even when browser is closed) ---

  function urlBase64ToUint8Array(base64String) {
    const padding = '='.repeat((4 - base64String.length % 4) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  }

  function updatePushButtonUI(subscribed) {
    if (!btnEnablePush) return;
    if (subscribed) {
      btnEnablePush.textContent = '✓ Push Alerts On';
      btnEnablePush.disabled = true;
    } else {
      btnEnablePush.textContent = 'Enable Push Alerts';
      btnEnablePush.disabled = false;
    }
  }

  async function subscribeToWebPush(askPermission = false) {
    if (!currentUser || !('serviceWorker' in navigator) || !('PushManager' in window)) return;
    try {
      if (!swRegistration) {
        swRegistration = await navigator.serviceWorker.register('/sw.js');
      }
      if (Notification.permission === 'denied') return;
      if (Notification.permission !== 'granted') {
        if (!askPermission) return;
        const perm = await Notification.requestPermission();
        if (perm !== 'granted') {
          showToast('Notification permission declined.');
          return;
        }
      }

      let sub = await swRegistration.pushManager.getSubscription();
      if (!sub) {
        const keyRes = await fetch('/api/push/vapid-public-key');
        const keyData = await keyRes.json();
        if (!keyData.publicKey) return;
        sub = await swRegistration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(keyData.publicKey)
        });
      }

      const saveRes = await fetch('/api/push/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ subscription: sub.toJSON() })
      });
      if (saveRes.ok) {
        updatePushButtonUI(true);
        if (askPermission) showToast('Background push notifications enabled!');
      }
    } catch (err) {
      console.error('Web Push error:', err);
      if (askPermission) showToast('Could not enable push alerts on this browser.');
    }
  }

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').then(reg => {
      swRegistration = reg;
      if (currentUser && Notification.permission === 'granted') {
        subscribeToWebPush(false);
      }
    }).catch(console.error);

    navigator.serviceWorker.addEventListener('message', (event) => {
      if (event.data && event.data.type === 'OPEN_CHAT' && event.data.sender) {
        openChatModal(event.data.sender);
      }
    });
  }

  if (btnEnablePush) {
    btnEnablePush.addEventListener('click', () => subscribeToWebPush(true));
  }
});
