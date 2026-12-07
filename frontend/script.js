/**
 * EquipGuard - Enterprise Warranty Claims & Machine License Center
 * Frontend Controller, 14-Day SLA Monitoring, Modal Orchestration, and Streamlit Integration.
 */

// =========================================================================
// Global Application State
// =========================================================================

const state = {
  authenticated: false,
  user: null,
  claims: [],
  repairs: [],
  machines: [],
  sales: [],
  devices: [],
  notifications: [],
  activityLogs: [],
  analytics: {},
  claimsAnalytics: {},
  repairsAnalytics: {},
  cloudSync: { configured: false, email: null, status: "Local Storage" },
  activeTab: "dashboard",

  claimsFilters: {
    status: "all",
    startDate: "",
    endDate: "",
    search: ""
  },

  repairsFilters: {
    status: "all",
    startDate: "",
    endDate: "",
    search: ""
  },

  machinesFilters: {
    category: "all",
    license: "all",
    startDate: "",
    endDate: "",
    search: ""
  },

  salesFilters: {
    startDate: "",
    endDate: "",
    search: ""
  },

  dashboardWarrantyFilter: "all",
  recycleBin: [],
  userPermissions: [],
  salesProfiles: ["Admin", "Yohan", "Imasha"],

  filters: {
    category: "all",
    department: "all",
    status: "all",
    search: "",
    warrantyHorizon: "all",
    upcomingFilter: "all"
  },

  charts: {
    claimStatus: null,
    machinesCategory: null,
    statusDoughnut: null,
    categoryBar: null
  },

  lastSeenToastId: null,
  lastDownloadedId: null,
  autoLoginAttempted: false,
  isStreamlitConnected: false,
  componentReady: false,
  pendingRequestId: null,
  pendingAction: null,
  syncSafetyTimer: null,
  syncStepTimer: null,
  theme: "light",
  sidebarCollapsed: false
};

// =========================================================================
// Streamlit Custom Component Protocol Bridge & Cool Loading Card Engine
// =========================================================================

const CRUD_LOADING_MESSAGES = {
  add_claim: { title: "Saving Warranty Claim", subtitle: "Recording claim details & syncing with Google Drive..." },
  update_claim: { title: "Updating Warranty Claim", subtitle: "Applying status & handover updates to Google Drive..." },
  delete_claim: { title: "Deleting Warranty Claim", subtitle: "Removing claim record & updating cloud sheet..." },
  add_repair: { title: "Saving Repair Job", subtitle: "Recording repair details & syncing with Google Drive..." },
  update_repair: { title: "Updating Repair Job", subtitle: "Applying repair status & handover updates to Google Drive..." },
  delete_repair: { title: "Deleting Repair Job", subtitle: "Archiving repair record & updating cloud sheet..." },
  add_machine: { title: "Registering Machine & Keys", subtitle: "Saving machine & license keys to Google Drive..." },
  update_machine: { title: "Updating Machine & Keys", subtitle: "Syncing updated hardware & license keys..." },
  delete_machine: { title: "Deleting Machine Record", subtitle: "Removing machine & keys from Google Drive..." },
  add_sale: { title: "Issuing Sales Invoice", subtitle: "Calculating totals & syncing invoice to Google Drive..." },
  update_sale: { title: "Updating Sales Invoice", subtitle: "Applying invoice edits & syncing cloud sheet..." },
  delete_sale: { title: "Deleting Sales Invoice", subtitle: "Removing invoice & updating sales ledger..." },
  add_device: { title: "Adding Device", subtitle: "Syncing device record with Google Drive..." },
  update_device: { title: "Updating Device", subtitle: "Syncing updated device with Google Drive..." },
  delete_device: { title: "Deleting Device", subtitle: "Removing device from Google Drive..." },
  sync_drive: { title: "Syncing Google Drive", subtitle: "Refreshing live records from your cloud Excel workbook..." },
  logout: { title: "Signing Out", subtitle: "Ending your active session securely..." },
  export_claims_excel: { title: "Exporting Claims Excel", subtitle: "Compiling filtered warranty claims into .xlsx..." },
  export_claims_pdf: { title: "Exporting Claims PDF", subtitle: "Building formatted warranty claims PDF report..." },
  export_repairs_excel: { title: "Exporting Repairs Excel", subtitle: "Compiling filtered repair jobs into .xlsx..." },
  export_repairs_pdf: { title: "Exporting Repairs PDF", subtitle: "Building formatted repair management PDF report..." },
  export_machines_excel: { title: "Exporting Machines Excel", subtitle: "Compiling machines & license keys into .xlsx..." },
  export_machines_pdf: { title: "Exporting Machines PDF", subtitle: "Building machines & license keys PDF report..." },
  export_sales_excel: { title: "Exporting Sales Excel", subtitle: "Compiling sales invoices ledger into .xlsx..." },
  export_sales_pdf: { title: "Exporting Sales PDF", subtitle: "Building formatted sales invoices PDF report..." },
  save_user_permissions: { title: "Saving User Permissions", subtitle: "Updating Firebase access & Google Drive permission sheet..." }
};

function setSyncLoadingSteps(activeStep) {
  const s1 = document.getElementById("sync-step-1");
  const s2 = document.getElementById("sync-step-2");
  const s3 = document.getElementById("sync-step-3");
  const steps = [s1, s2, s3];
  steps.forEach((el, idx) => {
    if (!el) return;
    const stepNum = idx + 1;
    el.classList.remove("active", "done");
    if (stepNum < activeStep) el.classList.add("done");
    else if (stepNum === activeStep) el.classList.add("active");
  });
}

function showSyncLoadingCard(title, subtitle) {
  const overlay = document.getElementById("sync-loading-overlay");
  const titleEl = document.getElementById("sync-loader-title");
  const subEl = document.getElementById("sync-loader-subtitle");
  if (!overlay) return;

  if (titleEl && title) titleEl.innerText = title;
  if (subEl && subtitle) subEl.innerText = subtitle;

  if (state.syncStepTimer) {
    clearTimeout(state.syncStepTimer);
    state.syncStepTimer = null;
  }
  if (state.syncSafetyTimer) {
    clearTimeout(state.syncSafetyTimer);
    state.syncSafetyTimer = null;
  }

  setSyncLoadingSteps(1);
  overlay.classList.add("show");
  overlay.setAttribute("aria-hidden", "false");

  state.syncStepTimer = setTimeout(() => {
    setSyncLoadingSteps(2);
  }, 220);

  // Fallback safeguard so UI never remains locked if transport drops
  state.syncSafetyTimer = setTimeout(() => {
    state.pendingRequestId = null;
    state.pendingAction = null;
    hideSyncLoadingCard();
  }, 30000);
}

function hideSyncLoadingCard(markComplete = false) {
  const overlay = document.getElementById("sync-loading-overlay");
  if (!overlay) return;

  if (state.syncStepTimer) {
    clearTimeout(state.syncStepTimer);
    state.syncStepTimer = null;
  }
  if (state.syncSafetyTimer) {
    clearTimeout(state.syncSafetyTimer);
    state.syncSafetyTimer = null;
  }

  if (markComplete && overlay.classList.contains("show")) {
    setSyncLoadingSteps(3);
    setTimeout(() => {
      overlay.classList.remove("show");
      overlay.setAttribute("aria-hidden", "true");
    }, 60);
  } else {
    overlay.classList.remove("show");
    overlay.setAttribute("aria-hidden", "true");
  }
}

function triggerManualDriveSync() {
  sendToStreamlit("sync_drive", {});
}

function sendToStreamlit(action, payload = {}) {
  const reqId = Date.now() + "_" + Math.random().toString(36).substring(2, 9);
  const loaderMeta = CRUD_LOADING_MESSAGES[action];

  if (loaderMeta && state.isStreamlitConnected) {
    state.pendingRequestId = reqId;
    state.pendingAction = action;
    showSyncLoadingCard(loaderMeta.title, loaderMeta.subtitle);
  }

  const message = {
    isStreamlitMessage: true,
    type: "streamlit:setComponentValue",
    value: {
      action: action,
      payload: payload,
      requestId: reqId,
    }
  };
  window.parent.postMessage(message, "*");
  return reqId;
}

function notifyFrameHeight() {
  if (!state.componentReady) return;
  const height = Math.max(
    document.documentElement.scrollHeight,
    document.body.scrollHeight,
    window.innerHeight || 850
  );
  window.parent.postMessage({
    isStreamlitMessage: true,
    type: "streamlit:setFrameHeight",
    height: Math.max(height, 850)
  }, "*");
}

// Listen for incoming state updates from Streamlit Python backend
window.addEventListener("message", function (event) {
  if (!event.data) return;
  if (event.data.type === "streamlit:render") {
    state.isStreamlitConnected = true;
    const args = event.data.args || {};
    const serverState = args.state || args.args || args;
    applyServerState(serverState);
  }
});

window.addEventListener("load", function () {
  window.parent.postMessage({
    isStreamlitMessage: true,
    type: "streamlit:componentReady",
    apiVersion: 1
  }, "*");
  state.componentReady = true;
  notifyFrameHeight();
});

document.addEventListener("DOMContentLoaded", function () {
  initTheme();
  initSidebar();
  initEventListeners();
  notifyFrameHeight();
  if (!state.authenticated && !state.user) {
    showLoginView();
  }
});

// =========================================================================
// State Synchronization & Rendering Engine
// =========================================================================

function applyServerState(serverState) {
  if (!serverState) return;

  // Ignore the initial pre-action stale render while a tracked CRUD/sync action is still processing
  if (state.pendingRequestId) {
    if (serverState.last_processed_req_id && serverState.last_processed_req_id === state.pendingRequestId) {
      state.pendingRequestId = null;
      state.pendingAction = null;
      hideSyncLoadingCard(true);
    } else if (serverState.last_processed_req_id !== undefined) {
      return;
    } else {
      state.pendingRequestId = null;
      state.pendingAction = null;
      hideSyncLoadingCard(false);
    }
  }

  state.authenticated = !!serverState.authenticated;
  state.user = serverState.user || null;

  if (Array.isArray(serverState.claims)) state.claims = serverState.claims;
  if (Array.isArray(serverState.repairs)) state.repairs = serverState.repairs;
  if (Array.isArray(serverState.machines)) state.machines = serverState.machines;
  if (Array.isArray(serverState.sales)) state.sales = serverState.sales;
  if (Array.isArray(serverState.devices)) state.devices = serverState.devices;
  if (Array.isArray(serverState.notifications)) state.notifications = serverState.notifications;
  if (Array.isArray(serverState.activity_logs)) state.activityLogs = serverState.activity_logs;
  if (serverState.analytics) state.analytics = serverState.analytics;
  if (serverState.claims_analytics) state.claimsAnalytics = serverState.claims_analytics;
  if (serverState.repairs_analytics) state.repairsAnalytics = serverState.repairs_analytics;
  if (Array.isArray(serverState.recycle_bin)) state.recycleBin = serverState.recycle_bin;
  if (Array.isArray(serverState.user_permissions)) state.userPermissions = serverState.user_permissions;
  if (Array.isArray(serverState.sales_profiles)) state.salesProfiles = serverState.sales_profiles;
  if (serverState.cloud_sync) state.cloudSync = serverState.cloud_sync;
  populateSalesProfileDropdowns();

  // Persist session token if authenticated
  if (state.authenticated && state.user && state.user.token) {
    try {
      localStorage.setItem("equipguard_session_token", state.user.token);
    } catch (e) { }
  }

  // Handle server-side errors cleanly without wiping an active authenticated session
  if (serverState.error) {
    if (state.authenticated && state.user) {
      showToast(serverState.error, "error");
    } else {
      try {
        localStorage.removeItem("equipguard_session_token");
      } catch (e) { }
      showLoginAlert(serverState.error);
      resetLoginButtonState();
    }
  } else {
    hideLoginAlert();
  }

  // Handle toast notifications without duplication
  if (serverState.toast) {
    const tId = serverState.toast_id || serverState.toast;
    if (tId !== state.lastSeenToastId) {
      state.lastSeenToastId = tId;
      showToast(serverState.toast, "info");
    }
  }

  // Handle direct file download once per unique payload ID (prevents duplicate downloads on re-render)
  if (serverState.download_payload && serverState.download_payload.data) {
    const dl = serverState.download_payload;
    const dlId = dl.download_id || `${dl.filename || 'file'}_${dl.data.length}_${dl.data.slice(0, 32)}`;
    if (dlId !== state.lastDownloadedId) {
      state.lastDownloadedId = dlId;
      downloadBase64File(dl.data, dl.filename, dl.mime);
    }
  }

  // Auto-login check if not authenticated yet and saved session token exists
  if (!state.authenticated && !state.autoLoginAttempted) {
    state.autoLoginAttempted = true;
    try {
      const savedToken = localStorage.getItem("equipguard_session_token");
      if (savedToken) {
        const submitBtn = document.getElementById("btn-login-submit");
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.innerHTML = `<span>Restoring session...</span>`;
        }
        sendToStreamlit("login", { idToken: savedToken });
        return;
      }
    } catch (e) { }
  }

  // Render proper view based on authentication status
  if (state.authenticated && state.user) {
    resetLoginButtonState();
    showAppView();
    updateUserInfoUI();
    updateCloudSyncUI();
    applyPermissionsToUI();
    if ((state.activeTab === "permissions" || state.activeTab === "recycle-bin") && !isMasterAdmin()) {
      switchTab("dashboard");
    }
    try { renderDashboard(); } catch (e) { console.warn("renderDashboard:", e); }
    try { renderClaimsTable(); } catch (e) { console.warn("renderClaimsTable:", e); }
    try { renderRepairsTable(); } catch (e) { console.warn("renderRepairsTable:", e); }
    try { renderMachinesTable(); } catch (e) { console.warn("renderMachinesTable:", e); }
    try { renderSalesTable(); } catch (e) { console.warn("renderSalesTable:", e); }
    try { renderNotificationsList(); } catch (e) { console.warn("renderNotificationsList:", e); }
    try { renderReportsView(); } catch (e) { console.warn("renderReportsView:", e); }
    if (isMasterAdmin()) {
      try { renderPermissionsTable(); } catch (e) { console.warn("renderPermissionsTable:", e); }
      try { renderRecycleBinTable(); } catch (e) { console.warn("renderRecycleBinTable:", e); }
    }
  } else {
    resetLoginButtonState();
    showLoginView();
  }

  notifyFrameHeight();
}

// =========================================================================
// Theme Management (Light & Dark Mode)
// =========================================================================

function initTheme() {
  let savedTheme = null;
  try {
    savedTheme = localStorage.getItem("equipguard_theme");
  } catch (e) { }

  if (!savedTheme) {
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    savedTheme = prefersDark ? "dark" : "light";
  }

  setTheme(savedTheme, false);
}

function setTheme(theme, rerenderCharts = true) {
  state.theme = theme;
  const isDark = theme === "dark";

  if (isDark) {
    document.documentElement.classList.add("dark-mode");
    document.body.classList.add("dark-mode");
  } else {
    document.documentElement.classList.remove("dark-mode");
    document.body.classList.remove("dark-mode");
  }

  try {
    localStorage.setItem("equipguard_theme", theme);
  } catch (e) { }

  const iconSun = document.getElementById("theme-icon-sun");
  const iconMoon = document.getElementById("theme-icon-moon");
  if (iconSun && iconMoon) {
    if (isDark) {
      iconSun.style.display = "none";
      iconMoon.style.display = "block";
    } else {
      iconSun.style.display = "block";
      iconMoon.style.display = "none";
    }
  }

  if (rerenderCharts && state.authenticated) {
    try { renderDashboardCharts(); } catch (e) { }
  }
}

function toggleTheme() {
  const newTheme = state.theme === "dark" ? "light" : "dark";
  setTheme(newTheme, true);
  showToast(`Switched to ${newTheme} mode`, "info");
}

// =========================================================================
// Collapsible Sidebar Management
// =========================================================================

function initSidebar() {
  let saved = null;
  try {
    saved = localStorage.getItem("equipguard_sidebar_collapsed");
  } catch (e) { }

  if (saved === "true") {
    state.sidebarCollapsed = true;
    const sidebar = document.getElementById("main-sidebar");
    if (sidebar) sidebar.classList.add("collapsed");
  }
}

function toggleSidebar() {
  state.sidebarCollapsed = !state.sidebarCollapsed;
  const sidebar = document.getElementById("main-sidebar");
  if (sidebar) {
    sidebar.classList.toggle("collapsed", state.sidebarCollapsed);
  }
  try {
    localStorage.setItem("equipguard_sidebar_collapsed", state.sidebarCollapsed ? "true" : "false");
  } catch (e) { }
  notifyFrameHeight();
}

// =========================================================================
// Animated Count-Up for Metric Numbers
// =========================================================================

function animateCountUp(elementId, targetValue, duration = 220) {
  const el = document.getElementById(elementId);
  if (!el) return;

  const target = Number(targetValue) || 0;
  const start = 0;
  const startTime = performance.now();

  function updateCount(currentTime) {
    const elapsed = currentTime - startTime;
    const progress = Math.min(elapsed / duration, 1);
    const ease = 1 - Math.pow(1 - progress, 3);
    const current = Math.floor(start + (target - start) * ease);

    el.innerText = current.toLocaleString();

    if (progress < 1) {
      requestAnimationFrame(updateCount);
    } else {
      el.innerText = target.toLocaleString();
    }
  }

  requestAnimationFrame(updateCount);
}

// =========================================================================
// Navigation & Tab Switching
// =========================================================================

function switchTab(tabName) {
  state.activeTab = tabName;

  document.querySelectorAll(".nav-item").forEach(item => {
    if (item.getAttribute("data-tab") === tabName) {
      item.classList.add("active");
    } else {
      item.classList.remove("active");
    }
  });

  document.querySelectorAll(".tab-content").forEach(section => {
    section.style.display = "none";
  });

  const activeSection = document.getElementById(`tab-${tabName}`);
  if (activeSection) {
    activeSection.style.display = "block";
  }

  if (tabName === "dashboard") {
    renderDashboard();
  } else if (tabName === "claims") {
    renderClaimsTable();
  } else if (tabName === "repairs") {
    renderRepairsTable();
  } else if (tabName === "machines") {
    renderMachinesTable();
  } else if (tabName === "sales") {
    renderSalesTable();
  } else if (tabName === "reports") {
    renderReportsView();
  } else if (tabName === "permissions") {
    if (!isMasterAdmin()) {
      showToast("Master Admin privileges required.", "error");
      switchTab("dashboard");
      return;
    }
    renderPermissionsTable();
  } else if (tabName === "recycle-bin") {
    if (!isMasterAdmin()) {
      showToast("Master Admin privileges required.", "error");
      switchTab("dashboard");
      return;
    }
    renderRecycleBinTable();
  }

  notifyFrameHeight();
}

// =========================================================================
// Event Listeners Setup
// =========================================================================

function initEventListeners() {
  // Theme Toggle Button
  const themeToggleBtn = document.getElementById("btn-theme-toggle");
  if (themeToggleBtn) {
    themeToggleBtn.addEventListener("click", toggleTheme);
  }

  // Sidebar Collapse Button
  const sidebarToggleBtn = document.getElementById("btn-toggle-sidebar");
  if (sidebarToggleBtn) {
    sidebarToggleBtn.addEventListener("click", toggleSidebar);
  }

  // Login Form Submission
  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", handleLoginSubmit);
  }

  // Logout Button
  const logoutBtn = document.getElementById("btn-logout");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", handleLogout);
  }

  // Navigation Items
  document.querySelectorAll(".nav-item").forEach(item => {
    item.addEventListener("click", () => {
      const tab = item.getAttribute("data-tab");
      if (tab) switchTab(tab);
    });
  });

  // Global Search Input with Ctrl+K shortcut
  const searchInput = document.getElementById("global-search-input");
  const searchDropdown = document.getElementById("search-results-dropdown");

  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      const query = e.target.value.trim();
      handleGlobalSearchInput(query);
    });

    searchInput.addEventListener("focus", (e) => {
      if (e.target.value.trim()) {
        handleGlobalSearchInput(e.target.value.trim());
      }
    });
  }

  document.addEventListener("click", (e) => {
    if (searchDropdown && !searchDropdown.contains(e.target) && e.target !== searchInput) {
      searchDropdown.classList.remove("show");
    }
  });

  // Close modals when clicking directly on backdrop
  document.querySelectorAll(".modal-backdrop").forEach(backdrop => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) {
        closeClaimModal();
        closeClaimDetailsModal();
        closeMachineModal();
        closeMachineDetailsModal();
        closeSaleModal();
        closeInvoiceViewerModal();
      }
    });
  });

  window.addEventListener("resize", () => {
    notifyFrameHeight();
  });

  // Keyboard shortcut: Ctrl+K or / to focus search, Escape to close modals
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (searchInput) {
        searchInput.focus();
        searchInput.select();
      }
    } else if (e.key === "/" && document.activeElement !== searchInput && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      if (searchInput) {
        searchInput.focus();
        searchInput.select();
      }
    } else if (e.key === "Escape") {
      closeClaimModal();
      closeClaimDetailsModal();
      closeMachineModal();
      closeMachineDetailsModal();
      closeSaleModal();
      closeInvoiceViewerModal();
      if (searchDropdown) searchDropdown.classList.remove("show");
      const notifDrawer = document.getElementById("notification-drawer");
      if (notifDrawer) notifDrawer.classList.remove("show");
    }
  });

  // Notification Bell Toggle
  const notifBell = document.getElementById("btn-notification-bell");
  const notifDrawer = document.getElementById("notification-drawer");
  if (notifBell && notifDrawer) {
    notifBell.addEventListener("click", (e) => {
      e.stopPropagation();
      notifDrawer.classList.toggle("show");
    });

    document.addEventListener("click", (e) => {
      if (!notifDrawer.contains(e.target) && e.target !== notifBell && !notifBell.contains(e.target)) {
        notifDrawer.classList.remove("show");
      }
    });
  }

  // Mark all notifications read
  const markAllBtn = document.getElementById("btn-mark-all-read");
  if (markAllBtn) {
    markAllBtn.addEventListener("click", () => {
      sendToStreamlit("mark_all_notifications_read");
    });
  }

  // Claim Quick Status Filters
  document.querySelectorAll(".claim-quick-filter").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".claim-quick-filter").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      state.claimsFilters.status = btn.getAttribute("data-claim-status");
      renderClaimsTable();
    });
  });

  // Repair Quick Status Filters
  document.querySelectorAll(".repair-quick-filter").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".repair-quick-filter").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      state.repairsFilters.status = btn.getAttribute("data-repair-status");
      renderRepairsTable();
    });
  });

  // Prevent native form submission & Edge/Chrome autofill popups on CRUD modals
  ["#claim-modal", "#repair-modal", "#machine-modal", "#sale-modal"].forEach(modalSel => {
    const modalEl = document.querySelector(modalSel);
    if (!modalEl) return;
    modalEl.querySelectorAll("input, select, textarea").forEach(el => {
      if (!el.getAttribute("autocomplete")) {
        el.setAttribute("autocomplete", "off");
      }
      el.setAttribute("data-lpignore", "true");
      el.setAttribute("data-1p-ignore", "true");
      el.setAttribute("data-form-type", "other");
    });
  });

  // Fallback form submit listeners (in case triggered programmatically)
  const claimForm = document.getElementById("claim-form");
  if (claimForm) {
    claimForm.addEventListener("submit", handleClaimFormSubmit);
  }

  const repairForm = document.getElementById("repair-form");
  if (repairForm) {
    repairForm.addEventListener("submit", handleRepairFormSubmit);
  }

  const machineForm = document.getElementById("machine-form");
  if (machineForm) {
    machineForm.addEventListener("submit", handleMachineFormSubmit);
  }

  const saleForm = document.getElementById("sale-form");
  if (saleForm) {
    saleForm.addEventListener("submit", handleSaleFormSubmit);
  }
}

function submitModalForm(formId, handlerFn) {
  const form = document.getElementById(formId);
  if (form && typeof form.reportValidity === "function" && !form.reportValidity()) {
    return;
  }
  if (typeof handlerFn === "function") {
    handlerFn({ preventDefault: () => { } });
  }
}

// =========================================================================
// User & Auth Management
// =========================================================================

function showLoginView() {
  const loginView = document.getElementById("login-view");
  const appView = document.getElementById("app-view");
  if (loginView) loginView.style.display = "flex";
  if (appView) appView.style.display = "none";
  notifyFrameHeight();
}

function showAppView() {
  const loginView = document.getElementById("login-view");
  const appView = document.getElementById("app-view");
  if (loginView) loginView.style.display = "none";
  if (appView) appView.style.display = "block";
  notifyFrameHeight();
}

function showLoginAlert(msg) {
  const alertBox = document.getElementById("login-alert");
  if (alertBox) {
    alertBox.innerText = msg;
    alertBox.style.display = "block";
  }
}

function hideLoginAlert() {
  const alertBox = document.getElementById("login-alert");
  if (alertBox) alertBox.style.display = "none";
}

