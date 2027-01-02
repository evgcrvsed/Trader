const CODE_LIFETIME = 30;

async function api(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error('Кабинет не отвечает. Проверь, что бот запущен.');
  }
  if (response.status === 401) location.href = '/login';
  const data = await response.json().catch(() => ({}));
  if (response.status === 422) throw new Error('Файл или данные не подходят');
  if (!response.ok) throw new Error(data.detail || 'Что-то пошло не так, подробности в логах');
  return data;
}

function show(element, text, kind = '') {
  element.textContent = text;
  element.className = `note ${kind}`;
  element.hidden = false;
}

function watchCode(card) {
  const box = card.querySelector('[data-code]');
  const value = box.querySelector('[data-value]');
  const bar = box.querySelector('[data-bar]');
  const hint = box.querySelector('[data-hint]');
  const usualHint = hint.textContent;
  let expiresAt = 0;
  let isLoading = false;

  async function tick() {
    const left = Math.max(0, (expiresAt - Date.now()) / 1000);
    bar.style.width = `${(left / CODE_LIFETIME) * 100}%`;
    bar.classList.toggle('late', left < 6);
    if (left > 0 || isLoading) return;

    isLoading = true;
    try {
      const answer = await api(`/api/accounts/${card.dataset.account}/code`);
      value.textContent = answer.code;
      expiresAt = Date.now() + answer.seconds_left * 1000;
      if (hint.dataset.isError) hint.textContent = usualHint;
      delete hint.dataset.isError;
    } catch (error) {
      value.textContent = '·····';
      hint.textContent = error.message;
      hint.dataset.isError = 'yes';
      expiresAt = Date.now() + 5000;
    } finally {
      isLoading = false;
    }
  }

  box.addEventListener('click', async () => {
    await navigator.clipboard.writeText(value.textContent);
    hint.textContent = 'Скопировано';
    setTimeout(() => { hint.textContent = usualHint; }, 1500);
  });

  tick();
  setInterval(tick, 500);
}

function watchLogin(card) {
  const button = card.querySelector('[data-login]');
  const message = card.querySelector('[data-message]');
  const status = card.querySelector('[data-status]');

  button.addEventListener('click', async () => {
    button.disabled = true;
    button.textContent = 'Вхожу…';
    message.hidden = true;
    try {
      const answer = await api(`/api/accounts/${card.dataset.account}/login`, { method: 'POST' });
      card.querySelector('[data-balance]').textContent = answer.balance;
      card.querySelector('[data-checked]').textContent = 'только что';
      status.textContent = 'вход выполнен';
      status.classList.add('on');
      show(message, 'Вход работает', 'good');
    } catch (error) {
      status.textContent = 'вход не удался';
      status.classList.remove('on');
      show(message, error.message, 'bad');
    } finally {
      button.disabled = false;
      button.textContent = 'Проверить вход';
    }
  });
}

function watchTrading(cards) {
  let tradingId = null;

  function render(state) {
    tradingId = state.account_id;
    for (const card of cards) {
      const button = card.querySelector('[data-trading]');
      const isMine = String(tradingId) === card.dataset.account;
      button.disabled = tradingId !== null && !isMine;
      button.textContent = isMine ? 'Остановить торговлю' : 'Запустить торговлю';
      button.classList.toggle('main', !isMine);
      button.classList.toggle('bad', isMine);
      card.querySelector('[data-activity]').textContent = isMine ? state.activity || 'Запускаюсь…' : '';
    }
  }

  async function refresh() {
    try {
      render(await api('/api/trading'));
    } catch { /* кабинет перезапускается, спросим ещё раз */ }
  }

  for (const card of cards) {
    const button = card.querySelector('[data-trading]');
    button.addEventListener('click', async () => {
      const isOn = tradingId === null;
      if (isOn && !confirm('Бот начнёт торговать по правилам со страниц «Торговля» и «Закупка». Запустить?')) return;
      button.disabled = true;
      button.textContent = isOn ? 'Запускаю…' : 'Останавливаю…';
      try {
        render(await api(`/api/accounts/${card.dataset.account}/trading`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ is_on: isOn }),
        }));
      } catch (error) {
        show(card.querySelector('[data-message]'), error.message, 'bad');
        refresh();
      }
    });
  }
  refresh();
  setInterval(refresh, 3000);
}

async function moveAccount(text, hint) {
  hint.textContent = 'Переношу…';
  try {
    await api('/api/accounts/import', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: text });
    location.href = '/';
  } catch (error) {
    hint.textContent = error.message;
  }
}

