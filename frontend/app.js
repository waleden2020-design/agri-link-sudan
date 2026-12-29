// AGRI LINK SUDAN — Main SPA Controller (Offline-first, Bilingual AR/EN, Enterprise UI)
const API = "/api/v1";

const state = {
  lang: localStorage.getItem("als_lang") || "ar",
  token: localStorage.getItem("als_token") || null,
  user: JSON.parse(localStorage.getItem("als_user") || "null"),
  viewMode: "cards",
  selectedCompare: new Set(),
  crops: [],
  states: [],
  listings: [],
  requests: [],
  overview: null,
};

function fmt(n) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return "—";
  return Number(n).toLocaleString(state.lang === "ar" ? "en-US" : "en-US");
}

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove("show"), 3200);
}

function openModal(id) { document.getElementById(id).classList.add("open"); }
function closeModal(id) { document.getElementById(id).classList.remove("open"); }
function fillDemo(phone) {
  document.getElementById("loginPhone").value = phone;
  document.getElementById("loginPassword").value = "Password123!";
}

async function apiFetch(path, opts = {}) {
  const headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  const res = await fetch(`${API}${path}`, { ...opts, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.message_ar || `HTTP ${res.status}`);
  return data;
}

function applyLanguage() {
  const d = window.I18N[state.lang];
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
  document.getElementById("langToggleBtn").textContent = state.lang === "ar" ? "EN" : "عربي";
  document.getElementById("brandTitle").textContent = d.brandTitle;
  document.getElementById("brandSub").textContent = d.brandSub;
  document.getElementById("tabMarket").textContent = d.navMarket;
  document.getElementById("tabMatching").textContent = d.navMatching;
  document.getElementById("tabDeals").textContent = d.navDeals;
  document.getElementById("tabLogistics").textContent = d.navLogistics;
  document.getElementById("tabAnalytics").textContent = d.navAnalytics;
  document.getElementById("pilotBannerText").textContent = d.pilotBanner;
  document.getElementById("commissionBannerText").textContent = d.commissionBadge;
  document.getElementById("footerText").textContent = d.footerNote;
  document.getElementById("searchInput").placeholder = d.searchPlaceholder;
  document.getElementById("openNewListingBtn").textContent = d.newListingBtn;
  document.getElementById("compareBtn").textContent = d.compareBtn;
  document.getElementById("toggleViewBtn").textContent = state.viewMode === "cards" ? d.viewTable : d.viewCards;
  updateSyncUI();
  renderAuthSlot();
}

function renderAuthSlot() {
  const slot = document.getElementById("authSlot");
  const d = window.I18N[state.lang];
  if (state.user) {
    slot.innerHTML = `
      <span class="status-badge status-green">${state.user.full_name} (${state.user.role})</span>
      <button class="btn btn-sm" id="logoutBtn" type="button">${d.logoutBtn}</button>
    `;
    document.getElementById("logoutBtn").onclick = () => {
      state.token = null; state.user = null;
      localStorage.removeItem("als_token"); localStorage.removeItem("als_user");
      renderAuthSlot();
      loadDeals();
      toast("تم تسجيل الخروج");
    };
  } else {
    slot.innerHTML = `<button class="btn btn-sm btn-primary" id="openLoginBtn" type="button">${d.loginBtn}</button>`;
    document.getElementById("openLoginBtn").onclick = () => openModal("loginModal");
  }
}

async function updateSyncUI() {
  const chip = document.getElementById("syncStatusChip");
  const text = document.getElementById("syncStatusText");
  const d = window.I18N[state.lang];
  if (navigator.onLine) {
    chip.classList.remove("offline");
    text.textContent = d.syncOnline;
  } else {
    chip.classList.add("offline");
    text.textContent = d.syncOffline;
  }
  const q = await window.OfflineStore.getQueue();
  const banner = document.getElementById("syncPendingBanner");
  if (q.length > 0) {
    banner.style.display = "flex";
    document.getElementById("syncPendingCount").textContent = String(q.length);
  } else {
    banner.style.display = "none";
  }
}

async function flushSyncQueue() {
  if (!state.token) { toast("سجّل الدخول أولاً لإتمام المزامنة."); return openModal("loginModal"); }
  const q = await window.OfflineStore.getQueue();
  if (!q.length) return toast("لا توجد عمليات معلقة للمزامنة.");
  try {
    const res = await apiFetch("/sync/batch", {
      method: "POST",
      body: JSON.stringify({ operations: q }),
    });
    await window.OfflineStore.clearQueueIds(q.map((x) => x.client_mutation_id));
    toast(`تمت مزامنة ${res.processed} عملية بنجاح.`);
    updateSyncUI();
    await loadMarketplace();
  } catch (e) {
    toast(`تعذرت المزامنة: ${e.message}`);
  }
}

async function loadMeta() {
  try {
    const [cropsRes, statesRes, ovRes] = await Promise.all([
      apiFetch("/agriculture/crops"),
      apiFetch("/agriculture/states"),
      apiFetch("/analytics/overview"),
    ]);
    state.crops = cropsRes.crops;
    state.states = statesRes.states;
    state.overview = ovRes;
    window.OfflineStore.setCache("meta", { crops: state.crops, states: state.states, overview: state.overview });
  } catch (_) {
    const cached = await window.OfflineStore.getCache("meta");
    if (cached?.data) Object.assign(state, cached.data);
  }
  populateSelects();
  renderKPIs();
  renderSudanMap();
}

function populateSelects() {
  const fill = (id, items, valKey, labelFn, allLabel) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = allLabel ? `<option value="">${allLabel}</option>` : "";
    items.forEach((it) => {
      const opt = document.createElement("option");
      opt.value = it[valKey];
      opt.textContent = labelFn(it);
      el.appendChild(opt);
    });
  };
  fill("filterCrop", state.crops, "id", (c) => c.name_ar, "كل المحاصيل");
  fill("filterState", state.states, "name_ar", (s) => `${s.name_ar}${s.is_pilot ? " ★" : ""}`, "كل الولايات");
  fill("aiCrop", state.crops, "id", (c) => c.name_ar, null);
  fill("aiState", state.states.filter((s) => s.is_pilot), "name_ar", (s) => s.name_ar, null);
  fill("nlCrop", state.crops, "id", (c) => c.name_ar, null);
  fill("nlState", state.states, "name_ar", (s) => s.name_ar, null);
}