function handleLoginSubmit(e) {
  e.preventDefault();
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const submitBtn = document.getElementById("btn-login-submit");

  const email = emailInput ? emailInput.value.trim() : "";
  const password = passwordInput ? passwordInput.value : "";

  if (!email || !password) {
    showLoginAlert("Please enter both email address and password.");
    return;
  }

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span>Verifying credentials...</span>`;
  }

  hideLoginAlert();
  sendToStreamlit("login", { email: email, password: password });
}

function resetLoginButtonState() {
  const submitBtn = document.getElementById("btn-login-submit");
  if (submitBtn) {
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<span>Sign In to Dashboard</span><svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>`;
  }
}

function handleLogout() {
  try {
    localStorage.removeItem("equipguard_session_token");
  } catch (e) { }
  state.autoLoginAttempted = true;
  state.authenticated = false;
  state.user = null;
  const pwdInput = document.getElementById("login-password");
  if (pwdInput) pwdInput.value = "";
  resetLoginButtonState();
  hideLoginAlert();
  sendToStreamlit("logout");
}

function updateUserInfoUI() {
  if (!state.user) return;
  const nameEl = document.getElementById("sidebar-user-name");
  const roleEl = document.getElementById("sidebar-user-role");
  const avatarEl = document.getElementById("sidebar-user-avatar");

  const displayName = state.user.display_name || state.user.email || "Administrator";
  const role = state.user.role || (state.user.is_admin ? "IT Administrator" : "Claims Specialist");

  if (nameEl) nameEl.innerText = displayName;
  if (roleEl) roleEl.innerText = role;

  if (avatarEl) {
    const seed = encodeURIComponent(displayName);
    avatarEl.src = `https://api.dicebear.com/7.x/initials/svg?seed=${seed}&backgroundColor=F68900&textColor=FFFFFF&fontWeight=700`;
  }
}

function updateCloudSyncUI() {
  const textEl = document.getElementById("cloud-sync-text");
  const pillEl = document.getElementById("cloud-sync-pill");
  if (!textEl || !pillEl) return;

  if (state.cloudSync && state.cloudSync.configured) {
    textEl.innerText = "Google Drive Synced";
    pillEl.classList.remove("disconnected");
  } else {
    textEl.innerText = "Local Database";
    pillEl.classList.add("disconnected");
  }
}

// =========================================================================
// TAB 1: EXECUTIVE DASHBOARD RENDERING & SOLD WARRANTY TRACKING
// =========================================================================

function getSaleItemModelLabel(item) {
  if (!item) return "";
  const rawModel = String(item.model_name || "").trim();
  const rawItemNo = String(item.item_no || "").trim();
  const rawDesc = String(item.description || "").trim();
  if (rawModel) return rawModel;
  if (rawItemNo && !rawItemNo.startsWith("ITM-")) return rawItemNo;
  return rawDesc || rawItemNo || "";
}

function addCalendarMonths(isoDate, months) {
  if (!isoDate || !months || months <= 0) return "";
  const parts = String(isoDate).split("T")[0].split("-");
  if (parts.length !== 3) return "";
  const y = parseInt(parts[0], 10);
  const m = parseInt(parts[1], 10) - 1;
  const d = parseInt(parts[2], 10);
  if (isNaN(y) || isNaN(m) || isNaN(d)) return "";

  const targetTotal = m + parseInt(months, 10);
  const ny = y + Math.floor(targetTotal / 12);
  const nm = ((targetTotal % 12) + 12) % 12;
  const maxDay = new Date(ny, nm + 1, 0).getDate();
  const nd = Math.min(d, maxDay);
  return `${ny}-${String(nm + 1).padStart(2, "0")}-${String(nd).padStart(2, "0")}`;
}

function computeSoldWarrantyStatus(invoiceDateIso, warrantyMonths) {
  const months = Math.max(0, parseInt(warrantyMonths || 0, 10) || 0);
  const startIso = String(invoiceDateIso || "").split("T")[0];
  if (months <= 0 || !startIso) {
    return {
      has_warranty: false,
      warranty_months: months,
      start_date: startIso,
      end_date: "",
      status: "No Warranty",
      color: "none",
      days_total: 0,
      days_remaining: null,
      percent_remaining: 0,
      countdown_text: "No warranty"
    };
  }

  const endIso = addCalendarMonths(startIso, months);
  if (!endIso) {
    return { has_warranty: false, warranty_months: months, start_date: startIso, end_date: "", status: "No Warranty", color: "none", days_total: 0, days_remaining: null, percent_remaining: 0, countdown_text: "No warranty" };
  }

  const startMs = new Date(startIso + "T00:00:00").getTime();
  const endMs = new Date(endIso + "T00:00:00").getTime();
  const now = new Date();
  const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const todayMs = new Date(todayIso + "T00:00:00").getTime();

  const daysTotal = Math.max(1, Math.round((endMs - startMs) / 86400000));
  const daysRemaining = Math.round((endMs - todayMs) / 86400000);

  if (daysRemaining < 0) {
    const daysAgo = Math.abs(daysRemaining);
    return {
      has_warranty: true,
      warranty_months: months,
      start_date: startIso,
      end_date: endIso,
      status: "Expired",
      color: "red",
      days_total: daysTotal,
      days_remaining: daysRemaining,
      percent_remaining: 100,
      countdown_text: `Expired ${daysAgo} day${daysAgo === 1 ? "" : "s"} ago`
    };
  }

  const pct = Math.max(4, Math.min(100, Math.round((daysRemaining / daysTotal) * 100)));
  const color = daysRemaining <= 30 ? "yellow" : "green";
  const status = daysRemaining <= 30 ? "Expiring Soon" : "Active";
  const countdownText = daysRemaining === 0
    ? "Expires today!"
    : `${daysRemaining} day${daysRemaining === 1 ? "" : "s"} left`;

  return {
    has_warranty: true,
    warranty_months: months,
    start_date: startIso,
    end_date: endIso,
    status: status,
    color: color,
    days_total: daysTotal,
    days_remaining: daysRemaining,
    percent_remaining: pct,
    countdown_text: countdownText
  };
}

function inferLegacyWarrantiesFromText(text) {
  const raw = String(text || "").trim();
  if (!raw) return { warranty_months: 0, sub_warranties: [] };

  const subKeywords = ["battery", "batt", "adapter", "charger", "cable", "screen", "display", "panel", "keyboard", "ram", "memory", "ssd", "hdd", "fan", "motherboard", "board"];
  const segments = raw.split(/[,;/|]+/).map(s => s.trim()).filter(Boolean);
  let mainMonths = 0;
  const subs = [];
  const pat = /\b(\d+)\s*(years?|yrs?|months?|mos?)\b/i;

  segments.forEach(seg => {
    const m = seg.match(pat);
    if (!m) return;
    const num = parseInt(m[1], 10);
    const unit = m[2].toLowerCase();
    const months = unit.startsWith("y") ? num * 12 : num;
    if (months <= 0) return;

    const rem = seg.replace(pat, "").replace(/^[\s\-:]+|[\s\-:]+$/g, "").trim();
    const isSubKw = subKeywords.some(kw => rem.toLowerCase().includes(kw));
    if (isSubKw || mainMonths > 0) {
      const partName = rem ? rem.charAt(0).toUpperCase() + rem.slice(1).toLowerCase() : `Part ${subs.length + 1}`;
      subs.push({ part: partName, warranty_months: months });
    } else {
      mainMonths = months;
    }
  });

  return { warranty_months: mainMonths, sub_warranties: subs };
}

function getEffectiveItemWarranty(item) {
  let wMo = Math.max(0, parseInt((item && item.warranty_months) || 0, 10) || 0);
  let subs = Array.isArray(item && item.sub_warranties) ? item.sub_warranties : [];
  if (wMo === 0 && subs.length === 0 && item && item.description) {
    const inferred = inferLegacyWarrantiesFromText(item.description);
    wMo = inferred.warranty_months;
    subs = inferred.sub_warranties;
  }
  return { warranty_months: wMo, sub_warranties: subs };
}

function collectSoldWarrantyEntries() {
  const entries = [];
  (state.sales || []).forEach(sale => {
    const invDate = String(sale.Invoice_Date || "").split("T")[0];
    const items = sale.items || [];
    items.forEach(it => {
      const modelLabel = getSaleItemModelLabel(it);
      const serial = String(it.serial_number || "").trim();
      const eff = getEffectiveItemWarranty(it);
      const mainMonths = eff.warranty_months;
      if (mainMonths > 0) {
        entries.push({
          isSub: false,
          label: modelLabel || "Sold Product",
          parentLabel: modelLabel || "Sold Product",
          partName: "",
          months: mainMonths,
          serial_number: serial,
          bill_number: sale.Bill_Number,
          customer_name: sale.Customer_Name || "",
          invoice_date: invDate,
          info: computeSoldWarrantyStatus(invDate, mainMonths)
        });
      }
      const subs = eff.sub_warranties;
      subs.forEach(sub => {
        const part = String(sub.part || "").trim();
        const sMonths = Math.max(0, parseInt(sub.warranty_months || 0, 10) || 0);
        if (part && sMonths > 0) {
          entries.push({
            isSub: true,
            label: `${modelLabel || "Product"} — ${part}`,
            parentLabel: modelLabel || "Product",
            partName: part,
            months: sMonths,
            serial_number: serial,
            bill_number: sale.Bill_Number,
            customer_name: sale.Customer_Name || "",
            invoice_date: invDate,
            info: computeSoldWarrantyStatus(invDate, sMonths)
          });
        }
      });
    });
  });
  return entries;
}

function collectSoldWarrantyGroups() {
  const groups = [];
  (state.sales || []).forEach(sale => {
    const invDate = String(sale.Invoice_Date || "").split("T")[0];
    const sp = String(sale.Sales_Person || "Admin").trim() || "Admin";
    (sale.items || []).forEach(it => {
      const modelLabel = getSaleItemModelLabel(it) || "Sold Product";
      const serial = String(it.serial_number || "").trim();
      const eff = getEffectiveItemWarranty(it);
      const mainMonths = eff.warranty_months;
      const mainInfo = mainMonths > 0 ? computeSoldWarrantyStatus(invDate, mainMonths) : null;

      const subParts = eff.sub_warranties
        .filter(sub => String(sub.part || "").trim() && (parseInt(sub.warranty_months || 0, 10) || 0) > 0)
        .map(sub => {
          const sMonths = parseInt(sub.warranty_months || 0, 10) || 0;
          return {
            part: String(sub.part || "").trim(),
            months: sMonths,
            info: computeSoldWarrantyStatus(invDate, sMonths)
          };
        });

      if (!mainInfo && subParts.length === 0) return;

      const daysCandidates = [];
      const colorsSet = new Set();
      if (mainInfo && mainInfo.has_warranty) {
        colorsSet.add(mainInfo.color);
        if (mainInfo.days_remaining !== null) daysCandidates.push(mainInfo.days_remaining);
      }
      subParts.forEach(spItem => {
        if (spItem.info && spItem.info.has_warranty) {
          colorsSet.add(spItem.info.color);
          if (spItem.info.days_remaining !== null) daysCandidates.push(spItem.info.days_remaining);
        }
      });

      groups.push({
        modelLabel: modelLabel,
        serial_number: serial,
        bill_number: sale.Bill_Number,
        customer_name: sale.Customer_Name || "",
        sales_person: sp,
        invoice_date: invDate,
        mainMonths: mainMonths,
        mainInfo: mainInfo,
        subParts: subParts,
        colorsSet: colorsSet,
        minDaysRemaining: daysCandidates.length > 0 ? Math.min(...daysCandidates) : 99999
      });
    });
  });
  return groups;
}

function renderWarrantyBarHtml(wInfo, showExpiry = true, mini = false) {
  if (!wInfo || !wInfo.has_warranty) return "";
  const color = wInfo.color || "green";
  const pillClass = color === "red" ? "warranty-pill-red" : (color === "yellow" ? "warranty-pill-yellow" : "warranty-pill-green");
  const barClass = color === "red" ? "warranty-bar-red" : (color === "yellow" ? "warranty-bar-yellow" : "warranty-bar-green");
  const widthPct = color === "red" ? 100 : (wInfo.percent_remaining || 10);

  if (mini) {
    return `
      <div class="warranty-bar-track mini" style="margin-top: 3px;">
        <div class="warranty-bar-fill ${barClass}" style="width: ${widthPct}%;"></div>
      </div>
    `;
  }

  return `
    <div style="margin-top: 6px;">
      <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 4px;">
        <span class="${pillClass}">${escapeHtml(wInfo.status)} • ${escapeHtml(wInfo.countdown_text)}</span>
        ${showExpiry ? `<span style="font-size: 11px; color: var(--text-muted);">${wInfo.warranty_months} mo (Exp: ${escapeHtml(wInfo.end_date)})</span>` : ""}
      </div>
      <div class="warranty-bar-track">
        <div class="warranty-bar-fill ${barClass}" style="width: ${widthPct}%;"></div>
      </div>
    </div>
  `;
}

