// ===================== أدوات مساعدة =====================
const ARABIC_DIGITS = ['٠', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩'];

function toArabicNumber(num) {
  let s = Number(num).toString();
  if (s.includes('.')) {
    s = parseFloat(s).toString();
  }
  return s.replace(/[0-9]/g, (d) => ARABIC_DIGITS[d]);
}

function formatMoney(num) {
  return `${toArabicNumber(num)} ج.م`;
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str ?? '';
  return div.innerHTML;
}

let toastTimer = null;
function showToast(message, isError = false) {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.classList.toggle('error', isError);
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2800);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.message || 'حدث خطأ غير متوقع');
  }
  return data;
}

let currentUser = null;

// ===================== النوافذ المنبثقة (Modal) =====================
function openModal(html) {
  document.getElementById('modalBox').innerHTML = html;
  document.getElementById('modalOverlay').classList.add('show');
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('show');
  document.getElementById('modalBox').innerHTML = '';
}

document.addEventListener('click', (e) => {
  if (e.target.id === 'modalOverlay') closeModal();
});

// ===================== تسجيل الدخول =====================
function showLoginScreen() {
  document.getElementById('loginScreen').style.display = 'flex';
  document.getElementById('appRoot').style.display = 'none';
}

function showApp() {
  document.getElementById('loginScreen').style.display = 'none';
  document.getElementById('appRoot').style.display = 'flex';
}

function setupLogin() {
  const doLogin = async () => {
    const username = document.getElementById('loginUsername').value.trim();
    const password = document.getElementById('loginPassword').value;
    const errorBox = document.getElementById('loginError');
    errorBox.textContent = '';

    if (!username || !password) {
      errorBox.textContent = 'اكتب اسم المستخدم وكلمة المرور';
      return;
    }

    try {
      const res = await api('/api/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      currentUser = res.user;
      document.getElementById('loginPassword').value = '';
      showApp();
      await bootstrapApp();
    } catch (e) {
      errorBox.textContent = e.message;
    }
  };

  document.getElementById('loginBtn').addEventListener('click', doLogin);
  document.getElementById('loginPassword').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') doLogin();
  });
  document.getElementById('loginUsername').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') document.getElementById('loginPassword').focus();
  });

  document.getElementById('logoutBtn').addEventListener('click', async () => {
    await api('/api/logout', { method: 'POST' });
    currentUser = null;
    showLoginScreen();
  });
}

function applyRolePermissions() {
  const isAdmin = currentUser && currentUser.role === 'مدير';
  document.querySelectorAll('.nav-item').forEach((btn) => {
    const page = btn.dataset.page;
    if (page !== 'pos' && !isAdmin) {
      btn.style.display = 'none';
    } else {
      btn.style.display = '';
    }
  });
  document.getElementById('currentUserName').textContent = `${currentUser.full_name} (${currentUser.role})`;
}

// ===================== التنقل بين الصفحات =====================
function setupNavigation() {
  const navItems = document.querySelectorAll('.nav-item');
  navItems.forEach((btn) => {
    btn.addEventListener('click', () => {
      navItems.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');

      document.querySelectorAll('.page').forEach((p) => p.classList.remove('active'));
      const target = document.getElementById(`page-${btn.dataset.page}`);
      if (target) target.classList.add('active');

      if (btn.dataset.page === 'inventory') loadInventoryPage();
      if (btn.dataset.page === 'reports') loadReportsPage();
      if (btn.dataset.page === 'users') loadUsersPage();
    });
  });
}

// ===================== الأصناف (نقطة البيع) =====================
let activeCategoryId = '';
let searchTerm = '';
let productsCache = [];
let categoriesCache = [];

async function loadCategories() {
  categoriesCache = await api('/api/categories');
  const container = document.getElementById('categoryFilters');
  container.innerHTML = '<button class="chip active" data-cat="">الكل</button>';
  categoriesCache.forEach((cat) => {
    const chip = document.createElement('button');
    chip.className = 'chip';
    chip.dataset.cat = cat.id;
    chip.textContent = cat.name;
    container.appendChild(chip);
  });

  container.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      container.querySelectorAll('.chip').forEach((c) => c.classList.remove('active'));
      chip.classList.add('active');
      activeCategoryId = chip.dataset.cat;
      loadProducts();
    });
  });
}

