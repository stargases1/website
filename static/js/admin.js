// Admin page: sign in, edit the Track License cylinder data, save it through the admin service.
(function () {
  var API = (document.body.dataset.api || '').replace(/\/+$/, '');
  var LICENSE_URL = document.body.dataset.licenses;
  var TOKEN_KEY = 'star-admin-token';

  var $ = function (id) { return document.getElementById(id); };
  var loginView = $('login-view'), editorView = $('editor-view');
  var loginForm = $('login-form'), loginMsg = $('login-msg'), loginBtn = $('login-btn');
  var gasList = $('gas-list'), saveMsg = $('save-msg');

  var state = { gases: [], sha: null, files: [], previews: {} };
  var dirty = false;
  var pollTimer = null;

  // ---------- small helpers
  function getToken() { try { return sessionStorage.getItem(TOKEN_KEY); } catch (e) { return state.token || null; } }
  function setToken(t) {
    state.token = t;
    try { if (t) sessionStorage.setItem(TOKEN_KEY, t); else sessionStorage.removeItem(TOKEN_KEY); } catch (e) {}
  }
  function setMsg(el, text, kind) {
    el.textContent = text || '';
    el.className = el.className.replace(/\s?is-(error|ok|busy)/g, '') + (kind ? ' is-' + kind : '');
  }
  function slugify(name) {
    return String(name).toLowerCase().replace(/[₂]/g, '2').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'gas';
  }
  function uniqueId(base, ignore) {
    var taken = state.gases.filter(function (g) { return g !== ignore; }).map(function (g) { return g.id; });
    var id = base, n = 2;
    while (taken.indexOf(id) !== -1) { id = base.slice(0, 36) + '-' + n++; }
    return id;
  }
  function markDirty() { dirty = true; }

  function api(path, options) {
    options = options || {};
    var headers = options.headers || {};
    var token = getToken();
    if (token) headers.Authorization = 'Bearer ' + token;
    if (options.json !== undefined) {
      headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(options.json);
    }
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, 90000);
    return fetch(API + path, { method: options.method || 'GET', headers: headers, body: options.body, signal: controller.signal })
      .then(function (res) {
        clearTimeout(timer);
        return res.json().catch(function () { return {}; }).then(function (body) {
          if (res.status === 401 && path !== '/api/login') { signOut(body.error || 'Sign in again.'); }
          if (!res.ok) { var err = new Error(body.error || ('Something went wrong (' + res.status + '). Try again.')); err.status = res.status; throw err; }
          return body;
        });
      }, function (err) {
        clearTimeout(timer);
        throw new Error(err.name === 'AbortError'
          ? "The admin service didn't answer. Check your connection and try again."
          : "Couldn't reach the admin service. It may still be starting, or not set up on Render yet. Try again in a minute.");
      });
  }

  // While the free admin service wakes up, tell the person why it's slow.
  function slowNotice(el, after) {
    return setTimeout(function () { setMsg(el, 'Starting the admin service… this can take up to a minute after it has been idle.', 'busy'); }, after || 3000);
  }

  // ---------- sign in / out
  loginForm.addEventListener('submit', function (e) {
    e.preventDefault();
    var username = $('username').value.trim(), password = $('password').value;
    if (!username || !password) { setMsg(loginMsg, 'Enter your username and password.', 'error'); return; }
    if (!API) { setMsg(loginMsg, "The admin service address isn't set up yet.", 'error'); return; }
    loginBtn.disabled = true;
    setMsg(loginMsg, 'Signing in…', 'busy');
    var slow = slowNotice(loginMsg);
    api('/api/login', { method: 'POST', json: { username: username, password: password } })
      .then(function (body) { setToken(body.token); $('password').value = ''; return loadData(); })
      .catch(function (err) { setMsg(loginMsg, err.message, 'error'); })
      .then(function () { clearTimeout(slow); loginBtn.disabled = false; });
  });

  $('forgot-btn').addEventListener('click', function () {
    if (!API) { setMsg(loginMsg, "The admin service address isn't set up yet.", 'error'); return; }
    var btn = $('forgot-btn');
    btn.disabled = true;
    setMsg(loginMsg, 'Sending the login details…', 'busy');
    var slow = slowNotice(loginMsg);
    api('/api/forgot', { method: 'POST', json: {} })
      .then(function (body) { setMsg(loginMsg, 'Sent. The username and password are on their way to ' + body.sent_to + '. Check the spam folder if you don\'t see it.', 'ok'); })
      .catch(function (err) { setMsg(loginMsg, err.message, 'error'); })
      .then(function () { clearTimeout(slow); btn.disabled = false; });
  });

  function signOut(message) {
    setToken(null);
    dirty = false;
    editorView.hidden = true;
    loginView.hidden = false;
    $('sign-out').hidden = true;
    setMsg(loginMsg, message || '', message ? 'error' : '');
  }
  $('sign-out').addEventListener('click', function () {
    if (dirty && !confirmLeave()) return;
    signOut('');
  });

  function confirmLeave() {
    return window.confirm('You have unsaved changes. Leave without saving?');
  }
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  // ---------- load data
  function loadData() {
    setMsg(loginMsg, 'Loading cylinder data…', 'busy');
    return api('/api/cylinders').then(function (body) {
      state.gases = body.data.gases.map(function (g) {
        return { id: g.id, name: g.name, ranges: g.ranges.slice(), serials: g.serials.slice(), license: g.license, isNew: false };
      });
      state.sha = body.sha;
      state.files = body.license_files || [];
      loginView.hidden = true;
      editorView.hidden = false;
      $('sign-out').hidden = false;
      setMsg(loginMsg, '');
      setMsg(saveMsg, '');
      dirty = false;
      render();
    });
  }

  // ---------- render editor
  function render() {
    gasList.innerHTML = '';
    state.gases.forEach(function (gas) { gasList.appendChild(renderGas(gas)); });
  }

  function licenseLabel(file) {
    var owner = state.gases.filter(function (g) { return g.id + '.jpg' === file || g.id + '.png' === file || g.id + '.webp' === file || g.id + '.jpeg' === file; })[0];
    return owner ? owner.name + ' license (' + file + ')' : file;
  }

  function renderGas(gas) {
    var node = $('tpl-gas').content.firstElementChild.cloneNode(true);
    var nameInput = node.querySelector('.gas-name-input');
    nameInput.value = gas.name;
    nameInput.addEventListener('input', function () { gas.name = nameInput.value; markDirty(); });

    // ranges
    var rows = node.querySelector('.range-rows');
    function addRow(range) {
      var row = $('tpl-range').content.firstElementChild.cloneNode(true);
      var from = row.querySelector('.range-from'), to = row.querySelector('.range-to');
      from.value = range[0] == null ? '' : range[0];
      to.value = range[1] == null ? '' : range[1];
      function sync() { range[0] = from.value === '' ? null : Number(from.value); range[1] = to.value === '' ? null : Number(to.value); markDirty(); }
      from.addEventListener('input', sync);
      to.addEventListener('input', sync);
      row.querySelector('.range-remove').addEventListener('click', function () {
        gas.ranges.splice(gas.ranges.indexOf(range), 1);
        row.remove();
        markDirty();
      });
      rows.appendChild(row);
      return from;
    }
    gas.ranges.forEach(addRow);
    node.querySelector('.add-range').addEventListener('click', function () {
      var range = [null, null];
      gas.ranges.push(range);
      addRow(range).focus();
      markDirty();
    });

    // single serials
    var serials = node.querySelector('.serials-input');
    serials.value = gas.serialsText !== undefined ? gas.serialsText : gas.serials.join(', ');
    serials.addEventListener('input', function () { gas.serialsText = serials.value; markDirty(); });

    // license
    var select = node.querySelector('.license-select');
    var preview = node.querySelector('.license-preview');
    var uploadMsg = node.querySelector('.upload-msg');
    function fillSelect() {
      select.innerHTML = '';
      var none = document.createElement('option');
      none.value = ''; none.textContent = 'No image ("call us for a copy" message)';
      select.appendChild(none);
      state.files.forEach(function (f) {
        var o = document.createElement('option');
        o.value = f; o.textContent = licenseLabel(f);
        select.appendChild(o);
      });
      select.value = gas.license || '';
    }
    function showPreview() {
      preview.innerHTML = '';
      if (!gas.license) {
        var p = document.createElement('p');
        p.className = 'license-empty';
        p.textContent = 'No license image';
        preview.appendChild(p);
        return;
      }
      var a = document.createElement('a');
      var src = state.previews[gas.license] || (LICENSE_URL + gas.license + '?t=' + Date.now());
      a.href = src; a.target = '_blank'; a.rel = 'noopener';
      var img = document.createElement('img');
      img.src = src; img.alt = 'License image for ' + gas.name;
      a.appendChild(img);
      preview.appendChild(a);
    }
    fillSelect();
    showPreview();
    select.addEventListener('change', function () { gas.license = select.value || null; showPreview(); markDirty(); });

    node.querySelector('.license-file').addEventListener('change', function (e) {
      var file = e.target.files[0];
      if (!file) return;
      if (!gas.name.trim()) { setMsg(uploadMsg, 'Give the gas a name first.', 'error'); e.target.value = ''; return; }
      if (!gas.id) gas.id = uniqueId(slugify(gas.name), gas);
      var body = new FormData();
      body.append('gas_id', gas.id);
      body.append('file', file);
      setMsg(uploadMsg, 'Uploading…', 'busy');
      var slow = slowNotice(uploadMsg, 6000);
      api('/api/license', { method: 'POST', body: body })
        .then(function (res) {
          state.files = res.license_files;
          state.previews[res.file] = URL.createObjectURL(file);
          gas.license = res.file;
          markDirty();
          render();
          var card = gasList.children[state.gases.indexOf(gas)];
          setMsg(card.querySelector('.upload-msg'), 'Uploaded. Press "Save changes" to use it on Track License.', 'ok');
        })
        .catch(function (err) { setMsg(uploadMsg, err.message, 'error'); })
        .then(function () { clearTimeout(slow); e.target.value = ''; });
    });

    // delete (press twice)
    var del = node.querySelector('.delete-gas');
    var armed = null;
    del.addEventListener('click', function () {
      if (!armed) {
        del.textContent = 'Click again to delete';
        del.classList.add('is-armed');
        armed = setTimeout(function () { armed = null; del.textContent = 'Delete gas'; del.classList.remove('is-armed'); }, 4000);
        return;
      }
      clearTimeout(armed);
      state.gases.splice(state.gases.indexOf(gas), 1);
      markDirty();
      render();
      setMsg(saveMsg, gas.name + ' removed. Press "Save changes" to update the site.', 'busy');
    });

    return node;
  }

  $('add-gas').addEventListener('click', function () {
    var gas = { id: '', name: '', ranges: [[null, null]], serials: [], license: null, isNew: true };
    state.gases.push(gas);
    markDirty();
    render();
    var card = gasList.lastElementChild;
    card.scrollIntoView({ behavior: 'smooth', block: 'center' });
    card.querySelector('.gas-name-input').focus();
  });

  // ---------- save
  function collect() {
    return {
      gases: state.gases.map(function (g) {
        var text = g.serialsText !== undefined ? g.serialsText : g.serials.join(', ');
        var parts = text.split(/[\s,;]+/).filter(Boolean);
        var bad = parts.filter(function (p) { return !/^\d+$/.test(p); });
        if (bad.length) throw new Error((g.name || 'New gas') + ': "' + bad[0] + '" isn\'t a serial number. Use numbers only.');
        var ranges = g.ranges.filter(function (r) { return !(r[0] == null && r[1] == null); });
        ranges.forEach(function (r) {
          if (r[0] == null || r[1] == null) throw new Error((g.name || 'New gas') + ': fill in both numbers of each range, or remove it.');
        });
        if (!g.id) g.id = uniqueId(slugify(g.name), g);
        return { id: g.id, name: g.name.trim(), ranges: ranges, serials: parts.map(Number), license: g.license || null };
      })
    };
  }

  function save() {
    var data;
    try { data = collect(); } catch (err) { setMsg(saveMsg, err.message, 'error'); return; }
    setButtons(true);
    setMsg(saveMsg, 'Saving…', 'busy');
    var slow = slowNotice(saveMsg);
    api('/api/cylinders', { method: 'PUT', json: { data: data, sha: state.sha } })
      .then(function (body) {
        clearTimeout(slow);
        state.sha = body.sha;
        state.gases = body.data.gases.map(function (g) {
          return { id: g.id, name: g.name, ranges: g.ranges.slice(), serials: g.serials.slice(), license: g.license, isNew: false };
        });
        dirty = false;
        render();
        setMsg(saveMsg, 'Saved. Track License will show the changes in about 2 minutes.', 'ok');
        waitUntilLive(body.data);
      })
      .catch(function (err) { clearTimeout(slow); setMsg(saveMsg, err.message, 'error'); })
      .then(function () { setButtons(false); });
  }
  function setButtons(disabled) {
    ['save-top', 'save-bottom', 'add-gas'].forEach(function (id) { $(id).disabled = disabled; });
  }
  $('save-top').addEventListener('click', save);
  $('save-bottom').addEventListener('click', save);

  // After saving, check the live site until it shows the new data.
  // JSON text with object keys in a fixed order, so two copies of the same data compare equal.
  function canonical(value) {
    if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
    if (value && typeof value === 'object') {
      return '{' + Object.keys(value).sort().map(function (k) { return JSON.stringify(k) + ':' + canonical(value[k]); }).join(',') + '}';
    }
    return JSON.stringify(value);
  }

  function waitUntilLive(saved) {
    clearInterval(pollTimer);
    var want = canonical(saved), tries = 0;
    pollTimer = setInterval(function () {
      tries++;
      fetch('/cylinder-data.json?t=' + Date.now(), { cache: 'no-store' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (live) {
          if (live && canonical(live) === want) {
            clearInterval(pollTimer);
            setMsg(saveMsg, 'Saved and live: Track License now shows these changes.', 'ok');
          } else if (tries >= 36) {
            clearInterval(pollTimer);
            setMsg(saveMsg, "Saved. The site is taking longer than usual to update; check Track License in a few minutes.", 'ok');
          }
        })
        .catch(function () {});
    }, 10000);
  }

  // ---------- start
  if (getToken()) {
    loginView.hidden = true;
    loadData().catch(function (err) { signOut(err.status === 401 ? '' : err.message); });
  }
})();