function scrollToSoldWarrantyMonitor() {
  const card = document.getElementById("sold-warranty-monitor-card");
  if (card) {
    card.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function setDashboardWarrantyFilter(filterKey, btnEl) {
  state.dashboardWarrantyFilter = filterKey || "all";
  document.querySelectorAll(".warranty-monitor-filter").forEach(b => b.classList.remove("active"));
  if (btnEl) btnEl.classList.add("active");
  renderDashboardWarrantyMonitor();
}

function resetDashboardWarrantyFilters() {
  const qEl = document.getElementById("dashboard-warranty-search");
  const pEl = document.getElementById("dashboard-warranty-profile");
  const tEl = document.getElementById("dashboard-warranty-type");
  const sEl = document.getElementById("dashboard-warranty-sort");
  if (qEl) qEl.value = "";
  if (pEl) pEl.value = "all";
  if (tEl) tEl.value = "all";
  if (sEl) sEl.value = "urgent";
  const allBtn = document.querySelector('.warranty-monitor-filter[data-wfilter="all"]');
  setDashboardWarrantyFilter("all", allBtn);
}

function renderDashboardWarrantyMonitor() {
  const container = document.getElementById("sold-warranty-monitor-list");
  if (!container) return;

  const groups = collectSoldWarrantyGroups();
  const filterKey = state.dashboardWarrantyFilter || "all";
  const q = (document.getElementById("dashboard-warranty-search")?.value || "").trim().toLowerCase();
  const profileFilter = document.getElementById("dashboard-warranty-profile")?.value || "all";
  const typeFilter = document.getElementById("dashboard-warranty-type")?.value || "all";
  const sortBy = document.getElementById("dashboard-warranty-sort")?.value || "urgent";

  let filtered = groups.filter(g => {
    if (filterKey !== "all" && !g.colorsSet.has(filterKey)) return false;
    if (profileFilter !== "all" && g.sales_person.toLowerCase() !== profileFilter.toLowerCase()) return false;
    if (typeFilter === "subparts" && g.subParts.length === 0) return false;
    if (typeFilter === "single" && g.subParts.length > 0) return false;
    if (q) {
      const subText = g.subParts.map(sp => `${sp.part} ${sp.info.status}`).join(" ");
      const hay = `${g.modelLabel} ${g.serial_number} ${g.bill_number} ${g.customer_name} ${g.sales_person} ${g.mainInfo?.status || ""} ${subText}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (sortBy === "newest") {
    filtered.sort((a, b) => String(b.invoice_date || "").localeCompare(String(a.invoice_date || "")));
  } else if (sortBy === "longest") {
    filtered.sort((a, b) => b.minDaysRemaining - a.minDaysRemaining);
  } else {
    filtered.sort((a, b) => a.minDaysRemaining - b.minDaysRemaining);
  }

  if (groups.length === 0) {
    container.innerHTML = `<div style="padding: 20px; text-align: center; color: var(--text-muted); font-size: 13px;">No invoiced warranties recorded yet. Enter <strong>Warranty (Months)</strong> when creating a Sales Invoice to track expiry bars here.</div>`;
    return;
  }

  if (filtered.length === 0) {
    container.innerHTML = `<div style="padding: 20px; text-align: center; color: var(--text-muted); font-size: 13px;">No sold product warranties match the selected filters.</div>`;
    return;
  }

  container.innerHTML = filtered.map(g => {
    const showMain = g.mainInfo && g.mainInfo.has_warranty && (filterKey === "all" || g.mainInfo.color === filterKey || g.subParts.some(sp => sp.info.color === filterKey));
    const visibleSubs = filterKey === "all" ? g.subParts : g.subParts.filter(sp => sp.info.color === filterKey || g.subParts.length > 0);

    const mainSection = showMain ? `
      <div style="margin-top: 8px;">
        <div style="font-size: 11.5px; font-weight: 700; color: var(--text-secondary);">Main Unit Coverage (${g.mainMonths} mo)</div>
        ${renderWarrantyBarHtml(g.mainInfo, true)}
      </div>
    ` : "";

    const subSection = visibleSubs.length > 0 ? `
      <div class="warranty-subparts-panel">
        ${visibleSubs.map(sp => `
          <div class="warranty-subpart-item">
            <div style="font-size: 12px; font-weight: 700; color: var(--text-primary);">
              <span style="color: var(--primary);">↳ Part Warranty:</span> ${escapeHtml(sp.part)} (${sp.months} mo)
            </div>
            ${renderWarrantyBarHtml(sp.info, true)}
          </div>
        `).join("")}
      </div>
    ` : "";

    const coverageTag = g.subParts.length > 0
      ? `<span style="font-size: 10.5px; font-weight: 700; padding: 2px 7px; border-radius: 999px; background: rgba(37, 99, 235, 0.12); color: var(--primary); margin-left: 6px;">Unit + ${g.subParts.length} Part${g.subParts.length > 1 ? "s" : ""}</span>`
      : "";

    return `
      <div class="warranty-monitor-row">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap;">
          <div>
            <div style="display: flex; align-items: center; flex-wrap: wrap; gap: 4px;">
              <span style="font-size: 13.5px; font-weight: 700; color: var(--text-primary);">${escapeHtml(g.modelLabel)}</span>
              ${coverageTag}
              <span style="margin-left: 4px;">${formatSalesPersonBadge(g.sales_person)}</span>
            </div>
            <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 3px;">
              Customer: <strong>${escapeHtml(g.customer_name)}</strong>
              • Bill #<strong>${escapeHtml(g.bill_number)}</strong>
              ${g.serial_number ? ` • S/N: <strong>${escapeHtml(g.serial_number)}</strong>` : ""}
              • Sold: ${escapeHtml(g.invoice_date)}
            </div>
          </div>
          <div style="display: inline-flex; gap: 6px; white-space: nowrap;">
            <button type="button" class="btn-secondary" style="padding: 3px 9px; font-size: 11.5px;" onclick="createClaimFromBill('${escapeHtml(g.bill_number)}')">+ Claim</button>
            <button type="button" class="btn-secondary" style="padding: 3px 9px; font-size: 11.5px;" onclick="openInvoiceViewerModal('${escapeHtml(g.bill_number)}')">View Bill</button>
          </div>
        </div>
        ${mainSection}
        ${subSection}
      </div>
    `;
  }).join("");
  notifyFrameHeight();
}

function renderDashboard() {
  const claims = state.claims || [];
  const machines = state.machines || [];

  const totalClaims = claims.length;
  let pendingCount = 0;
  let overdueCount = 0;
  let completedCount = 0;

  claims.forEach(c => {
    const status = (c.Claim_Status || "").toLowerCase();
    if (c.is_overdue) {
      overdueCount++;
    }
    if (status === "pending" || status === "in progress" || status === "processing") {
      pendingCount++;
    } else if (status === "complete" || status === "completed") {
      completedCount++;
    }
  });

  // 1. KPI Numbers Count-Up
  animateCountUp("metric-total-claims", totalClaims);
  animateCountUp("metric-pending-claims", pendingCount);
  animateCountUp("metric-overdue-claims", overdueCount);
  animateCountUp("metric-completed-claims", completedCount);
  animateCountUp("metric-total-machines", machines.length);

  // Resolution Rate
  const resRateEl = document.getElementById("metric-resolution-rate");
  if (resRateEl) {
    const rate = totalClaims > 0 ? Math.round((completedCount / totalClaims) * 100) : 100;
    resRateEl.innerText = `${rate}% resolution rate`;
  }

  // Machine License summary
  const licSumEl = document.getElementById("metric-license-summary");
  if (licSumEl) {
    let winCount = 0;
    let offCount = 0;
    machines.forEach(m => {
      if (m.Windows_Key && m.Windows_Key.trim()) winCount++;
      if (m.Office_Key && m.Office_Key.trim()) offCount++;
    });
    licSumEl.innerText = `${winCount} Windows & ${offCount} Office keys`;
  }

  // 2. Overdue Action Alert Banner
  const banner = document.getElementById("action-alert-banner");
  const bannerText = document.getElementById("action-alert-text");
  const sidebarOverdueBadge = document.getElementById("sidebar-overdue-badge");
  const sidebarRepairsOverdueBadge = document.getElementById("sidebar-repairs-overdue-badge");
  const repairsOverdueCount = (state.repairs || []).filter(r => r.is_overdue).length;
  if (sidebarRepairsOverdueBadge) {
    if (repairsOverdueCount > 0) {
      sidebarRepairsOverdueBadge.style.display = "inline-flex";
      sidebarRepairsOverdueBadge.innerText = repairsOverdueCount;
    } else {
      sidebarRepairsOverdueBadge.style.display = "none";
    }
  }

  if (overdueCount > 0) {
    if (banner) banner.style.display = "flex";
    if (bannerText) bannerText.innerText = `${overdueCount} warranty claim${overdueCount > 1 ? 's are' : ' is'} overdue (>14 days) — immediate action required!`;
    if (sidebarOverdueBadge) {
      sidebarOverdueBadge.style.display = "inline-flex";
      sidebarOverdueBadge.innerText = overdueCount;
    }
  } else {
    if (banner) banner.style.display = "none";
    if (sidebarOverdueBadge) sidebarOverdueBadge.style.display = "none";
  }

  // 3. 14-Day SLA Health Gauge
  const healthCircle = document.getElementById("health-score-circle");
  const healthLabel = document.getElementById("health-score-label");
  const healthStatus = document.getElementById("health-score-status");

  const slaScore = totalClaims > 0 ? Math.max(0, Math.round(((totalClaims - overdueCount) / totalClaims) * 100)) : 100;
  if (healthLabel) healthLabel.innerText = `${slaScore}%`;
  if (healthCircle) {
    const offset = 100 - slaScore;
    healthCircle.style.strokeDashoffset = offset;
    if (slaScore >= 90) {
      healthCircle.style.stroke = "#10B981";
      if (healthStatus) { healthStatus.innerText = "SLA Met (Healthy)"; healthStatus.style.color = "#10B981"; }
    } else if (slaScore >= 70) {
      healthCircle.style.stroke = "#F59E0B";
      if (healthStatus) { healthStatus.innerText = "Review Required"; healthStatus.style.color = "#F59E0B"; }
    } else {
      healthCircle.style.stroke = "#EF4444";
      if (healthStatus) { healthStatus.innerText = "Critical Attention"; healthStatus.style.color = "#EF4444"; }
    }
  }

  // 4. Render Charts
  renderDashboardCharts();

  // 5. Render Urgent & Active Claims list
  renderUrgentClaimsList();

  // 6. Render Recent Activity Timeline
  renderRecentActivityTimeline();

  // 7. Render Sold Product & Sub-Part Warranty KPI + Coverage Bars (count products, report sub-parts separately)
  const warrantyGroups = collectSoldWarrantyGroups();
  let greenW = 0, yellowW = 0, redW = 0;
  let subTotal = 0, subYellow = 0, subRed = 0;
  warrantyGroups.forEach(g => {
    const primaryInfo = g.mainInfo || (g.subParts[0] ? g.subParts[0].info : null);
    if (primaryInfo) {
      if (primaryInfo.color === "green") greenW++;
      else if (primaryInfo.color === "yellow") yellowW++;
      else if (primaryInfo.color === "red") redW++;
    }
    (g.subParts || []).forEach(sp => {
      subTotal++;
      if (sp.info && sp.info.color === "red") subRed++;
      else if (sp.info && sp.info.color === "yellow") subYellow++;
    });
  });
  animateCountUp("metric-active-warranties", greenW + yellowW);
  const wSumEl = document.getElementById("metric-warranties-summary");
  if (wSumEl) {
    let subPartTag = "";
    if (subTotal > 0) {
      if (subRed > 0) subPartTag = ` • <span style="color:#EF4444;font-weight:700;">${subRed} Part Expired</span>`;
      else if (subYellow > 0) subPartTag = ` • <span style="color:#D97706;font-weight:700;">${subYellow} Part ≤30d</span>`;
      else subPartTag = ` • <span style="color:var(--text-muted);font-weight:600;">+${subTotal} Sub-Part${subTotal === 1 ? "" : "s"}</span>`;
    }
    wSumEl.innerHTML = `<span style="color:#10B981;font-weight:700;">${greenW} Active</span> • <span style="color:#D97706;font-weight:700;">${yellowW} ≤30d</span> • <span style="color:#EF4444;font-weight:700;">${redW} Expired</span>${subPartTag}`;
  }
  renderDashboardWarrantyMonitor();

  // 8. Render Today's & Total Sales Revenue cards on Dashboard
  const dashRev = computeSalesRevenueSummary(state.sales || [], state.sales || []);
  const dashTodayVal = document.getElementById("dashboard-metric-today-revenue");
  const dashTodayMeta = document.getElementById("dashboard-metric-today-meta");
  const dashTotalVal = document.getElementById("dashboard-metric-total-revenue");
  const dashTotalMeta = document.getElementById("dashboard-metric-total-meta");
  if (dashTodayVal) dashTodayVal.innerText = formatLkr(dashRev.todayRevenue);
  if (dashTodayMeta) dashTodayMeta.innerText = `${dashRev.todayLocalIso} • ${dashRev.todayInvoiceCount} invoice${dashRev.todayInvoiceCount === 1 ? "" : "s"} today`;
  if (dashTotalVal) dashTotalVal.innerText = formatLkr(dashRev.totalRevenue);
  if (dashTotalMeta) dashTotalMeta.innerText = `Cumulative billed total (${dashRev.invoiceCount} invoice${dashRev.invoiceCount === 1 ? "" : "s"})`;
}

function dismissActionAlert() {
  const banner = document.getElementById("action-alert-banner");
  if (banner) banner.style.display = "none";
}

function renderDashboardCharts() {
  const isDark = state.theme === "dark";
  const textColor = isDark ? "#94A3B8" : "#64748B";
  const gridColor = isDark ? "rgba(255, 255, 255, 0.08)" : "#E2E8F0";

  // Chart 1: Claims by Status (Doughnut)
  const claimCtx = document.getElementById("chart-claim-status");
  if (claimCtx && typeof Chart !== "undefined") {
    let pending = 0, processing = 0, completed = 0, overdue = 0, other = 0;
    (state.claims || []).forEach(c => {
      if (c.is_overdue) {
        overdue++;
      } else {
        const s = (c.Claim_Status || "").toLowerCase();
        if (s === "pending") pending++;
        else if (s === "in progress" || s === "processing") processing++;
        else if (s === "complete" || s === "completed") completed++;
        else other++;
      }
    });

    if (state.charts.claimStatus) {
      state.charts.claimStatus.destroy();
    }

    state.charts.claimStatus = new Chart(claimCtx, {
      type: "doughnut",
      data: {
        labels: ["Pending", "In Progress", "Complete", "Overdue (>14d)", "Other"],
        datasets: [{
          data: [pending, processing, completed, overdue, other],
          backgroundColor: ["#F68900", "#5C656E", "#10B981", "#EF4444", "#47607D"],
          borderWidth: 2,
          borderColor: isDark ? "#111827" : "#FFFFFF"
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: textColor, boxWidth: 12, font: { family: "Inter", size: 12 } }
          }
        },
        cutout: "68%"
      }
    });
  }

  // Chart 2: Machines by Category & Licenses (Bar)
  const macCtx = document.getElementById("chart-machines-category");
  if (macCtx && typeof Chart !== "undefined") {
    const categoryCounts = {};
    (state.machines || []).forEach(m => {
      const cat = m.Category || "Other";
      categoryCounts[cat] = (categoryCounts[cat] || 0) + 1;
    });

    const labels = Object.keys(categoryCounts);
    const data = labels.map(k => categoryCounts[k]);

    if (state.charts.machinesCategory) {
      state.charts.machinesCategory.destroy();
    }

    state.charts.machinesCategory = new Chart(macCtx, {
      type: "bar",
      data: {
        labels: labels.length > 0 ? labels : ["No Machines"],
        datasets: [{
          label: "Registered Machines",
          data: data.length > 0 ? data : [0],
          backgroundColor: "#F68900",
          borderRadius: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { ticks: { color: textColor, font: { family: "Inter", size: 11 } }, grid: { display: false } },
          y: { ticks: { color: textColor, stepSize: 1, font: { family: "Inter", size: 11 } }, grid: { color: gridColor } }
        },
        plugins: {
          legend: { display: false }
        }
      }
    });
  }
}

function renderUrgentClaimsList() {
  const container = document.getElementById("urgent-claims-list");
  if (!container) return;

  const claims = state.claims || [];
  // Filter active claims (not complete)
  const active = claims.filter(c => {
    const st = (c.Claim_Status || "").toLowerCase();
    return st !== "complete" && st !== "completed";
  });

  if (active.length === 0) {
    container.innerHTML = `
      <div style="padding: 24px; text-align: center; color: var(--text-muted); font-size: 13.5px;">
        <svg width="36" height="36" fill="none" stroke="#10B981" viewBox="0 0 24 24" style="margin: 0 auto 8px auto; display: block;">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
        </svg>
        All warranty claims are resolved! No active or overdue claims.
      </div>`;
    return;
  }

  // Sort: Overdue first, then by days remaining ascending
  active.sort((a, b) => {
    if (a.is_overdue && !b.is_overdue) return -1;
    if (!a.is_overdue && b.is_overdue) return 1;
    return (a.days_remaining || 0) - (b.days_remaining || 0);
  });

  const listItems = active.slice(0, 6).map(c => {
    let slaBadge = "";
    if (c.is_overdue) {
      slaBadge = `<span class="badge-overdue">⚠️ Overdue by ${c.days_overdue || Math.abs(c.days_remaining)}d</span>`;
    } else if (c.is_due_soon) {
      slaBadge = `<span class="badge-due-soon">⏱️ ${c.days_remaining}d left</span>`;
    } else {
      slaBadge = `<span class="badge-pending">${c.days_remaining}d left</span>`;
    }

    const trackingText = c.Courier_Tracking_ID || c.Courier_Details || "";
    const courierInfo = trackingText ? ` • Tracking: ${escapeHtml(trackingText)}` : "";

    return `
      <div class="expiring-item ${c.is_overdue ? 'row-overdue' : ''}" style="cursor: pointer; padding: 12px 14px; border-radius: 8px; margin-bottom: 8px;" onclick="openClaimDetailsModal('${escapeHtml(c.Claim_ID)}')">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
          <div>
            <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
              <span style="font-weight: 700; font-size: 13px; color: var(--primary);">${escapeHtml(c.Claim_ID)}</span>
              ${c.Bill_Number ? `<span style="font-size: 11px; padding: 1px 6px; border-radius: 4px; background: var(--bg-card-subtle); color: var(--text-secondary);">Bill #${escapeHtml(c.Bill_Number)}</span>` : ""}
              <span style="font-weight: 600; font-size: 13.5px; color: var(--text-primary);">${escapeHtml(c.Customer_Name)}</span>
              ${slaBadge}
            </div>
            <div style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">
              ${escapeHtml(c.Machine_Name)} (S/N: ${escapeHtml(c.Serial_Number)})${courierInfo}
            </div>
          </div>
          <div style="text-align: right; white-space: nowrap;">
            <div style="font-size: 11.5px; color: var(--text-muted);">Item in Date: ${escapeHtml(c.Claim_Date || '')}</div>
            <div style="font-size: 11px; font-weight: 600; color: ${c.is_overdue ? 'var(--danger)' : 'var(--text-muted)'}; margin-top: 2px;">
              Deadline: ${escapeHtml(c.Deadline_Date || '')}
            </div>
          </div>
        </div>
      </div>`;
  }).join("");

  container.innerHTML = listItems;
}

function renderRecentActivityTimeline() {
  const container = document.getElementById("activity-timeline");
  if (!container) return;

  const logs = state.activityLogs && state.activityLogs.length > 0 ? state.activityLogs : [];
  const notifs = state.notifications || [];

  if (logs.length > 0) {
    container.innerHTML = logs.slice(0, 6).map(log => {
      const ts = (log.Timestamp || "").replace("T", " ").substring(0, 19);
      return `
        <div class="timeline-item" style="display: flex; gap: 12px; margin-bottom: 14px; align-items: flex-start;">
          <span class="timeline-dot" style="width: 8px; height: 8px; border-radius: 50%; background: var(--primary); margin-top: 6px; flex-shrink: 0;"></span>
          <div>
            <div style="font-size: 13px; font-weight: 600; color: var(--text-primary);">${escapeHtml(log.Action || 'Activity')}: ${escapeHtml(log.Device_ID || '')}</div>
            <div style="font-size: 12px; color: var(--text-secondary); margin-top: 2px;">${escapeHtml(log.Details || '')}</div>
            <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">${escapeHtml(ts)} • ${escapeHtml(log.User_Email || '')}</div>
          </div>
        </div>`;
    }).join("");
    return;
  }

  if (notifs.length === 0) {
    container.innerHTML = `<div style="padding: 20px; text-align: center; color: var(--text-muted); font-size: 13px;">No recent system activity recorded.</div>`;
    return;
  }

  const items = notifs.slice(0, 6).map(n => {
    return `
      <div class="timeline-item" style="display: flex; gap: 12px; margin-bottom: 14px; align-items: flex-start;">
        <span class="timeline-dot" style="width: 8px; height: 8px; border-radius: 50%; background: var(--primary); margin-top: 6px; flex-shrink: 0;"></span>
        <div>
          <div style="font-size: 13px; font-weight: 600; color: var(--text-primary);">${escapeHtml(n.Message || n.Action || 'System Alert')}</div>
          <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 2px;">
            ${escapeHtml(n.Created_At || n.Date || '')} • Device/Claim: ${escapeHtml(n.Device_ID || 'General')}
          </div>
        </div>
      </div>`;
  }).join("");

  container.innerHTML = items;
}

// =========================================================================
// TAB 2 & 2B: SHARED SERVICE TICKET TABLE (WARRANTY CLAIMS & REPAIRS)
// =========================================================================

const TICKET_CONFIG = {
  claims: {
    permModule: "claims",
    stateKey: "claims",
    filtersKey: "claimsFilters",
    tbodyId: "claims-table-body",
    countId: "claims-count-label",
    searchInputId: "claim-filter-search",
    startDateId: "claim-filter-start-date",
    endDateId: "claim-filter-end-date",
    quickFilterClass: ".claim-quick-filter",
    quickFilterAttr: "data-claim-status",
    idField: "Claim_ID",
    origIdField: "Original_Claim_ID",
    dateField: "Claim_Date",
    statusField: "Claim_Status",
    idLabel: "Warranty Claim ID",
    entityWord: "Claim",
    entityWordLower: "warranty claim",
    emptyMsg: "No warranty claims found matching your filter criteria.",
    modalId: "claim-modal",
    modalTitleId: "claim-modal-title",
    detailsModalId: "claim-details-modal",
    detailsBodyId: "claim-details-body",
    detailsEditBtnId: "btn-edit-from-claim-details",
    isEditId: "form-claim-is-edit",
    origIdInputId: "form-claim-orig-id",
    refIdInputId: "form-claim-ref-id",
    idInputId: "form-claim-id",
    billInputId: "form-claim-bill-number",
    billPreviewId: "claim-bill-lookup-preview",
    custNameId: "form-claim-customer-name",
    custContactId: "form-claim-customer-contact",
    machineNameId: "form-claim-machine-name",
    serialInputId: "form-claim-serial-number",
    serialsDatalistId: "claim-serials-datalist",
    serialPreviewId: "claim-serial-lookup-preview",
    dateInputId: "form-claim-date",
    deadlineInputId: "form-claim-deadline",
    trackingInputId: "form-claim-courier-tracking",
    sendDateInputId: "form-claim-courier-send-date",
    courierCbId: "form-claim-courier-complete",
    handoverCbId: "form-claim-handover-complete",
    handoverDateId: "form-claim-handover-date",
    statusSelectId: "form-claim-status",
    completeOptId: "opt-claim-status-complete",
    ruleHintId: "claim-status-rule-hint",
    issueInputId: "form-claim-issue",
    remarksInputId: "form-claim-remarks",
    addAction: "add_claim",
    updateAction: "update_claim",
    deleteAction: "delete_claim",
    createTitle: "Create Warranty Claim",
    editPrefix: "Edit Warranty Claim",
    openDetailsFn: "openClaimDetailsModal",
    openEditFn: "openEditClaimModal",
    deleteFn: "deleteClaim",
    selectSaleItemFn: "selectSaleItemForClaim",
    lookupBillFn: (s) => lookupBillForClaim(s),
    lookupSerialFn: (s) => lookupSerialForClaim(s),
    syncStatusFn: () => syncClaimCompletionStatus(),
    recalcDeadlineFn: () => recalculateClaimDeadline(),
    closeModalFn: () => closeClaimModal(),
    closeDetailsFn: () => closeClaimDetailsModal(),
  },
  repairs: {
    permModule: "repairs",
    stateKey: "repairs",
    filtersKey: "repairsFilters",
    tbodyId: "repairs-table-body",
    countId: "repairs-count-label",
    searchInputId: "repair-filter-search",
    startDateId: "repair-filter-start-date",
    endDateId: "repair-filter-end-date",
    quickFilterClass: ".repair-quick-filter",
    quickFilterAttr: "data-repair-status",
    idField: "Job_Number",
    origIdField: "Original_Job_Number",
    dateField: "Repair_Date",
    statusField: "Repair_Status",
    idLabel: "Job Number",
    entityWord: "Repair",
    entityWordLower: "repair job",
    emptyMsg: "No repair jobs found matching your filter criteria.",
    modalId: "repair-modal",
    modalTitleId: "repair-modal-title",
    detailsModalId: "repair-details-modal",
    detailsBodyId: "repair-details-body",
    detailsEditBtnId: "btn-edit-from-repair-details",
    isEditId: "form-repair-is-edit",
    origIdInputId: "form-repair-orig-id",
    refIdInputId: "form-repair-ref-id",
    idInputId: "form-repair-id",
    billInputId: "form-repair-bill-number",
    billPreviewId: "repair-bill-lookup-preview",
    custNameId: "form-repair-customer-name",
    custContactId: "form-repair-customer-contact",
    machineNameId: "form-repair-machine-name",
    serialInputId: "form-repair-serial-number",
    serialsDatalistId: "repair-serials-datalist",
    serialPreviewId: "repair-serial-lookup-preview",
    dateInputId: "form-repair-date",
    deadlineInputId: "form-repair-deadline",
    trackingInputId: "form-repair-courier-tracking",
    sendDateInputId: "form-repair-courier-send-date",
    courierCbId: "form-repair-courier-complete",
    handoverCbId: "form-repair-handover-complete",
    handoverDateId: "form-repair-handover-date",
    statusSelectId: "form-repair-status",
    completeOptId: "opt-repair-status-complete",
    ruleHintId: "repair-status-rule-hint",
    issueInputId: "form-repair-issue",
    remarksInputId: "form-repair-remarks",
    addAction: "add_repair",
    updateAction: "update_repair",
    deleteAction: "delete_repair",
    createTitle: "Create Repair Job",
    editPrefix: "Edit Repair Job",
    openDetailsFn: "openRepairDetailsModal",
    openEditFn: "openEditRepairModal",
    deleteFn: "deleteRepair",
    selectSaleItemFn: "selectSaleItemForRepair",
    lookupBillFn: (s) => lookupBillForRepair(s),
    lookupSerialFn: (s) => lookupSerialForRepair(s),
    syncStatusFn: () => syncRepairCompletionStatus(),
    recalcDeadlineFn: () => recalculateRepairDeadline(),
    closeModalFn: () => closeRepairModal(),
    closeDetailsFn: () => closeRepairDetailsModal(),
  }
};

function filterTicketRecords(recordsInput, idField, dateField, statusField, statusFilter, startDate, endDate, searchQuery) {
  let rows = [...(recordsInput || [])];

  if (statusFilter && statusFilter !== "all") {
    const sf = statusFilter.toLowerCase();
    if (sf === "overdue") {
      rows = rows.filter(r => r.is_overdue);
    } else if (sf === "due_soon") {
      rows = rows.filter(r => r.is_due_soon);
    } else if (sf === "complete" || sf === "completed") {
      rows = rows.filter(r => ["complete", "completed"].includes((r[statusField] || "").toLowerCase()));
    } else if (sf === "in progress" || sf === "processing") {
      rows = rows.filter(r => ["in progress", "processing"].includes((r[statusField] || "").toLowerCase()));
    } else {
      rows = rows.filter(r => (r[statusField] || "").toLowerCase() === sf);
    }
  }

  if (startDate) {
    rows = rows.filter(r => r[dateField] && r[dateField] >= startDate);
  }
  if (endDate) {
    rows = rows.filter(r => r[dateField] && r[dateField] <= endDate);
  }

  const query = (searchQuery || "").toLowerCase().trim();
  if (query) {
    rows = rows.filter(r =>
      (r[idField] || "").toLowerCase().includes(query) ||
      (r.Bill_Number || "").toLowerCase().includes(query) ||
      (r.Customer_Name || "").toLowerCase().includes(query) ||
      (r.Customer_Contact || "").toLowerCase().includes(query) ||
      (r.Machine_Name || "").toLowerCase().includes(query) ||
      (r.Serial_Number || "").toLowerCase().includes(query) ||
      (r.Courier_Tracking_ID || "").toLowerCase().includes(query) ||
      (r.Courier_Details || "").toLowerCase().includes(query) ||
      (r.Issue || "").toLowerCase().includes(query) ||
      (r.Remarks || "").toLowerCase().includes(query)
    );
  }
  return rows;
}

function filterClaimsData(claimsInput, statusFilter, startDate, endDate, searchQuery) {
  return filterTicketRecords(claimsInput, "Claim_ID", "Claim_Date", "Claim_Status", statusFilter, startDate, endDate, searchQuery);
}

function filterRepairsData(repairsInput, statusFilter, startDate, endDate, searchQuery) {
  return filterTicketRecords(repairsInput, "Job_Number", "Repair_Date", "Repair_Status", statusFilter, startDate, endDate, searchQuery);
}

function renderTicketTable(mode) {
  const cfg = TICKET_CONFIG[mode];
  const tbody = document.getElementById(cfg.tbodyId);
  const countLabel = document.getElementById(cfg.countId);
  if (!tbody) return;

  const f = state[cfg.filtersKey];
  const rows = filterTicketRecords(state[cfg.stateKey], cfg.idField, cfg.dateField, cfg.statusField, f.status, f.startDate, f.endDate, f.search);
  if (countLabel) countLabel.innerText = rows.length;

  if (rows.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px;">
          ${cfg.emptyMsg}
        </td>
      </tr>`;
    notifyFrameHeight();
    return;
  }

  tbody.innerHTML = rows.map(c => {
    const recId = c[cfg.idField] || "";
    const statusText = c[cfg.statusField] || "Pending";
    const s = statusText.toLowerCase();
    const isCompleted = s === "complete" || s === "completed";

    let slaCell = "";
    if (isCompleted) {
      slaCell = `<span class="badge-completed">✓ Complete</span><div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">${escapeHtml(c.Handover_Date || c.Completed_Date || '')}</div>`;
    } else if (c.is_overdue) {
      slaCell = `<span class="badge-overdue">⚠️ Overdue ${c.days_overdue || Math.abs(c.days_remaining)}d</span>
                 <div style="font-size: 11px; color: var(--danger); font-weight: 600; margin-top: 2px;">Due: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    } else if (c.is_due_soon) {
      slaCell = `<span class="badge-due-soon">⏱️ ${c.days_remaining}d left</span>
                 <div style="font-size: 11px; color: var(--warning); margin-top: 2px;">Due: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    } else {
      slaCell = `<span style="font-weight: 600; font-size: 12.5px;">${c.days_remaining}d left</span>
                 <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Due: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    }

    let statusBadge = "";
    if (s === "pending") statusBadge = `<span class="badge-pending">Pending</span>`;
    else if (s === "in progress" || s === "processing") statusBadge = `<span class="badge-processing">In Progress</span>`;
    else if (isCompleted) statusBadge = `<span class="badge-completed">Complete</span>`;
    else if (s === "rejected") statusBadge = `<span class="badge-overdue">Rejected</span>`;
    else statusBadge = `<span class="badge-pending">${escapeHtml(statusText)}</span>`;

    const trId = c.Courier_Tracking_ID || c.Courier_Details || "";
    const sendDate = c.Courier_Send_Date || "";
    const courierDone = !!c.courier_complete;
    const handoverDone = !!c.handover_complete;

    const courierSummaryHtml = `
      <div style="font-size: 12px; line-height: 1.4;">
        <div>${trId ? `<strong>Track:</strong> ${escapeHtml(trId)}` : '<span style="color: var(--text-muted);">No Tracking ID</span>'}${sendDate ? ` (${escapeHtml(sendDate)})` : ''}</div>
        <div style="display: flex; gap: 6px; margin-top: 3px; flex-wrap: wrap;">
          <span style="font-size: 10.5px; padding: 1px 6px; border-radius: 4px; background: ${courierDone ? 'rgba(16,185,129,0.14)' : 'var(--bg-card-subtle)'}; color: ${courierDone ? '#059669' : 'var(--text-muted)'}; font-weight: 600;">
            ${courierDone ? '✓ Courier' : '○ Courier'}
          </span>
          <span style="font-size: 10.5px; padding: 1px 6px; border-radius: 4px; background: ${handoverDone ? 'rgba(16,185,129,0.14)' : 'var(--bg-card-subtle)'}; color: ${handoverDone ? '#059669' : 'var(--text-muted)'}; font-weight: 600;">
            ${handoverDone ? '✓ Hand Over' : '○ Hand Over'}
          </span>
        </div>
      </div>`;

    return `
      <tr class="${c.is_overdue && !isCompleted ? 'row-overdue' : ''}">
        <td>
          <div style="font-weight: 700; color: var(--primary); font-family: monospace; font-size: 13px;">${escapeHtml(recId)}</div>
          ${c.Bill_Number ? `<div style="font-size: 11.5px; color: var(--text-muted); margin-top: 2px;">Bill #${escapeHtml(c.Bill_Number)}</div>` : ''}
        </td>
        <td>
          <div style="font-weight: 600; color: var(--text-primary);">${escapeHtml(c.Customer_Name)}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(c.Customer_Contact)}</div>
        </td>
        <td>
          <div style="font-weight: 500; color: var(--text-primary);">${escapeHtml(c.Machine_Name)}</div>
          <div style="font-size: 11.5px; font-family: monospace; color: var(--text-muted);">S/N: ${escapeHtml(c.Serial_Number)}</div>
        </td>
        <td style="white-space: nowrap; font-size: 13px;">
          ${escapeHtml(c[cfg.dateField] || '—')}
        </td>
        <td>${slaCell}</td>
        <td style="max-width: 220px;">${courierSummaryHtml}</td>
        <td>${statusBadge}</td>
        <td style="text-align: right; white-space: nowrap;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="${cfg.openDetailsFn}('${escapeHtml(recId)}')">View</button>
            ${hasPermission(cfg.permModule, "edit") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="${cfg.openEditFn}('${escapeHtml(recId)}')">Edit</button>` : ''}
            ${hasPermission(cfg.permModule, "delete") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px; color: var(--danger);" onclick="${cfg.deleteFn}('${escapeHtml(recId)}')">Delete</button>` : ''}
          </div>
        </td>
      </tr>`;
  }).join("");

  notifyFrameHeight();
}

function onClaimSearchInput() {
  const searchEl = document.getElementById("claim-filter-search");
  state.claimsFilters.search = searchEl ? searchEl.value : "";
  renderClaimsTable();
}

function onRepairSearchInput() {
  const searchEl = document.getElementById("repair-filter-search");
  state.repairsFilters.search = searchEl ? searchEl.value : "";
  renderRepairsTable();
}

function renderClaimsTable() {
  renderTicketTable("claims");
}

function renderRepairsTable() {
  renderTicketTable("repairs");
}

function applyTicketDateFilter(mode) {
  const cfg = TICKET_CONFIG[mode];
  const startEl = document.getElementById(cfg.startDateId);
  const endEl = document.getElementById(cfg.endDateId);
  state[cfg.filtersKey].startDate = startEl ? startEl.value : "";
  state[cfg.filtersKey].endDate = endEl ? endEl.value : "";
  renderTicketTable(mode);
}

function resetTicketDateFilter(mode) {
  const cfg = TICKET_CONFIG[mode];
  const startEl = document.getElementById(cfg.startDateId);
  const endEl = document.getElementById(cfg.endDateId);
  const searchEl = document.getElementById(cfg.searchInputId);
  if (startEl) startEl.value = "";
  if (endEl) endEl.value = "";
  if (searchEl) searchEl.value = "";
  state[cfg.filtersKey].startDate = "";
  state[cfg.filtersKey].endDate = "";
  state[cfg.filtersKey].search = "";
  renderTicketTable(mode);
}

function setTicketFilterStatus(mode, status) {
  const cfg = TICKET_CONFIG[mode];
  state[cfg.filtersKey].status = status;
  document.querySelectorAll(cfg.quickFilterClass).forEach(btn => {
    if (btn.getAttribute(cfg.quickFilterAttr) === status) btn.classList.add("active");
    else btn.classList.remove("active");
  });
  renderTicketTable(mode);
}

function applyClaimsDateFilter() { applyTicketDateFilter("claims"); }
function resetClaimsDateFilter() { resetTicketDateFilter("claims"); }
function setClaimsFilterStatus(status) { setTicketFilterStatus("claims", status); }
function applyRepairsDateFilter() { applyTicketDateFilter("repairs"); }
function resetRepairsDateFilter() { resetTicketDateFilter("repairs"); }
function setRepairsFilterStatus(status) { setTicketFilterStatus("repairs", status); }

// =========================================================================
// TAB 3: MACHINES & SOFTWARE LICENSE KEYS MANAGEMENT
// =========================================================================

function formatLkr(amount) {
  const num = Number(amount) || 0;
  return `LKR ${num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function filterMachinesData(machinesInput, catFilter, licFilter, startDate, endDate, searchQuery) {
  let machines = [...(machinesInput || [])];

  if (catFilter && catFilter !== "all") {
    machines = machines.filter(m => (m.Category || "").toLowerCase() === catFilter.toLowerCase());
  }

  if (licFilter === "both") {
    machines = machines.filter(m => m.Windows_Key && m.Windows_Key.trim() && m.Office_Key && m.Office_Key.trim());
  } else if (licFilter === "windows") {
    machines = machines.filter(m => m.Windows_Key && m.Windows_Key.trim());
  } else if (licFilter === "office") {
    machines = machines.filter(m => m.Office_Key && m.Office_Key.trim());
  } else if (licFilter === "none") {
    machines = machines.filter(m => (!m.Windows_Key || !m.Windows_Key.trim()) && (!m.Office_Key || !m.Office_Key.trim()));
  }

  if (startDate) {
    machines = machines.filter(m => m.Purchase_Date && m.Purchase_Date >= startDate);
  }
  if (endDate) {
    machines = machines.filter(m => m.Purchase_Date && m.Purchase_Date <= endDate);
  }

  const query = (searchQuery || "").toLowerCase().trim();
  if (query) {
    machines = machines.filter(m =>
      (m.Machine_ID || "").toLowerCase().includes(query) ||
      (m.Bill_Number || "").toLowerCase().includes(query) ||
      (m.Machine_Name || "").toLowerCase().includes(query) ||
      (m.Serial_Number || "").toLowerCase().includes(query) ||
      (m.Customer_Location || "").toLowerCase().includes(query) ||
      (m.Windows_Key || "").toLowerCase().includes(query) ||
      (m.Office_Key || "").toLowerCase().includes(query) ||
      (m.Notes || "").toLowerCase().includes(query)
    );
  }
  return machines;
}

function renderMachinesTable() {
  const tbody = document.getElementById("machines-table-body");
  const countLabel = document.getElementById("machines-count-label");
  if (!tbody) return;

  const licFilter = document.getElementById("machine-filter-license")?.value || "all";

  const machines = filterMachinesData(
    state.machines,
    "all",
    licFilter,
    "",
    "",
    state.machinesFilters.search
  );

  if (countLabel) countLabel.innerText = machines.length;

  if (machines.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" style="text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px;">
          No machines found matching your filter criteria.
        </td>
      </tr>`;
    notifyFrameHeight();
    return;
  }

  const rowsHtml = machines.map(m => {
    const winKeyDisplay = m.Windows_Key && m.Windows_Key.trim()
      ? `<span class="license-key-tag" id="key-win-${escapeHtml(m.Machine_ID)}">
           <span class="key-text">${maskKey(m.Windows_Key)}</span>
           <button type="button" class="btn-copy-key" onclick="copyLicenseKey('${escapeHtml(m.Windows_Key)}', this)" title="Copy Windows Key">
             <svg width="13" height="13" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
           </button>
         </span>`
      : `<span style="color: var(--text-muted); font-size: 13px;">—</span>`;

    const offKeyDisplay = m.Office_Key && m.Office_Key.trim()
      ? `<span class="license-key-tag" id="key-off-${escapeHtml(m.Machine_ID)}">
           <span class="key-text">${maskKey(m.Office_Key)}</span>
           <button type="button" class="btn-copy-key" onclick="copyLicenseKey('${escapeHtml(m.Office_Key)}', this)" title="Copy Office Key">
             <svg width="13" height="13" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
           </button>
         </span>`
      : `<span style="color: var(--text-muted); font-size: 13px;">—</span>`;

    const hasWin = !!(m.Windows_Key && m.Windows_Key.trim());
    const hasOff = !!(m.Office_Key && m.Office_Key.trim());
    const licBadge = hasWin && hasOff
      ? `<span class="badge-completed">Win &amp; Office</span>`
      : (hasWin ? `<span class="badge-pending">Windows Only</span>` : (hasOff ? `<span class="badge-due-soon">Office Only</span>` : `<span style="color: var(--text-muted); font-size: 12px;">No Keys</span>`));

    return `
      <tr>
        <td>
          <div style="font-weight: 700; color: var(--primary); font-family: monospace; font-size: 13px;">${escapeHtml(m.Machine_ID)}</div>
          ${m.Bill_Number ? `<div style="font-size: 11.5px; color: var(--text-muted); margin-top: 2px;">Bill #${escapeHtml(m.Bill_Number)}</div>` : ''}
        </td>
        <td>
          <div style="font-weight: 600; color: var(--text-primary);">${escapeHtml(m.Machine_Name)}</div>
        </td>
        <td style="font-family: monospace; font-size: 13px; font-weight: 600;">
          ${escapeHtml(m.Serial_Number)}
        </td>
        <td>
          ${winKeyDisplay}
        </td>
        <td>
          ${offKeyDisplay}
        </td>
        <td>
          ${licBadge}
        </td>
        <td style="text-align: right; white-space: nowrap;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openMachineDetailsModal('${escapeHtml(m.Machine_ID)}')">View</button>
            ${hasPermission("machines", "edit") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openEditMachineModal('${escapeHtml(m.Machine_ID)}')">Edit</button>` : ''}
            ${hasPermission("machines", "delete") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px; color: var(--danger);" onclick="deleteMachine('${escapeHtml(m.Machine_ID)}')">Delete</button>` : ''}
          </div>
        </td>
      </tr>`;
  }).join("");

  tbody.innerHTML = rowsHtml;
  notifyFrameHeight();
}

function resetMachineDateFilter() {
  const startEl = document.getElementById("machine-filter-start-date");
  const endEl = document.getElementById("machine-filter-end-date");
  if (startEl) startEl.value = "";
  if (endEl) endEl.value = "";
  renderMachinesTable();
}

// License Key Masking & Copy Helper
function maskKey(key) {
  if (!key) return "—";
  const clean = key.trim();
  const parts = clean.split("-");
  if (parts.length >= 2) {
    return "•••••-" + parts.slice(1, -1).map(() => "•••••-").join("") + parts[parts.length - 1];
  }
  if (clean.length > 5) {
    return "•".repeat(clean.length - 5) + clean.substring(clean.length - 5);
  }
  return clean;
}

function copyLicenseKey(keyText, btnEl) {
  if (!keyText) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(keyText).then(() => {
      showToast("License key copied to clipboard!", "info");
    });
  } else {
    const ta = document.createElement("textarea");
    ta.value = keyText;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    showToast("License key copied to clipboard!", "info");
  }
}

// =========================================================================
// TAB 4: SALES & INVOICING (A/R INVOICE BILLING)
// =========================================================================

function isMasterAdmin() {
  const u = state.user || {};
  if (typeof u.is_master_admin === "boolean") return u.is_master_admin;
  const emailLow = String(u.email || "").trim().toLowerCase();
  return emailLow === "admin@equipguard.io" || emailLow === "kmnitofficer@gmail.com";
}

function isCurrentUserAdmin() {
  const u = state.user || {};
  if (isMasterAdmin() || u.is_admin_role === true) return true;
  if (String(u.role_level || "").trim().toLowerCase() === "admin") return true;
  const roleLow = String(u.role || "").trim().toLowerCase();
  const profLow = String(u.profile_name || "").trim().toLowerCase();
  const emailLow = String(u.email || "").trim().toLowerCase();
  return roleLow === "administrator" || profLow === "admin" || emailLow.includes("admin") || emailLow.includes("officer");
}

function hasPermission(module, action) {
  if (isMasterAdmin()) return true;
  const u = state.user || {};
  if (u.is_active === false) return false;
  const perms = u.permissions;
  if (perms && perms[module] && typeof perms[module][action] === "boolean") {
    return perms[module][action];
  }
  if (isCurrentUserAdmin()) return true;
  if (action === "delete") return false;
  return true;
}

function applyPermissionsToUI() {
  const master = isMasterAdmin();
  const masterNav = document.getElementById("nav-master-section");
  if (masterNav) masterNav.style.display = master ? "block" : "none";

  const recycleBadge = document.getElementById("sidebar-recycle-badge");
  if (recycleBadge) {
    const cnt = (state.recycleBin || []).length;
    recycleBadge.style.display = master && cnt > 0 ? "inline-flex" : "none";
    recycleBadge.innerText = cnt;
  }

  const navClaims = document.querySelector('.nav-item[data-tab="claims"]');
  const navRepairs = document.querySelector('.nav-item[data-tab="repairs"]');
  const navMachines = document.querySelector('.nav-item[data-tab="machines"]');
  const navSales = document.querySelector('.nav-item[data-tab="sales"]');
  const navReports = document.getElementById("nav-item-reports");
  if (navClaims) navClaims.style.display = hasPermission("claims", "view") ? "" : "none";
  if (navRepairs) navRepairs.style.display = hasPermission("repairs", "view") ? "" : "none";
  if (navMachines) navMachines.style.display = hasPermission("machines", "view") ? "" : "none";
  if (navSales) navSales.style.display = hasPermission("sales", "view") ? "" : "none";
  if (navReports) navReports.style.display = hasPermission("reports", "view") ? "" : "none";

  const hClaimBtn = document.getElementById("btn-header-add-claim");
  const hRepairBtn = document.getElementById("btn-header-add-repair");
  const hMachineBtn = document.getElementById("btn-header-add-machine");
  const hSaleBtn = document.getElementById("btn-header-add-sale");
  if (hClaimBtn) hClaimBtn.style.display = hasPermission("claims", "add") ? "" : "none";
  if (hRepairBtn) hRepairBtn.style.display = hasPermission("repairs", "add") ? "" : "none";
  if (hMachineBtn) hMachineBtn.style.display = hasPermission("machines", "add") ? "" : "none";
  if (hSaleBtn) hSaleBtn.style.display = hasPermission("sales", "add") ? "" : "none";

  const tabClaimAdd = document.querySelector("#tab-claims .page-header .btn-primary");
  const tabRepairAdd = document.querySelector("#tab-repairs .page-header .btn-primary");
  const tabMachineAdd = document.querySelector("#tab-machines .page-header .btn-primary");
  const tabSaleAdd = document.querySelector("#tab-sales .page-header .btn-primary");
  if (tabClaimAdd) tabClaimAdd.style.display = hasPermission("claims", "add") ? "" : "none";
  if (tabRepairAdd) tabRepairAdd.style.display = hasPermission("repairs", "add") ? "" : "none";
  if (tabMachineAdd) tabMachineAdd.style.display = hasPermission("machines", "add") ? "" : "none";
  if (tabSaleAdd) tabSaleAdd.style.display = hasPermission("sales", "add") ? "" : "none";

  const dashRevRow = document.getElementById("dashboard-revenue-row");
  if (dashRevRow) dashRevRow.style.display = hasPermission("sales", "view") ? "" : "none";

  const expExcel = document.getElementById("btn-report-export-excel");
  const expPdf = document.getElementById("btn-report-export-pdf");
  const allowExport = hasPermission("reports", "export");
  if (expExcel) expExcel.style.display = allowExport ? "" : "none";
  if (expPdf) expPdf.style.display = allowExport ? "" : "none";

  const salesGrp = document.getElementById("report-filter-sales-group");
  const repDataset = document.getElementById("report-dataset-select")?.value || "claims";
  if (salesGrp) salesGrp.style.display = (repDataset === "sales" && isCurrentUserAdmin()) ? "block" : "none";
}

function getAllKnownSalesProfiles() {
  const seen = new Map();
  const addName = (raw) => {
    const clean = String(raw || "").trim();
    if (!clean) return;
    const key = clean.toLowerCase();
    if (!seen.has(key)) seen.set(key, clean);
  };
  (state.salesProfiles || ["Admin", "Yohan", "Imasha"]).forEach(addName);
  const cu = state.user || {};
  if (cu.profile_name) addName(cu.profile_name);
  else if (cu.display_name && !String(cu.display_name).toLowerCase().includes("master admin")) addName(cu.display_name);
  (state.sales || []).forEach(s => addName(s.Sales_Person));
  return Array.from(seen.values());
}

function populateSalesProfileDropdowns() {
  const profiles = getAllKnownSalesProfiles();
  const profileOptions = profiles.map(p => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join("");

  const formSelect = document.getElementById("form-sale-person");
  if (formSelect) {
    const prev = formSelect.value;
    formSelect.innerHTML = profileOptions;
    if (prev && profiles.some(p => p.toLowerCase() === prev.toLowerCase())) {
      formSelect.value = profiles.find(p => p.toLowerCase() === prev.toLowerCase());
    }
  }

  ["sales-filter-user", "report-filter-sales-user", "dashboard-warranty-profile"].forEach(selId => {
    const sel = document.getElementById(selId);
    if (!sel) return;
    const prev = sel.value || "all";
    sel.innerHTML = `<option value="all">All Profiles</option>${profileOptions}`;
    const match = profiles.find(p => p.toLowerCase() === prev.toLowerCase());
    sel.value = match || "all";
  });
}

function getCurrentUserSalesProfile() {
  const u = state.user || {};
  const prof = String(u.profile_name || "").trim();
  if (prof) return prof;
  if (isMasterAdmin()) return "Admin";
  const disp = String(u.display_name || "").trim();
  if (disp && disp.toLowerCase() !== "administrator" && disp.toLowerCase() !== "master admin") {
    return disp.replace(/\s*\(Admin\)\s*$/i, "").trim();
  }
  const emailLow = String(u.email || "").trim().toLowerCase();
  if (emailLow.includes("yohan")) return "Yohan";
  if (emailLow.includes("imasha")) return "Imasha";
  if (emailLow.includes("admin") || emailLow.includes("officer") || !emailLow) return "Admin";
  return emailLow.split("@")[0].replace(/[._-]+/g, " ").replace(/\b\w/g, ch => ch.toUpperCase());
}

function formatSalesPersonBadge(person) {
  const p = String(person || "Admin").trim() || "Admin";
  const low = p.toLowerCase();
  let style = "background: rgba(37, 99, 235, 0.12); color: #2563EB;";
  if (low === "yohan") style = "background: rgba(16, 185, 129, 0.14); color: #059669;";
  else if (low === "imasha") style = "background: rgba(139, 92, 246, 0.14); color: #7C3AED;";
  else if (low !== "admin") {
    const palette = [
      "background: rgba(246, 137, 0, 0.14); color: #D97706;",
      "background: rgba(14, 165, 233, 0.14); color: #0284C7;",
      "background: rgba(236, 72, 153, 0.14); color: #DB2777;",
      "background: rgba(20, 184, 166, 0.14); color: #0D9488;"
    ];
    let hash = 0;
    for (let i = 0; i < low.length; i++) hash = (hash * 31 + low.charCodeAt(i)) >>> 0;
    style = palette[hash % palette.length];
  }
  return `<span style="display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; ${style}">${escapeHtml(p)}</span>`;
}

function filterSalesData(salesInput, startDate, endDate, searchQuery, salesPersonFilter = "all", warrantyFilter = "all") {
  let sales = [...(salesInput || [])];

  if (salesPersonFilter && salesPersonFilter !== "all") {
    const target = salesPersonFilter.toLowerCase();
    sales = sales.filter(s => String(s.Sales_Person || "Admin").trim().toLowerCase() === target);
  }

  if (warrantyFilter && warrantyFilter !== "all") {
    sales = sales.filter(s => {
      const invDate = String(s.Invoice_Date || "").split("T")[0];
      const items = s.items || [];
      if (warrantyFilter === "subparts") {
        return items.some(it => getEffectiveItemWarranty(it).sub_warranties.length > 0);
      }
      return items.some(it => {
        const eff = getEffectiveItemWarranty(it);
        if (eff.warranty_months > 0 && computeSoldWarrantyStatus(invDate, eff.warranty_months).color === warrantyFilter) {
          return true;
        }
        return eff.sub_warranties.some(sub => sub.warranty_months > 0 && computeSoldWarrantyStatus(invDate, sub.warranty_months).color === warrantyFilter);
      });
    });
  }

  if (startDate) {
    sales = sales.filter(s => s.Invoice_Date && s.Invoice_Date >= startDate);
  }
  if (endDate) {
    sales = sales.filter(s => s.Invoice_Date && s.Invoice_Date <= endDate);
  }

  const q = (searchQuery || "").toLowerCase().trim();
  if (q) {
    sales = sales.filter(s =>
      (s.Bill_Number || "").toLowerCase().includes(q) ||
      (s.Customer_Name || "").toLowerCase().includes(q) ||
      (s.Customer_Contact || "").toLowerCase().includes(q) ||
      (s.Sales_Person || "").toLowerCase().includes(q) ||
      (s.Items_Summary || "").toLowerCase().includes(q) ||
      (s.Items_JSON || "").toLowerCase().includes(q)
    );
  }
  return sales;
}

function renderMiniWarrantyBarsForSale(sale) {
  const invDate = String(sale.Invoice_Date || "").split("T")[0];
  const rows = [];
  (sale.items || []).forEach(it => {
    const model = getSaleItemModelLabel(it) || "Item";
    const eff = getEffectiveItemWarranty(it);
    if (eff.warranty_months > 0) {
      const info = computeSoldWarrantyStatus(invDate, eff.warranty_months);
      const colStyle = info.color === "red" ? "#EF4444" : (info.color === "yellow" ? "#D97706" : "#10B981");
      rows.push(`
        <div class="sale-mini-warranty-item">
          <div style="display: flex; justify-content: space-between; gap: 6px;">
            <span style="font-weight: 600; color: var(--text-secondary);">${escapeHtml(model)} (${eff.warranty_months}m)</span>
            <span style="font-weight: 700; color: ${colStyle};">${escapeHtml(info.countdown_text)}</span>
          </div>
          ${renderWarrantyBarHtml(info, false, true)}
        </div>
      `);
    }
    eff.sub_warranties.forEach(sub => {
      const sMo = parseInt(sub.warranty_months || 0, 10) || 0;
      if (sub.part && sMo > 0) {
        const sInfo = computeSoldWarrantyStatus(invDate, sMo);
        const sStyle = sInfo.color === "red" ? "#EF4444" : (sInfo.color === "yellow" ? "#D97706" : "#10B981");
        rows.push(`
          <div class="sale-mini-warranty-item" style="padding-left: 8px; border-left: 2px solid var(--primary);">
            <div style="display: flex; justify-content: space-between; gap: 6px;">
              <span style="color: var(--text-secondary);">↳ ${escapeHtml(sub.part)} (${sMo}m)</span>
              <span style="font-weight: 700; color: ${sStyle};">${escapeHtml(sInfo.countdown_text)}</span>
            </div>
            ${renderWarrantyBarHtml(sInfo, false, true)}
          </div>
        `);
      }
    });
  });
  return rows.length > 0 ? `<div class="sale-mini-warranty-list">${rows.join("")}</div>` : "";
}

function getLocalTodayIso(targetDate = new Date()) {
  const y = targetDate.getFullYear();
  const m = String(targetDate.getMonth() + 1).padStart(2, "0");
  const d = String(targetDate.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function computeSalesRevenueSummary(kpiSource, allSales, userFilter = "all") {
  let totalRevenue = 0;
  let totalUnits = 0;
  (kpiSource || []).forEach(s => {
    totalRevenue += Number(s.Total_Amount) || 0;
    const items = s.items || [];
    if (items.length > 0) {
      items.forEach(it => { totalUnits += Number(it.quantity) || 1; });
    } else {
      totalUnits += Number(s.Item_Count) || 0;
    }
  });

  const todayLocalIso = getLocalTodayIso();
  const todayProfileScope = userFilter !== "all"
    ? (allSales || []).filter(s => String(s.Sales_Person || "Admin").trim().toLowerCase() === userFilter.toLowerCase())
    : (allSales || []);
  let todayRevenue = 0;
  let todayInvoiceCount = 0;
  todayProfileScope.forEach(s => {
    const invDate = String(s.Invoice_Date || "").split("T")[0].trim();
    if (invDate === todayLocalIso) {
      todayRevenue += Number(s.Total_Amount) || 0;
      todayInvoiceCount += 1;
    }
  });

  return {
    todayLocalIso,
    todayRevenue,
    todayInvoiceCount,
    totalRevenue,
    totalUnits,
    invoiceCount: (kpiSource || []).length,
    latestBill: (kpiSource || []).length > 0 ? `#${kpiSource[0].Bill_Number}` : "—"
  };
}

function renderSalesTable() {
  const tbody = document.getElementById("sales-table-body");
  const countLabel = document.getElementById("sales-count-label");
  if (!tbody) return;

  const allSales = state.sales || [];
  const userFilter = document.getElementById("sales-filter-user")?.value || "all";
  const warrantyFilter = document.getElementById("sales-filter-warranty")?.value || "all";
  const searchQ = document.getElementById("sales-filter-search")?.value || "";
  const startD = document.getElementById("sales-filter-start-date")?.value || "";
  const endD = document.getElementById("sales-filter-end-date")?.value || "";

  const sales = filterSalesData(allSales, startD, endD, searchQ, userFilter, warrantyFilter);

  // Update KPIs cleanly for active view (all or user-filtered)
  const kpiSource = userFilter !== "all" || warrantyFilter !== "all" || startD || endD || searchQ ? sales : allSales;
  const revStats = computeSalesRevenueSummary(kpiSource, allSales, userFilter);

  const metricCount = document.getElementById("sales-metric-count");
  const metricTodayRev = document.getElementById("sales-metric-today-revenue");
  const metricTodayMeta = document.getElementById("sales-metric-today-meta");
  const metricRev = document.getElementById("sales-metric-revenue");
  const metricItems = document.getElementById("sales-metric-items");
  const metricLatest = document.getElementById("sales-metric-latest-bill");
  if (metricCount) metricCount.innerText = revStats.invoiceCount;
  if (metricTodayRev) metricTodayRev.innerText = formatLkr(revStats.todayRevenue);
  if (metricTodayMeta) {
    const scopeTag = userFilter !== "all" ? ` • ${userFilter}` : "";
    metricTodayMeta.innerText = `${revStats.todayLocalIso} • ${revStats.todayInvoiceCount} invoice${revStats.todayInvoiceCount === 1 ? "" : "s"} today${scopeTag}`;
  }
  if (metricRev) metricRev.innerText = formatLkr(revStats.totalRevenue);
  if (metricItems) metricItems.innerText = revStats.totalUnits;
  if (metricLatest) metricLatest.innerText = revStats.latestBill;

  if (countLabel) countLabel.innerText = sales.length;

  if (sales.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px;">
          No sales invoices found matching your filter criteria.
        </td>
      </tr>`;
    notifyFrameHeight();
    return;
  }

  tbody.innerHTML = sales.map(s => {
    const items = s.items || [];
    const totalQty = items.reduce((acc, it) => acc + (Number(it.quantity) || 1), 0) || (s.Item_Count || 0);
    return `
      <tr>
        <td style="font-weight: 700; color: var(--primary); font-family: monospace; font-size: 13.5px;">
          #${escapeHtml(s.Bill_Number)}
        </td>
        <td style="white-space: nowrap; font-size: 12.5px;">
          <div>${escapeHtml(s.Invoice_Date || '—')}</div>
          <div style="font-size: 11px; color: var(--text-muted);">${escapeHtml(s.Invoice_Time || '')}</div>
        </td>
        <td style="white-space: nowrap;">
          ${formatSalesPersonBadge(s.Sales_Person || "Admin")}
        </td>
        <td>
          <div style="font-weight: 600; color: var(--text-primary);">${escapeHtml(s.Customer_Name)}</div>
          ${s.Customer_Contact ? `<div style="font-size: 11.5px; color: var(--text-muted);">${escapeHtml(s.Customer_Contact)}</div>` : ''}
        </td>
        <td style="font-size: 12.5px; max-width: 310px; white-space: normal; line-height: 1.4;">
          <div>${escapeHtml(s.Items_Summary || '—')}</div>
          ${renderMiniWarrantyBarsForSale(s)}
        </td>
        <td style="font-weight: 600; text-align: center;">
          ${totalQty}
        </td>
        <td style="font-weight: 700; color: var(--text-primary); white-space: nowrap; font-variant-numeric: tabular-nums;">
          ${formatLkr(s.Total_Amount)}
        </td>
        <td style="text-align: right; white-space: nowrap;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openInvoiceViewerModal('${escapeHtml(s.Bill_Number)}')">Invoice</button>
            ${hasPermission("claims", "add") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="createClaimFromBill('${escapeHtml(s.Bill_Number)}')">+ Claim</button>` : ''}
            ${hasPermission("sales", "edit") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openEditSaleModal('${escapeHtml(s.Bill_Number)}')">Edit</button>` : ''}
            ${hasPermission("sales", "delete") ? `<button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px; color: var(--danger);" onclick="deleteSale('${escapeHtml(s.Bill_Number)}')">Delete</button>` : ''}
          </div>
        </td>
      </tr>`;
  }).join("");

  notifyFrameHeight();
}

function resetSalesFilters() {
  const s = document.getElementById("sales-filter-search");
  const u = document.getElementById("sales-filter-user");
  const wf = document.getElementById("sales-filter-warranty");
  const sd = document.getElementById("sales-filter-start-date");
  const ed = document.getElementById("sales-filter-end-date");
  if (s) s.value = "";
  if (u) u.value = "all";
  if (wf) wf.value = "all";
  if (sd) sd.value = "";
  if (ed) ed.value = "";
  renderSalesTable();
}

function nextBillNumberPreview() {
  let maxNum = 2085;
  (state.sales || []).forEach(s => {
    const m = String(s.Bill_Number || "").match(/(\d+)$/);
    if (m) {
      const n = parseInt(m[1], 10);
      if (n > maxNum) maxNum = n;
    }
  });
  return String(maxNum + 1);
}

function populateCustomersDatalist() {
  const dl = document.getElementById("sale-customers-datalist");
  if (!dl) return;
  const set = new Set();
  (state.sales || []).forEach(s => { if (s.Customer_Name) set.add(s.Customer_Name.trim()); });
  (state.machines || []).forEach(m => { if (m.Customer_Location) set.add(m.Customer_Location.trim()); });
  (state.claims || []).forEach(c => { if (c.Customer_Name) set.add(c.Customer_Name.trim()); });
  dl.innerHTML = Array.from(set).map(name => `<option value="${escapeHtml(name)}">`).join("");
}

function openAddSaleModal() {
  const modal = document.getElementById("sale-modal");
  const title = document.getElementById("sale-modal-title");
  const isEdit = document.getElementById("form-sale-is-edit");
  const origBill = document.getElementById("form-sale-orig-bill");
  const billInput = document.getElementById("form-sale-bill-number");

  if (title) title.innerText = "Create Sales Invoice (A/R Invoice)";
  if (isEdit) isEdit.value = "false";
  if (origBill) origBill.value = "";
  if (billInput) {
    billInput.readOnly = false;
    billInput.value = "";
  }

  const now = new Date();
  document.getElementById("form-sale-date").value = getLocalTodayIso(now);
  let hours = now.getHours();
  const mins = String(now.getMinutes()).padStart(2, "0");
  const ampm = hours >= 12 ? "PM" : "AM";
  hours = hours % 12 || 12;
  document.getElementById("form-sale-time").value = `${hours}:${mins}${ampm}`;

  document.getElementById("form-sale-customer-name").value = "";
  document.getElementById("form-sale-customer-contact").value = "";
  document.getElementById("form-sale-notes").value = "";
  populateSalesProfileDropdowns();
  const spGroup = document.getElementById("sale-person-group");
  const spSelect = document.getElementById("form-sale-person");
  const currentProf = getCurrentUserSalesProfile();
  if (spGroup) spGroup.style.display = isCurrentUserAdmin() ? "" : "none";
  if (spSelect) spSelect.value = currentProf;

  populateCustomersDatalist();

  const tbody = document.getElementById("sale-items-tbody");
  if (tbody) tbody.innerHTML = "";
  addSaleItemRow();
  recalculateSaleTotals();

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function openEditSaleModal(billNumber) {
  const sale = (state.sales || []).find(s => String(s.Bill_Number) === String(billNumber));
  if (!sale) return;

  const modal = document.getElementById("sale-modal");
  const title = document.getElementById("sale-modal-title");
  const isEdit = document.getElementById("form-sale-is-edit");
  const origBill = document.getElementById("form-sale-orig-bill");
  const billInput = document.getElementById("form-sale-bill-number");

  if (title) title.innerText = `Edit Sales Invoice (#${billNumber})`;
  if (isEdit) isEdit.value = "true";
  if (origBill) origBill.value = sale.Bill_Number || "";
  if (billInput) {
    billInput.readOnly = false;
    billInput.value = sale.Bill_Number || "";
  }
  document.getElementById("form-sale-date").value = sale.Invoice_Date || "";
  document.getElementById("form-sale-time").value = sale.Invoice_Time || "";
  document.getElementById("form-sale-customer-name").value = sale.Customer_Name || "";
  document.getElementById("form-sale-customer-contact").value = sale.Customer_Contact || "";
  document.getElementById("form-sale-notes").value = sale.Notes || "";
  populateSalesProfileDropdowns();
  const spGroup = document.getElementById("sale-person-group");
  const spSelect = document.getElementById("form-sale-person");
  if (spGroup) spGroup.style.display = isCurrentUserAdmin() ? "" : "none";
  if (spSelect) spSelect.value = sale.Sales_Person || getCurrentUserSalesProfile();

  populateCustomersDatalist();

  const tbody = document.getElementById("sale-items-tbody");
  if (tbody) tbody.innerHTML = "";
  const items = sale.items || [];
  if (items.length === 0) {
    addSaleItemRow();
  } else {
    items.forEach(it => addSaleItemRow(it));
  }
  recalculateSaleTotals();

  closeInvoiceViewerModal();
  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeSaleModal() {
  const modal = document.getElementById("sale-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

let saleItemRowSeq = 0;

function addSaleItemRow(existingItem = null) {
  const tbody = document.getElementById("sale-items-tbody");
  if (!tbody) return;

  const rowIdx = tbody.querySelectorAll("tr.sale-item-row").length + 1;
  const uid = `sale_row_${++saleItemRowSeq}`;
  const modelVal = existingItem ? getSaleItemModelLabel(existingItem) : "";
  const effWarranty = existingItem ? getEffectiveItemWarranty(existingItem) : { warranty_months: 0, sub_warranties: [] };
  const warrantyVal = effWarranty.warranty_months > 0 ? effWarranty.warranty_months : "";

  const tr = document.createElement("tr");
  tr.className = "sale-item-row";
  tr.dataset.uid = uid;
  tr.innerHTML = `
    <td class="sale-row-num" style="font-weight: 600; text-align: center;">${rowIdx}</td>
    <td><input type="text" autocomplete="off" data-lpignore="true" data-form-type="other" class="form-control sale-item-model" placeholder="e.g. Prolink 1200VA UPS" required value="${escapeHtml(modelVal)}"></td>
    <td><input type="text" autocomplete="off" data-lpignore="true" data-form-type="other" class="form-control sale-item-serial" placeholder="Serial Number" value="${escapeHtml(existingItem ? (existingItem.serial_number || '') : '')}"></td>
    <td><input type="number" autocomplete="off" min="1" step="1" class="form-control sale-item-qty" style="min-width: 58px; text-align: center;" value="${existingItem ? (existingItem.quantity || 1) : 1}" oninput="recalculateSaleTotals()" required></td>
    <td><input type="number" autocomplete="off" min="0" step="0.01" class="form-control sale-item-price" style="min-width: 96px; text-align: right;" value="${existingItem ? (existingItem.price || 0) : 0}" oninput="recalculateSaleTotals()" required></td>
    <td>
      <div style="display: flex; align-items: center; gap: 4px;">
        <input type="number" autocomplete="off" min="0" max="240" step="1" class="form-control sale-item-warranty" style="width: 62px; text-align: center;" placeholder="Mo" title="Warranty Period in Months (e.g. 12, 24)" value="${escapeHtml(String(warrantyVal))}">
        <button type="button" class="btn-secondary" style="padding: 4px 7px; font-size: 11px; white-space: nowrap;" onclick="addSaleSubWarrantyRow('${uid}')" title="Add sub-component warranty (e.g. Battery 12 mo)">+ Part</button>
      </div>
    </td>
    <td class="sale-item-total" style="text-align: right; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap;">LKR 0.00</td>
    <td style="text-align: center;">
      <button type="button" class="btn-secondary" style="padding: 4px 7px; color: var(--danger); font-size: 12px;" onclick="removeSaleItemRow(this)" title="Remove Row">&times;</button>
    </td>
  `;
  tbody.appendChild(tr);

  const subTr = document.createElement("tr");
  subTr.className = "sale-subwarranty-row";
  subTr.dataset.parentUid = uid;
  subTr.style.display = "none";
  subTr.innerHTML = `
    <td></td>
    <td colspan="7">
      <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
        <span style="font-size: 11.5px; font-weight: 700; color: var(--primary);">Sub-Part Warranties:</span>
        <div class="sale-subparts-container" style="display: flex; align-items: center; flex-wrap: wrap; gap: 4px;"></div>
      </div>
    </td>
  `;
  tbody.appendChild(subTr);

  const subs = effWarranty.sub_warranties;
  subs.forEach(s => addSaleSubWarrantyRow(uid, s.part || "", s.warranty_months || ""));

  recalculateSaleTotals();
}

function addSaleSubWarrantyRow(parentUid, partName = "", months = "") {
  const subTr = document.querySelector(`#sale-items-tbody tr.sale-subwarranty-row[data-parent-uid="${parentUid}"]`);
  if (!subTr) return;
  const container = subTr.querySelector(".sale-subparts-container");
  if (!container) return;

  subTr.style.display = "table-row";

  const chip = document.createElement("div");
  chip.className = "sale-subpart-chip";
  chip.innerHTML = `
    <input type="text" autocomplete="off" class="form-control sale-subpart-name" style="width: 120px; padding: 3px 7px; font-size: 11.5px;" placeholder="Part (e.g. Battery)" value="${escapeHtml(partName)}">
    <input type="number" autocomplete="off" min="1" max="240" step="1" class="form-control sale-subpart-months" style="width: 58px; padding: 3px 6px; font-size: 11.5px; text-align: center;" placeholder="Mo" value="${escapeHtml(String(months || ''))}">
    <span style="font-size: 11px; color: var(--text-muted);">mo</span>
    <button type="button" style="border: none; background: transparent; color: var(--danger); font-weight: 700; cursor: pointer; padding: 0 3px;" onclick="removeSaleSubWarrantyChip(this)" title="Remove part warranty">&times;</button>
  `;
  container.appendChild(chip);
  notifyFrameHeight();
}

function removeSaleSubWarrantyChip(btn) {
  const subTr = btn.closest("tr.sale-subwarranty-row");
  const chip = btn.closest(".sale-subpart-chip");
  if (chip) chip.remove();
  if (subTr) {
    const remaining = subTr.querySelectorAll(".sale-subpart-chip").length;
    if (remaining === 0) subTr.style.display = "none";
  }
}

function removeSaleItemRow(btn) {
  const tbody = document.getElementById("sale-items-tbody");
  if (!tbody) return;
  if (tbody.querySelectorAll("tr.sale-item-row").length <= 1) {
    showToast("Invoice must have at least one product row.", "error");
    return;
  }
  const tr = btn.closest("tr.sale-item-row");
  if (tr) {
    const uid = tr.dataset.uid;
    if (uid) {
      const subTr = tbody.querySelector(`tr.sale-subwarranty-row[data-parent-uid="${uid}"]`);
      if (subTr) subTr.remove();
    }
    tr.remove();
  }
  recalculateSaleTotals();
}

function recalculateSaleTotals() {
  const rows = document.querySelectorAll("#sale-items-tbody tr.sale-item-row");
  let grandTotal = 0;

  rows.forEach((tr, idx) => {
    const numCell = tr.querySelector(".sale-row-num");
    if (numCell) numCell.innerText = idx + 1;

    const qty = Number(tr.querySelector(".sale-item-qty")?.value) || 0;
    const price = Number(tr.querySelector(".sale-item-price")?.value) || 0;
    const lineTotal = qty * price;
    grandTotal += lineTotal;

    const totalCell = tr.querySelector(".sale-item-total");
    if (totalCell) totalCell.innerText = formatLkr(lineTotal);
  });

  const grandEl = document.getElementById("form-sale-grand-total");
  if (grandEl) grandEl.innerText = formatLkr(grandTotal);
}

function handleSaleFormSubmit(e) {
  e.preventDefault();

  const isEdit = document.getElementById("form-sale-is-edit")?.value === "true";
  const billNo = document.getElementById("form-sale-bill-number")?.value.trim();
  const origBill = document.getElementById("form-sale-orig-bill")?.value.trim();
  const invDate = document.getElementById("form-sale-date")?.value;
  const invTime = document.getElementById("form-sale-time")?.value.trim();
  const custName = document.getElementById("form-sale-customer-name")?.value.trim();
  const custContact = document.getElementById("form-sale-customer-contact")?.value.trim();
  const notes = document.getElementById("form-sale-notes")?.value.trim();

  if (!billNo) {
    showToast("Bill / Invoice Number is required (enter manually).", "error");
    return;
  }
  if (!custName || !invDate) {
    showToast("Customer Name and Invoice Date are required.", "error");
    return;
  }

  const items = [];
  document.querySelectorAll("#sale-items-tbody tr.sale-item-row").forEach(tr => {
    const modelName = tr.querySelector(".sale-item-model")?.value.trim() || "";
    const serial = tr.querySelector(".sale-item-serial")?.value.trim() || "";
    const qty = Number(tr.querySelector(".sale-item-qty")?.value) || 1;
    const price = Number(tr.querySelector(".sale-item-price")?.value) || 0;
    const warrantyMonths = Math.max(0, parseInt(tr.querySelector(".sale-item-warranty")?.value || "0", 10) || 0);

    const subWarranties = [];
    const uid = tr.dataset.uid;
    if (uid) {
      const subTr = document.querySelector(`#sale-items-tbody tr.sale-subwarranty-row[data-parent-uid="${uid}"]`);
      if (subTr) {
        subTr.querySelectorAll(".sale-subpart-chip").forEach(chip => {
          const partName = chip.querySelector(".sale-subpart-name")?.value.trim() || "";
          const partMonths = Math.max(0, parseInt(chip.querySelector(".sale-subpart-months")?.value || "0", 10) || 0);
          if (partName && partMonths > 0) {
            subWarranties.push({ part: partName, warranty_months: partMonths });
          }
        });
      }
    }

    if (modelName) {
      items.push({
        item_no: modelName,
        model_name: modelName,
        description: modelName,
        serial_number: serial,
        warranty_months: warrantyMonths,
        sub_warranties: subWarranties,
        quantity: qty,
        price: price
      });
    }
  });

  if (items.length === 0) {
    showToast("Please add at least one product with a Model Name / No.", "error");
    return;
  }

  const payload = {
    Bill_Number: billNo,
    Original_Bill_Number: origBill || billNo,
    Invoice_Date: invDate,
    Invoice_Time: invTime,
    Customer_Name: custName,
    Customer_Contact: custContact,
    Sales_Person: isCurrentUserAdmin()
      ? (document.getElementById("form-sale-person")?.value || getCurrentUserSalesProfile())
      : getCurrentUserSalesProfile(),
    Notes: notes,
    items: items
  };

  sendToStreamlit(isEdit ? "update_sale" : "add_sale", payload);
  closeSaleModal();
}

let pendingConfirmDeleteCallback = null;

function openConfirmDeleteModal(title, message, onConfirm) {
  const modal = document.getElementById("confirm-delete-modal");
  const titleEl = document.getElementById("confirm-delete-title");
  const msgEl = document.getElementById("confirm-delete-message");
  const proceedBtn = document.getElementById("btn-confirm-delete-proceed");

  if (!modal || !proceedBtn) {
    if (confirm(message)) onConfirm();
    return;
  }

  if (titleEl) titleEl.innerText = title || "Delete Record?";
  if (msgEl) msgEl.innerText = message || "This action cannot be undone.";
  pendingConfirmDeleteCallback = onConfirm;

  proceedBtn.onclick = () => {
    const cb = pendingConfirmDeleteCallback;
    closeConfirmDeleteModal();
    if (typeof cb === "function") cb();
  };

  modal.classList.add("show");
  notifyFrameHeight();
}

function closeConfirmDeleteModal() {
  const modal = document.getElementById("confirm-delete-modal");
  pendingConfirmDeleteCallback = null;
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

function deleteSale(billNumber, skipConfirm = false) {
  if (!hasPermission("sales", "delete")) {
    showToast("Permission denied: Your account does not have permission to delete sales invoices.", "error");
    return;
  }
  const execDelete = () => {
    sendToStreamlit("delete_sale", { Bill_Number: billNumber });
  };
  if (skipConfirm) {
    execDelete();
    return;
  }
  openConfirmDeleteModal(
    `Delete Invoice #${billNumber}?`,
    `Sales Invoice #${billNumber} will be removed from active sales and archived to the Master Admin Audit Recycle Bin.`,
    execDelete
  );
}

function formatInvoiceDateShort(isoDate) {
  if (!isoDate) return "";
  const parts = String(isoDate).split("-");
  if (parts.length === 3) {
    return `${parts[1]}/${parts[2]}/${parts[0].slice(-2)}`;
  }
  return isoDate;
}

function openInvoiceViewerModal(billNumber) {
  const sale = (state.sales || []).find(s => String(s.Bill_Number) === String(billNumber));
  if (!sale) {
    showToast(`Invoice #${billNumber} not found.`, "error");
    return;
  }

  const modal = document.getElementById("invoice-viewer-modal");
  const body = document.getElementById("invoice-viewer-body");
  const claimBtn = document.getElementById("btn-create-claim-from-invoice");
  if (claimBtn) {
    claimBtn.onclick = () => {
      closeInvoiceViewerModal();
      createClaimFromBill(billNumber);
    };
  }

  const items = sale.items || [];
  let itemRowsHtml = "";
  items.forEach((it, idx) => {
    const modelLabel = getSaleItemModelLabel(it);
    const legacyDesc = String(it.description || "").trim();
    const displayModel = (legacyDesc && modelLabel && legacyDesc.toLowerCase() !== modelLabel.toLowerCase())
      ? `${modelLabel} (${legacyDesc})`
      : modelLabel;
    const effW = getEffectiveItemWarranty(it);
    const wMo = effW.warranty_months;
    const subs = effW.sub_warranties;
    const wTexts = [];
    if (wMo > 0) wTexts.push(`${wMo} mo`);
    subs.forEach(s => { if (s.part && s.warranty_months > 0) wTexts.push(`${s.part}: ${s.warranty_months} mo`); });
    const warrantyColText = wTexts.length > 0 ? wTexts.join(" / ") : "—";

    itemRowsHtml += `
      <tr>
        <td style="text-align: center;">${idx + 1}</td>
        <td>${escapeHtml(displayModel)}</td>
        <td style="font-size: 12px;">${escapeHtml(warrantyColText)}</td>
        <td style="text-align: right;">${escapeHtml(it.quantity || 1)}</td>
        <td style="text-align: right;">${formatLkr(it.price || 0)}</td>
        <td style="text-align: right; font-weight: 600;">${formatLkr(it.total || 0)}</td>
      </tr>`;
    if (it.serial_number && it.serial_number.trim()) {
      itemRowsHtml += `
        <tr>
          <td></td>
          <td colspan="5" style="font-size: 12px; color: #1F2937;">Serial Numbers: ${escapeHtml(it.serial_number)}</td>
        </tr>`;
    }
  });

  if (body) {
    body.innerHTML = `
      <div class="ar-invoice-sheet">
        <!-- KMN IT Logo Top Right -->
        <div class="ar-invoice-top">
          <img src="kmn_it_logo.svg" alt="KMN IT Solutions" class="ar-invoice-logo-img">
        </div>

        <!-- Customer & Date/Time Header -->
        <div class="ar-invoice-meta-row">
          <div>
            <span style="margin-right: 28px; color: #374151;">To</span>
            <strong style="font-size: 14px; color: #111827;">${escapeHtml(sale.Customer_Name)}</strong>
            ${sale.Customer_Contact ? `<div style="margin-left: 44px; font-size: 12px; color: #4B5563;">${escapeHtml(sale.Customer_Contact)}</div>` : ''}
          </div>
          <div style="min-width: 170px;">
            <div style="display: flex; justify-content: space-between;"><span>Date</span><span>${escapeHtml(formatInvoiceDateShort(sale.Invoice_Date))}</span></div>
            <div style="display: flex; justify-content: space-between; margin-top: 3px;"><span>Time</span><span>${escapeHtml(sale.Invoice_Time || '')}</span></div>
            <div style="display: flex; justify-content: space-between; margin-top: 3px;"><span>Sold By</span><strong>${escapeHtml(sale.Sales_Person || 'Admin')}</strong></div>
          </div>
        </div>

        <!-- A/R Invoice Title Bar -->
        <div class="ar-invoice-title-bar">
          <div>A/R Invoice</div>
          <div style="text-align: center;">${escapeHtml(sale.Bill_Number)}</div>
          <div style="text-align: right;">Original</div>
        </div>

        <!-- Product Line Items Table -->
        <table class="ar-invoice-table">
          <thead>
            <tr>
              <th style="width: 30px;">#</th>
              <th>Model Name / No.</th>
              <th>Warranty</th>
              <th style="text-align: right;">Quantity</th>
              <th style="text-align: right;">Price</th>
              <th style="text-align: right;">Total</th>
            </tr>
          </thead>
          <tbody>
            ${itemRowsHtml}
          </tbody>
        </table>

        <!-- Grand Total Box -->
        <div class="ar-invoice-total-row">
          <span>Total</span>
          <div class="ar-invoice-total-box">${formatLkr(sale.Total_Amount)}</div>
        </div>

        <!-- Terms and Conditions (Sample Page 1) -->
        <div class="ar-invoice-terms">
          <div>Terms and Conditions:</div>
          <ol>
            <li>Any product purchased shall only be repaired or replaced strictly subject to the following terms and conditions.</li>
            <li>In the event of a request for repair or replacement, the product shall be subjected to an inspection by the Manufacturer/Supplier who shall after such inspection decide whether a product is liable to be repaired or replaced as per the Terms and Conditions of Warranty. The Customer may hand over the product to the Manufacturer/Supplier by him/herself or through KMN IT Solutions.</li>
            <li>If the warranty sticker is removed or tampered warranty will be void.</li>
            <li>Free items or any upgrades doesn't cover under the warranty unless mentioned in the invoice.</li>
            <li>For battery &amp; adapter warranty is valid for 350 Days.</li>
            <li>A product will only be repaired or replaced by the Manufacturer/Supplier strictly subject to the Terms and Conditions of Warranty of the Manufacturer/Supplier which the Customer after having read over and understood accepts by signing below.</li>
            <li>The decision as to whether a product will be repaired or replaced will be solely taken by the Manufacturer/Supplier, who in such event will repair or replace the product.</li>
            <li>Any request for repair or replacement shall be strictly subject to the Customer presenting the Original of the Warranty Card issued at the time of sale and will only be available for the original purchaser named in the Invoice.</li>
            <li>No request for repair or replacement for warranty will be entertained unless the Invoice is fully paid.</li>
            <li>Subject to the above, the Customer agrees that KMN IT Solutions shall not be liable to repair or replace any product purchased.</li>
            <li>In any event, if no policy of repair or replacement is available from the Manufacturer/Supplier for a product purchased, the Customer agrees that KMN IT Solutions shall not be liable to repair or replace any product purchased.</li>
          </ol>
          <p style="margin: 6px 0 0 0;">
            I, being the Customer named in the Invoice hereby state that I have read over and understood the terms and conditions set out above and agree to purchase the product(s) subject to the same. I also hereby accept the good(s) set out in the Invoice above being satisfied of its condition.
          </p>
        </div>

        <!-- Customer Signature -->
        <div class="ar-invoice-signature">
          <span>Signature:</span>
          <span class="ar-invoice-sig-line"></span>
        </div>

        <!-- Footer Brand & Contact -->
        <div class="ar-invoice-footer">
          <div style="font-size: 20px; font-weight: 700; color: #6B7280; letter-spacing: 0.5px;">SOLUTION SIMPLIFIED</div>
          <div style="display: flex; justify-content: space-between; font-size: 10px; font-weight: 700; color: #374151; flex-wrap: wrap; gap: 8px;">
            <span>📍 NO. 211, PUTTALAM ROAD, CHILAW</span>
            <span>✉️ INFO@KMNITSOLUTIONS@GMAIL.COM</span>
            <span>📞 070 6116116 / 070 2233322</span>
          </div>
        </div>
      </div>`;
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeInvoiceViewerModal() {
  const modal = document.getElementById("invoice-viewer-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

function createClaimFromBill(billNumber) {
  switchTab("claims");
  openAddClaimModal();
  const billInput = document.getElementById("form-claim-bill-number");
  if (billInput) {
    billInput.value = billNumber;
    lookupBillForClaim(true);
  }
}

// =========================================================================
// TAB 5: REPORTS & EXPORT CENTER (EXCLUSIVE EXPORT HUB)
// =========================================================================

function onReportDatasetChange() {
  const dataset = document.getElementById("report-dataset-select")?.value || "claims";
  const claimsGrp = document.getElementById("report-filter-claims-group");
  const machinesGrp = document.getElementById("report-filter-machines-group");
  const salesGrp = document.getElementById("report-filter-sales-group");

  if (claimsGrp) claimsGrp.style.display = (dataset === "claims" || dataset === "repairs") ? "block" : "none";
  if (machinesGrp) machinesGrp.style.display = dataset === "machines" ? "block" : "none";
  if (salesGrp) salesGrp.style.display = (dataset === "sales" && isCurrentUserAdmin()) ? "block" : "none";

  renderReportsView();
}

function resetReportFilters() {
  const sd = document.getElementById("report-export-start-date");
  const ed = document.getElementById("report-export-end-date");
  const st = document.getElementById("report-filter-claim-status");
  const lic = document.getElementById("report-filter-machine-license");
  const su = document.getElementById("report-filter-sales-user");
  const q = document.getElementById("report-filter-search");
  if (sd) sd.value = "";
  if (ed) ed.value = "";
  if (st) st.value = "all";
  if (lic) lic.value = "all";
  if (su) su.value = "all";
  if (q) q.value = "";
  renderReportsView();
}

function getFilteredReportRows() {
  const dataset = document.getElementById("report-dataset-select")?.value || "claims";
  const startDate = document.getElementById("report-export-start-date")?.value || "";
  const endDate = document.getElementById("report-export-end-date")?.value || "";
  const statusFilter = document.getElementById("report-filter-claim-status")?.value || "all";
  const licFilter = document.getElementById("report-filter-machine-license")?.value || "all";
  const salesUserFilter = isCurrentUserAdmin()
    ? (document.getElementById("report-filter-sales-user")?.value || "all")
    : "all";
  const searchQ = document.getElementById("report-filter-search")?.value || "";

  if (dataset === "claims") {
    return { dataset, rows: filterClaimsData(state.claims, statusFilter, startDate, endDate, searchQ) };
  }
  if (dataset === "repairs") {
    return { dataset, rows: filterRepairsData(state.repairs, statusFilter, startDate, endDate, searchQ) };
  }
  if (dataset === "machines") {
    return { dataset, rows: filterMachinesData(state.machines, "all", licFilter, startDate, endDate, searchQ) };
  }
  return { dataset, rows: filterSalesData(state.sales, startDate, endDate, searchQ, salesUserFilter) };
}

function renderReportsView() {
  const claims = state.claims || [];
  const machines = state.machines || [];
  const sales = state.sales || [];

  const totalClaims = claims.length;
  const overdueCount = claims.filter(c => c.is_overdue).length;
  const totalMachines = machines.length;

  let totalKeys = 0;
  machines.forEach(m => {
    if (m.Windows_Key && m.Windows_Key.trim()) totalKeys++;
    if (m.Office_Key && m.Office_Key.trim()) totalKeys++;
  });

  const { dataset, rows } = getFilteredReportRows();

  animateCountUp("report-metric-matching", rows.length);
  animateCountUp("report-metric-total-claims", totalClaims);
  animateCountUp("report-metric-overdue", overdueCount);
  animateCountUp("report-metric-total-mac", totalMachines);

  const subEl = document.getElementById("report-metric-matching-sub");
  if (subEl) {
    const subLabels = {
      claims: "Matching claims",
      repairs: "Matching repairs",
      machines: "Matching machines",
      sales: "Matching invoices"
    };
    subEl.innerText = subLabels[dataset] || "Filtered view";
  }
  const keysEl = document.getElementById("report-metric-total-keys");
  if (keysEl) {
    keysEl.innerText = `${totalKeys} keys • ${sales.length} invoices`;
  }

  const titleEl = document.getElementById("report-preview-title");
  const countBadge = document.getElementById("report-preview-count");
  const thead = document.getElementById("report-preview-thead");
  const tbody = document.getElementById("report-preview-tbody");
  if (!thead || !tbody) return;

  if (countBadge) countBadge.innerText = `${rows.length} record${rows.length === 1 ? '' : 's'}`;

  if (dataset === "claims" || dataset === "repairs") {
    const isRepair = dataset === "repairs";
    const idField = isRepair ? "Job_Number" : "Claim_ID";
    const dateField = isRepair ? "Repair_Date" : "Claim_Date";
    const statusField = isRepair ? "Repair_Status" : "Claim_Status";
    if (titleEl) titleEl.innerText = isRepair ? "Filtered Report Results — Repair Management" : "Filtered Report Results — Warranty Claims";
    thead.innerHTML = `
      <tr>
        <th>${isRepair ? "Job Number" : "Claim ID"}</th>
        <th>Bill #</th>
        <th>Customer</th>
        <th>Machine &amp; Serial #</th>
        <th>Item in Date</th>
        <th>Courier Tracking</th>
        <th>Handover Date</th>
        <th>Status / SLA</th>
      </tr>`;

    if (rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; padding: 30px; color: var(--text-muted);">No ${isRepair ? 'repair jobs' : 'warranty claims'} match the selected filters.</td></tr>`;
    } else {
      tbody.innerHTML = rows.map(c => `
        <tr class="${c.is_overdue ? 'row-overdue' : ''}">
          <td style="font-weight: 700; font-family: monospace; color: var(--primary);">${escapeHtml(c[idField])}</td>
          <td>${escapeHtml(c.Bill_Number || '—')}</td>
          <td>${escapeHtml(c.Customer_Name)}</td>
          <td>${escapeHtml(c.Machine_Name)} <span style="color: var(--text-muted); font-size: 11.5px;">(${escapeHtml(c.Serial_Number)})</span></td>
          <td>${escapeHtml(c[dateField] || '—')}</td>
          <td>${escapeHtml(c.Courier_Tracking_ID || c.Courier_Details || '—')}${c.Courier_Send_Date ? ` (${escapeHtml(c.Courier_Send_Date)})` : ''}</td>
          <td>${escapeHtml(c.Handover_Date || '—')}</td>
          <td><strong>${escapeHtml(c[statusField])}</strong> <span style="font-size: 11px; color: var(--text-muted);">(${escapeHtml(c.countdown_text || '')})</span></td>
        </tr>`).join("");
    }
  } else if (dataset === "machines") {
    if (titleEl) titleEl.innerText = "Filtered Report Results — Machines & License Keys";
    thead.innerHTML = `
      <tr>
        <th>Machine ID</th>
        <th>Machine Name / Model</th>
        <th>Serial Number</th>
        <th>Windows Key</th>
        <th>Office Key</th>
        <th>License Status</th>
      </tr>`;

    if (rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 30px; color: var(--text-muted);">No machines match the selected filters.</td></tr>`;
    } else {
      tbody.innerHTML = rows.map(m => {
        const hasW = !!(m.Windows_Key && m.Windows_Key.trim());
        const hasO = !!(m.Office_Key && m.Office_Key.trim());
        const lStat = hasW && hasO ? "Win & Office" : (hasW ? "Windows Only" : (hasO ? "Office Only" : "No Keys"));
        return `
        <tr>
          <td style="font-weight: 700; font-family: monospace; color: var(--primary);">${escapeHtml(m.Machine_ID)}</td>
          <td>${escapeHtml(m.Machine_Name)}</td>
          <td style="font-family: monospace;">${escapeHtml(m.Serial_Number)}</td>
          <td style="font-family: monospace; font-size: 12px;">${escapeHtml(m.Windows_Key || '—')}</td>
          <td style="font-family: monospace; font-size: 12px;">${escapeHtml(m.Office_Key || '—')}</td>
          <td>${lStat}</td>
        </tr>`;
      }).join("");
    }
  } else {
    const canSeeSoldBy = isCurrentUserAdmin();
    const salesUserFilter = canSeeSoldBy ? (document.getElementById("report-filter-sales-user")?.value || "all") : "all";
    const salesTotalAmt = rows.reduce((sum, s) => sum + (Number(s.Total_Amount) || 0), 0);
    if (titleEl) {
      const spLabel = canSeeSoldBy ? (salesUserFilter !== "all" ? ` (${salesUserFilter})` : " (All Profiles)") : "";
      titleEl.innerText = `Filtered Report Results — Sales & Billing Invoices${spLabel} • ${formatLkr(salesTotalAmt)}`;
    }
    thead.innerHTML = `
      <tr>
        <th>Bill #</th>
        <th>Invoice Date</th>
        <th>Time</th>
        ${canSeeSoldBy ? "<th>Sold By</th>" : ""}
        <th>Customer Name</th>
        <th>Products &amp; Serials</th>
        <th>Items</th>
        <th>Total Amount</th>
      </tr>`;

    if (rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="${canSeeSoldBy ? 8 : 7}" style="text-align: center; padding: 30px; color: var(--text-muted);">No sales invoices match the selected filters.</td></tr>`;
    } else {
      tbody.innerHTML = rows.map(s => `
        <tr>
          <td style="font-weight: 700; font-family: monospace; color: var(--primary);">#${escapeHtml(s.Bill_Number)}</td>
          <td>${escapeHtml(s.Invoice_Date || '—')}</td>
          <td>${escapeHtml(s.Invoice_Time || '—')}</td>
          ${canSeeSoldBy ? `<td>${formatSalesPersonBadge(s.Sales_Person || 'Admin')}</td>` : ""}
          <td>${escapeHtml(s.Customer_Name)}</td>
          <td>${escapeHtml(s.Items_Summary || '—')}</td>
          <td>${escapeHtml(s.Item_Count || (s.items || []).length)}</td>
          <td style="font-weight: 700;">${formatLkr(s.Total_Amount)}</td>
        </tr>`).join("");
    }
  }

  notifyFrameHeight();
}

function setReportDatePreset(preset) {
  const startEl = document.getElementById("report-export-start-date");
  const endEl = document.getElementById("report-export-end-date");
  if (!startEl || !endEl) return;

  const now = new Date();
  const todayIso = now.toISOString().substring(0, 10);

  if (preset === "all") {
    startEl.value = "";
    endEl.value = "";
  } else if (preset === "this_month") {
    const firstDay = new Date(now.getFullYear(), now.getMonth(), 1).toISOString().substring(0, 10);
    startEl.value = firstDay;
    endEl.value = todayIso;
  } else if (preset === "last_30") {
    const thirtyDaysAgo = new Date(now.getTime() - (30 * 24 * 60 * 60 * 1000)).toISOString().substring(0, 10);
    startEl.value = thirtyDaysAgo;
    endEl.value = todayIso;
  } else if (preset === "ytd") {
    const janFirst = new Date(now.getFullYear(), 0, 1).toISOString().substring(0, 10);
    startEl.value = janFirst;
    endEl.value = todayIso;
  }

  renderReportsView();
}

function triggerReportExport(format) {
  if (state.pendingRequestId && String(state.pendingAction || "").startsWith("export_")) {
    return;
  }
  const dataset = document.getElementById("report-dataset-select")?.value || "claims";
  const startDate = document.getElementById("report-export-start-date")?.value || null;
  const endDate = document.getElementById("report-export-end-date")?.value || null;
  const statusFilter = document.getElementById("report-filter-claim-status")?.value || "all";
  const licFilter = document.getElementById("report-filter-machine-license")?.value || "all";
  const salesUserFilter = isCurrentUserAdmin()
    ? (document.getElementById("report-filter-sales-user")?.value || "all")
    : "all";
  const searchQ = document.getElementById("report-filter-search")?.value || "";

  if (dataset === "claims") {
    sendToStreamlit(format === "excel" ? "export_claims_excel" : "export_claims_pdf", {
      start_date: startDate,
      end_date: endDate,
      status: statusFilter,
      search: searchQ
    });
  } else if (dataset === "repairs") {
    sendToStreamlit(format === "excel" ? "export_repairs_excel" : "export_repairs_pdf", {
      start_date: startDate,
      end_date: endDate,
      status: statusFilter,
      search: searchQ
    });
  } else if (dataset === "machines") {
    sendToStreamlit(format === "excel" ? "export_machines_excel" : "export_machines_pdf", {
      start_date: startDate,
      end_date: endDate,
      license: licFilter,
      search: searchQ
    });
  } else {
    sendToStreamlit(format === "excel" ? "export_sales_excel" : "export_sales_pdf", {
      start_date: startDate,
      end_date: endDate,
      sales_person: salesUserFilter,
      search: searchQ
    });
  }
}

// =========================================================================
// CLAIM & REPAIR MODALS: ADD, EDIT, DETAILS, BILL TRACING, 2-CHECK STATUS
// =========================================================================

function populateTicketModalLookups(mode) {
  const cfg = TICKET_CONFIG[mode];
  const billsDl = document.getElementById("sales-bills-datalist");
  if (billsDl) {
    billsDl.innerHTML = (state.sales || []).map(s =>
      `<option value="${escapeHtml(s.Bill_Number)}">${escapeHtml(s.Customer_Name)} — ${escapeHtml(s.Invoice_Date || '')} (${formatLkr(s.Total_Amount)})</option>`
    ).join("");
  }

  const serialsDl = document.getElementById(cfg.serialsDatalistId);
  if (serialsDl) {
    const serialMap = new Map();
    (state.repairs || []).forEach(r => {
      const sn = String(r.Serial_Number || "").trim();
      if (sn && !serialMap.has(sn.toUpperCase())) {
        serialMap.set(sn.toUpperCase(), { value: sn, label: `${r.Machine_Name || ''} • Repair (${r.Job_Number || ''})` });
      }
    });
    (state.claims || []).forEach(c => {
      const sn = String(c.Serial_Number || "").trim();
      if (sn && !serialMap.has(sn.toUpperCase())) {
        serialMap.set(sn.toUpperCase(), { value: sn, label: `${c.Machine_Name || ''} • Claimed (${c.Claim_ID || ''})` });
      }
    });
    (state.sales || []).forEach(s => {
      (s.items || []).forEach(it => {
        const sn = String(it.serial_number || "").trim();
        if (sn && !serialMap.has(sn.toUpperCase())) {
          serialMap.set(sn.toUpperCase(), { value: sn, label: `${getSaleItemModelLabel(it)} • Bill #${s.Bill_Number || ''}` });
        }
      });
    });
    (state.machines || []).forEach(m => {
      const sn = String(m.Serial_Number || "").trim();
      if (sn && !serialMap.has(sn.toUpperCase())) {
        serialMap.set(sn.toUpperCase(), { value: sn, label: `${m.Machine_Name || ''} • ${m.Machine_ID || ''}` });
      }
    });
    serialsDl.innerHTML = Array.from(serialMap.values()).map(item =>
      `<option value="${escapeHtml(item.value)}">${escapeHtml(item.label)}</option>`
    ).join("");
  }
}

function lookupSerialForTicket(mode, showFeedback = false) {
  const cfg = TICKET_CONFIG[mode];
  const serialNo = (document.getElementById(cfg.serialInputId)?.value || "").trim();
  const preview = document.getElementById(cfg.serialPreviewId);
  if (!preview) return;

  if (!serialNo) {
    preview.style.display = "none";
    preview.innerHTML = "";
    return;
  }

  const normSerial = serialNo.toUpperCase();
  const isEdit = document.getElementById(cfg.isEditId)?.value === "true";
  const origRecId = (document.getElementById(cfg.origIdInputId)?.value || "").trim();

  const matchingOwn = (state[cfg.stateKey] || [])
    .filter(c => String(c.Serial_Number || "").trim().toUpperCase() === normSerial && (!isEdit || String(c[cfg.idField] || "").trim() !== origRecId))
    .sort((a, b) => String(b[cfg.dateField] || "").localeCompare(String(a[cfg.dateField] || "")));

  let matchingSale = null;
  let matchingSaleItem = null;
  for (const s of (state.sales || [])) {
    const hit = (s.items || []).find(it => String(it.serial_number || "").trim().toUpperCase() === normSerial);
    if (hit) {
      matchingSale = s;
      matchingSaleItem = hit;
      break;
    }
  }

  const matchingMachine = (state.machines || []).find(
    m => String(m.Serial_Number || "").trim().toUpperCase() === normSerial
  );

  if (matchingOwn.length === 0 && !matchingSale && !matchingMachine) {
    preview.style.borderColor = "";
    preview.style.background = "";
    if (showFeedback) {
      preview.style.display = "block";
      preview.innerHTML = `<div style="font-size: 12.5px; color: var(--text-muted);">No previous ${cfg.entityWord.toLowerCase()}s, sales invoices, or registered machines found for S/N <strong>${escapeHtml(serialNo)}</strong>.</div>`;
    } else {
      preview.style.display = "none";
      preview.innerHTML = "";
    }
    return;
  }

  const macEl = document.getElementById(cfg.machineNameId);
  const custNameEl = document.getElementById(cfg.custNameId);
  const custContEl = document.getElementById(cfg.custContactId);
  const billEl = document.getElementById(cfg.billInputId);

  const inferredMachine = matchingMachine?.Machine_Name || getSaleItemModelLabel(matchingSaleItem) || matchingOwn[0]?.Machine_Name || "";
  const inferredCustomer = matchingSale?.Customer_Name || matchingOwn[0]?.Customer_Name || "";
  const inferredContact = matchingSale?.Customer_Contact || matchingOwn[0]?.Customer_Contact || "";
  const inferredBill = matchingSale?.Bill_Number || matchingOwn[0]?.Bill_Number || "";

  if (macEl && !macEl.value.trim() && inferredMachine) macEl.value = inferredMachine;
  if (custNameEl && !custNameEl.value.trim() && inferredCustomer) custNameEl.value = inferredCustomer;
  if (custContEl && !custContEl.value.trim() && inferredContact) custContEl.value = inferredContact;
  if (billEl && !billEl.value.trim() && inferredBill) {
    billEl.value = inferredBill;
    cfg.lookupBillFn(false);
  }

  const hasActiveOwn = matchingOwn.some(c => {
    const st = String(c[cfg.statusField] || "").toLowerCase();
    return st !== "complete" && st !== "completed" && st !== "cancelled" && st !== "rejected";
  });

  if (matchingOwn.length > 0) {
    preview.style.borderColor = hasActiveOwn ? "rgba(239, 68, 68, 0.5)" : "rgba(245, 158, 11, 0.45)";
    preview.style.background = hasActiveOwn ? "rgba(239, 68, 68, 0.08)" : "rgba(245, 158, 11, 0.08)";
  } else {
    preview.style.borderColor = "";
    preview.style.background = "";
  }

  let sectionsHtml = "";

  if (matchingOwn.length > 0) {
    const historyCards = matchingOwn.map(c => {
      const issueText = String(c.Issue || "").trim();
      const remarksText = String(c.Remarks || "").trim();
      const rId = c[cfg.idField] || "";
      const rDate = c[cfg.dateField] || "No date";
      const rStat = c[cfg.statusField] || "Pending";
      return `
        <div style="margin-top: 6px; padding: 8px 10px; border-radius: 8px; background: var(--bg-card); border: 1px solid var(--border-subtle); display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; flex-wrap: wrap;">
          <div style="font-size: 12px; color: var(--text-primary); line-height: 1.45;">
            <div>
              <strong>${escapeHtml(rId)}</strong>
              <span style="color: var(--text-muted);">• ${escapeHtml(rDate)}</span>
              ${c.Bill_Number ? `<span style="color: var(--text-muted);">• Bill #${escapeHtml(c.Bill_Number)}</span>` : ""}
              <span style="margin-left: 4px; padding: 1px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; background: rgba(148, 163, 184, 0.16);">${escapeHtml(rStat)}</span>
            </div>
            ${issueText ? `<div style="margin-top: 3px; color: var(--text-secondary);"><strong>Previous Issue:</strong> ${escapeHtml(issueText)}</div>` : ""}
            ${remarksText ? `<div style="margin-top: 2px; color: var(--text-muted);"><strong>Remarks:</strong> ${escapeHtml(remarksText)}</div>` : ""}
          </div>
          <button type="button" class="btn-secondary" style="padding: 3px 9px; font-size: 11.5px; white-space: nowrap;" onclick="${cfg.openDetailsFn}('${escapeHtml(rId)}')">View ${cfg.entityWord}</button>
        </div>
      `;
    }).join("");

    sectionsHtml += `
      <div>
        <div style="font-size: 12.5px; font-weight: 700; color: ${hasActiveOwn ? '#EF4444' : '#D97706'};">
          ${hasActiveOwn ? `⚠ Active / Prior ${cfg.entityWord} Found` : `⚠ Prior ${cfg.entityWord} History`}: ${matchingOwn.length} ${cfg.entityWord}${matchingOwn.length === 1 ? '' : 's'} for S/N ${escapeHtml(serialNo)}
        </div>
        <div style="font-size: 11.5px; color: var(--text-secondary); margin-top: 2px;">Review prior problem history below before creating another ${cfg.entityWord.toLowerCase()}.</div>
        ${historyCards}
      </div>
    `;
  }

  if (matchingSale) {
    let warrantyCoverageHtml = "";
    if (matchingSaleItem) {
      const invDate = String(matchingSale.Invoice_Date || "").split("T")[0];
      const effW = getEffectiveItemWarranty(matchingSaleItem);
      const wMo = effW.warranty_months;
      const subs = effW.sub_warranties;
      const bars = [];
      if (wMo > 0) {
        const wInfo = computeSoldWarrantyStatus(invDate, wMo);
        bars.push(`<div style="margin-top:6px;"><div style="font-size:11.5px;font-weight:700;color:var(--text-primary);">${escapeHtml(getSaleItemModelLabel(matchingSaleItem))} (${wMo} mo)</div>${renderWarrantyBarHtml(wInfo, true)}</div>`);
      }
      subs.forEach(sub => {
        const sMo = parseInt(sub.warranty_months || 0, 10) || 0;
        if (sub.part && sMo > 0) {
          const sInfo = computeSoldWarrantyStatus(invDate, sMo);
          bars.push(`<div style="margin-top:6px;padding-left:10px;border-left:2px solid var(--primary);"><div style="font-size:11.5px;font-weight:700;color:var(--text-primary);">Part: ${escapeHtml(sub.part)} (${sMo} mo)</div>${renderWarrantyBarHtml(sInfo, true)}</div>`);
        }
      });
      if (bars.length > 0) {
        warrantyCoverageHtml = `<div style="width: 100%; margin-top: 4px;">${bars.join("")}</div>`;
      }
    }

    sectionsHtml += `
      <div style="${matchingOwn.length > 0 ? 'margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border-subtle);' : ''} display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;">
        <div style="font-size: 12px; color: var(--text-secondary);">
          <strong style="color: var(--primary);">✓ Original Sale Traced:</strong> Bill #${escapeHtml(matchingSale.Bill_Number)} • ${escapeHtml(matchingSale.Customer_Name || '')} (${escapeHtml(matchingSale.Invoice_Date || '')})
        </div>
        <button type="button" class="btn-secondary" style="padding: 3px 9px; font-size: 11.5px;" onclick="openInvoiceViewerModal('${escapeHtml(matchingSale.Bill_Number)}')">View Bill</button>
        ${warrantyCoverageHtml}
      </div>
    `;
  }

  if (matchingMachine) {
    const keyTags = [
      matchingMachine.Windows_Key ? "Windows Key" : "",
      matchingMachine.Office_Key ? "Office Key" : ""
    ].filter(Boolean).join(" + ") || "No keys recorded";
    sectionsHtml += `
      <div style="${(matchingOwn.length > 0 || matchingSale) ? 'margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--border-subtle);' : ''} font-size: 12px; color: var(--text-secondary);">
        <strong style="color: var(--primary);">✓ Registered Machine:</strong> ${escapeHtml(matchingMachine.Machine_Name || '')} (${escapeHtml(matchingMachine.Machine_ID || '')}) • ${escapeHtml(keyTags)}
      </div>
    `;
  }

  preview.style.display = "block";
  preview.innerHTML = sectionsHtml;
  notifyFrameHeight();

  if (showFeedback) {
    if (matchingOwn.length > 0) {
      showToast(`Found ${matchingOwn.length} previous ${cfg.entityWord.toLowerCase()}(s) for S/N ${serialNo}.`, "info");
    } else {
      showToast(`Traced details for S/N ${serialNo}.`, "success");
    }
  }
}

function lookupBillForTicket(mode, showFeedback = false) {
  const cfg = TICKET_CONFIG[mode];
  const billNo = (document.getElementById(cfg.billInputId)?.value || "").trim();
  const preview = document.getElementById(cfg.billPreviewId);
  if (!preview) return;

  if (!billNo) {
    preview.style.display = "none";
    preview.innerHTML = "";
    return;
  }

  const sale = (state.sales || []).find(s => String(s.Bill_Number || "").trim().toUpperCase() === billNo.toUpperCase());
  if (!sale) {
    if (showFeedback) {
      preview.style.display = "block";
      preview.innerHTML = `<div style="font-size: 12.5px; color: var(--text-muted);">No internal sales bill matching <strong>#${escapeHtml(billNo)}</strong>. You can still save this external Bill Number on the ${cfg.entityWord.toLowerCase()}.</div>`;
    } else {
      preview.style.display = "none";
    }
    return;
  }

  const custNameEl = document.getElementById(cfg.custNameId);
  const custContEl = document.getElementById(cfg.custContactId);
  if (custNameEl && !custNameEl.value.trim()) custNameEl.value = sale.Customer_Name || "";
  if (custContEl && !custContEl.value.trim() && sale.Customer_Contact) custContEl.value = sale.Customer_Contact;

  const items = sale.items || [];
  if (items.length === 1) {
    const it = items[0];
    const macEl = document.getElementById(cfg.machineNameId);
    const snEl = document.getElementById(cfg.serialInputId);
    if (macEl && !macEl.value.trim()) macEl.value = getSaleItemModelLabel(it);
    if (snEl && !snEl.value.trim() && it.serial_number) {
      snEl.value = it.serial_number;
      cfg.lookupSerialFn(false);
    }
  }

  const chipsHtml = items.map((it, idx) => `
    <button type="button" class="sale-item-chip" onclick="${cfg.selectSaleItemFn}('${escapeHtml(sale.Bill_Number)}', ${idx})">
      <span>Use: ${escapeHtml(getSaleItemModelLabel(it))}${it.serial_number ? ` (S/N: ${escapeHtml(it.serial_number)})` : ''}${it.warranty_months > 0 ? ` [${it.warranty_months}m]` : ''}</span>
    </button>
  `).join("");

  preview.style.display = "block";
  preview.innerHTML = `
    <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;">
      <div>
        <div style="font-size: 12px; font-weight: 700; color: var(--primary);">✓ Original Sale Traced: Bill #${escapeHtml(sale.Bill_Number)}</div>
        <div style="font-size: 12px; color: var(--text-secondary);">Customer: <strong>${escapeHtml(sale.Customer_Name)}</strong> • Date: ${escapeHtml(sale.Invoice_Date || '')} • Total: ${formatLkr(sale.Total_Amount)}</div>
      </div>
      <button type="button" class="btn-secondary" style="padding: 3px 9px; font-size: 11.5px;" onclick="openInvoiceViewerModal('${escapeHtml(sale.Bill_Number)}')">View Original Bill</button>
    </div>
    ${items.length > 0 ? `<div style="margin-top: 6px;">${chipsHtml}</div>` : ''}
  `;
}

function selectSaleItemForTicket(mode, billNumber, itemIndex) {
  const cfg = TICKET_CONFIG[mode];
  const sale = (state.sales || []).find(s => String(s.Bill_Number) === String(billNumber));
  if (!sale || !sale.items || !sale.items[itemIndex]) return;
  const it = sale.items[itemIndex];

  document.getElementById(cfg.custNameId).value = sale.Customer_Name || "";
  if (sale.Customer_Contact) document.getElementById(cfg.custContactId).value = sale.Customer_Contact;
  document.getElementById(cfg.machineNameId).value = getSaleItemModelLabel(it);
  document.getElementById(cfg.serialInputId).value = it.serial_number || "";
  cfg.lookupSerialFn(false);
  showToast("Populated product & customer from original sale!", "info");
}

function syncTicketCompletionStatus(mode) {
  const cfg = TICKET_CONFIG[mode];
  const courierCb = document.getElementById(cfg.courierCbId);
  const handoverCb = document.getElementById(cfg.handoverCbId);
  const handoverDateEl = document.getElementById(cfg.handoverDateId);
  const statusSelect = document.getElementById(cfg.statusSelectId);
  const completeOpt = document.getElementById(cfg.completeOptId);
  const hint = document.getElementById(cfg.ruleHintId);
  if (!courierCb || !handoverCb || !statusSelect) return;

  const courierDone = courierCb.checked;
  const handoverDone = handoverCb.checked;

  if (completeOpt) completeOpt.disabled = !(courierDone && handoverDone);

  if (courierDone && handoverDone) {
    statusSelect.value = "Complete";
    if (handoverDateEl && !handoverDateEl.value) {
      handoverDateEl.value = new Date().toISOString().substring(0, 10);
    }
    if (hint) {
      hint.innerText = "Both Courier Complete and Customer Hand Over Complete satisfied — Status automatically set to Complete.";
      hint.style.color = "#10B981";
    }
  } else if (courierDone || handoverDone) {
    if (statusSelect.value !== "Rejected" && statusSelect.value !== "Cancelled") {
      statusSelect.value = "In Progress";
    }
    if (hint) {
      hint.innerText = `Only one condition completed — ${cfg.entityWord} remains In Progress until both Courier & Customer Hand Over are done.`;
      hint.style.color = "#F59E0B";
    }
  } else {
    if (statusSelect.value === "Complete" || statusSelect.value === "In Progress") {
      statusSelect.value = "Pending";
    }
    if (hint) {
      hint.innerText = `${cfg.entityWord} is marked Complete only when both Courier Complete and Customer Hand Over Complete are checked.`;
      hint.style.color = "var(--primary)";
    }
  }
}

function onTicketStatusDropdownChange(mode) {
  const cfg = TICKET_CONFIG[mode];
  const courierDone = !!document.getElementById(cfg.courierCbId)?.checked;
  const handoverDone = !!document.getElementById(cfg.handoverCbId)?.checked;
  const statusSelect = document.getElementById(cfg.statusSelectId);
  if (!statusSelect) return;

  if (statusSelect.value === "Complete" && !(courierDone && handoverDone)) {
    showToast("Both Courier Complete and Customer Hand Over Complete must be checked before marking Complete.", "error");
    cfg.syncStatusFn();
  } else if ((courierDone !== handoverDone) && statusSelect.value !== "Rejected" && statusSelect.value !== "Cancelled") {
    statusSelect.value = "In Progress";
    showToast(`${cfg.entityWord} must remain In Progress while only one completion condition is met.`, "info");
  }
}

function openAddTicketModal(mode) {
  const cfg = TICKET_CONFIG[mode];
  const modal = document.getElementById(cfg.modalId);
  const title = document.getElementById(cfg.modalTitleId);
  const isEdit = document.getElementById(cfg.isEditId);
  const origIdInput = document.getElementById(cfg.origIdInputId);
  const refIdInput = document.getElementById(cfg.refIdInputId);
  const idInput = document.getElementById(cfg.idInputId);
  const dateInput = document.getElementById(cfg.dateInputId);

  if (title) title.innerText = cfg.createTitle;
  if (isEdit) isEdit.value = "false";
  if (origIdInput) origIdInput.value = "";
  if (refIdInput) refIdInput.value = "";
  if (idInput) {
    idInput.disabled = false;
    idInput.value = "";
  }

  if (dateInput) dateInput.value = new Date().toISOString().substring(0, 10);

  document.getElementById(cfg.billInputId).value = "";
  document.getElementById(cfg.custNameId).value = "";
  document.getElementById(cfg.custContactId).value = "";
  document.getElementById(cfg.machineNameId).value = "";
  document.getElementById(cfg.serialInputId).value = "";
  document.getElementById(cfg.trackingInputId).value = "";
  document.getElementById(cfg.sendDateInputId).value = "";
  document.getElementById(cfg.courierCbId).checked = false;
  document.getElementById(cfg.handoverCbId).checked = false;
  document.getElementById(cfg.handoverDateId).value = "";
  document.getElementById(cfg.statusSelectId).value = "Pending";
  const issueEl = document.getElementById(cfg.issueInputId);
  if (issueEl) issueEl.value = "";
  document.getElementById(cfg.remarksInputId).value = "";

  const preview = document.getElementById(cfg.billPreviewId);
  if (preview) { preview.style.display = "none"; preview.innerHTML = ""; }
  const serialPreview = document.getElementById(cfg.serialPreviewId);
  if (serialPreview) { serialPreview.style.display = "none"; serialPreview.innerHTML = ""; serialPreview.style.borderColor = ""; serialPreview.style.background = ""; }

  populateTicketModalLookups(mode);
  cfg.recalcDeadlineFn();
  cfg.syncStatusFn();

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function openEditTicketModal(mode, recordId) {
  const cfg = TICKET_CONFIG[mode];
  const record = (state[cfg.stateKey] || []).find(c => c[cfg.idField] === recordId);
  if (!record) return;

  const modal = document.getElementById(cfg.modalId);
  const title = document.getElementById(cfg.modalTitleId);
  const isEdit = document.getElementById(cfg.isEditId);
  const origIdInput = document.getElementById(cfg.origIdInputId);
  const refIdInput = document.getElementById(cfg.refIdInputId);
  const idInput = document.getElementById(cfg.idInputId);

  if (title) title.innerText = `${cfg.editPrefix} (${recordId})`;
  if (isEdit) isEdit.value = "true";
  if (origIdInput) origIdInput.value = record[cfg.idField] || "";
  if (refIdInput) refIdInput.value = record.Internal_Ref_ID || "";
  if (idInput) {
    idInput.disabled = false;
    idInput.value = record[cfg.idField] || "";
  }

  document.getElementById(cfg.billInputId).value = record.Bill_Number || "";
  document.getElementById(cfg.custNameId).value = record.Customer_Name || "";
  document.getElementById(cfg.custContactId).value = record.Customer_Contact || "";
  document.getElementById(cfg.machineNameId).value = record.Machine_Name || "";
  document.getElementById(cfg.serialInputId).value = record.Serial_Number || "";
  document.getElementById(cfg.dateInputId).value = record[cfg.dateField] || "";
  document.getElementById(cfg.trackingInputId).value = record.Courier_Tracking_ID || record.Courier_Details || "";
  document.getElementById(cfg.sendDateInputId).value = record.Courier_Send_Date || "";
  document.getElementById(cfg.courierCbId).checked = !!record.courier_complete;
  document.getElementById(cfg.handoverCbId).checked = !!record.handover_complete;
  document.getElementById(cfg.handoverDateId).value = record.Handover_Date || "";

  let statusVal = record[cfg.statusField] || "Pending";
  if (statusVal === "Completed") statusVal = "Complete";
  if (statusVal === "Processing") statusVal = "In Progress";
  document.getElementById(cfg.statusSelectId).value = statusVal;
  const issueEl = document.getElementById(cfg.issueInputId);
  if (issueEl) issueEl.value = record.Issue || "";
  document.getElementById(cfg.remarksInputId).value = record.Remarks || "";

  populateTicketModalLookups(mode);
  cfg.lookupBillFn(false);
  cfg.lookupSerialFn(false);
  cfg.recalcDeadlineFn();
  cfg.syncStatusFn();
  cfg.closeDetailsFn();
  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function recalculateTicketDeadline(mode) {
  const cfg = TICKET_CONFIG[mode];
  const dateInput = document.getElementById(cfg.dateInputId);
  const deadlineInput = document.getElementById(cfg.deadlineInputId);
  if (!dateInput || !deadlineInput) return;

  const val = dateInput.value;
  if (!val) {
    deadlineInput.value = "";
    return;
  }
  const d = new Date(val);
  if (!isNaN(d.getTime())) {
    d.setDate(d.getDate() + 14);
    deadlineInput.value = d.toISOString().substring(0, 10);
  }
}

function handleTicketFormSubmit(mode, e) {
  e.preventDefault();
  const cfg = TICKET_CONFIG[mode];

  const isEdit = document.getElementById(cfg.isEditId)?.value === "true";
  const recordId = document.getElementById(cfg.idInputId)?.value.trim();
  const origId = document.getElementById(cfg.origIdInputId)?.value.trim();
  const refId = document.getElementById(cfg.refIdInputId)?.value.trim();
  const billNumber = document.getElementById(cfg.billInputId)?.value.trim();
  const customerName = document.getElementById(cfg.custNameId)?.value.trim();
  const customerContact = document.getElementById(cfg.custContactId)?.value.trim();
  const machineName = document.getElementById(cfg.machineNameId)?.value.trim();
  const serialNumber = document.getElementById(cfg.serialInputId)?.value.trim();
  const ticketDate = document.getElementById(cfg.dateInputId)?.value;
  const trackingId = document.getElementById(cfg.trackingInputId)?.value.trim();
  const sendDate = document.getElementById(cfg.sendDateInputId)?.value;
  const courierComplete = !!document.getElementById(cfg.courierCbId)?.checked;
  const handoverComplete = !!document.getElementById(cfg.handoverCbId)?.checked;
  const handoverDate = document.getElementById(cfg.handoverDateId)?.value;
  const status = document.getElementById(cfg.statusSelectId)?.value;
  const issue = document.getElementById(cfg.issueInputId)?.value.trim() || "";
  const remarks = document.getElementById(cfg.remarksInputId)?.value.trim();

  if (!recordId) {
    showToast(`Please enter ${cfg.idLabel} manually.`, "error");
    return;
  }
  if (!customerName || !customerContact || !machineName || !serialNumber || !ticketDate) {
    showToast(`Please fill all required ${cfg.entityWord.toLowerCase()} fields.`, "error");
    return;
  }

  const payload = {
    [cfg.idField]: recordId,
    Bill_Number: billNumber,
    Customer_Name: customerName,
    Customer_Contact: customerContact,
    Machine_Name: machineName,
    Serial_Number: serialNumber,
    [cfg.dateField]: ticketDate,
    Courier_Tracking_ID: trackingId,
    Courier_Send_Date: sendDate,
    Courier_Complete: courierComplete,
    Handover_Complete: handoverComplete,
    Handover_Date: handoverDate,
    [cfg.statusField]: status,
    Issue: issue,
    Remarks: remarks
  };

  if (isEdit) {
    payload.Internal_Ref_ID = refId;
    if (origId && origId !== recordId && !refId) {
      payload[cfg.origIdField] = origId;
    }
    sendToStreamlit(cfg.updateAction, payload);
  } else {
    sendToStreamlit(cfg.addAction, payload);
  }

  cfg.closeModalFn();
}

function deleteTicketRecord(mode, recordId, skipConfirm = false) {
  const cfg = TICKET_CONFIG[mode];
  if (!hasPermission(cfg.permModule, "delete")) {
    showToast(`Permission denied: Your account does not have permission to delete ${cfg.entityWordLower}s.`, "error");
    return;
  }
  const execDelete = () => {
    sendToStreamlit(cfg.deleteAction, { [cfg.idField]: recordId });
  };
  if (skipConfirm) {
    execDelete();
    return;
  }
  openConfirmDeleteModal(
    `Delete ${cfg.entityWord} ${recordId}?`,
    `${cfg.entityWord} ${recordId} will be removed from active records and archived to the Master Admin Audit Recycle Bin.`,
    execDelete
  );
}

function openTicketDetailsModal(mode, recordId) {
  const cfg = TICKET_CONFIG[mode];
  const record = (state[cfg.stateKey] || []).find(c => c[cfg.idField] === recordId);
  if (!record) return;

  const modal = document.getElementById(cfg.detailsModalId);
  const body = document.getElementById(cfg.detailsBodyId);
  const editBtn = document.getElementById(cfg.detailsEditBtnId);

  if (editBtn) {
    editBtn.onclick = () => {
      if (mode === "repairs") openEditRepairModal(recordId);
      else openEditClaimModal(recordId);
    };
  }

  const stLower = (record[cfg.statusField] || "").toLowerCase();
  let slaAlertBox = "";
  if (stLower === "complete" || stLower === "completed") {
    slaAlertBox = `<div style="background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #10B981; font-weight: 600;">✓ ${cfg.entityWord} Complete — Handed over on ${escapeHtml(record.Handover_Date || record.Completed_Date || 'Record')}</div>`;
  } else if (record.is_overdue) {
    slaAlertBox = `<div style="background: rgba(239, 68, 68, 0.14); border: 1px solid rgba(239, 68, 68, 0.4); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #DC2626; font-weight: 700;">⚠️ OVERDUE BY ${record.days_overdue || Math.abs(record.days_remaining)} DAYS — 14-day SLA deadline was ${escapeHtml(record.Deadline_Date || '')}</div>`;
  } else if (record.is_due_soon) {
    slaAlertBox = `<div style="background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #D97706; font-weight: 600;">⏱️ DUE IN ${record.days_remaining} DAYS — 14-day SLA deadline is ${escapeHtml(record.Deadline_Date || '')}</div>`;
  } else {
    slaAlertBox = `<div style="background: rgba(37, 99, 235, 0.1); border: 1px solid rgba(37, 99, 235, 0.25); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #2563EB; font-weight: 600;">⏱️ ${record.days_remaining} days remaining until 14-day deadline (${escapeHtml(record.Deadline_Date || '')})</div>`;
  }

  const billAction = record.has_linked_sale
    ? `<button type="button" class="btn-secondary" style="padding: 2px 8px; font-size: 11px; margin-left: 8px;" onclick="closeClaimDetailsModal(); closeRepairDetailsModal(); openInvoiceViewerModal('${escapeHtml(record.Bill_Number)}')">View Invoice</button>`
    : '';

  if (body) {
    body.innerHTML = `
      ${slaAlertBox}
      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px;">
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">${cfg.idLabel}</div>
          <div style="font-size: 16px; font-weight: 700; color: var(--primary); font-family: monospace;">${escapeHtml(record[cfg.idField])}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Bill Number (Invoice #)</div>
          <div style="font-size: 15px; font-weight: 600; display: flex; align-items: center;">
            ${record.Bill_Number ? `#${escapeHtml(record.Bill_Number)}` : '—'}${billAction}
          </div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Customer Name</div>
          <div style="font-size: 14.5px; font-weight: 600; color: var(--text-primary);">${escapeHtml(record.Customer_Name)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Customer Contact</div>
          <div style="font-size: 14px; color: var(--text-primary);">${escapeHtml(record.Customer_Contact)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Machine Name / Model</div>
          <div style="font-size: 14.5px; font-weight: 600; color: var(--text-primary);">${escapeHtml(record.Machine_Name)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Machine Serial Number</div>
          <div style="font-size: 14px; font-family: monospace; font-weight: 600;">${escapeHtml(record.Serial_Number)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Item in Date</div>
          <div style="font-size: 14px;">${escapeHtml(record[cfg.dateField] || '—')}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">14-Day SLA Deadline</div>
          <div style="font-size: 14px; font-weight: 600;">${escapeHtml(record.Deadline_Date || '—')}</div>
        </div>
      </div>

      <div class="form-section-box" style="margin-bottom: 14px;">
        <div style="font-size: 11.5px; text-transform: uppercase; color: var(--text-muted); font-weight: 700; margin-bottom: 8px;">Courier Details &amp; Completion Status</div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 13px;">
          <div><strong>Tracking ID:</strong> ${escapeHtml(record.Courier_Tracking_ID || record.Courier_Details || '—')}</div>
          <div><strong>Send Date:</strong> ${escapeHtml(record.Courier_Send_Date || '—')}</div>
          <div><strong>Courier Complete:</strong> ${record.courier_complete ? '<span style="color:#10B981;font-weight:700;">✓ Yes</span>' : 'No'}</div>
          <div><strong>Customer Hand Over Complete:</strong> ${record.handover_complete ? '<span style="color:#10B981;font-weight:700;">✓ Yes</span>' : 'No'}</div>
          <div><strong>Customer Hand Over Date:</strong> ${escapeHtml(record.Handover_Date || '—')}</div>
          <div><strong>Overall ${cfg.entityWord} Status:</strong> <strong>${escapeHtml(record[cfg.statusField] || 'Pending')}</strong></div>
        </div>
      </div>

      <div style="margin-bottom: 12px;">
        <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 4px;">Issue</div>
        <div style="background: var(--bg-card-subtle); padding: 10px 14px; border-radius: 8px; font-size: 13.5px; border: 1px solid var(--border-subtle); white-space: pre-wrap;">
          ${record.Issue ? escapeHtml(record.Issue) : 'No issue description entered.'}
        </div>
      </div>

      <div>
        <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 4px;">Additional Remarks &amp; Technical Notes</div>
        <div style="background: var(--bg-card-subtle); padding: 10px 14px; border-radius: 8px; font-size: 13.5px; border: 1px solid var(--border-subtle); white-space: pre-wrap;">
          ${record.Remarks ? escapeHtml(record.Remarks) : 'No remarks entered.'}
        </div>
      </div>`;
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

// Public Claim Modal & Action Bindings
function populateClaimModalLookups() { populateTicketModalLookups("claims"); }
function lookupSerialForClaim(showFeedback = false) { lookupSerialForTicket("claims", showFeedback); }
function lookupBillForClaim(showFeedback = false) { lookupBillForTicket("claims", showFeedback); }
function selectSaleItemForClaim(billNumber, itemIndex) { selectSaleItemForTicket("claims", billNumber, itemIndex); }
function syncClaimCompletionStatus() { syncTicketCompletionStatus("claims"); }
function onClaimStatusDropdownChange() { onTicketStatusDropdownChange("claims"); }
function openAddClaimModal() { openAddTicketModal("claims"); }
function openEditClaimModal(claimId) { openEditTicketModal("claims", claimId); }
function closeClaimModal() { const m = document.getElementById("claim-modal"); if (m) m.classList.remove("show"); notifyFrameHeight(); }
function recalculateClaimDeadline() { recalculateTicketDeadline("claims"); }
function handleClaimFormSubmit(e) { handleTicketFormSubmit("claims", e); }
function deleteClaim(claimId, skipConfirm = false) { deleteTicketRecord("claims", claimId, skipConfirm); }
function openClaimDetailsModal(claimId) { openTicketDetailsModal("claims", claimId); }
function closeClaimDetailsModal() { const m = document.getElementById("claim-details-modal"); if (m) m.classList.remove("show"); notifyFrameHeight(); }

// Public Repair Management Modal & Action Bindings
function populateRepairModalLookups() { populateTicketModalLookups("repairs"); }
function lookupSerialForRepair(showFeedback = false) { lookupSerialForTicket("repairs", showFeedback); }
function lookupBillForRepair(showFeedback = false) { lookupBillForTicket("repairs", showFeedback); }
function selectSaleItemForRepair(billNumber, itemIndex) { selectSaleItemForTicket("repairs", billNumber, itemIndex); }
function syncRepairCompletionStatus() { syncTicketCompletionStatus("repairs"); }
function onRepairStatusDropdownChange() { onTicketStatusDropdownChange("repairs"); }
function openAddRepairModal() { openAddTicketModal("repairs"); }
function openEditRepairModal(jobNumber) { openEditTicketModal("repairs", jobNumber); }
function closeRepairModal() { const m = document.getElementById("repair-modal"); if (m) m.classList.remove("show"); notifyFrameHeight(); }
function recalculateRepairDeadline() { recalculateTicketDeadline("repairs"); }
function handleRepairFormSubmit(e) { handleTicketFormSubmit("repairs", e); }
function deleteRepair(jobNumber, skipConfirm = false) { deleteTicketRecord("repairs", jobNumber, skipConfirm); }
function openRepairDetailsModal(jobNumber) { openTicketDetailsModal("repairs", jobNumber); }
function closeRepairDetailsModal() { const m = document.getElementById("repair-details-modal"); if (m) m.classList.remove("show"); notifyFrameHeight(); }

// =========================================================================
// MACHINE MODALS: ADD, EDIT, DETAILS
// =========================================================================

function openAddMachineModal() {
  const modal = document.getElementById("machine-modal");
  const title = document.getElementById("machine-modal-title");
  const isEdit = document.getElementById("form-machine-is-edit");
  const idInput = document.getElementById("form-machine-id");

  if (title) title.innerText = "Register Machine & License Keys";
  if (isEdit) isEdit.value = "false";

  const nextIdNum = (state.machines || []).length + 1001;
  if (idInput) idInput.value = `MAC-${nextIdNum} (Auto)`;

  document.getElementById("form-machine-name").value = "";
  document.getElementById("form-machine-serial").value = "";
  const billEl = document.getElementById("form-machine-bill-number");
  if (billEl) billEl.value = "";
  document.getElementById("form-machine-windows-key").value = "";
  document.getElementById("form-machine-office-key").value = "";

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function openEditMachineModal(machineId) {
  const machine = (state.machines || []).find(m => m.Machine_ID === machineId);
  if (!machine) return;

  const modal = document.getElementById("machine-modal");
  const title = document.getElementById("machine-modal-title");
  const isEdit = document.getElementById("form-machine-is-edit");
  const idInput = document.getElementById("form-machine-id");

  if (title) title.innerText = `Edit Machine (${machineId})`;
  if (isEdit) isEdit.value = "true";
  if (idInput) idInput.value = machineId;

  document.getElementById("form-machine-name").value = machine.Machine_Name || "";
  document.getElementById("form-machine-serial").value = machine.Serial_Number || "";
  const billEl = document.getElementById("form-machine-bill-number");
  if (billEl) billEl.value = machine.Bill_Number || "";
  document.getElementById("form-machine-windows-key").value = machine.Windows_Key || "";
  document.getElementById("form-machine-office-key").value = machine.Office_Key || "";

  closeMachineDetailsModal();
  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeMachineModal() {
  const modal = document.getElementById("machine-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

function handleMachineFormSubmit(e) {
  e.preventDefault();

  const isEdit = document.getElementById("form-machine-is-edit")?.value === "true";
  const machineId = document.getElementById("form-machine-id")?.value;
  const name = document.getElementById("form-machine-name")?.value.trim();
  const serial = document.getElementById("form-machine-serial")?.value.trim();
  const billNo = document.getElementById("form-machine-bill-number")?.value.trim() || "";
  const winKey = document.getElementById("form-machine-windows-key")?.value.trim().toUpperCase();
  const offKey = document.getElementById("form-machine-office-key")?.value.trim().toUpperCase();

  if (!name || !serial) {
    showToast("Machine Name / Model and Serial Number are required.", "error");
    return;
  }

  const payload = {
    Machine_Name: name,
    Bill_Number: billNo,
    Serial_Number: serial,
    Windows_Key: winKey,
    Office_Key: offKey
  };

  if (isEdit) {
    payload.Machine_ID = machineId;
    sendToStreamlit("update_machine", payload);
  } else {
    sendToStreamlit("add_machine", payload);
  }

  closeMachineModal();
}

function deleteMachine(machineId, skipConfirm = false) {
  if (!hasPermission("machines", "delete")) {
    showToast("Permission denied: Your account does not have permission to delete machines.", "error");
    return;
  }
  const execDelete = () => {
    sendToStreamlit("delete_machine", { Machine_ID: machineId });
  };
  if (skipConfirm) {
    execDelete();
    return;
  }
  openConfirmDeleteModal(
    `Delete Machine ${machineId}?`,
    `Machine ${machineId} will be removed from active machines and archived to the Master Admin Audit Recycle Bin.`,
    execDelete
  );
}

function openMachineDetailsModal(machineId) {
  const machine = (state.machines || []).find(m => m.Machine_ID === machineId);
  if (!machine) return;

  const modal = document.getElementById("machine-details-modal");
  const body = document.getElementById("machine-details-body");
  const editBtn = document.getElementById("btn-edit-from-machine-details");

  if (editBtn) {
    editBtn.onclick = () => openEditMachineModal(machineId);
  }

  const winKeyDisplay = machine.Windows_Key
    ? `<div style="display: flex; align-items: center; justify-content: space-between; background: var(--bg-card); padding: 10px 14px; border: 1px solid var(--border-subtle); border-radius: 8px;">
         <span style="font-family: monospace; font-size: 14px; font-weight: 700; letter-spacing: 0.05em;" id="details-win-key-text">${escapeHtml(machine.Windows_Key)}</span>
         <button type="button" class="btn-secondary" style="padding: 4px 10px; font-size: 12px;" onclick="copyLicenseKey('${escapeHtml(machine.Windows_Key)}', this)">Copy Key</button>
       </div>`
    : `<div style="color: var(--text-muted); font-size: 13px; font-style: italic;">No Windows license key configured.</div>`;

  const offKeyDisplay = machine.Office_Key
    ? `<div style="display: flex; align-items: center; justify-content: space-between; background: var(--bg-card); padding: 10px 14px; border: 1px solid var(--border-subtle); border-radius: 8px;">
         <span style="font-family: monospace; font-size: 14px; font-weight: 700; letter-spacing: 0.05em;" id="details-off-key-text">${escapeHtml(machine.Office_Key)}</span>
         <button type="button" class="btn-secondary" style="padding: 4px 10px; font-size: 12px;" onclick="copyLicenseKey('${escapeHtml(machine.Office_Key)}', this)">Copy Key</button>
       </div>`
    : `<div style="color: var(--text-muted); font-size: 13px; font-style: italic;">No Office license key configured.</div>`;

  if (body) {
    body.innerHTML = `
      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px;">
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Machine ID</div>
          <div style="font-size: 16px; font-weight: 700; color: var(--primary); font-family: monospace;">${escapeHtml(machine.Machine_ID)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Hardware Serial Number</div>
          <div style="font-size: 15px; font-weight: 700; font-family: monospace;">${escapeHtml(machine.Serial_Number)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Machine Name / Model</div>
          <div style="font-size: 15px; font-weight: 600; color: var(--text-primary);">${escapeHtml(machine.Machine_Name)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Bill Number</div>
          <div style="font-size: 15px; font-weight: 600; font-family: monospace; color: var(--text-primary);">${machine.Bill_Number ? `#${escapeHtml(machine.Bill_Number)}` : '—'}</div>
        </div>
      </div>

      <!-- License Keys Display Card -->
      <div style="background: var(--bg-card-subtle); border: 1px solid var(--border-subtle); border-radius: 10px; padding: 18px;">
        <h4 style="margin: 0 0 14px 0; font-size: 14px; font-weight: 700; color: var(--text-primary);">Configured Software License Keys</h4>
        <div style="margin-bottom: 12px;">
          <div style="font-size: 12px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px;">Windows Product Key</div>
          ${winKeyDisplay}
        </div>
        <div>
          <div style="font-size: 12px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px;">Microsoft Office Product Key</div>
          ${offKeyDisplay}
        </div>
      </div>`;
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeMachineDetailsModal() {
  const modal = document.getElementById("machine-details-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

// =========================================================================
// GLOBAL SEARCH INPUT
// =========================================================================

function handleGlobalSearchInput(query) {
  const dropdown = document.getElementById("search-results-dropdown");
  if (!dropdown) return;

  if (!query || query.length < 2) {
    dropdown.classList.remove("show");
    dropdown.innerHTML = "";
    return;
  }

  const q = query.toLowerCase();
  const matchedClaims = (state.claims || []).filter(c =>
    (c.Claim_ID || "").toLowerCase().includes(q) ||
    (c.Bill_Number || "").toLowerCase().includes(q) ||
    (c.Customer_Name || "").toLowerCase().includes(q) ||
    (c.Machine_Name || "").toLowerCase().includes(q) ||
    (c.Serial_Number || "").toLowerCase().includes(q) ||
    (c.Courier_Tracking_ID || "").toLowerCase().includes(q)
  ).slice(0, 4);

  const matchedRepairs = (state.repairs || []).filter(r =>
    (r.Job_Number || "").toLowerCase().includes(q) ||
    (r.Bill_Number || "").toLowerCase().includes(q) ||
    (r.Customer_Name || "").toLowerCase().includes(q) ||
    (r.Machine_Name || "").toLowerCase().includes(q) ||
    (r.Serial_Number || "").toLowerCase().includes(q) ||
    (r.Courier_Tracking_ID || "").toLowerCase().includes(q)
  ).slice(0, 4);

  const matchedMachines = (state.machines || []).filter(m =>
    (m.Machine_ID || "").toLowerCase().includes(q) ||
    (m.Machine_Name || "").toLowerCase().includes(q) ||
    (m.Serial_Number || "").toLowerCase().includes(q) ||
    (m.Customer_Location || "").toLowerCase().includes(q)
  ).slice(0, 4);

  const matchedSales = (state.sales || []).filter(s =>
    (s.Bill_Number || "").toLowerCase().includes(q) ||
    (s.Customer_Name || "").toLowerCase().includes(q) ||
    (s.Items_Summary || "").toLowerCase().includes(q)
  ).slice(0, 4);

  if (matchedClaims.length === 0 && matchedRepairs.length === 0 && matchedMachines.length === 0 && matchedSales.length === 0) {
    dropdown.innerHTML = `<div style="padding: 12px 16px; font-size: 13px; color: var(--text-muted);">No claims, repairs, machines, or invoices matching "${escapeHtml(query)}"</div>`;
    dropdown.classList.add("show");
    return;
  }

  let html = "";
  if (matchedClaims.length > 0) {
    html += `<div style="padding: 8px 14px; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); background: var(--bg-card-subtle);">Warranty Claims</div>`;
    matchedClaims.forEach(c => {
      html += `
        <div style="padding: 10px 14px; border-bottom: 1px solid var(--border-subtle); cursor: pointer;" onclick="openClaimDetailsModal('${escapeHtml(c.Claim_ID)}'); document.getElementById('search-results-dropdown').classList.remove('show');">
          <div style="font-weight: 600; font-size: 13px; color: var(--primary);">${escapeHtml(c.Claim_ID)}: ${escapeHtml(c.Customer_Name)}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(c.Machine_Name)} • S/N: ${escapeHtml(c.Serial_Number)}</div>
        </div>`;
    });
  }

  if (matchedRepairs.length > 0) {
    html += `<div style="padding: 8px 14px; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); background: var(--bg-card-subtle);">Repair Management</div>`;
    matchedRepairs.forEach(r => {
      html += `
        <div style="padding: 10px 14px; border-bottom: 1px solid var(--border-subtle); cursor: pointer;" onclick="openRepairDetailsModal('${escapeHtml(r.Job_Number)}'); document.getElementById('search-results-dropdown').classList.remove('show');">
          <div style="font-weight: 600; font-size: 13px; color: var(--primary);">${escapeHtml(r.Job_Number)}: ${escapeHtml(r.Customer_Name)}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(r.Machine_Name)} • S/N: ${escapeHtml(r.Serial_Number)}</div>
        </div>`;
    });
  }

  if (matchedSales.length > 0) {
    html += `<div style="padding: 8px 14px; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); background: var(--bg-card-subtle);">Sales Invoices</div>`;
    matchedSales.forEach(s => {
      html += `
        <div style="padding: 10px 14px; border-bottom: 1px solid var(--border-subtle); cursor: pointer;" onclick="openInvoiceViewerModal('${escapeHtml(s.Bill_Number)}'); document.getElementById('search-results-dropdown').classList.remove('show');">
          <div style="font-weight: 600; font-size: 13px; color: var(--success);">Bill #${escapeHtml(s.Bill_Number)}: ${escapeHtml(s.Customer_Name)}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(s.Invoice_Date || '')} • ${formatLkr(s.Total_Amount)}</div>
        </div>`;
    });
  }

  if (matchedMachines.length > 0) {
    html += `<div style="padding: 8px 14px; font-size: 11px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); background: var(--bg-card-subtle);">Machines</div>`;
    matchedMachines.forEach(m => {
      html += `
        <div style="padding: 10px 14px; border-bottom: 1px solid var(--border-subtle); cursor: pointer;" onclick="openMachineDetailsModal('${escapeHtml(m.Machine_ID)}'); document.getElementById('search-results-dropdown').classList.remove('show');">
          <div style="font-weight: 600; font-size: 13px; color: var(--text-primary);">${escapeHtml(m.Machine_Name)} (S/N: ${escapeHtml(m.Serial_Number)})</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(m.Customer_Location)}</div>
        </div>`;
    });
  }

  dropdown.innerHTML = html;
  dropdown.classList.add("show");
}

// =========================================================================
// NOTIFICATIONS LIST
// =========================================================================

function renderNotificationsList() {
  const list = document.getElementById("notif-items-list");
  const badge = document.getElementById("notif-count-badge");
  if (!list) return;

  const notifs = state.notifications || [];
  const unread = notifs.filter(n => !n.Is_Read);

  if (badge) {
    if (unread.length > 0) {
      badge.style.display = "inline-flex";
      badge.innerText = unread.length;
    } else {
      badge.style.display = "none";
    }
  }

  if (notifs.length === 0) {
    list.innerHTML = `<div style="padding: 24px; text-align: center; color: var(--text-muted); font-size: 13px;">No notifications.</div>`;
    return;
  }

  const items = notifs.map(n => `
    <div style="padding: 12px 16px; border-bottom: 1px solid var(--border-subtle); background: ${n.Is_Read ? 'transparent' : 'var(--bg-card-subtle)'};">
      <div style="font-size: 13px; font-weight: ${n.Is_Read ? '500' : '700'}; color: var(--text-primary);">${escapeHtml(n.Message || '')}</div>
      <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 4px;">${escapeHtml(n.Created_At || '')}</div>
    </div>`).join("");

  list.innerHTML = items;
}

// =========================================================================
// UTILITIES: TOASTS, ESCAPING, FILE DOWNLOAD
// =========================================================================

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerText = message;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(10px)";
    setTimeout(() => {
      if (toast.parentNode) toast.parentNode.removeChild(toast);
    }, 300);
  }, 4000);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function downloadBase64File(base64Data, filename, mimeType) {
  try {
    const byteCharacters = atob(base64Data);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: mimeType });

    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showToast(`Downloaded: ${filename}`, "info");
  } catch (e) {
    console.error("Download failed:", e);
    showToast("Error processing file download.", "error");
  }
}

// =========================================================================
// TAB 6 & 7: MASTER ADMIN PERMISSIONS & AUDIT RECYCLE BIN
// =========================================================================

function formatPermChips(modPerms, keys = ["view", "add", "edit", "delete"]) {
  const letters = { view: "V", add: "A", edit: "E", delete: "D", export: "EX" };
  return `<div class="perm-chip-row">${keys.map(k => {
    const on = !!(modPerms && modPerms[k]);
    return `<span class="perm-chip ${on ? 'perm-chip-on' : 'perm-chip-off'}" title="${escapeHtml(k)}">${letters[k] || k[0].toUpperCase()}</span>`;
  }).join("")}</div>`;
}

function renderPermissionsTable() {
  const tbody = document.getElementById("permissions-table-body");
  if (!tbody || !isMasterAdmin()) return;

  const users = state.userPermissions || [];
  if (users.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" style="text-align: center; padding: 36px; color: var(--text-muted);">No managed user profiles loaded.</td></tr>`;
    return;
  }

  tbody.innerHTML = users.map(u => {
    const isMaster = !!u.is_master_admin || u.Role_Level === "Master Admin";
    const roleBadge = isMaster
      ? `<span class="badge-processing">Master Admin</span>`
      : (u.Role_Level === "Admin"
        ? `<span class="badge-pending">Admin</span>`
        : `<span class="badge-completed">Staff</span>`);
    const statusBadge = u.Is_Active === false
      ? `<span class="badge-overdue">Disabled</span>`
      : `<span class="badge-completed">Active</span>`;
    const perms = u.permissions || {};

    return `
      <tr>
        <td>
          <div style="font-weight: 700; color: var(--text-primary);">${escapeHtml(u.Display_Name || '')}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(u.User_Email || '')}</div>
        </td>
        <td>${roleBadge}</td>
        <td>${formatPermChips(perms.claims)}</td>
        <td>${formatPermChips(perms.repairs || perms.claims)}</td>
        <td>${formatPermChips(perms.machines)}</td>
        <td>${formatPermChips(perms.sales)}</td>
        <td>${formatPermChips(perms.reports, ["view", "export"])}</td>
        <td>${statusBadge}</td>
        <td style="text-align: right; white-space: nowrap;">
          ${isMaster
        ? `<span style="font-size: 12px; color: var(--text-muted); font-weight: 600;">Full Control (Locked)</span>`
        : `<button type="button" class="btn-secondary" style="padding: 4px 10px; font-size: 12px;" onclick="openUserPermissionModal('${escapeHtml(u.User_Email)}')">Edit Access</button>`}
        </td>
      </tr>
    `;
  }).join("");
  notifyFrameHeight();
}

function setModalPermissionCheckboxes(perms) {
  const p = perms || {};
  const setCb = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.checked = !!val;
  };
  ["claims", "repairs", "machines", "sales"].forEach(mod => {
    ["view", "add", "edit", "delete"].forEach(act => {
      setCb(`perm-${mod}-${act}`, p[mod] ? p[mod][act] : (act !== "delete"));
    });
  });
  setCb("perm-reports-view", p.reports ? p.reports.view : true);
  setCb("perm-reports-export", p.reports ? p.reports.export : true);
}

function applyPermissionPresetToModal() {
  const roleVal = document.getElementById("form-perm-role")?.value || "Staff";
  const allowDel = roleVal === "Admin";
  setModalPermissionCheckboxes({
    claims: { view: true, add: true, edit: true, delete: allowDel },
    repairs: { view: true, add: true, edit: true, delete: allowDel },
    machines: { view: true, add: true, edit: true, delete: allowDel },
    sales: { view: true, add: true, edit: true, delete: allowDel },
    reports: { view: true, export: true }
  });
}

function openUserPermissionModal(editEmail = null) {
  if (!isMasterAdmin()) {
    showToast("Only Master Admin can manage user permissions.", "error");
    return;
  }

  const modal = document.getElementById("user-permission-modal");
  const titleEl = document.getElementById("perm-modal-title");
  const isEditEl = document.getElementById("form-perm-is-edit");
  const emailEl = document.getElementById("form-perm-email");
  const nameEl = document.getElementById("form-perm-name");
  const pwdEl = document.getElementById("form-perm-password");
  const roleEl = document.getElementById("form-perm-role");
  const activeEl = document.getElementById("form-perm-active");

  if (editEmail) {
    const user = (state.userPermissions || []).find(u => String(u.User_Email).toLowerCase() === String(editEmail).toLowerCase());
    if (!user) return;
    if (titleEl) titleEl.innerText = `Configure Permissions — ${user.Display_Name || user.User_Email}`;
    if (isEditEl) isEditEl.value = "true";
    if (emailEl) { emailEl.value = user.User_Email || ""; emailEl.readOnly = true; }
    if (nameEl) nameEl.value = user.Display_Name || "";
    if (pwdEl) pwdEl.value = "";
    if (roleEl) roleEl.value = user.Role_Level === "Admin" ? "Admin" : "Staff";
    if (activeEl) activeEl.checked = user.Is_Active !== false;
    setModalPermissionCheckboxes(user.permissions);
  } else {
    if (titleEl) titleEl.innerText = "Add User / Admin Account";
    if (isEditEl) isEditEl.value = "false";
    if (emailEl) { emailEl.value = ""; emailEl.readOnly = false; }
    if (nameEl) nameEl.value = "";
    if (pwdEl) pwdEl.value = "";
    if (roleEl) roleEl.value = "Admin";
    if (activeEl) activeEl.checked = true;
    applyPermissionPresetToModal();
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeUserPermissionModal() {
  const modal = document.getElementById("user-permission-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

function handleUserPermissionSubmit(e) {
  e.preventDefault();
  if (!isMasterAdmin()) {
    showToast("Only Master Admin can save user permissions.", "error");
    return;
  }

  const isEdit = document.getElementById("form-perm-is-edit")?.value === "true";
  const email = (document.getElementById("form-perm-email")?.value || "").trim().toLowerCase();
  const displayName = (document.getElementById("form-perm-name")?.value || "").trim();
  const password = document.getElementById("form-perm-password")?.value || "";
  const roleLevel = document.getElementById("form-perm-role")?.value || "Staff";
  const isActive = !!document.getElementById("form-perm-active")?.checked;

  if (!email || !displayName) {
    showToast("User Email and Display Name are required.", "error");
    return;
  }
  if (!isEdit && password && password.length < 6) {
    showToast("Password must be at least 6 characters long.", "error");
    return;
  }

  const getCb = (id) => !!document.getElementById(id)?.checked;
  const permissions = {
    claims: { view: getCb("perm-claims-view"), add: getCb("perm-claims-add"), edit: getCb("perm-claims-edit"), delete: getCb("perm-claims-delete") },
    repairs: { view: getCb("perm-repairs-view"), add: getCb("perm-repairs-add"), edit: getCb("perm-repairs-edit"), delete: getCb("perm-repairs-delete") },
    machines: { view: getCb("perm-machines-view"), add: getCb("perm-machines-add"), edit: getCb("perm-machines-edit"), delete: getCb("perm-machines-delete") },
    sales: { view: getCb("perm-sales-view"), add: getCb("perm-sales-add"), edit: getCb("perm-sales-edit"), delete: getCb("perm-sales-delete") },
    reports: { view: getCb("perm-reports-view"), export: getCb("perm-reports-export") }
  };

  sendToStreamlit("save_user_permissions", {
    User_Email: email,
    Display_Name: displayName,
    Role_Level: roleLevel,
    Is_Active: isActive,
    password: password,
    create_in_firebase: !!password,
    permissions: permissions
  });
  closeUserPermissionModal();
}

function resetRecycleBinFilters() {
  const s = document.getElementById("recycle-filter-search");
  const t = document.getElementById("recycle-filter-type");
  const u = document.getElementById("recycle-filter-user");
  if (s) s.value = "";
  if (t) t.value = "all";
  if (u) u.value = "all";
  renderRecycleBinTable();
}

function renderRecycleBinTable() {
  const tbody = document.getElementById("recycle-bin-table-body");
  const countEl = document.getElementById("recycle-count-label");
  const userSelect = document.getElementById("recycle-filter-user");
  if (!tbody || !isMasterAdmin()) return;

  const entries = state.recycleBin || [];

  if (userSelect) {
    const prev = userSelect.value || "all";
    const emails = Array.from(new Set(entries.map(r => String(r.Deleted_By_Email || "").trim()).filter(Boolean)));
    userSelect.innerHTML = `<option value="all">Deleted By: Everyone</option>` + emails.map(em => `<option value="${escapeHtml(em)}">${escapeHtml(em)}</option>`).join("");
    if (emails.includes(prev)) userSelect.value = prev;
  }

  const q = (document.getElementById("recycle-filter-search")?.value || "").trim().toLowerCase();
  const typeF = document.getElementById("recycle-filter-type")?.value || "all";
  const userF = (userSelect?.value || "all").toLowerCase();

  const filtered = entries.filter(item => {
    if (typeF !== "all" && String(item.Entity_Type || "") !== typeF) return false;
    if (userF !== "all" && String(item.Deleted_By_Email || "").toLowerCase() !== userF) return false;
    if (q) {
      const hay = `${item.Trash_ID} ${item.Entity_Type} ${item.Record_ID} ${item.Summary} ${item.Deleted_By_Email} ${item.Deleted_By_Name} ${item.Original_Data_JSON || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (countEl) countEl.innerText = filtered.length;

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 36px; color: var(--text-muted);">No deleted records found matching your filter criteria.</td></tr>`;
    notifyFrameHeight();
    return;
  }

  tbody.innerHTML = filtered.map(item => {
    const typePill = item.Entity_Type === "Sale"
      ? `<span class="badge-completed">Sale</span>`
      : (item.Entity_Type === "Machine" ? `<span class="badge-processing">Machine</span>`
        : (item.Entity_Type === "Repair" ? `<span class="badge-due-soon">Repair</span>` : `<span class="badge-pending">Claim</span>`));
    const dtText = String(item.Deleted_At || "").replace("T", " ").substring(0, 19);

    return `
      <tr>
        <td style="font-family: monospace; font-weight: 700; color: var(--primary);">${escapeHtml(item.Trash_ID)}</td>
        <td>${typePill}</td>
        <td style="font-family: monospace; font-weight: 600;">${escapeHtml(item.Record_ID)}</td>
        <td style="max-width: 280px; white-space: normal; font-size: 12.5px;">${escapeHtml(item.Summary || '—')}</td>
        <td>
          <div style="font-weight: 700; font-size: 12.5px; color: var(--text-primary);">${escapeHtml(item.Deleted_By_Name || 'User')}</div>
          <div style="font-size: 11px; color: var(--text-muted);">${escapeHtml(item.Deleted_By_Email || '')} • ${escapeHtml(item.Deleted_By_Role || '')}</div>
        </td>
        <td style="font-size: 12px; white-space: nowrap;">${escapeHtml(dtText)}</td>
        <td style="text-align: right;">
          <button type="button" class="btn-secondary" style="padding: 4px 10px; font-size: 12px;" onclick="openRecycleSnapshotModal('${escapeHtml(item.Trash_ID)}')">Inspect</button>
        </td>
      </tr>
    `;
  }).join("");
  notifyFrameHeight();
}

function openRecycleSnapshotModal(trashId) {
  if (!isMasterAdmin()) return;
  const item = (state.recycleBin || []).find(r => r.Trash_ID === trashId);
  if (!item) return;

  const modal = document.getElementById("recycle-snapshot-modal");
  const body = document.getElementById("recycle-snapshot-body");
  let orig = item.original_data || {};
  if ((!orig || Object.keys(orig).length === 0) && item.Original_Data_JSON) {
    try { orig = JSON.parse(item.Original_Data_JSON); } catch (e) { orig = {}; }
  }

  const rows = Object.entries(orig).map(([k, v]) => `
    <tr>
      <td style="font-weight: 700; color: var(--text-secondary); width: 34%; vertical-align: top;">${escapeHtml(k)}</td>
      <td style="word-break: break-word; font-family: ${typeof v === 'string' && v.startsWith('[') ? 'monospace' : 'inherit'}; font-size: 12.5px;">${escapeHtml(v === null || v === undefined || v === "" ? "—" : String(v))}</td>
    </tr>
  `).join("");

  if (body) {
    body.innerHTML = `
      <div style="background: var(--bg-card-subtle); border: 1px solid var(--border-subtle); border-radius: 10px; padding: 12px 14px; margin-bottom: 14px; font-size: 12.5px;">
        <div><strong>Trash ID:</strong> ${escapeHtml(item.Trash_ID)} • <strong>Type:</strong> ${escapeHtml(item.Entity_Type)} • <strong>Record ID:</strong> ${escapeHtml(item.Record_ID)}</div>
        <div style="margin-top: 4px;"><strong>Deleted By:</strong> ${escapeHtml(item.Deleted_By_Name)} (${escapeHtml(item.Deleted_By_Email)}, ${escapeHtml(item.Deleted_By_Role)}) on <strong>${escapeHtml(String(item.Deleted_At || '').replace('T', ' ').substring(0, 19))}</strong></div>
      </div>
      <div class="table-responsive" style="max-height: 360px; overflow-y: auto;">
        <table class="data-table">
          <thead><tr><th>Field Name</th><th>Archived Value</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeRecycleSnapshotModal() {
  const modal = document.getElementById("recycle-snapshot-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}