async function loadProducts() {
  const params = new URLSearchParams();
  if (searchTerm) params.set('search', searchTerm);
  if (activeCategoryId) params.set('category_id', activeCategoryId);

  productsCache = await api(`/api/products?${params.toString()}`);
  renderProducts();
}

function renderProducts() {
  const grid = document.getElementById('productsGrid');
  grid.innerHTML = '';

  if (productsCache.length === 0) {
    grid.innerHTML = '<div class="invoice-empty">لا توجد أصناف مطابقة</div>';
    return;
  }

  productsCache.forEach((p) => {
    const card = document.createElement('div');
    const outOfStock = p.quantity <= 0;
    card.className = 'product-card' + (outOfStock ? ' disabled' : '');

    const lowStock = p.quantity > 0 && p.quantity <= p.low_stock_threshold;

    card.innerHTML = `
      <div class="product-category">${escapeHtml(p.category_name || '')}</div>
      <div class="product-name">${escapeHtml(p.name)}</div>
      <div class="product-footer">
        <div class="product-stock ${lowStock ? 'low' : ''}">
          ${outOfStock ? 'غير متوفر' : `متوفر: ${toArabicNumber(p.quantity)}`}
        </div>
        <div class="product-price">${formatMoney(p.sale_price)}</div>
      </div>
    `;

    if (!outOfStock) {
      card.addEventListener('click', () => addToCart(p.id));
    }
    grid.appendChild(card);
  });
}

let searchDebounce = null;
function setupSearch() {
  const input = document.getElementById('searchInput');
  input.addEventListener('input', () => {
    searchTerm = input.value;
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(loadProducts, 250);
  });
}

// ===================== الفاتورة (السلة) =====================
async function addToCart(productId) {
  try {
    const res = await api('/api/cart/add', {
      method: 'POST',
      body: JSON.stringify({ product_id: productId, quantity: 1 }),
    });
    renderCart(res.cart);
    loadProducts();
  } catch (e) {
    showToast(e.message, true);
  }
}

async function updateCartQty(productId, quantity) {
  try {
    const res = await api('/api/cart/update', {
      method: 'POST',
      body: JSON.stringify({ product_id: productId, quantity }),
    });
    renderCart(res.cart);
    loadProducts();
  } catch (e) {
    showToast(e.message, true);
  }
}

async function removeFromCart(productId) {
  const res = await api('/api/cart/remove', {
    method: 'POST',
    body: JSON.stringify({ product_id: productId }),
  });
  renderCart(res.cart);
  loadProducts();
}

async function clearCart() {
  const res = await api('/api/cart/clear', { method: 'POST' });
  document.getElementById('discountInput').value = 0;
  renderCart(res.cart);
  loadProducts();
}

async function refreshCart() {
  const cart = await api('/api/cart');
  renderCart(cart);
}

function renderCart(cart) {
  const itemsContainer = document.getElementById('invoiceItems');
  const emptyLabel = document.getElementById('invoiceEmpty');
  const checkoutBtn = document.getElementById('checkoutBtn');
  const clearBtn = document.getElementById('clearCartBtn');
  const discountRow = document.getElementById('discountRow');

  itemsContainer.innerHTML = '';

  if (cart.is_empty) {
    emptyLabel.style.display = 'block';
    checkoutBtn.disabled = true;
    checkoutBtn.classList.remove('ready');
    clearBtn.style.display = 'none';
    discountRow.style.display = 'none';
  } else {
    emptyLabel.style.display = 'none';
    checkoutBtn.disabled = false;
    checkoutBtn.classList.add('ready');
    clearBtn.style.display = 'block';
    discountRow.style.display = 'flex';

    cart.items.forEach((item) => {
      const row = document.createElement('div');
      row.className = 'invoice-item';
      row.innerHTML = `
        <div class="invoice-item-top">
          <span>${escapeHtml(item.name)}</span>
          <button class="invoice-item-remove" title="إزالة">✕</button>
        </div>
        <div class="invoice-item-controls">
          <div class="qty-controls">
            <button class="qty-btn minus">−</button>
            <span class="qty-value">${toArabicNumber(item.quantity)}</span>
            <button class="qty-btn plus">+</button>
          </div>
          <div class="line-total">${formatMoney(item.line_total)}</div>
        </div>
      `;

      row.querySelector('.invoice-item-remove').addEventListener('click', () => removeFromCart(item.product_id));
      row.querySelector('.plus').addEventListener('click', () => updateCartQty(item.product_id, item.quantity + 1));
      row.querySelector('.minus').addEventListener('click', () => updateCartQty(item.product_id, item.quantity - 1));

      itemsContainer.appendChild(row);
    });
  }

  document.getElementById('subtotalValue').textContent = formatMoney(cart.subtotal);
  document.getElementById('totalValue').textContent = formatMoney(cart.total);
}