function watchMafile(form) {
  const input = form.querySelector('[data-mafile]');
  const hint = form.querySelector('[data-mafile-hint]');

  input.addEventListener('change', async () => {
    try {
      const text = await input.files[0].text();
      const data = JSON.parse(text);
      if (data.account && !location.pathname.endsWith('/new')) throw new Error();
      if (data.account) {
        await moveAccount(text, hint);
        return;
      }
      if (!data.shared_secret || !data.identity_secret) throw new Error();
      form.elements.shared_secret.value = data.shared_secret;
      form.elements.identity_secret.value = data.identity_secret;
      if (data.account_name) form.elements.login.value = data.account_name;
      // Steam ID не помещается в число JavaScript без потери точности, поэтому берём его из текста
      const steamId = text.match(/"steam_?id"\s*:\s*"?(7656\d{13})/i);
      if (steamId) form.elements.steam_id.value = steamId[1];
      hint.textContent = steamId ? 'Готово: секреты и Steam ID заполнены' : 'Секреты заполнены, Steam ID впиши сам';
    } catch {
      hint.textContent = 'Это не maFile или он зашифрован';
    }
  });
}

async function watchConfirmations(box) {
  const message = box.querySelector('[data-message]');
  const list = box.querySelector('[data-list]');
  const url = `/api/accounts/${box.dataset.confirmations}/confirmations`;

  function addItem(item) {
    const row = document.createElement('li');
    const text = document.createElement('div');
    const title = document.createElement('h2');
    title.textContent = item.headline || 'Подтверждение';
    const summary = document.createElement('p');
    summary.className = 'muted';
    summary.textContent = item.summary;
    text.append(title, summary);

    const actions = document.createElement('div');
    actions.className = 'actions';
    for (const [label, accept, kind] of [['Подтвердить', true, 'main'], ['Отклонить', false, 'bad']]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `button ${kind}`;
      button.textContent = label;
      button.addEventListener('click', async () => {
        for (const other of actions.children) other.disabled = true;
        try {
          await api(`${url}/${item.data_confid}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ accept }),
          });
          row.remove();
          message.textContent = list.children.length ? `Ждут ответа: ${list.children.length}` : 'Больше подтверждать нечего';
        } catch (error) {
          message.textContent = error.message;
          for (const other of actions.children) other.disabled = false;
        }
      });
      actions.append(button);
    }
    row.append(text, actions);
    list.append(row);
  }

  try {
    const items = await api(url);
    message.textContent = items.length ? `Ждут ответа: ${items.length}` : 'Подтверждать нечего';
    items.forEach(addItem);
  } catch (error) {
    message.textContent = error.message;
  }
}

function watchProxies(box) {
  const button = box.querySelector('[data-check-all]');

  async function check(row) {
    const status = row.querySelector('[data-status]');
    status.className = 'status';
    status.textContent = 'проверяю…';
    try {
      const answer = await api(`/api/proxies/${row.dataset.proxy}/check`, { method: 'POST' });
      status.classList.add(answer.is_working ? 'on' : 'off');
      status.textContent = answer.is_working ? `работает, ${answer.latency} мс` : answer.error;
      return answer.is_working;
    } catch (error) {
      status.classList.add('off');
      status.textContent = error.message;
      return false;
    }
  }

  button.addEventListener('click', async () => {
    button.disabled = true;
    const results = await Promise.all([...box.querySelectorAll('[data-proxy]')].map(check));
    button.textContent = `Проверить все (работает ${results.filter(Boolean).length} из ${results.length})`;
    button.disabled = false;
  });
}

function watchLots(box) {
  const search = box.querySelector('[data-search]');
  const game = box.querySelector('select[data-game]');
  const demand = box.querySelector('select[data-demand]');
  const order = box.querySelector('[data-order]');
  const levels = [...demand.options].map((option) => option.value);
  const orders = {
    hot: (a, b) => levels.indexOf(a.dataset.demand) - levels.indexOf(b.dataset.demand) || b.dataset.price - a.dataset.price,
    expensive: (a, b) => b.dataset.price - a.dataset.price,
    cheap: (a, b) => a.dataset.price - b.dataset.price,
    fresh: (a, b) => b.dataset.time - a.dataset.time,
  };
  const loaded = {};

  function arrange() {
    const list = box.querySelector('[data-part=list]');
    const cards = [...list.querySelectorAll('[data-id]')].sort(orders[order.value]);
    const text = search.value.trim().toLowerCase();
    for (const card of cards) {
      card.hidden = !card.dataset.text.includes(text)
        || (game.value !== '' && card.dataset.game !== game.value)
        || (demand.value !== '' && card.dataset.demand !== demand.value);
      list.append(card);
    }
    box.querySelector('[data-nothing]').hidden = !cards.length || cards.some((card) => !card.hidden);
  }

  async function refresh() {
    let page;
    try {
      const response = await fetch(location.href);
      if (response.redirected) location.href = '/login';
      page = new DOMParser().parseFromString(await response.text(), 'text/html');
    } catch { return; /* кабинет перезапускается, спросим ещё раз */ }

    const opened = [...box.querySelectorAll('[data-id]:has(details[open])')].map((card) => card.dataset.id);
    for (const part of page.querySelectorAll('[data-part]')) {
      const { part: name } = part.dataset;
      if (loaded[name] === part.outerHTML) continue;
      loaded[name] = part.outerHTML;
      const old = box.querySelector(`[data-part=${name}]`);
      if (old.open) part.open = true;
      old.replaceWith(part);
    }
    for (const id of opened) box.querySelector(`[data-id="${id}"] details`)?.setAttribute('open', '');
    arrange();
  }

  search.addEventListener('input', arrange);
  game.addEventListener('change', arrange);
  demand.addEventListener('change', arrange);
  order.addEventListener('change', arrange);
  arrange();
  setInterval(refresh, 10000);
}

function watchFilter(input) {
  input.addEventListener('input', () => {
    const text = input.value.trim().toLowerCase();
    for (const row of document.querySelectorAll(input.dataset.filter)) row.hidden = !row.textContent.toLowerCase().includes(text);
  });
}

function watchLogs(box) {
  let last = null;
  async function load() {
    try {
      const { lines } = await api('/api/logs');
      const text = lines.join('\n') || 'Пока пусто';
      if (text === last) return;
      const isAtBottom = last === null || box.scrollHeight - box.scrollTop - box.clientHeight < 40;
      box.textContent = last = text;
      if (isAtBottom) box.scrollTop = box.scrollHeight;
    } catch (error) {
      box.textContent = last = error.message;
    }
  }
  load();
  setInterval(load, 3000);
}

function watchGames(box) {
  setInterval(async () => {
    try {
      const response = await fetch(`/parser/games?game=${box.dataset.games}`);
      if (response.redirected) location.href = '/login';
      if (response.ok) box.innerHTML = await response.text();
    } catch { /* кабинет перезапускается, спросим ещё раз */ }
  }, 5000);
}

function watchLive(box) {
  setInterval(async () => {
    try {
      const response = await fetch(location.pathname + location.search);
      if (response.redirected) location.href = '/login';
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      for (const part of page.querySelectorAll('[data-live] [data-part]')) {
        const old = box.querySelector(`[data-part=${part.dataset.part}]`);
        if (old && old.innerHTML !== part.innerHTML) old.replaceWith(part);
      }
    } catch { /* кабинет перезапускается, спросим ещё раз */ }
  }, 15000);
}

function watchTips() {
  const tip = document.createElement('div');
  tip.className = 'tip';
  tip.setAttribute('role', 'tooltip');
  tip.hidden = true;
  document.body.append(tip);

  document.addEventListener('mouseover', (event) => {
    const target = event.target.closest('[data-tip]');
    tip.hidden = !target;
    if (!target) return;
    tip.textContent = target.dataset.tip;
    const place = target.getBoundingClientRect();
    const left = Math.min(place.left, innerWidth - tip.offsetWidth - 12);
    const isBelow = place.bottom + tip.offsetHeight + 8 < innerHeight;
    tip.style.left = `${Math.max(12, left)}px`;
    tip.style.top = `${isBelow ? place.bottom + 6 : Math.max(6, place.top - tip.offsetHeight - 6)}px`;
  });
  document.addEventListener('scroll', () => { tip.hidden = true; }, { passive: true, capture: true });
}

const cards = [...document.querySelectorAll('[data-account]')];
watchTips();
for (const card of cards) {
  watchCode(card);
  watchLogin(card);
}
if (cards.length) watchTrading(cards);
document.querySelectorAll('[data-account-form]').forEach(watchMafile);
document.querySelectorAll('[data-confirmations]').forEach(watchConfirmations);
document.querySelectorAll('[data-proxies]').forEach(watchProxies);
document.querySelectorAll('[data-lots]').forEach(watchLots);
document.querySelectorAll('[data-filter]').forEach(watchFilter);
document.querySelectorAll('[data-logs]').forEach(watchLogs);
document.querySelectorAll('[data-games]').forEach(watchGames);
document.querySelectorAll('[data-live]').forEach(watchLive);
for (const select of document.querySelectorAll('[data-submit]')) {
  select.addEventListener('change', () => select.form.requestSubmit());
}
for (const input of document.querySelectorAll('[data-timezone]')) {
  input.value = Intl.DateTimeFormat().resolvedOptions().timeZone;
}
document.addEventListener('submit', (event) => {  // на документе: части страницы обновляются на ходу
  const question = event.target.dataset.confirm;
  if (question && !confirm(question)) event.preventDefault();
});