function renderKPIs() {
  const k = state.overview?.kpis;
  if (!k) return;
  const items = [
    { label: "العروض النشطة", val: k.active_listings, foot: "سوق المحاصيل" },
    { label: "طلبات الشراء", val: k.open_requests, foot: "جاهزة للمطابقة" },
    { label: "الصفقات الجارية/المكتملة", val: `${k.total_transactions} / ${k.completed_transactions}`, foot: "توثيق مزدوج" },
    { label: "قيمة التداول الإجمالية", val: `${fmt(k.total_gmv_sdg)} SDG`, foot: "العمولة 2% عند الاكتمال" },
    { label: "الولايات المدعومة", val: `${k.states_supported} (${k.pilot_states_active} تجريبية)`, foot: "القضارف • سنار • النيل الأبيض" },
    { label: "مزودو النقل المعتمدون", val: k.approved_transport_providers, foot: `نزاعات مفتوحة: ${k.open_disputes}` },
  ];
  document.getElementById("topKpis").innerHTML = items.map((i) => `
    <div class="kpi-card">
      <div class="kpi-label">${i.label}</div>
      <div class="kpi-value">${i.val}</div>
      <div class="kpi-foot">${i.foot}</div>
    </div>
  `).join("");
}

function renderSudanMap() {
  const countMap = {};
  (state.overview?.by_state || []).forEach((r) => { countMap[r.state_name] = r.listing_count; });
  const pilotPins = [
    { name: "القضارف", x: 252, y: 126, color: "#0f4c35" },
    { name: "سنار", x: 205, y: 162, color: "#1d6b4d" },
    { name: "النيل الأبيض", x: 138, y: 158, color: "#b8862b" },
    { name: "الخرطوم", x: 168, y: 74, color: "#64748b" },
    { name: "الجزيرة", x: 210, y: 108, color: "#64748b" },
  ];
  document.getElementById("sudanMapBox").innerHTML = `
    <svg viewBox="0 0 320 230" width="100%" style="max-width:320px;">
      <path d="M90,25 L235,20 L275,70 L285,125 L250,185 L185,205 L110,195 L45,155 L35,90 Z"
            fill="#e8f2ee" stroke="#0f4c35" stroke-width="2" />
      <path d="M165,25 Q180,95 160,195" fill="none" stroke="#93c5fd" stroke-width="3" opacity="0.65"/>
      <path d="M235,145 Q205,125 170,88" fill="none" stroke="#93c5fd" stroke-width="2.5" opacity="0.65"/>
      ${pilotPins.map((p) => `
        <g class="state-node" onclick="document.getElementById('filterState').value='${p.name}';loadMarketplace();">
          <circle cx="${p.x}" cy="${p.y}" r="${countMap[p.name] ? 15 : 9}" fill="${p.color}" opacity="0.92"/>
          <text x="${p.x}" y="${p.y + 4}" text-anchor="middle" fill="#fff" font-size="10" font-weight="bold">${countMap[p.name] || 0}</text>
          <text x="${p.x}" y="${p.y + 28}" text-anchor="middle" fill="#16241f" font-size="11" font-weight="700">${p.name}</text>
        </g>
      `).join("")}
    </svg>
    <p class="panel-sub" style="margin-top:6px;">اضغط على أي ولاية لتصفية العروض مباشرةً (دعم offline-cache)</p>
  `;
}

