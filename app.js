// Shared app logic: cart state, layout injection, utilities.

const CART_KEY = 'cellardirect.cart';
const AGE_KEY = 'cellardirect.age_confirmed';

const Cart = {
  read() {
    try { return JSON.parse(localStorage.getItem(CART_KEY)) || []; }
    catch { return []; }
  },
  write(items) {
    localStorage.setItem(CART_KEY, JSON.stringify(items));
    window.dispatchEvent(new Event('cart:change'));
  },
  count() {
    return this.read().reduce((s, i) => s + i.qty, 0);
  },
  add(id, qty = 1) {
    const items = this.read();
    const hit = items.find(i => i.id === id);
    if (hit) hit.qty += qty;
    else items.push({ id, qty });
    this.write(items);
  },
  setQty(id, qty) {
    const items = this.read().map(i => i.id === id ? { ...i, qty } : i).filter(i => i.qty > 0);
    this.write(items);
  },
  remove(id) {
    this.write(this.read().filter(i => i.id !== id));
  },
  clear() { this.write([]); },
  subtotal() {
    return this.read().reduce((s, i) => {
      const w = WINES.find(w => w.id === i.id);
      return w ? s + w.price * i.qty : s;
    }, 0);
  },
  items() {
    return this.read().map(i => ({ ...WINES.find(w => w.id === i.id), qty: i.qty })).filter(i => i.id);
  }
};

const fmt = n => '$' + n.toFixed(2);

function qs(k) {
  return new URLSearchParams(location.search).get(k);
}

function toast(msg) {
  let t = document.querySelector('.toast');
  if (!t) {
    t = document.createElement('div');
    t.className = 'toast';
    document.body.appendChild(t);
  }
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._hide);
  t._hide = setTimeout(() => t.classList.remove('show'), 2200);
}

function renderHeader(active) {
  const links = [
    { href: 'catalog.html', label: 'Shop', key: 'catalog' },
    { href: 'index.html#regions', label: 'Regions', key: 'regions' },
    { href: 'request.html', label: 'Custom Request', key: 'request' },
    { href: 'index.html#about', label: 'About', key: 'about' }
  ];
  const header = document.createElement('header');
  header.className = 'site';
  header.innerHTML = `
    <div class="wrap nav">
      <a href="index.html" class="brand">Cellar <em>Direct</em></a>
      <nav class="nav-links">
        ${links.map(l => `<a href="${l.href}" ${l.key === active ? 'class="active"' : ''}>${l.label}</a>`).join('')}
      </nav>
      <div class="nav-right">
        <a href="cart.html" class="cart-link">Cart <span class="cart-badge" id="cart-badge">0</span></a>
      </div>
    </div>`;
  document.body.prepend(header);
  updateCartBadge();
  window.addEventListener('cart:change', updateCartBadge);
}

function updateCartBadge() {
  const b = document.getElementById('cart-badge');
  if (b) b.textContent = Cart.count();
}

function renderFooter() {
  const f = document.createElement('footer');
  f.className = 'site';
  f.innerHTML = `
    <div class="wrap">
      <div class="cols">
        <div>
          <div class="brand" style="font-size: 1.3rem; margin-bottom: 0.75rem;">Cellar <em>Direct</em></div>
          <p style="max-width: 26rem;">Vineyard-direct Italian and French wines, shipped to your door in the US. We handle the import, so you can just pour.</p>
        </div>
        <div>
          <h5>Shop</h5>
          <a href="catalog.html?country=Italy">Italian Wines</a>
          <a href="catalog.html?country=France">French Wines</a>
          <a href="catalog.html">All Wines</a>
          <a href="request.html">Custom Request</a>
        </div>
        <div>
          <h5>Help</h5>
          <a href="#">Shipping &amp; Returns</a>
          <a href="#">Age Verification</a>
          <a href="#">FAQ</a>
          <a href="#">Contact</a>
        </div>
        <div>
          <h5>Follow</h5>
          <a href="#">Instagram</a>
          <a href="#">Newsletter</a>
        </div>
      </div>
      <div class="fine">
        <span>© ${new Date().getFullYear()} Cellar Direct. Must be 21+ to purchase.</span>
        <span><a href="#">Privacy</a> · <a href="#">Terms</a></span>
      </div>
    </div>`;
  document.body.appendChild(f);
}

function ageGate() {
  if (localStorage.getItem(AGE_KEY) === 'yes') return;
  const gate = document.createElement('div');
  gate.className = 'age-gate';
  gate.innerHTML = `
    <div class="box">
      <h2>Are you 21 or older?</h2>
      <p>You must be of legal drinking age in the United States to enter this site.</p>
      <div class="btns">
        <button class="accent" id="age-yes">I am 21+</button>
        <button class="ghost" id="age-no">Not yet</button>
      </div>
    </div>`;
  document.body.appendChild(gate);
  gate.querySelector('#age-yes').onclick = () => {
    localStorage.setItem(AGE_KEY, 'yes');
    gate.remove();
  };
  gate.querySelector('#age-no').onclick = () => {
    location.href = 'https://www.google.com';
  };
}

function wineCard(w) {
  return `
    <a class="wine-card" href="wine.html?id=${w.id}">
      <div class="img" style="background-image: url('${w.image}')"></div>
      <div class="body">
        <div class="region">${w.country} · ${w.region}</div>
        <h3>${w.name}</h3>
        <div class="producer">${w.producer}</div>
        <div class="row">
          <span class="price">${fmt(w.price)}</span>
          <span class="vintage">${w.vintage}</span>
        </div>
      </div>
    </a>`;
}
