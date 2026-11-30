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
  machines: [],
  devices: [],
  notifications: [],
  analytics: {},
  claimsAnalytics: {},
  cloudSync: { configured: false, email: null, status: "Local Storage" },
  activeTab: "dashboard",
  
  claimsFilters: {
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
  autoLoginAttempted: false,
  isStreamlitConnected: false,
  theme: "light",
  sidebarCollapsed: false
};

// =========================================================================
// Streamlit Custom Component Protocol Bridge
// =========================================================================

function sendToStreamlit(action, payload = {}) {
  const message = {
    isStreamlitMessage: true,
    type: "streamlit:setComponentValue",
    value: {
      action: action,
      payload: payload,
      requestId: Date.now() + "_" + Math.random().toString(36).substring(2, 9),
    }
  };
  window.parent.postMessage(message, "*");
}

function notifyFrameHeight() {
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
window.addEventListener("message", function(event) {
  if (!event.data) return;
  if (event.data.type === "streamlit:render") {
    state.isStreamlitConnected = true;
    const args = event.data.args || {};
    const serverState = args.state || args.args || args;
    applyServerState(serverState);
  }
});

window.addEventListener("load", function() {
  window.parent.postMessage({
    isStreamlitMessage: true,
    type: "streamlit:componentReady",
    apiVersion: 1
  }, "*");
  notifyFrameHeight();
});

document.addEventListener("DOMContentLoaded", function() {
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

  state.authenticated = !!serverState.authenticated;
  state.user = serverState.user || null;

  if (serverState.claims) state.claims = serverState.claims;
  if (serverState.machines) state.machines = serverState.machines;
  if (serverState.devices) state.devices = serverState.devices;
  if (serverState.notifications) state.notifications = serverState.notifications;
  if (serverState.analytics) state.analytics = serverState.analytics;
  if (serverState.claims_analytics) state.claimsAnalytics = serverState.claims_analytics;
  if (serverState.cloud_sync) state.cloudSync = serverState.cloud_sync;

  // Persist session token if authenticated
  if (state.authenticated && state.user && state.user.token) {
    try {
      localStorage.setItem("equipguard_session_token", state.user.token);
    } catch(e) {}
  }

  // Handle server-side errors
  if (serverState.error) {
    try {
      localStorage.removeItem("equipguard_session_token");
    } catch(e) {}
    showLoginAlert(serverState.error);
    const submitBtn = document.getElementById("btn-login-submit");
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.innerHTML = `<span>Sign In to Dashboard</span><svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>`;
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

  // Handle direct file download requested from backend
  if (serverState.download_payload && serverState.download_payload.data) {
    downloadBase64File(
      serverState.download_payload.data,
      serverState.download_payload.filename,
      serverState.download_payload.mime
    );
    sendToStreamlit("clear_download_payload");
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
    } catch(e) {}
  }

  // Render proper view based on authentication status
  if (state.authenticated && state.user) {
    showAppView();
    updateUserInfoUI();
    updateCloudSyncUI();
    try { renderDashboard(); } catch (e) { console.warn("renderDashboard:", e); }
    try { renderClaimsTable(); } catch (e) { console.warn("renderClaimsTable:", e); }
    try { renderMachinesTable(); } catch (e) { console.warn("renderMachinesTable:", e); }
    try { renderDevicesTable(); } catch (e) { console.warn("renderDevicesTable:", e); }
    try { renderNotificationsList(); } catch (e) { console.warn("renderNotificationsList:", e); }
    try { renderReportsView(); } catch (e) { console.warn("renderReportsView:", e); }
  } else {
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
  } catch(e) {}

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
  } catch(e) {}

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
    try { renderDashboardCharts(); } catch(e) {}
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
  } catch(e) {}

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
  } catch(e) {}
  notifyFrameHeight();
}

// =========================================================================
// Animated Count-Up for Metric Numbers
// =========================================================================

