/* ==========================================================================
   Capterra Mock - Main JavaScript
   ========================================================================== */

(function () {
  'use strict';

  /* -----------------------------------------------------------------------
   * Utility helpers
   * --------------------------------------------------------------------- */
  function qs(sel, ctx) {
    return (ctx || document).querySelector(sel);
  }

  function qsa(sel, ctx) {
    return Array.from((ctx || document).querySelectorAll(sel));
  }

  function on(el, evt, handler, opts) {
    if (el) el.addEventListener(evt, handler, opts || false);
  }

  function debounce(fn, ms) {
    var timer;
    return function () {
      var ctx = this, args = arguments;
      clearTimeout(timer);
      timer = setTimeout(function () { fn.apply(ctx, args); }, ms);
    };
  }

  /* -----------------------------------------------------------------------
   * Toast Notifications
   * --------------------------------------------------------------------- */
  var Toast = (function () {
    var container;

    function getContainer() {
      if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
      }
      return container;
    }

    function show(message, type) {
      type = type || 'info';
      var icons = { success: '\u2713', error: '\u2717', info: '\u24D8' };
      var toast = document.createElement('div');
      toast.className = 'toast toast-' + type;
      toast.innerHTML =
        '<span class="toast-icon">' + (icons[type] || '') + '</span>' +
        '<span class="toast-message">' + message + '</span>' +
        '<button class="toast-close" aria-label="Close">&times;</button>';

      getContainer().appendChild(toast);

      var closeBtn = toast.querySelector('.toast-close');
      on(closeBtn, 'click', function () { remove(toast); });

      setTimeout(function () { remove(toast); }, 4500);
    }

    function remove(toast) {
      if (!toast || !toast.parentNode) return;
      toast.classList.add('removing');
      setTimeout(function () {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 300);
    }

    return { show: show };
  })();

  // Expose globally so templates can use it
  window.Toast = Toast;

  /* -----------------------------------------------------------------------
   * Mobile Menu Toggle
   * --------------------------------------------------------------------- */
  function initMobileMenu() {
    var toggle = qs('.mobile-menu-toggle');
    var nav = qs('.header-nav');
    if (!toggle || !nav) return;

    on(toggle, 'click', function () {
      toggle.classList.toggle('active');
      nav.classList.toggle('active');
    });

    // Close menu when clicking outside
    on(document, 'click', function (e) {
      if (!toggle.contains(e.target) && !nav.contains(e.target)) {
        toggle.classList.remove('active');
        nav.classList.remove('active');
      }
    });
  }

  /* -----------------------------------------------------------------------
   * Search Autocomplete
   * --------------------------------------------------------------------- */
  function initSearchAutocomplete() {
    var input = qs('.header-search input[type="search"], .header-search input[type="text"]');
    if (!input) return;

    var wrapper = input.closest('.header-search');
    var dropdown = qs('.autocomplete-dropdown', wrapper);

    // Create dropdown if it does not exist in the markup
    if (!dropdown) {
      dropdown = document.createElement('div');
      dropdown.className = 'autocomplete-dropdown';
      wrapper.appendChild(dropdown);
    }

    var currentRequest = null;
    var highlightedIndex = -1;

    function renderItems(items) {
      if (!items || items.length === 0) {
        dropdown.classList.remove('active');
        return;
      }
      dropdown.innerHTML = items.map(function (item, i) {
        var icon = item.icon || item.name.charAt(0).toUpperCase();
        var cat = item.category ? '<span class="item-category">' + escapeHtml(item.category) + '</span>' : '';
        return '<div class="autocomplete-item" data-index="' + i + '" data-url="' + escapeHtml(item.url || '#') + '">' +
          '<span class="item-icon">' + escapeHtml(icon) + '</span>' +
          '<span class="item-text">' + escapeHtml(item.name) + cat + '</span>' +
          '</div>';
      }).join('');
      dropdown.classList.add('active');
      highlightedIndex = -1;
    }

    function fetchSuggestions(query) {
      if (currentRequest) currentRequest.abort();

      if (!query || query.length < 2) {
        dropdown.classList.remove('active');
        return;
      }

      currentRequest = new XMLHttpRequest();
      currentRequest.open('GET', '/api/search-suggestions?q=' + encodeURIComponent(query));
      currentRequest.onload = function () {
        if (currentRequest.status >= 200 && currentRequest.status < 300) {
          try {
            var data = JSON.parse(currentRequest.responseText);
            renderItems(data.suggestions || data);
          } catch (e) {
            dropdown.classList.remove('active');
          }
        }
      };
      currentRequest.onerror = function () {
        dropdown.classList.remove('active');
      };
      currentRequest.send();
    }

    var debouncedFetch = debounce(fetchSuggestions, 250);

    on(input, 'input', function () {
      debouncedFetch(input.value.trim());
    });

    on(input, 'focus', function () {
      if (dropdown.children.length > 0 && input.value.trim().length >= 2) {
        dropdown.classList.add('active');
      }
    });

    // Keyboard navigation
    on(input, 'keydown', function (e) {
      var items = qsa('.autocomplete-item', dropdown);
      if (!items.length) return;

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        highlightedIndex = Math.min(highlightedIndex + 1, items.length - 1);
        updateHighlight(items);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        highlightedIndex = Math.max(highlightedIndex - 1, 0);
        updateHighlight(items);
      } else if (e.key === 'Enter' && highlightedIndex >= 0) {
        e.preventDefault();
        var url = items[highlightedIndex].getAttribute('data-url');
        if (url && url !== '#') window.location.href = url;
      } else if (e.key === 'Escape') {
        dropdown.classList.remove('active');
      }
    });

    function updateHighlight(items) {
      items.forEach(function (el, idx) {
        el.classList.toggle('highlighted', idx === highlightedIndex);
      });
    }

    // Click on suggestion
    on(dropdown, 'click', function (e) {
      var item = e.target.closest('.autocomplete-item');
      if (item) {
        var url = item.getAttribute('data-url');
        if (url && url !== '#') {
          window.location.href = url;
        } else {
          var text = item.querySelector('.item-text');
          if (text) input.value = text.textContent;
          dropdown.classList.remove('active');
        }
      }
    });

    // Close dropdown on outside click
    on(document, 'click', function (e) {
      if (!wrapper.contains(e.target)) {
        dropdown.classList.remove('active');
      }
    });
  }

  /* -----------------------------------------------------------------------
   * Sort Dropdown Handler
   * --------------------------------------------------------------------- */
  function initSortDropdown() {
    var sortSelect = qs('.sort-bar select');
    if (!sortSelect) return;

    on(sortSelect, 'change', function () {
      var url = new URL(window.location.href);
      url.searchParams.set('sort', sortSelect.value);
      url.searchParams.delete('page'); // reset to page 1
      window.location.href = url.toString();
    });
  }

  /* -----------------------------------------------------------------------
   * Filter Form Submission
   * --------------------------------------------------------------------- */
  function initFilters() {
    var sidebar = qs('.filter-sidebar');
    if (!sidebar) return;

    // Apply button
    var applyBtn = qs('.btn-apply', sidebar);
    if (applyBtn) {
      on(applyBtn, 'click', function (e) {
        e.preventDefault();
        applyFilters();
      });
    }

    // Clear button
    var clearBtn = qs('.btn-clear', sidebar);
    if (clearBtn) {
      on(clearBtn, 'click', function (e) {
        e.preventDefault();
        clearFilters();
      });
    }

    // Collapsible sections
    qsa('.filter-section-title .toggle-icon', sidebar).forEach(function (icon) {
      on(icon, 'click', function () {
        icon.classList.toggle('collapsed');
        var body = icon.closest('.filter-section').querySelector('.filter-group');
        if (body) body.style.display = icon.classList.contains('collapsed') ? 'none' : '';
      });
    });

    // Mobile filter toggle
    var filterToggle = qs('.filter-toggle-mobile', sidebar);
    if (filterToggle) {
      on(filterToggle, 'click', function () {
        sidebar.classList.toggle('mobile-hidden');
      });
    }

    function applyFilters() {
      var url = new URL(window.location.href);
      // Remove existing filter params
      var keysToRemove = [];
      url.searchParams.forEach(function (_v, k) {
        if (k !== 'q' && k !== 'sort') keysToRemove.push(k);
      });
      keysToRemove.forEach(function (k) { url.searchParams.delete(k); });

      // Collect checked checkboxes
      qsa('input[type="checkbox"]:checked', sidebar).forEach(function (cb) {
        if (cb.name && !cb.name.startsWith('compare')) {
          url.searchParams.append(cb.name, cb.value);
        }
      });

      // Collect selects
      qsa('select', sidebar).forEach(function (sel) {
        if (sel.name && sel.value) {
          url.searchParams.set(sel.name, sel.value);
        }
      });

      // Collect range inputs
      qsa('.filter-range input', sidebar).forEach(function (inp) {
        if (inp.name && inp.value) {
          url.searchParams.set(inp.name, inp.value);
        }
      });

      url.searchParams.delete('page');
      window.location.href = url.toString();
    }

    function clearFilters() {
      var url = new URL(window.location.href);
      var q = url.searchParams.get('q');
      url.search = '';
      if (q) url.searchParams.set('q', q);
      window.location.href = url.toString();
    }
  }

  /* -----------------------------------------------------------------------
   * Star Rating Selector (Write Review Form)
   * --------------------------------------------------------------------- */
  function initStarSelector() {
    qsa('.star-selector').forEach(function (selector) {
      var labels = qsa('label', selector);
      var inputs = qsa('input', selector);

      labels.forEach(function (label) {
        on(label, 'mouseenter', function () {
          var val = parseInt(label.getAttribute('for').replace('star', ''), 10) || 0;
          highlightStars(labels, val);
        });

        on(label, 'mouseleave', function () {
          // Restore to checked value
          var checked = qs('input:checked', selector);
          var val = checked ? parseInt(checked.value, 10) : 0;
          highlightStars(labels, val);
        });
      });

      inputs.forEach(function (inp) {
        on(inp, 'change', function () {
          highlightStars(labels, parseInt(inp.value, 10));
        });
      });
    });

    function highlightStars(labels, rating) {
      // Labels are in reverse order (RTL trick), so label index 0 = star 5
      labels.forEach(function (label) {
        var starVal = parseInt(label.getAttribute('for').replace('star', ''), 10) || 0;
        label.style.color = starVal <= rating ? 'var(--color-star)' : 'var(--color-star-empty)';
      });
    }
  }

  /* -----------------------------------------------------------------------
   * Compare Product Functionality
   * --------------------------------------------------------------------- */
  function initCompare() {
    var compareBar = qs('.compare-bar');
    var selected = new Set();
    var MAX_COMPARE = 4;

    if (!compareBar) {
      // Create compare bar dynamically
      compareBar = document.createElement('div');
      compareBar.className = 'compare-bar';
      compareBar.innerHTML =
        '<span class="compare-count"></span>' +
        '<button class="btn-compare">Compare Now</button>' +
        '<button class="btn-clear-compare">Clear All</button>';
      document.body.appendChild(compareBar);
    }

    var countEl = qs('.compare-count', compareBar);
    var compareBtn = qs('.btn-compare', compareBar);
    var clearBtn = qs('.btn-clear-compare', compareBar);

    // Listen for compare checkboxes
    on(document, 'change', function (e) {
      var cb = e.target.closest('.compare-checkbox input[type="checkbox"]');
      if (!cb) return;

      var productId = cb.value || cb.getAttribute('data-product-id');
      if (!productId) return;

      if (cb.checked) {
        if (selected.size >= MAX_COMPARE) {
          cb.checked = false;
          Toast.show('You can compare up to ' + MAX_COMPARE + ' products at a time.', 'error');
          return;
        }
        selected.add(productId);
      } else {
        selected.delete(productId);
      }

      updateCompareBar();
    });

    function updateCompareBar() {
      if (selected.size >= 2) {
        compareBar.classList.add('active');
        countEl.textContent = selected.size + ' products selected';
      } else {
        compareBar.classList.remove('active');
      }
    }

    // Compare button click
    on(compareBtn, 'click', function () {
      if (selected.size < 2) return;
      var ids = Array.from(selected).join(',');
      window.location.href = '/compare?products=' + encodeURIComponent(ids);
    });

    // Clear all
    on(clearBtn, 'click', function () {
      selected.clear();
      qsa('.compare-checkbox input[type="checkbox"]').forEach(function (cb) {
        cb.checked = false;
      });
      updateCompareBar();
    });

    // Expose for modal usage
    window.CompareProducts = {
      getSelected: function () { return Array.from(selected); },
      clear: function () {
        selected.clear();
        qsa('.compare-checkbox input[type="checkbox"]').forEach(function (cb) {
          cb.checked = false;
        });
        updateCompareBar();
      }
    };
  }

  /* -----------------------------------------------------------------------
   * Compare Modal
   * --------------------------------------------------------------------- */
  function initCompareModal() {
    var overlay = qs('.modal-overlay');
    if (!overlay) return;

    var closeBtn = qs('.modal-close', overlay);

    function openModal() {
      overlay.classList.add('active');
      document.body.style.overflow = 'hidden';
    }

    function closeModal() {
      overlay.classList.remove('active');
      document.body.style.overflow = '';
    }

    if (closeBtn) {
      on(closeBtn, 'click', closeModal);
    }

    on(overlay, 'click', function (e) {
      if (e.target === overlay) closeModal();
    });

    on(document, 'keydown', function (e) {
      if (e.key === 'Escape' && overlay.classList.contains('active')) {
        closeModal();
      }
    });

    window.CompareModal = { open: openModal, close: closeModal };
  }

  /* -----------------------------------------------------------------------
   * Pagination (Optional AJAX)
   * --------------------------------------------------------------------- */
  function initPagination() {
    var paginationContainer = qs('.pagination');
    if (!paginationContainer) return;

    var productList = qs('.product-list');

    on(paginationContainer, 'click', function (e) {
      e.preventDefault();
      var link = e.target.closest('a');
      if (!link || link.classList.contains('disabled') || link.classList.contains('active')) return;

      var url = link.getAttribute('href');
      if (!url) return;

      // If the product list is present, attempt AJAX pagination
      if (productList && window.fetch) {
        loadPage(url);
      } else {
        window.location.href = url;
      }
    });

    function loadPage(url) {
      productList.style.opacity = '0.5';

      fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
        .then(function (res) {
          if (!res.ok) throw new Error('Network response was not ok');
          return res.text();
        })
        .then(function (html) {
          var parser = new DOMParser();
          var doc = parser.parseFromString(html, 'text/html');
          var newList = doc.querySelector('.product-list');
          var newPag = doc.querySelector('.pagination');

          if (newList) productList.innerHTML = newList.innerHTML;
          if (newPag) paginationContainer.innerHTML = newPag.innerHTML;

          productList.style.opacity = '1';
          window.history.pushState(null, '', url);
          window.scrollTo({ top: productList.offsetTop - 80, behavior: 'smooth' });
        })
        .catch(function () {
          // Fallback to full page load
          window.location.href = url;
        });
    }

    // Handle browser back/forward
    on(window, 'popstate', function () {
      window.location.reload();
    });
  }

  /* -----------------------------------------------------------------------
   * Login / Register / Write-Review Form Handling
   * --------------------------------------------------------------------- */
  function initForms() {
    // Login form
    var loginForm = qs('#login-form');
    if (loginForm) {
      on(loginForm, 'submit', function (e) {
        e.preventDefault();
        if (!validateForm(loginForm)) return;

        var formData = new FormData(loginForm);
        submitForm('/api/login', formData, loginForm, function (data) {
          if (data.success) {
            Toast.show('Logged in successfully!', 'success');
            setTimeout(function () {
              window.location.href = data.redirect || '/';
            }, 800);
          } else {
            Toast.show(data.message || 'Login failed. Please try again.', 'error');
          }
        });
      });
    }

    // Register form
    var registerForm = qs('#register-form');
    if (registerForm) {
      on(registerForm, 'submit', function (e) {
        e.preventDefault();
        if (!validateForm(registerForm)) return;

        // Password match check
        var pw = qs('input[name="password"]', registerForm);
        var pw2 = qs('input[name="password_confirm"]', registerForm);
        if (pw && pw2 && pw.value !== pw2.value) {
          showFieldError(pw2, 'Passwords do not match');
          return;
        }

        var formData = new FormData(registerForm);
        submitForm('/api/register', formData, registerForm, function (data) {
          if (data.success) {
            Toast.show('Account created! Redirecting...', 'success');
            setTimeout(function () {
              window.location.href = data.redirect || '/login';
            }, 800);
          } else {
            Toast.show(data.message || 'Registration failed.', 'error');
          }
        });
      });
    }

    // Write review form
    var reviewForm = qs('#write-review-form');
    if (reviewForm) {
      on(reviewForm, 'submit', function (e) {
        e.preventDefault();
        if (!validateForm(reviewForm)) return;

        // Ensure a star rating is selected
        var starInput = qs('.star-selector input:checked', reviewForm);
        if (!starInput) {
          Toast.show('Please select a star rating.', 'error');
          return;
        }

        var formData = new FormData(reviewForm);
        submitForm('/api/reviews', formData, reviewForm, function (data) {
          if (data.success) {
            Toast.show('Review submitted successfully! It will appear after moderation.', 'success');
            reviewForm.reset();
            // Reset star display
            qsa('.star-selector label', reviewForm).forEach(function (l) {
              l.style.color = 'var(--color-star-empty)';
            });
          } else {
            Toast.show(data.message || 'Failed to submit review.', 'error');
          }
        });
      });
    }

    // Logout button
    var logoutBtn = qs('.btn-logout, [data-action="logout"]');
    if (logoutBtn) {
      on(logoutBtn, 'click', function (e) {
        e.preventDefault();
        fetch('/api/logout', { method: 'POST', credentials: 'same-origin' })
          .then(function () {
            Toast.show('Logged out.', 'info');
            setTimeout(function () { window.location.href = '/'; }, 600);
          })
          .catch(function () {
            window.location.href = '/';
          });
      });
    }
  }

  function submitForm(url, formData, form, onSuccess) {
    var btn = qs('.btn-submit, button[type="submit"]', form);
    if (btn) {
      btn.disabled = true;
      btn.setAttribute('data-original-text', btn.textContent);
      btn.textContent = 'Please wait...';
    }

    fetch(url, {
      method: 'POST',
      body: formData,
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        onSuccess(data);
      })
      .catch(function () {
        Toast.show('A network error occurred. Please try again.', 'error');
      })
      .finally(function () {
        if (btn) {
          btn.disabled = false;
          btn.textContent = btn.getAttribute('data-original-text') || 'Submit';
        }
      });
  }

  function validateForm(form) {
    var valid = true;

    // Clear previous errors
    qsa('.form-control.error', form).forEach(function (el) {
      el.classList.remove('error');
    });
    qsa('.form-error.visible', form).forEach(function (el) {
      el.classList.remove('visible');
    });

    // Required fields
    qsa('[required]', form).forEach(function (field) {
      if (!field.value.trim()) {
        showFieldError(field, 'This field is required');
        valid = false;
      }
    });

    // Email validation
    qsa('input[type="email"]', form).forEach(function (field) {
      if (field.value && !isValidEmail(field.value)) {
        showFieldError(field, 'Please enter a valid email address');
        valid = false;
      }
    });

    // Password minimum length
    qsa('input[type="password"]', form).forEach(function (field) {
      if (field.value && field.value.length < 6) {
        showFieldError(field, 'Password must be at least 6 characters');
        valid = false;
      }
    });

    return valid;
  }

  function showFieldError(field, message) {
    field.classList.add('error');
    var errorEl = field.parentNode.querySelector('.form-error');
    if (errorEl) {
      errorEl.textContent = message;
      errorEl.classList.add('visible');
    }

    // Clear error on input
    var handler = function () {
      field.classList.remove('error');
      if (errorEl) errorEl.classList.remove('visible');
      field.removeEventListener('input', handler);
    };
    on(field, 'input', handler);
  }

  function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  }

  /* -----------------------------------------------------------------------
   * HTML-escape helper
   * --------------------------------------------------------------------- */
  function escapeHtml(str) {
    var div = document.createElement('div');
    div.appendChild(document.createTextNode(str || ''));
    return div.innerHTML;
  }

  /* -----------------------------------------------------------------------
   * Initialize everything on DOM ready
   * --------------------------------------------------------------------- */
  function init() {
    initMobileMenu();
    initSearchAutocomplete();
    initSortDropdown();
    initFilters();
    initStarSelector();
    initCompare();
    initCompareModal();
    initPagination();
    initForms();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