function setupDiscount() {
  const input = document.getElementById('discountInput');
  let debounce = null;
  input.addEventListener('input', () => {
    clearTimeout(debounce);
    debounce = setTimeout(async () => {
      const res = await api('/api/cart/discount', {
        method: 'POST',
        body: JSON.stringify({ discount: parseFloat(input.value) || 0 }),
      });
      renderCart(res.cart);
    }, 300);
  });
}

function setupCheckout() {
  document.getElementById('checkoutBtn').addEventListener('click', async () => {
    try {
      const res = await api('/api/checkout', { method: 'POST' });
      if (res.printed) {
        showToast(`تم إتمام البيع والطباعة — فاتورة رقم ${res.invoice_number} بإجمالي ${formatMoney(res.total)}`);
      } else {
        showToast(`تم إتمام البيع، لكن الطباعة فشلت (${res.print_error || 'غير معروف'}) — فاتورة رقم ${res.invoice_number}`, true);
      }
      document.getElementById('discountInput').value = 0;
      await refreshCart();
      await loadProducts();
    } catch (e) {
      showToast(e.message, true);
    }
  });

  document.getElementById('clearCartBtn').addEventListener('click', clearCart);
}

// ===================== صفحة الأصناف والمخزون =====================
function categoryOptionsHtml(selectedId) {
  let html = '<option value="">بدون تصنيف</option>';
  categoriesCache.forEach((c) => {
    const selected = String(c.id) === String(selectedId) ? 'selected' : '';
    html += `<option value="${c.id}" ${selected}>${escapeHtml(c.name)}</option>`;
  });
  return html;
}

async function loadInventoryPage() {
  await loadCategories();
  const items = await api('/api/products?include_archived=0');
  renderInventoryTable(items);
}