function animateCountUp(elementId, targetValue, duration = 600) {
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
  } else if (tabName === "machines") {
    renderMachinesTable();
  } else if (tabName === "devices") {
    renderDevicesTable();
  } else if (tabName === "reports") {
    renderReportsView();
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
        closeDeviceModal();
        closeDeviceDetailsModal();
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
      closeDeviceModal();
      closeDeviceDetailsModal();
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

  // Claim Form Submission
  const claimForm = document.getElementById("claim-form");
  if (claimForm) {
    claimForm.addEventListener("submit", handleClaimFormSubmit);
  }

  // Machine Form Submission
  const machineForm = document.getElementById("machine-form");
  if (machineForm) {
    machineForm.addEventListener("submit", handleMachineFormSubmit);
  }

  // Legacy Device Form Submission
  const deviceForm = document.getElementById("device-form");
  if (deviceForm) {
    deviceForm.addEventListener("submit", handleDeviceFormSubmit);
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

function handleLogout() {
  try {
    localStorage.removeItem("equipguard_session_token");
  } catch(e) {}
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
    avatarEl.src = `https://api.dicebear.com/7.x/initials/svg?seed=${seed}&backgroundColor=2563EB&textColor=FFFFFF&fontWeight=700`;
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
// TAB 1: EXECUTIVE DASHBOARD RENDERING
// =========================================================================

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
    if (status === "pending" || status === "processing") {
      pendingCount++;
    } else if (status === "completed") {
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
        else if (s === "processing") processing++;
        else if (s === "completed") completed++;
        else other++;
      }
    });

    if (state.charts.claimStatus) {
      state.charts.claimStatus.destroy();
    }

    state.charts.claimStatus = new Chart(claimCtx, {
      type: "doughnut",
      data: {
        labels: ["Pending", "Processing", "Completed", "Overdue (>14d)", "Other"],
        datasets: [{
          data: [pending, processing, completed, overdue, other],
          backgroundColor: ["#3B82F6", "#8B5CF6", "#10B981", "#EF4444", "#64748B"],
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
          backgroundColor: "#4F46E5",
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
  // Filter active claims (not completed)
  const active = claims.filter(c => (c.Claim_Status || "").toLowerCase() !== "completed");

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

    const courierInfo = c.Courier_Details ? ` • Courier: ${escapeHtml(c.Courier_Details)}` : "";

    return `
      <div class="expiring-item ${c.is_overdue ? 'row-overdue' : ''}" style="cursor: pointer; padding: 12px 14px; border-radius: 8px; margin-bottom: 8px;" onclick="openClaimDetailsModal('${escapeHtml(c.Claim_ID)}')">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
          <div>
            <div style="display: flex; align-items: center; gap: 8px;">
              <span style="font-weight: 700; font-size: 13px; color: var(--primary);">${escapeHtml(c.Claim_ID)}</span>
              <span style="font-weight: 600; font-size: 13.5px; color: var(--text-primary);">${escapeHtml(c.Customer_Name)}</span>
              ${slaBadge}
            </div>
            <div style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">
              ${escapeHtml(c.Machine_Name)} (S/N: ${escapeHtml(c.Serial_Number)})${courierInfo}
            </div>
          </div>
          <div style="text-align: right; white-space: nowrap;">
            <div style="font-size: 11.5px; color: var(--text-muted);">Claim Date: ${escapeHtml(c.Claim_Date || '')}</div>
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

  const notifs = state.notifications || [];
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
// TAB 2: WARRANTY CLAIMS TABLE (14-DAY SLA TRACKING)
// =========================================================================

function renderClaimsTable() {
  const tbody = document.getElementById("claims-table-body");
  const countLabel = document.getElementById("claims-count-label");
  if (!tbody) return;

  let claims = [...(state.claims || [])];

  // 1. Status Filter
  const statusFilter = state.claimsFilters.status;
  if (statusFilter && statusFilter !== "all") {
    if (statusFilter === "overdue") {
      claims = claims.filter(c => c.is_overdue);
    } else if (statusFilter === "due_soon") {
      claims = claims.filter(c => c.is_due_soon);
    } else {
      claims = claims.filter(c => (c.Claim_Status || "").toLowerCase() === statusFilter.toLowerCase());
    }
  }

  // 2. Date Range Filter
  const startDate = state.claimsFilters.startDate;
  const endDate = state.claimsFilters.endDate;

  if (startDate) {
    claims = claims.filter(c => c.Claim_Date && c.Claim_Date >= startDate);
  }
  if (endDate) {
    claims = claims.filter(c => c.Claim_Date && c.Claim_Date <= endDate);
  }

  // 3. Search Filter
  const query = (state.claimsFilters.search || "").toLowerCase().trim();
  if (query) {
    claims = claims.filter(c =>
      (c.Claim_ID || "").toLowerCase().includes(query) ||
      (c.Customer_Name || "").toLowerCase().includes(query) ||
      (c.Customer_Contact || "").toLowerCase().includes(query) ||
      (c.Machine_Name || "").toLowerCase().includes(query) ||
      (c.Serial_Number || "").toLowerCase().includes(query) ||
      (c.Courier_Details || "").toLowerCase().includes(query) ||
      (c.Remarks || "").toLowerCase().includes(query)
    );
  }

  if (countLabel) countLabel.innerText = claims.length;

  if (claims.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="9" style="text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px;">
          No warranty claims found matching your filter criteria.
        </td>
      </tr>`;
    notifyFrameHeight();
    return;
  }

  const rowsHtml = claims.map(c => {
    // SLA Remaining Cell
    let slaCell = "";
    const isCompleted = (c.Claim_Status || "").toLowerCase() === "completed";

    if (isCompleted) {
      slaCell = `<span class="badge-completed">✓ Completed</span><div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Closed ${escapeHtml(c.Completed_Date || '')}</div>`;
    } else if (c.is_overdue) {
      slaCell = `<span class="badge-overdue">⚠️ Overdue by ${c.days_overdue || Math.abs(c.days_remaining)}d</span>
                 <div style="font-size: 11px; color: var(--danger); font-weight: 600; margin-top: 2px;">Deadline: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    } else if (c.is_due_soon) {
      slaCell = `<span class="badge-due-soon">⏱️ ${c.days_remaining}d left</span>
                 <div style="font-size: 11px; color: var(--warning); margin-top: 2px;">Deadline: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    } else {
      slaCell = `<span style="font-weight: 600; font-size: 13px;">${c.days_remaining} days left</span>
                 <div style="font-size: 11px; color: var(--text-muted); margin-top: 2px;">Deadline: ${escapeHtml(c.Deadline_Date || '')}</div>`;
    }

    // Status Badge
    let statusBadge = "";
    const s = (c.Claim_Status || "Pending").toLowerCase();
    if (s === "pending") statusBadge = `<span class="badge-pending">Pending</span>`;
    else if (s === "processing") statusBadge = `<span class="badge-processing">Processing</span>`;
    else if (s === "completed") statusBadge = `<span class="badge-completed">Completed</span>`;
    else if (s === "rejected") statusBadge = `<span class="badge-overdue">Rejected</span>`;
    else statusBadge = `<span class="badge-pending">${escapeHtml(c.Claim_Status || 'Pending')}</span>`;

    return `
      <tr class="${c.is_overdue && !isCompleted ? 'row-overdue' : ''}">
        <td style="font-weight: 700; color: var(--primary); font-family: monospace; font-size: 13px;">
          ${escapeHtml(c.Claim_ID)}
        </td>
        <td>
          <div style="font-weight: 600; color: var(--text-primary);">${escapeHtml(c.Customer_Name)}</div>
          <div style="font-size: 12px; color: var(--text-muted);">${escapeHtml(c.Customer_Contact)}</div>
        </td>
        <td>
          <div style="font-weight: 500; color: var(--text-primary);">${escapeHtml(c.Machine_Name)}</div>
        </td>
        <td style="font-family: monospace; font-size: 12.5px;">
          ${escapeHtml(c.Serial_Number)}
        </td>
        <td style="white-space: nowrap; font-size: 13px;">
          ${escapeHtml(c.Claim_Date || '—')}
        </td>
        <td>
          ${slaCell}
        </td>
        <td style="font-size: 12.5px; max-width: 180px; white-space: normal; line-height: 1.3;">
          ${c.Courier_Details ? escapeHtml(c.Courier_Details) : '<span style="color: var(--text-muted);">—</span>'}
        </td>
        <td>
          ${statusBadge}
        </td>
        <td style="text-align: right; white-space: nowrap;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openClaimDetailsModal('${escapeHtml(c.Claim_ID)}')">View</button>
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openEditClaimModal('${escapeHtml(c.Claim_ID)}')">Edit</button>
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px; color: var(--danger);" onclick="deleteClaim('${escapeHtml(c.Claim_ID)}')">Delete</button>
          </div>
        </td>
      </tr>`;
  }).join("");

  tbody.innerHTML = rowsHtml;
  notifyFrameHeight();
}

function applyClaimsDateFilter() {
  const startEl = document.getElementById("claim-filter-start-date");
  const endEl = document.getElementById("claim-filter-end-date");
  state.claimsFilters.startDate = startEl ? startEl.value : "";
  state.claimsFilters.endDate = endEl ? endEl.value : "";
  renderClaimsTable();
}

function resetClaimsDateFilter() {
  const startEl = document.getElementById("claim-filter-start-date");
  const endEl = document.getElementById("claim-filter-end-date");
  if (startEl) startEl.value = "";
  if (endEl) endEl.value = "";
  state.claimsFilters.startDate = "";
  state.claimsFilters.endDate = "";
  renderClaimsTable();
}

function setClaimsFilterStatus(status) {
  state.claimsFilters.status = status;
  document.querySelectorAll(".claim-quick-filter").forEach(btn => {
    if (btn.getAttribute("data-claim-status") === status) {
      btn.classList.add("active");
    } else {
      btn.classList.remove("active");
    }
  });
  renderClaimsTable();
}

function exportClaimsFiltered(format) {
  const startDate = document.getElementById("claim-filter-start-date")?.value || null;
  const endDate = document.getElementById("claim-filter-end-date")?.value || null;

  if (format === "excel") {
    sendToStreamlit("export_claims_excel", { start_date: startDate, end_date: endDate });
    showToast("Generating filtered claims Excel export...", "info");
  } else {
    sendToStreamlit("export_claims_pdf", { start_date: startDate, end_date: endDate });
    showToast("Generating filtered claims PDF report...", "info");
  }
}

// =========================================================================
// TAB 3: MACHINES & SOFTWARE LICENSE KEYS MANAGEMENT
// =========================================================================

function renderMachinesTable() {
  const tbody = document.getElementById("machines-table-body");
  const countLabel = document.getElementById("machines-count-label");
  if (!tbody) return;

  let machines = [...(state.machines || [])];

  // 1. Category Filter
  const catFilter = document.getElementById("machine-filter-category")?.value || "all";
  if (catFilter !== "all") {
    machines = machines.filter(m => (m.Category || "").toLowerCase() === catFilter.toLowerCase());
  }

  // 2. License Key Filter
  const licFilter = document.getElementById("machine-filter-license")?.value || "all";
  if (licFilter === "both") {
    machines = machines.filter(m => m.Windows_Key && m.Windows_Key.trim() && m.Office_Key && m.Office_Key.trim());
  } else if (licFilter === "windows") {
    machines = machines.filter(m => m.Windows_Key && m.Windows_Key.trim());
  } else if (licFilter === "office") {
    machines = machines.filter(m => m.Office_Key && m.Office_Key.trim());
  } else if (licFilter === "none") {
    machines = machines.filter(m => (!m.Windows_Key || !m.Windows_Key.trim()) && (!m.Office_Key || !m.Office_Key.trim()));
  }

  // 3. Date Range Filter (Purchase Date)
  const startDate = document.getElementById("machine-filter-start-date")?.value;
  const endDate = document.getElementById("machine-filter-end-date")?.value;
  if (startDate) {
    machines = machines.filter(m => m.Purchase_Date && m.Purchase_Date >= startDate);
  }
  if (endDate) {
    machines = machines.filter(m => m.Purchase_Date && m.Purchase_Date <= endDate);
  }

  // 4. Search Filter
  const query = (state.machinesFilters.search || "").toLowerCase().trim();
  if (query) {
    machines = machines.filter(m =>
      (m.Machine_ID || "").toLowerCase().includes(query) ||
      (m.Machine_Name || "").toLowerCase().includes(query) ||
      (m.Serial_Number || "").toLowerCase().includes(query) ||
      (m.Customer_Location || "").toLowerCase().includes(query) ||
      (m.Windows_Key || "").toLowerCase().includes(query) ||
      (m.Office_Key || "").toLowerCase().includes(query) ||
      (m.Notes || "").toLowerCase().includes(query)
    );
  }

  if (countLabel) countLabel.innerText = machines.length;

  if (machines.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="9" style="text-align: center; padding: 40px; color: var(--text-muted); font-size: 14px;">
          No hardware machines found matching your filter criteria.
        </td>
      </tr>`;
    notifyFrameHeight();
    return;
  }

  const rowsHtml = machines.map(m => {
    // Mask Windows Key
    const winKeyDisplay = m.Windows_Key && m.Windows_Key.trim()
      ? `<span class="license-key-tag" id="key-win-${escapeHtml(m.Machine_ID)}">
           <span class="key-text">${maskKey(m.Windows_Key)}</span>
           <button type="button" class="btn-copy-key" onclick="copyLicenseKey('${escapeHtml(m.Windows_Key)}', this)" title="Copy Windows Key">
             <svg width="13" height="13" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
           </button>
         </span>`
      : `<span style="color: var(--text-muted); font-size: 13px;">—</span>`;

    // Mask Office Key
    const offKeyDisplay = m.Office_Key && m.Office_Key.trim()
      ? `<span class="license-key-tag" id="key-off-${escapeHtml(m.Machine_ID)}">
           <span class="key-text">${maskKey(m.Office_Key)}</span>
           <button type="button" class="btn-copy-key" onclick="copyLicenseKey('${escapeHtml(m.Office_Key)}', this)" title="Copy Office Key">
             <svg width="13" height="13" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
           </button>
         </span>`
      : `<span style="color: var(--text-muted); font-size: 13px;">—</span>`;

    return `
      <tr>
        <td style="font-weight: 700; color: var(--primary); font-family: monospace; font-size: 13px;">
          ${escapeHtml(m.Machine_ID)}
        </td>
        <td>
          <div style="font-weight: 600; color: var(--text-primary);">${escapeHtml(m.Machine_Name)}</div>
          <div style="font-size: 11.5px; color: var(--text-muted);">${escapeHtml(m.Brand || '')} ${escapeHtml(m.Model_Number || '')}</div>
        </td>
        <td style="font-family: monospace; font-size: 13px; font-weight: 600;">
          ${escapeHtml(m.Serial_Number)}
        </td>
        <td style="font-size: 13px; color: var(--text-primary);">
          ${escapeHtml(m.Customer_Location)}
        </td>
        <td>
          <span class="badge-pending" style="font-size: 11px;">${escapeHtml(m.Category || 'Other')}</span>
        </td>
        <td>
          ${winKeyDisplay}
        </td>
        <td>
          ${offKeyDisplay}
        </td>
        <td style="white-space: nowrap; font-size: 12.5px;">
          ${escapeHtml(m.Purchase_Date || '—')}
        </td>
        <td style="text-align: right; white-space: nowrap;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openMachineDetailsModal('${escapeHtml(m.Machine_ID)}')">View</button>
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openEditMachineModal('${escapeHtml(m.Machine_ID)}')">Edit</button>
            <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px; color: var(--danger);" onclick="deleteMachine('${escapeHtml(m.Machine_ID)}')">Delete</button>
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

function exportMachinesFiltered(format) {
  const startDate = document.getElementById("machine-filter-start-date")?.value || null;
  const endDate = document.getElementById("machine-filter-end-date")?.value || null;

  if (format === "excel") {
    sendToStreamlit("export_machines_excel", { start_date: startDate, end_date: endDate });
    showToast("Generating filtered machines Excel export...", "info");
  } else {
    sendToStreamlit("export_machines_pdf", { start_date: startDate, end_date: endDate });
    showToast("Generating filtered machines PDF report...", "info");
  }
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
// TAB 4: REPORTS & EXPORT CENTER
// =========================================================================

function renderReportsView() {
  const claims = state.claims || [];
  const machines = state.machines || [];

  const totalClaims = claims.length;
  const overdueCount = claims.filter(c => c.is_overdue).length;
  const totalMachines = machines.length;

  let totalKeys = 0;
  machines.forEach(m => {
    if (m.Windows_Key && m.Windows_Key.trim()) totalKeys++;
    if (m.Office_Key && m.Office_Key.trim()) totalKeys++;
  });

  animateCountUp("report-metric-total-claims", totalClaims);
  animateCountUp("report-metric-overdue", overdueCount);
  animateCountUp("report-metric-total-mac", totalMachines);
  animateCountUp("report-metric-total-keys", totalKeys);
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
}

function triggerReportExport(format) {
  const dataset = document.getElementById("report-dataset-select")?.value || "claims";
  const startDate = document.getElementById("report-export-start-date")?.value || null;
  const endDate = document.getElementById("report-export-end-date")?.value || null;

  if (dataset === "claims") {
    sendToStreamlit(format === "excel" ? "export_claims_excel" : "export_claims_pdf", {
      start_date: startDate,
      end_date: endDate
    });
    showToast(`Generating filtered warranty claims ${format.toUpperCase()} export...`, "info");
  } else if (dataset === "machines") {
    sendToStreamlit(format === "excel" ? "export_machines_excel" : "export_machines_pdf", {
      start_date: startDate,
      end_date: endDate
    });
    showToast(`Generating filtered machines & licenses ${format.toUpperCase()} export...`, "info");
  } else {
    sendToStreamlit(format === "excel" ? "export_excel" : "export_pdf", {});
    showToast(`Generating device inventory ${format.toUpperCase()} export...`, "info");
  }
}

// =========================================================================
// CLAIM MODALS: ADD, EDIT, DETAILS
// =========================================================================

function openAddClaimModal() {
  const modal = document.getElementById("claim-modal");
  const title = document.getElementById("claim-modal-title");
  const isEdit = document.getElementById("form-claim-is-edit");
  const idInput = document.getElementById("form-claim-id");
  const dateInput = document.getElementById("form-claim-date");

  if (title) title.innerText = "Create Warranty Claim";
  if (isEdit) isEdit.value = "false";

  // Pre-calculate next ID preview
  const nextIdNum = (state.claims || []).length + 1001;
  if (idInput) idInput.value = `CLM-${nextIdNum} (Auto)`;

  const todayIso = new Date().toISOString().substring(0, 10);
  if (dateInput) dateInput.value = todayIso;

  // Clear inputs
  document.getElementById("form-claim-customer-name").value = "";
  document.getElementById("form-claim-customer-contact").value = "";
  document.getElementById("form-claim-machine-name").value = "";
  document.getElementById("form-claim-serial-number").value = "";
  document.getElementById("form-claim-courier").value = "";
  document.getElementById("form-claim-status").value = "Pending";
  document.getElementById("form-claim-remarks").value = "";

  recalculateClaimDeadline();
  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function openEditClaimModal(claimId) {
  const claim = (state.claims || []).find(c => c.Claim_ID === claimId);
  if (!claim) return;

  const modal = document.getElementById("claim-modal");
  const title = document.getElementById("claim-modal-title");
  const isEdit = document.getElementById("form-claim-is-edit");
  const idInput = document.getElementById("form-claim-id");

  if (title) title.innerText = `Edit Warranty Claim (${claimId})`;
  if (isEdit) isEdit.value = "true";
  if (idInput) idInput.value = claimId;

  document.getElementById("form-claim-customer-name").value = claim.Customer_Name || "";
  document.getElementById("form-claim-customer-contact").value = claim.Customer_Contact || "";
  document.getElementById("form-claim-machine-name").value = claim.Machine_Name || "";
  document.getElementById("form-claim-serial-number").value = claim.Serial_Number || "";
  document.getElementById("form-claim-date").value = claim.Claim_Date || "";
  document.getElementById("form-claim-courier").value = claim.Courier_Details || "";
  document.getElementById("form-claim-status").value = claim.Claim_Status || "Pending";
  document.getElementById("form-claim-remarks").value = claim.Remarks || "";

  recalculateClaimDeadline();
  closeClaimDetailsModal();
  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeClaimModal() {
  const modal = document.getElementById("claim-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

function recalculateClaimDeadline() {
  const dateInput = document.getElementById("form-claim-date");
  const deadlineInput = document.getElementById("form-claim-deadline");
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

function handleClaimFormSubmit(e) {
  e.preventDefault();

  const isEdit = document.getElementById("form-claim-is-edit")?.value === "true";
  const claimId = document.getElementById("form-claim-id")?.value;
  const customerName = document.getElementById("form-claim-customer-name")?.value.trim();
  const customerContact = document.getElementById("form-claim-customer-contact")?.value.trim();
  const machineName = document.getElementById("form-claim-machine-name")?.value.trim();
  const serialNumber = document.getElementById("form-claim-serial-number")?.value.trim();
  const claimDate = document.getElementById("form-claim-date")?.value;
  const courier = document.getElementById("form-claim-courier")?.value.trim();
  const status = document.getElementById("form-claim-status")?.value;
  const remarks = document.getElementById("form-claim-remarks")?.value.trim();

  if (!customerName || !customerContact || !machineName || !serialNumber || !claimDate) {
    showToast("Please fill all required claim fields.", "error");
    return;
  }

  const payload = {
    Customer_Name: customerName,
    Customer_Contact: customerContact,
    Machine_Name: machineName,
    Serial_Number: serialNumber,
    Claim_Date: claimDate,
    Courier_Details: courier,
    Claim_Status: status,
    Remarks: remarks
  };

  if (isEdit) {
    payload.Claim_ID = claimId;
    sendToStreamlit("update_claim", payload);
  } else {
    sendToStreamlit("add_claim", payload);
  }

  closeClaimModal();
  showToast("Saving claim to database...", "info");
}

function deleteClaim(claimId) {
  if (confirm(`Are you sure you want to delete warranty claim ${claimId}? This action cannot be undone.`)) {
    sendToStreamlit("delete_claim", { Claim_ID: claimId });
    showToast(`Deleting claim ${claimId}...`, "info");
  }
}

function openClaimDetailsModal(claimId) {
  const claim = (state.claims || []).find(c => c.Claim_ID === claimId);
  if (!claim) return;

  const modal = document.getElementById("claim-details-modal");
  const body = document.getElementById("claim-details-body");
  const editBtn = document.getElementById("btn-edit-from-claim-details");

  if (editBtn) {
    editBtn.onclick = () => openEditClaimModal(claimId);
  }

  let slaAlertBox = "";
  if (claim.Claim_Status === "Completed") {
    slaAlertBox = `<div style="background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #10B981; font-weight: 600;">✓ Claim Resolved and Closed on ${escapeHtml(claim.Completed_Date || 'Record')}</div>`;
  } else if (claim.is_overdue) {
    slaAlertBox = `<div style="background: rgba(239, 68, 68, 0.14); border: 1px solid rgba(239, 68, 68, 0.4); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #DC2626; font-weight: 700;">⚠️ OVERDUE BY ${claim.days_overdue || Math.abs(claim.days_remaining)} DAYS — 14-day SLA deadline was ${escapeHtml(claim.Deadline_Date || '')}</div>`;
  } else if (claim.is_due_soon) {
    slaAlertBox = `<div style="background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.4); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #D97706; font-weight: 600;">⏱️ DUE IN ${claim.days_remaining} DAYS — 14-day SLA deadline is ${escapeHtml(claim.Deadline_Date || '')}</div>`;
  } else {
    slaAlertBox = `<div style="background: rgba(37, 99, 235, 0.1); border: 1px solid rgba(37, 99, 235, 0.25); border-radius: 8px; padding: 12px; margin-bottom: 16px; color: #2563EB; font-weight: 600;">⏱️ ${claim.days_remaining} days remaining until 14-day deadline (${escapeHtml(claim.Deadline_Date || '')})</div>`;
  }

  if (body) {
    body.innerHTML = `
      ${slaAlertBox}
      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px;">
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Claim ID</div>
          <div style="font-size: 16px; font-weight: 700; color: var(--primary); font-family: monospace;">${escapeHtml(claim.Claim_ID)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Current Status</div>
          <div style="font-size: 15px; font-weight: 600;">${escapeHtml(claim.Claim_Status || 'Pending')}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Customer Name</div>
          <div style="font-size: 14.5px; font-weight: 600; color: var(--text-primary);">${escapeHtml(claim.Customer_Name)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Customer Contact</div>
          <div style="font-size: 14px; color: var(--text-primary);">${escapeHtml(claim.Customer_Contact)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Machine Name / Model</div>
          <div style="font-size: 14.5px; font-weight: 600; color: var(--text-primary);">${escapeHtml(claim.Machine_Name)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Hardware Serial Number</div>
          <div style="font-size: 14px; font-family: monospace; font-weight: 600;">${escapeHtml(claim.Serial_Number)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Warranty Claim Date</div>
          <div style="font-size: 14px;">${escapeHtml(claim.Claim_Date || '—')}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">14-Day Deadline</div>
          <div style="font-size: 14px; font-weight: 600;">${escapeHtml(claim.Deadline_Date || '—')}</div>
        </div>
      </div>

      <div style="margin-bottom: 16px;">
        <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 4px;">Courier & Shipping Details</div>
        <div style="background: var(--bg-card-subtle); padding: 10px 14px; border-radius: 8px; font-size: 13.5px; border: 1px solid var(--border-subtle);">
          ${claim.Courier_Details ? escapeHtml(claim.Courier_Details) : 'No courier details recorded.'}
        </div>
      </div>

      <div>
        <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 4px;">Additional Remarks & Technical Notes</div>
        <div style="background: var(--bg-card-subtle); padding: 10px 14px; border-radius: 8px; font-size: 13.5px; border: 1px solid var(--border-subtle); white-space: pre-wrap;">
          ${claim.Remarks ? escapeHtml(claim.Remarks) : 'No remarks entered.'}
        </div>
      </div>`;
  }

  if (modal) modal.classList.add("show");
  notifyFrameHeight();
}

function closeClaimDetailsModal() {
  const modal = document.getElementById("claim-details-modal");
  if (modal) modal.classList.remove("show");
  notifyFrameHeight();
}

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
  document.getElementById("form-machine-location").value = "";
  document.getElementById("form-machine-category").value = "Laptop";
  document.getElementById("form-machine-brand").value = "";
  document.getElementById("form-machine-model").value = "";
  document.getElementById("form-machine-purchase-date").value = new Date().toISOString().substring(0, 10);
  document.getElementById("form-machine-windows-key").value = "";
  document.getElementById("form-machine-office-key").value = "";
  document.getElementById("form-machine-notes").value = "";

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
  document.getElementById("form-machine-location").value = machine.Customer_Location || "";
  document.getElementById("form-machine-category").value = machine.Category || "Laptop";
  document.getElementById("form-machine-brand").value = machine.Brand || "";
  document.getElementById("form-machine-model").value = machine.Model_Number || "";
  document.getElementById("form-machine-purchase-date").value = machine.Purchase_Date || "";
  document.getElementById("form-machine-windows-key").value = machine.Windows_Key || "";
  document.getElementById("form-machine-office-key").value = machine.Office_Key || "";
  document.getElementById("form-machine-notes").value = machine.Notes || "";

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
  const location = document.getElementById("form-machine-location")?.value.trim();
  const category = document.getElementById("form-machine-category")?.value;
  const brand = document.getElementById("form-machine-brand")?.value.trim();
  const model = document.getElementById("form-machine-model")?.value.trim();
  const purchaseDate = document.getElementById("form-machine-purchase-date")?.value;
  const winKey = document.getElementById("form-machine-windows-key")?.value.trim().toUpperCase();
  const offKey = document.getElementById("form-machine-office-key")?.value.trim().toUpperCase();
  const notes = document.getElementById("form-machine-notes")?.value.trim();

  if (!name || !serial || !location) {
    showToast("Machine name, serial number, and customer/location are required.", "error");
    return;
  }

  const payload = {
    Machine_Name: name,
    Serial_Number: serial,
    Customer_Location: location,
    Category: category,
    Brand: brand,
    Model_Number: model,
    Purchase_Date: purchaseDate,
    Windows_Key: winKey,
    Office_Key: offKey,
    Notes: notes
  };

  if (isEdit) {
    payload.Machine_ID = machineId;
    sendToStreamlit("update_machine", payload);
  } else {
    sendToStreamlit("add_machine", payload);
  }

  closeMachineModal();
  showToast("Saving machine...", "info");
}

function deleteMachine(machineId) {
  if (confirm(`Are you sure you want to delete machine ${machineId}? This action cannot be undone.`)) {
    sendToStreamlit("delete_machine", { Machine_ID: machineId });
    showToast(`Deleting machine ${machineId}...`, "info");
  }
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
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Customer / Location</div>
          <div style="font-size: 14.5px; font-weight: 600; color: var(--text-primary);">${escapeHtml(machine.Customer_Location)}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Category</div>
          <div style="font-size: 14px;">${escapeHtml(machine.Category || 'Other')}</div>
        </div>
        <div>
          <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600;">Purchase Date</div>
          <div style="font-size: 14px;">${escapeHtml(machine.Purchase_Date || '—')}</div>
        </div>
      </div>

      <!-- License Keys Display Card -->
      <div style="background: var(--bg-card-subtle); border: 1px solid var(--border-subtle); border-radius: 10px; padding: 18px; margin-bottom: 20px;">
        <h4 style="margin: 0 0 14px 0; font-size: 14px; font-weight: 700; color: var(--text-primary);">Configured Software License Keys</h4>
        <div style="margin-bottom: 12px;">
          <div style="font-size: 12px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px;">Windows Product Key</div>
          ${winKeyDisplay}
        </div>
        <div>
          <div style="font-size: 12px; font-weight: 600; color: var(--text-muted); margin-bottom: 6px;">Microsoft Office Product Key</div>
          ${offKeyDisplay}
        </div>
      </div>

      <div>
        <div style="font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 4px;">Hardware Specs & Notes</div>
        <div style="background: var(--bg-card-subtle); padding: 10px 14px; border-radius: 8px; font-size: 13.5px; border: 1px solid var(--border-subtle); white-space: pre-wrap;">
          ${machine.Notes ? escapeHtml(machine.Notes) : 'No additional hardware notes recorded.'}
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
    (c.Customer_Name || "").toLowerCase().includes(q) ||
    (c.Machine_Name || "").toLowerCase().includes(q) ||
    (c.Serial_Number || "").toLowerCase().includes(q)
  ).slice(0, 4);

  const matchedMachines = (state.machines || []).filter(m =>
    (m.Machine_ID || "").toLowerCase().includes(q) ||
    (m.Machine_Name || "").toLowerCase().includes(q) ||
    (m.Serial_Number || "").toLowerCase().includes(q) ||
    (m.Customer_Location || "").toLowerCase().includes(q)
  ).slice(0, 4);

  if (matchedClaims.length === 0 && matchedMachines.length === 0) {
    dropdown.innerHTML = `<div style="padding: 12px 16px; font-size: 13px; color: var(--text-muted);">No claims or machines matching "${escapeHtml(query)}"</div>`;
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
// LEGACY DEVICE PRESERVATION
// =========================================================================

function renderDevicesTable() {
  const tbody = document.getElementById("devices-table-body");
  const countLabel = document.getElementById("devices-count-label");
  if (!tbody) return;

  const devices = state.devices || [];
  if (countLabel) countLabel.innerText = devices.length;

  if (devices.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; padding: 30px; color: var(--text-muted);">No devices registered.</td></tr>`;
    return;
  }

  const rows = devices.map(d => `
    <tr>
      <td style="font-weight: 600; color: var(--text-primary);">${escapeHtml(d.Device_Name || '')}</td>
      <td>${escapeHtml(d.Category || '')}</td>
      <td style="font-family: monospace;">${escapeHtml(d.Serial_Number || '')}</td>
      <td>${escapeHtml(d.Assigned_User || '')}</td>
      <td>${escapeHtml(d.Department || '')}</td>
      <td>${escapeHtml(d.Warranty_End_Date || '')}</td>
      <td><span class="badge-pending">${escapeHtml(d.status || 'Active')}</span></td>
      <td style="text-align: right;">
        <button type="button" class="btn-secondary" style="padding: 4px 8px; font-size: 12px;" onclick="openEditDeviceModal('${escapeHtml(d.Device_ID)}')">Edit</button>
      </td>
    </tr>`).join("");

  tbody.innerHTML = rows;
}

function openAddDeviceModal() {
  const modal = document.getElementById("device-modal");
  if (modal) modal.classList.add("show");
}

function closeDeviceModal() {
  const modal = document.getElementById("device-modal");
  if (modal) modal.classList.remove("show");
}

function openEditDeviceModal(id) {
  openAddDeviceModal();
}

function closeDeviceDetailsModal() {
  const modal = document.getElementById("device-details-modal");
  if (modal) modal.classList.remove("show");
}

function handleDeviceFormSubmit(e) {
  e.preventDefault();
  closeDeviceModal();
}

function recalculateDuration() {}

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
  } catch(e) {
    console.error("Download failed:", e);
    showToast("Error processing file download.", "error");
  }
}
