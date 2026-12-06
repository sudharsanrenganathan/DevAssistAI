/**
 * Context DNA — shared JS utility for DevAssist AI
 * Provides: thinking animation, event emission, profile helpers.
 * Include AFTER auth-guard.js on any page that uses personalization.
 */

/* ─── Thinking animation ──────────────────────────────────────────── */

/**
 * Start the Context DNA thinking animation and return a handle immediately.
 * The API fetch and step animation run in the background (parallel with the
 * main AI request) so this function never blocks the caller.
 *
 * @param {string} feature  - Feature name: "circuit" | "global_chat" | "secret_ai" etc.
 * @param {string} query    - The user's query (used to build relevant steps).
 * @param {HTMLElement} scrollEl - The chat scroll container to append the bubble to.
 * @returns {{ el: HTMLElement, resolve: function(elapsed: number) }}
 *   Call resolve(elapsed) to mark done and show "Thought for Xs".
 */
function startDnaThinking(feature, query, scrollEl) {
  // Build the bubble immediately with a spinner — synchronous, no await
  var bubble = document.createElement('div');
  bubble.className = 'dna-think';
  bubble.innerHTML =
    '<div class="dna-think-hd" onclick="this.parentElement.classList.toggle(\'collapsed\')">' +
      '<span class="dna-spin"></span>' +
      '<span class="dna-think-lbl">Thinking with Context DNA</span>' +
      '<span class="dna-elapsed"></span>' +
      '<span class="dna-chev">▼</span>' +
    '</div>' +
    '<div class="dna-think-body"><div class="dna-steps"></div></div>';
  scrollEl.appendChild(bubble);
  scrollEl.scrollTop = scrollEl.scrollHeight;

  var stepsEl = bubble.querySelector('.dna-steps');
  var elapsedEl = bubble.querySelector('.dna-elapsed');
  var labelEl  = bubble.querySelector('.dna-think-lbl');
  var spinEl   = bubble.querySelector('.dna-spin');
  var startMs  = Date.now();
  var timer    = setInterval(function() {
    var s = Math.round((Date.now() - startMs) / 1000);
    elapsedEl.textContent = s + 's';
  }, 500);
  var cancelled = false;

  // Fetch steps + run animation entirely in background — never blocks caller
  (async function() {
    var steps = ['Accessing Context DNA...', 'Building personalized response...'];
    try {
      var r = await authFetch('/api/context-dna/think?feature=' +
          encodeURIComponent(feature) + '&query=' + encodeURIComponent((query || '').slice(0, 120)));
      if (r.ok) {
        var d = await r.json();
        if (d.steps && d.steps.length) steps = d.steps;
      }
    } catch (_) {}

    for (var i = 0; i < steps.length && !cancelled; i++) {
      var row = document.createElement('div');
      row.className = 'dna-step';
      row.innerHTML = '<span class="dna-step-dot">◦</span><span>' +
          escHtml(steps[i]) + '</span>';
      stepsEl.appendChild(row);
      scrollEl.scrollTop = scrollEl.scrollHeight;
      await sleep(450);
    }
  })();

  return {
    el: bubble,
    resolve: function(elapsed) {
      cancelled = true;
      clearInterval(timer);
      var s = elapsed != null ? elapsed : Math.round((Date.now() - startMs) / 1000);
      spinEl.style.display = 'none';
      labelEl.textContent = 'Thought for ' + s + 's';
      elapsedEl.textContent = '';
      bubble.classList.add('collapsed');
    }
  };
}

function sleep(ms) { return new Promise(function(r){ setTimeout(r, ms); }); }

function escHtml(t) {
  return String(t || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

/* ─── Event emission ──────────────────────────────────────────────── */

/**
 * Fire-and-forget: record a Context DNA event.
 * Never throws — logging failure must not break the user flow.
 */
function emitDnaEvent(feature, eventType, summary, metadata) {
  authFetch('/api/context-dna/event', {
    method: 'POST',
    body: JSON.stringify({
      feature: feature,
      event_type: eventType,
      summary: (summary || '').slice(0, 400),
      metadata: metadata || {}
    })
  }).catch(function() {});
}

/* ─── Profile helpers ─────────────────────────────────────────────── */

async function getDnaProfile() {
  try {
    var r = await authFetch('/api/context-dna/profile');
    if (r.ok) return await r.json();
  } catch (_) {}
  return null;
}

async function saveDnaProfile(data) {
  return authFetch('/api/context-dna/profile', {
    method: 'PUT',
    body: JSON.stringify(data)
  });
}

/* ─── Shared CSS (injected once) ─────────────────────────────────── */

(function injectDnaStyles() {
  if (document.getElementById('dna-styles')) return;
  var s = document.createElement('style');
  s.id = 'dna-styles';
  s.textContent = `
/* ── Context DNA thinking bubble ── */
.dna-think {
  align-self: flex-start;
  max-width: 94%;
  background: rgba(124,58,237,0.07);
  border: 1px solid rgba(124,58,237,0.3);
  border-radius: 12px 12px 12px 2px;
  font-size: 13px;
  overflow: hidden;
  transition: border-color .2s;
}
.dna-think-hd {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  cursor: pointer;
  user-select: none;
  color: #c084fc;
  font-size: 12.5px;
  font-weight: 500;
}
.dna-think-hd:hover { background: rgba(124,58,237,0.1); }
.dna-elapsed { font-size: 11px; color: #94a3b8; margin-left: 2px; }
.dna-chev { margin-left: auto; font-size: 10px; color: #94a3b8; transition: transform .2s; }
.dna-think.collapsed .dna-chev { transform: rotate(-90deg); }
.dna-think-body { padding: 2px 14px 12px 14px; }
.dna-think.collapsed .dna-think-body { display: none; }
.dna-steps { display: flex; flex-direction: column; gap: 5px; }
.dna-step {
  display: flex; align-items: flex-start; gap: 8px;
  color: #94a3b8; font-size: 12px; line-height: 1.4;
  animation: dnaFadeIn .3s ease;
}
.dna-step-dot { color: #7c3aed; flex-shrink: 0; margin-top: 1px; }
@keyframes dnaFadeIn { from { opacity:0; transform:translateY(4px); } to { opacity:1; transform:none; } }

/* spinner */
.dna-spin {
  width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0;
  border: 2px solid rgba(192,132,252,0.3);
  border-top-color: #c084fc;
  animation: dna-spin .7s linear infinite;
}
@keyframes dna-spin { to { transform: rotate(360deg); } }

/* DNA badge in nav */
.dna-nav-badge {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11px; color: #c084fc;
  background: rgba(124,58,237,0.15); border: 1px solid rgba(124,58,237,0.35);
  padding: 3px 10px; border-radius: 20px; cursor: pointer; text-decoration: none;
}
.dna-nav-badge:hover { background: rgba(124,58,237,0.25); }
`;
  document.head.appendChild(s);
})();