function renderInventoryTable(items) {
  const body = document.getElementById('inventoryTableBody');
  body.innerHTML = '';

  if (items.length === 0) {
    body.innerHTML = '<tr><td colspan="8" style="text-align:center; color:#8B8FA0;">لا توجد أصناف بعد</td></tr>';
    return;
  }

  items.forEach((p) => {
    const lowStock = p.quantity <= p.low_stock_threshold;
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${escapeHtml(p.name)}</td>
      <td>${escapeHtml(p.category_name || '—')}</td>
      <td>${formatMoney(p.cost_price)}</td>
      <td>${formatMoney(p.sale_price)}</td>
      <td>${toArabicNumber(p.quantity)}</td>
      <td>${escapeHtml(p.unit)}</td>
      <td><span class="badge ${lowStock ? 'low' : 'ok'}">${lowStock ? 'كمية منخفضة' : 'متوفر'}</span></td>
      <td>
        <div class="table-actions">
          <button class="icon-btn edit-btn" title="تعديل">✎</button>
          <button class="icon-btn danger archive-btn" title="حذف">🗑</button>
        </div>
      </td>
    `;
    tr.querySelector('.edit-btn').addEventListener('click', () => openProductModal(p));
    tr.querySelector('.archive-btn').addEventListener('click', () => confirmArchiveProduct(p));
    body.appendChild(tr);
  });
}

function openProductModal(product = null) {
  const isEdit = !!product;
  openModal(`
    <h2>${isEdit ? 'تعديل صنف' : 'إضافة صنف جديد'}</h2>
    <div class="modal-error" id="productModalError"></div>
    <div class="form-group">
      <label>اسم الصنف</label>
      <input type="text" id="pf_name" value="${isEdit ? escapeHtml(product.name) : ''}">
    </div>
    <div class="form-group">
      <label>التصنيف</label>
      <select id="pf_category">${categoryOptionsHtml(isEdit ? product.category_id : '')}</select>
    </div>
    <div class="form-row-2">
      <div class="form-group">
        <label>سعر التكلفة</label>
        <input type="number" step="0.01" id="pf_cost" value="${isEdit ? product.cost_price : ''}">
      </div>
      <div class="form-group">
        <label>سعر البيع</label>
        <input type="number" step="0.01" id="pf_price" value="${isEdit ? product.sale_price : ''}">
      </div>
    </div>
    <div class="form-row-2">
      <div class="form-group">
        <label>الكمية المتاحة</label>
        <input type="number" step="0.01" id="pf_qty" value="${isEdit ? product.quantity : ''}">
      </div>
      <div class="form-group">
        <label>الوحدة</label>
        <input type="text" id="pf_unit" value="${isEdit ? escapeHtml(product.unit) : 'قطعة'}">
      </div>
    </div>
    <div class="form-group">
      <label>حد تنبيه نقص المخزون</label>
      <input type="number" step="0.01" id="pf_threshold" value="${isEdit ? product.low_stock_threshold : 5}">
    </div>
    <div class="modal-actions">
      <button class="primary-btn" id="pf_save" style="flex:1;">${isEdit ? 'حفظ التعديلات' : 'إضافة الصنف'}</button>
      <button class="secondary-btn" id="pf_cancel" style="flex:1;">إلغاء</button>
    </div>
  `);

  document.getElementById('pf_cancel').addEventListener('click', closeModal);
  document.getElementById('pf_save').addEventListener('click', async () => {
    const errorBox = document.getElementById('productModalError');
    const payload = {
      name: document.getElementById('pf_name').value,
      category_id: document.getElementById('pf_category').value || null,
      cost_price: document.getElementById('pf_cost').value,
      sale_price: document.getElementById('pf_price').value,
      quantity: document.getElementById('pf_qty').value,
      unit: document.getElementById('pf_unit').value,
      low_stock_threshold: document.getElementById('pf_threshold').value,
    };

    try {
      if (isEdit) {
        await api(`/api/products/${product.id}`, { method: 'PUT', body: JSON.stringify(payload) });
        showToast('تم تعديل الصنف بنجاح');
      } else {
        await api('/api/products', { method: 'POST', body: JSON.stringify(payload) });
        showToast('تمت إضافة الصنف بنجاح');
      }
      closeModal();
      await loadInventoryPage();
    } catch (e) {
      errorBox.textContent = e.message;
    }
  });
}

function confirmArchiveProduct(product) {
  openModal(`
    <h2>حذف صنف</h2>
    <p style="color:#4A4E5E; font-size:14px; line-height:1.7;">
      هل تريد حذف "<strong>${escapeHtml(product.name)}</strong>"؟ لن يظهر الصنف بعد كده في نقطة البيع،
      لكن فواتير المبيعات القديمة اللي فيها هيفضل محفوظة في التقارير.
    </p>
    <div class="modal-actions">
      <button class="primary-btn" id="confirmArchive" style="flex:1; background:var(--danger);">تأكيد الحذف</button>
      <button class="secondary-btn" id="cancelArchive" style="flex:1;">إلغاء</button>
    </div>
  `);
  document.getElementById('cancelArchive').addEventListener('click', closeModal);
  document.getElementById('confirmArchive').addEventListener('click', async () => {
    try {
      await api(`/api/products/${product.id}/archive`, { method: 'POST' });
      showToast('تم حذف الصنف');
      closeModal();
      await loadInventoryPage();
    } catch (e) {
      showToast(e.message, true);
    }
  });
}

function openCategoryModal() {
  openModal(`
    <h2>تصنيف جديد</h2>
    <div class="modal-error" id="categoryModalError"></div>
    <div class="form-group">
      <label>اسم التصنيف</label>
      <input type="text" id="cf_name" placeholder="مثال: منظفات">
    </div>
    <div class="modal-actions">
      <button class="primary-btn" id="cf_save" style="flex:1;">إضافة</button>
      <button class="secondary-btn" id="cf_cancel" style="flex:1;">إلغاء</button>
    </div>
  `);
  document.getElementById('cf_cancel').addEventListener('click', closeModal);
  document.getElementById('cf_save').addEventListener('click', async () => {
    const errorBox = document.getElementById('categoryModalError');
    try {
      await api('/api/categories', { method: 'POST', body: JSON.stringify({ name: document.getElementById('cf_name').value }) });
      showToast('تمت إضافة التصنيف');
      closeModal();
      await loadCategories();
    } catch (e) {
      errorBox.textContent = e.message;
    }
  });
}

function setupInventoryPage() {
  document.getElementById('addProductBtn').addEventListener('click', () => openProductModal());
  document.getElementById('addCategoryBtn').addEventListener('click', openCategoryModal);

  let debounce = null;
  document.getElementById('invSearchInput').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(async () => {
      const items = await api(`/api/products?search=${encodeURIComponent(e.target.value)}`);
      renderInventoryTable(items);
    }, 250);
  });
}

// ===================== صفحة التقارير =====================
async function loadReportsPage() {
  const from = document.getElementById('reportFrom').value;
  const to = document.getElementById('reportTo').value;
  const params = new URLSearchParams();
  if (from) params.set('from', from);
  if (to) params.set('to', to);
  const qs = params.toString() ? `?${params.toString()}` : '';

  try {
    const [summary, topProducts, lowStock] = await Promise.all([
      api(`/api/reports/summary${qs}`),
      api(`/api/reports/top-products${qs}`),
      api('/api/reports/low-stock'),
    ]);
    renderSummaryCards(summary);
    renderTopProducts(topProducts);
    renderLowStockReport(lowStock);
  } catch (e) {
    showToast(e.message, true);
  }
}

function renderSummaryCards(summary) {
  const container = document.getElementById('summaryCards');
  container.innerHTML = `
    <div class="summary-card">
      <div class="label">عدد الفواتير</div>
      <div class="value">${toArabicNumber(summary.invoice_count)}</div>
    </div>
    <div class="summary-card">
      <div class="label">إجمالي المبيعات</div>
      <div class="value orange">${formatMoney(summary.total_sales)}</div>
    </div>
    <div class="summary-card">
      <div class="label">إجمالي الأرباح</div>
      <div class="value orange">${formatMoney(summary.total_profit)}</div>
    </div>
    <div class="summary-card">
      <div class="label">متوسط الفاتورة</div>
      <div class="value">${formatMoney(summary.avg_invoice)}</div>
    </div>
  `;
}

function renderTopProducts(rows) {
  const body = document.getElementById('topProductsBody');
  body.innerHTML = rows.length
    ? rows.map((r) => `
        <tr>
          <td>${escapeHtml(r.name)}</td>
          <td>${toArabicNumber(r.total_quantity)}</td>
          <td>${formatMoney(r.total_sales)}</td>
        </tr>
      `).join('')
    : '<tr><td colspan="3" style="text-align:center; color:#8B8FA0;">لا توجد مبيعات في هذه الفترة</td></tr>';
}

function renderLowStockReport(rows) {
  const body = document.getElementById('lowStockBody');
  body.innerHTML = rows.length
    ? rows.map((r) => `
        <tr>
          <td>${escapeHtml(r.name)}</td>
          <td>${toArabicNumber(r.quantity)}</td>
          <td>${toArabicNumber(r.low_stock_threshold)}</td>
        </tr>
      `).join('')
    : '<tr><td colspan="3" style="text-align:center; color:#8B8FA0;">كل الأصناف بكمية كافية</td></tr>';
}

function setupReportsPage() {
  document.getElementById('applyReportFilter').addEventListener('click', loadReportsPage);
  document.getElementById('clearReportFilter').addEventListener('click', () => {
    document.getElementById('reportFrom').value = '';
    document.getElementById('reportTo').value = '';
    loadReportsPage();
  });
}

// ===================== صفحة المستخدمين والصلاحيات =====================
async function loadUsersPage() {
  const users = await api('/api/users');
  renderUsersTable(users);
}

function renderUsersTable(users) {
  const body = document.getElementById('usersTableBody');
  body.innerHTML = '';

  users.forEach((u) => {
    const tr = document.createElement('tr');
    const roleBadge = u.role === 'مدير' ? 'role-admin' : 'role-cashier';
    const isSelf = currentUser && u.id === currentUser.id;
    tr.innerHTML = `
      <td>${escapeHtml(u.username)}</td>
      <td>${escapeHtml(u.full_name)}</td>
      <td><span class="badge ${roleBadge}">${escapeHtml(u.role)}</span></td>
      <td><span class="badge ${u.is_active ? 'ok' : 'low'}">${u.is_active ? 'مفعّل' : 'موقوف'}</span></td>
      <td>
        <div class="table-actions">
          <button class="icon-btn edit-btn" title="تعديل">✎</button>
          ${isSelf ? '' : `<button class="icon-btn ${u.is_active ? 'danger' : ''} toggle-btn" title="${u.is_active ? 'إيقاف' : 'تفعيل'}">${u.is_active ? '⏸' : '▶'}</button>`}
        </div>
      </td>
    `;
    tr.querySelector('.edit-btn').addEventListener('click', () => openUserModal(u));
    const toggleBtn = tr.querySelector('.toggle-btn');
    if (toggleBtn) toggleBtn.addEventListener('click', () => toggleUserActive(u));
    body.appendChild(tr);
  });
}

function openUserModal(user = null) {
  const isEdit = !!user;
  openModal(`
    <h2>${isEdit ? 'تعديل مستخدم' : 'مستخدم جديد'}</h2>
    <div class="modal-error" id="userModalError"></div>
    ${isEdit ? '' : `
    <div class="form-group">
      <label>اسم المستخدم (لتسجيل الدخول)</label>
      <input type="text" id="uf_username" autocomplete="off">
    </div>`}
    <div class="form-group">
      <label>الاسم الكامل</label>
      <input type="text" id="uf_fullname" value="${isEdit ? escapeHtml(user.full_name) : ''}">
    </div>
    <div class="form-group">
      <label>الدور</label>
      <select id="uf_role">
        <option value="كاشير" ${isEdit && user.role === 'كاشير' ? 'selected' : ''}>كاشير (نقطة البيع فقط)</option>
        <option value="مدير" ${isEdit && user.role === 'مدير' ? 'selected' : ''}>مدير النظام (كل الصلاحيات)</option>
      </select>
    </div>
    <div class="form-group">
      <label>${isEdit ? 'كلمة مرور جديدة (اتركها فارغة لعدم التغيير)' : 'كلمة المرور'}</label>
      <input type="password" id="uf_password" autocomplete="new-password">
    </div>
    <div class="modal-actions">
      <button class="primary-btn" id="uf_save" style="flex:1;">${isEdit ? 'حفظ التعديلات' : 'إضافة المستخدم'}</button>
      <button class="secondary-btn" id="uf_cancel" style="flex:1;">إلغاء</button>
    </div>
  `);

  document.getElementById('uf_cancel').addEventListener('click', closeModal);
  document.getElementById('uf_save').addEventListener('click', async () => {
    const errorBox = document.getElementById('userModalError');
    try {
      if (isEdit) {
        await api(`/api/users/${user.id}`, {
          method: 'PUT',
          body: JSON.stringify({
            full_name: document.getElementById('uf_fullname').value,
            role: document.getElementById('uf_role').value,
            password: document.getElementById('uf_password').value,
          }),
        });
        showToast('تم تعديل بيانات المستخدم');
      } else {
        await api('/api/users', {
          method: 'POST',
          body: JSON.stringify({
            username: document.getElementById('uf_username').value,
            full_name: document.getElementById('uf_fullname').value,
            role: document.getElementById('uf_role').value,
            password: document.getElementById('uf_password').value,
          }),
        });
        showToast('تمت إضافة المستخدم');
      }
      closeModal();
      await loadUsersPage();
    } catch (e) {
      errorBox.textContent = e.message;
    }
  });
}

async function toggleUserActive(user) {
  try {
    await api(`/api/users/${user.id}/toggle-active`, { method: 'POST' });
    await loadUsersPage();
  } catch (e) {
    showToast(e.message, true);
  }
}

function setupUsersPage() {
  document.getElementById('addUserBtn').addEventListener('click', () => openUserModal());
}

// ===================== التشغيل الأولي =====================
async function bootstrapApp() {
  applyRolePermissions();
  // نحمّل الأقسام والأصناف والفاتورة في نفس الوقت بدل واحدة ورا التانية
  await Promise.all([loadCategories(), loadProducts(), refreshCart()]);
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.remove('active'));
  document.querySelector('.nav-item[data-page="pos"]').classList.add('active');
  document.querySelectorAll('.page').forEach((p) => p.classList.remove('active'));
  document.getElementById('page-pos').classList.add('active');
}

async function init() {
  setupLogin();
  setupNavigation();
  setupSearch();
  setupDiscount();
  setupCheckout();
  setupInventoryPage();
  setupReportsPage();
  setupUsersPage();

  const user = await api('/api/current_user');
  if (user) {
    currentUser = user;
    showApp();
    await bootstrapApp();
  } else {
    showLoginScreen();
  }
}

document.addEventListener('DOMContentLoaded', init);