async function loadMarketplace() {
  const qs = new URLSearchParams();
  const c = document.getElementById("filterCrop").value;
  const s = document.getElementById("filterState").value;
  const g = document.getElementById("filterGrade").value;
  const q = document.getElementById("searchInput").value.trim();
  const sort = document.getElementById("sortSelect").value;
  if (c) qs.set("crop_id", c);
  if (s) qs.set("state_name", s);
  if (g) qs.set("grade", g);
  if (q) qs.set("search", q);
  if (sort) qs.set("sort_by", sort);

  try {
    const [lstRes, reqRes] = await Promise.all([
      apiFetch(`/marketplace/listings?${qs.toString()}`),
      apiFetch(`/marketplace/requests`),
    ]);
    state.listings = lstRes.items;
    state.requests = reqRes.items;
    window.OfflineStore.setCache("listings", state.listings);
    window.OfflineStore.setCache("requests", state.requests);
  } catch (_) {
    const cl = await window.OfflineStore.getCache("listings");
    const cr = await window.OfflineStore.getCache("requests");
    if (cl?.data) state.listings = cl.data;
    if (cr?.data) state.requests = cr.data;
  }
  renderListings();
  renderRequests();
}

function renderListings() {
  const box = document.getElementById("listingsContainer");
  if (!state.listings.length) {
    box.innerHTML = `<p class="panel-sub">لا توجد عروض مطابقة لمعايير البحث الحالية.</p>`;
    return;
  }
  if (state.viewMode === "table") {
    box.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead><tr><th></th><th>المحصول</th><th>الصنف</th><th>الدرجة</th><th>الكمية</th><th>السعر</th><th>الولاية</th><th>الرطوبة</th></tr></thead>
          <tbody>
            ${state.listings.map((l) => `
              <tr>
                <td><input type="checkbox" ${state.selectedCompare.has(l.id) ? "checked" : ""} onchange="toggleCompare(${l.id})" /></td>
                <td><strong>${l.crop_name_ar}</strong></td>
                <td>${l.variety || "—"}</td>
                <td><span class="grade-badge">${l.grade || "—"}</span></td>
                <td>${fmt(l.quantity)} ${l.unit_label_ar}</td>
                <td><strong>${fmt(l.asking_price)} ${l.currency}</strong></td>
                <td>${l.state_name}</td>
                <td>${l.moisture_pct !== null ? l.moisture_pct + "%" : "غير محدد"}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
    return;
  }
  box.innerHTML = `<div class="cards-grid">${state.listings.map((l) => `
    <article class="listing-card">
      <div class="listing-top">
        <div>
          <span class="crop-tag">${l.crop_name_ar}</span>
          <span class="grade-badge">${l.grade || "—"}</span>
        </div>
        ${l.seller_verified ? `<span class="verified-badge">✓ موثق</span>` : `<span class="status-badge status-gray">قيد التحقق</span>`}
      </div>
      <div>
        <strong style="font-size:1rem;">${l.variety || l.crop_name_ar}</strong>
        <div class="price-highlight">${fmt(l.asking_price)} <span class="price-unit">${l.currency} / ${l.unit_label_ar}</span></div>
      </div>
      <div class="meta-row">
        <span>📦 ${fmt(l.quantity)} ${l.unit_label_ar}</span>
        <span>📍 ${l.state_name}${l.locality_name ? " - " + l.locality_name : ""}</span>
        <span>💧 ${l.moisture_pct !== null ? l.moisture_pct + "% (" + (l.moisture_source || "") + ")" : "غير مفحوص"}</span>
      </div>
      <p class="panel-sub" style="margin:0;">${l.description || ""}</p>
      <div class="card-actions">
        <label class="btn btn-sm" style="cursor:pointer;">
          <input type="checkbox" ${state.selectedCompare.has(l.id) ? "checked" : ""} onchange="toggleCompare(${l.id})" /> مقارنة
        </label>
        <button class="btn btn-sm btn-primary" onclick="startNegotiation(${l.id})" type="button">تفاوض</button>
        <button class="btn btn-sm" onclick="quickPriceCheck(${l.crop_id}, '${l.state_name}', '${l.grade || "A"}', ${l.asking_price})" type="button">سعر إرشادي</button>
      </div>
    </article>
  `).join("")}</div>`;
}

function toggleCompare(id) {
  if (state.selectedCompare.has(id)) state.selectedCompare.delete(id);
  else state.selectedCompare.add(id);
}

function renderRequests() {
  const box = document.getElementById("requestsList");
  const sel = document.getElementById("matchRequestSelect");
  sel.innerHTML = state.requests.map((r) => `<option value="${r.id}">#${r.id} — ${r.crop_name_ar} (${fmt(r.quantity)} ${r.unit_label_ar}) — ${r.state_name}</option>`).join("");
  if (!state.requests.length) { box.innerHTML = `<p class="panel-sub">لا توجد طلبات شراء مفتوحة.</p>`; return; }
  box.innerHTML = state.requests.map((r) => `
    <div style="border-bottom:1px solid var(--border);padding:10px 0;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>${r.crop_name_ar} — ${fmt(r.quantity)} ${r.unit_label_ar}</strong>
        <button class="btn btn-sm btn-primary" onclick="jumpToMatch(${r.id})" type="button">مطابقة ذكية</button>
      </div>
      <div class="meta-row" style="margin-top:4px;">
        <span>السعر المستهدف: ${fmt(r.target_price)} ${r.currency}</span>
        <span>📍 ${r.state_name}</span>
        <span>📅 ${r.needed_by}</span>
      </div>
    </div>
  `).join("");
}

function jumpToMatch(reqId) {
  switchView("matching");
  document.getElementById("matchRequestSelect").value = String(reqId);
  runMatching();
}

function quickPriceCheck(cropId, stateName, grade, price) {
  switchView("matching");
  document.getElementById("aiCrop").value = String(cropId);
  document.getElementById("aiState").value = stateName;
  document.getElementById("aiGrade").value = grade;
  document.getElementById("aiSellerPrice").value = String(price);
  runPriceGuidance();
}

async function runMatching() {
  const reqId = document.getElementById("matchRequestSelect").value;
  if (!reqId) return;
  const res = await apiFetch(`/matching/request/${reqId}`);
  const box = document.getElementById("matchResultsBox");
  const labels = {
    crop_and_specs: "المحصول والمواصفات (35%)",
    price: "السعر (25%)",
    quantity: "الكمية (20%)",
    location: "الموقع (10%)",
    delivery_date: "موعد التسليم (10%)",
  };
  box.innerHTML = res.matches.slice(0, 4).map((m) => `
    <div class="panel" style="margin-bottom:12px;background:var(--surface-alt);">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <strong>عرض #${m.listing_id}: ${m.listing_summary.crop_name_ar} — ${m.listing_summary.variety || ""} (${m.listing_summary.state_name})</strong>
        <span class="status-badge ${m.total_score >= 70 ? "status-green" : m.total_score >= 40 ? "status-gold" : "status-gray"}">${m.total_score}%</span>
      </div>
      <div style="margin-top:8px;">
        ${Object.entries(m.breakdown).map(([k, v]) => `
          <div class="bar-row">
            <div class="bar-label"><span>${labels[k] || k}</span><strong>${v.points} / ${Math.round(v.weight * 100)}</strong></div>
            <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.round(v.raw * 100)}%"></div></div>
          </div>
        `).join("")}
      </div>
      <p class="panel-sub">${m.explanation_ar}</p>
      ${m.missing_fields.length ? `<div class="advisory-box">بيانات مفقودة (لم تُحتسب إيجابياً): <code>${m.missing_fields.join(", ")}</code></div>` : ""}
    </div>
  `).join("");
}

async function runPriceGuidance() {
  const payload = {
    crop_id: Number(document.getElementById("aiCrop").value),
    state_name: document.getElementById("aiState").value,
    grade: document.getElementById("aiGrade").value,
    seller_price_per_ton: Number(document.getElementById("aiSellerPrice").value) || null,
  };
  const r = await apiFetch("/ai/price-guidance", { method: "POST", body: JSON.stringify(payload) });
  const box = document.getElementById("aiPriceResult");
  if (!r.available) {
    box.innerHTML = `<div class="advisory-box">${r.message_ar}</div>`;
    return;
  }
  box.innerHTML = `
    <div style="background:var(--brand-soft);border-radius:10px;padding:12px;">
      <div style="font-size:0.82rem;color:var(--brand);font-weight:700;">${r.scope_note} • ${r.sample_count} مشاهدات • ثقة: ${r.confidence_label}</div>
      <div style="font-size:1.35rem;font-weight:800;color:var(--brand);margin:6px 0;">الوسيط الإرشادي: ${fmt(r.suggested_median_sdg)} SDG / طن</div>
      <div class="meta-row">
        <span>الأدنى: ${fmt(r.suggested_min_sdg)}</span>
        <span>الأعلى: ${fmt(r.suggested_max_sdg)}</span>
        <span>آخر تحديث: ${r.latest_observation_date}</span>
      </div>
      ${r.seller_comparison ? `<div style="margin-top:6px;font-weight:700;">تقييم سعر البائع: ${r.seller_comparison.assessment_ar} (${r.seller_comparison.deviation_from_median_pct}%)</div>` : ""}
      <div class="panel-sub" style="margin-top:6px;">المصادر: ${r.sources.join("، ")}</div>
    </div>
    <div class="advisory-box">${r.disclaimer_ar}</div>
  `;
}

async function loadAIModels() {
  try {
    const r = await apiFetch("/ai/models");
    document.getElementById("aiModelsBox").innerHTML = r.models.map((m) => `
      <div style="border-bottom:1px solid var(--border);padding:8px 0;">
        <div style="display:flex;justify-content:space-between;">
          <strong>${m.model_name}</strong>
          <span class="status-badge status-gray">v${m.version}</span>
        </div>
        <div class="panel-sub">${m.limitations_ar}</div>
      </div>
    `).join("");
  } catch (_) {}
}

async function startNegotiation(listingId) {
  if (!state.token) { toast("يرجى تسجيل الدخول لبدء التفاوض."); return openModal("loginModal"); }
  try {
    await apiFetch("/negotiation/conversations", {
      method: "POST",
      body: JSON.stringify({ listing_id: listingId, subject: `تفاوض حول العرض #${listingId}` }),
    });
    toast("تم فتح محادثة تفاوض جديدة!");
    switchView("deals");
  } catch (e) { toast(e.message); }
}

async function loadDeals() {
  const box = document.getElementById("dealsBox");
  const cbox = document.getElementById("conversationsBox");
  if (!state.token) {
    box.innerHTML = `<div class="advisory-box">سجّل الدخول لعرض صفقاتك واتفاقياتك والعمولات (اضغط زر «تسجيل الدخول» أعلى الصفحة واختر حساباً تجريبياً).</div>`;
    cbox.innerHTML = "";
    return;
  }
  try {
    const [txRes, cvRes] = await Promise.all([apiFetch("/transactions"), apiFetch("/negotiation/conversations")]);
    if (!txRes.transactions.length) {
      box.innerHTML = `<p class="panel-sub">لا توجد صفقات مرتبطة بهذا الحساب حالياً.</p>`;
    } else {
      box.innerHTML = `<div class="table-wrap"><table>
        <thead><tr><th>الصفقة</th><th>البائع</th><th>المشتري</th><th>القيمة المعتمدة</th><th>العمولة 2%</th><th>الفحص</th><th>الحالة</th></tr></thead>
        <tbody>
          ${txRes.transactions.map((t) => `
            <tr>
              <td><strong>#${t.id}</strong></td>
              <td>${t.seller_name}</td>
              <td>${t.buyer_name}</td>
              <td><strong>${fmt(t.final_approved_value)} ${t.currency}</strong></td>
              <td>${t.commission ? `${fmt(t.commission.total_amount)} (${t.commission.status})` : "—"}</td>
              <td>${t.inspection_completed ? "✓ مكتمل" : "بانتظار الفحص"}</td>
              <td><span class="status-badge ${t.status === "Completed" ? "status-green" : t.status === "Disputed" ? "status-red" : "status-gold"}">${t.status}</span></td>
            </tr>
          `).join("")}
        </tbody>
      </table></div>`;
    }
    cbox.innerHTML = cvRes.conversations.map((c) => `
      <div style="border-bottom:1px solid var(--border);padding:8px 0;display:flex;justify-content:space-between;align-items:center;">
        <div><strong>${c.subject}</strong><div class="panel-sub">${c.seller_name} ↔ ${c.buyer_name}</div></div>
        <span class="status-badge status-gray">${c.status}</span>
      </div>
    `).join("") || `<p class="panel-sub">لا توجد محادثات بعد.</p>`;
  } catch (e) { box.innerHTML = `<p class="panel-sub">${e.message}</p>`; }
}

async function loadLogistics() {
  const [pRes, rRes] = await Promise.all([apiFetch("/logistics/providers"), apiFetch("/logistics/requests")]);
  document.getElementById("providersBox").innerHTML = pRes.providers.map((p) => `
    <div style="border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:10px;">
      <div style="display:flex;justify-content:space-between;">
        <strong>${p.company_name}</strong>
        <span class="status-badge status-green">${p.approval_status}</span>
      </div>
      <div class="panel-sub">التغطية: ${p.coverage_states} • السعر الأساسي: ${fmt(p.base_rate_per_km_ton)} ج.س/طن·كم</div>
      <div class="panel-sub">المركبات: ${p.vehicles.map((v) => `${v.vehicle_type} (${v.plate_number})`).join("، ")}</div>
    </div>
  `).join("");
  document.getElementById("transportRequestsBox").innerHTML = rRes.requests.map((t) => `
    <div style="border:1px solid var(--border);border-radius:10px;padding:12px;margin-bottom:10px;">
      <div style="display:flex;justify-content:space-between;">
        <strong>طلب نقل #${t.id} (صفقة #${t.transaction_id})</strong>
        <span class="status-badge status-gold">${t.status}</span>
      </div>
      <div class="panel-sub">${t.origin_location} ← ${t.destination_location} (${t.distance_km} كم • ${t.quantity_tons} طن)</div>
      <div class="panel-sub">تقدير غير ملزم: <strong>${fmt(t.estimated_cost_sdg)} SDG</strong> • المزود: ${t.provider_name}</div>
    </div>
  `).join("") || `<p class="panel-sub">لا توجد طلبات نقل حالياً.</p>`;
}

async function loadAnalytics() {
  const [ov, ret] = await Promise.all([apiFetch("/analytics/overview"), apiFetch("/analytics/retention-policies")]);
  const maxQ = Math.max(1, ...ov.by_state.map((s) => s.total_quantity));
  document.getElementById("analyticsChartsBox").innerHTML = `
    <p class="panel-sub">آخر مزامنة: ${new Date(ov.synced_at).toLocaleString()}</p>
    ${ov.by_state.map((s) => `
      <div class="bar-row">
        <div class="bar-label"><span>${s.state_name} (${s.listing_count} عروض)</span><strong>${fmt(s.total_quantity)} وحدة</strong></div>
        <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.round((s.total_quantity / maxQ) * 100)}%"></div></div>
      </div>
    `).join("")}
  `;
  document.getElementById("retentionBox").innerHTML = ret.policies.map((p) => `
    <div style="border-bottom:1px solid var(--border);padding:8px 0;">
      <div style="display:flex;justify-content:space-between;">
        <strong>${p.data_domain}</strong>
        <span class="status-badge status-gray">${p.retention_days} يوم • ${p.classification}</span>
      </div>
      <div class="panel-sub">${p.legal_basis}</div>
    </div>
  `).join("");
  const abox = document.getElementById("auditLogBox");
  if (state.user?.role === "admin") {
    const al = await apiFetch("/analytics/audit-logs?limit=15");
    abox.innerHTML = `<div class="table-wrap"><table><thead><tr><th>الإجراء</th><th>الكيان</th><th>الدور</th><th>التصنيف</th><th>الوقت</th></tr></thead><tbody>
      ${al.logs.map((l) => `<tr><td><code>${l.action}</code></td><td>${l.entity_type} #${l.entity_id || ""}</td><td>${l.actor_role || "system"}</td><td>${l.data_classification}</td><td>${new Date(l.created_at).toLocaleString()}</td></tr>`).join("")}
    </tbody></table></div>`;
  } else {
    abox.innerHTML = `<p class="panel-sub">يتاح سجل التدقيق الأمني لحساب الإدارة (Admin) فقط وفق مبدأ أقل صلاحية (القرار 32).</p>`;
  }
}

function switchView(name) {
  document.querySelectorAll(".view-section").forEach((s) => s.classList.remove("active"));
  document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
  document.getElementById(`view-${name}`).classList.add("active");
  document.querySelector(`.nav-tab[data-view="${name}"]`).classList.add("active");
  if (name === "matching") { runMatching().catch(() => {}); loadAIModels(); }
  if (name === "deals") loadDeals();
  if (name === "logistics") loadLogistics();
  if (name === "analytics") loadAnalytics();
}

async function init() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.onclick = () => switchView(btn.dataset.view);
  });
  document.getElementById("langToggleBtn").onclick = () => {
    state.lang = state.lang === "ar" ? "en" : "ar";
    localStorage.setItem("als_lang", state.lang);
    applyLanguage();
    renderListings();
  };
  document.getElementById("toggleViewBtn").onclick = () => {
    state.viewMode = state.viewMode === "cards" ? "table" : "cards";
    applyLanguage();
    renderListings();
  };
  document.getElementById("compareBtn").onclick = async () => {
    if (state.selectedCompare.size < 2) return toast("اختر عرضين على الأقل للمقارنة.");
    const ids = [...state.selectedCompare].join(",");
    const res = await apiFetch(`/marketplace/listings/compare?ids=${ids}`);
    document.getElementById("compareBox").innerHTML = `<div class="table-wrap"><table>
      <thead><tr><th>العرض</th><th>المحصول</th><th>الصنف</th><th>الدرجة</th><th>الكمية</th><th>السعر</th><th>الرطوبة</th><th>الولاية</th></tr></thead>
      <tbody>${res.comparison.map((l) => `<tr><td>#${l.id}</td><td>${l.crop_name_ar}</td><td>${l.variety || "—"}</td><td>${l.grade}</td><td>${fmt(l.quantity)} ${l.unit_label_ar}</td><td>${fmt(l.asking_price)}</td><td>${l.moisture_pct ?? "غير محدد"}</td><td>${l.state_name}</td></tr>`).join("")}</tbody>
    </table></div>`;
    openModal("compareModal");
  };
  document.getElementById("openNewListingBtn").onclick = () => openModal("listingModal");
  document.getElementById("syncNowBtn").onclick = flushSyncQueue;
  document.getElementById("runMatchBtn").onclick = () => runMatching().catch((e) => toast(e.message));
  document.getElementById("runPriceBtn").onclick = () => runPriceGuidance().catch((e) => toast(e.message));
  ["filterCrop", "filterState", "filterGrade", "sortSelect"].forEach((id) => {
    document.getElementById(id).onchange = loadMarketplace;
  });
  document.getElementById("searchInput").oninput = () => {
    clearTimeout(init._st); init._st = setTimeout(loadMarketplace, 250);
  };

  document.getElementById("loginForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/identity/login", {
        method: "POST",
        body: JSON.stringify({
          phone: document.getElementById("loginPhone").value,
          password: document.getElementById("loginPassword").value,
        }),
      });
      state.token = res.access_token;
      state.user = res.user;
      localStorage.setItem("als_token", state.token);
      localStorage.setItem("als_user", JSON.stringify(state.user));
      closeModal("loginModal");
      renderAuthSlot();
      toast(`مرحباً ${state.user.full_name}`);
      loadDeals();
    } catch (err) { toast(err.message); }
  };

  document.getElementById("newListingForm").onsubmit = async (e) => {
    e.preventDefault();
    const payload = {
      crop_id: Number(document.getElementById("nlCrop").value),
      state_name: document.getElementById("nlState").value,
      variety: document.getElementById("nlVariety").value || null,
      grade: document.getElementById("nlGrade").value,
      quantity: Number(document.getElementById("nlQty").value),
      unit: document.getElementById("nlUnit").value,
      weight_per_unit_kg: document.getElementById("nlUnitKg").value ? Number(document.getElementById("nlUnitKg").value) : null,
      asking_price: Number(document.getElementById("nlPrice").value),
      available_from: document.getElementById("nlDate").value,
      moisture_pct: document.getElementById("nlMoisture").value ? Number(document.getElementById("nlMoisture").value) : null,
      description: document.getElementById("nlDesc").value || null,
    };
    if (!navigator.onLine || !state.token) {
      await window.OfflineStore.enqueue("listing", payload);
      closeModal("listingModal");
      updateSyncUI();
      return toast("تم حفظ العرض محلياً في قائمة المزامنة (Offline Queue).");
    }
    try {
      await apiFetch("/marketplace/listings", { method: "POST", body: JSON.stringify(payload) });
      closeModal("listingModal");
      toast("تم نشر العرض بنجاح!");
      await Promise.all([loadMeta(), loadMarketplace()]);
    } catch (err) { toast(err.message); }
  };

  window.addEventListener("online", updateSyncUI);
  window.addEventListener("offline", updateSyncUI);

  applyLanguage();
  await loadMeta();
  await loadMarketplace();
}

window.addEventListener("DOMContentLoaded", init);
