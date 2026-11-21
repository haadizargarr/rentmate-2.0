/**
 * RentMate Analytics & Portfolio Reporting UI Module.
 *
 * Implements the executive dashboard, financial analytics, occupancy rates,
 * maintenance tickets, property comparisons, time-series trends, and CSV export.
 * Adheres strictly to RentMate design system, RBAC, and backend API schemas.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { Toast } from '../shared/toast.js';

export class AnalyticsUI {
  static activeTab = 'overview'; // 'overview' | 'financial' | 'occupancy' | 'maintenance' | 'properties' | 'trends'
  static requestId = 0;
  static currentFilters = {
    preset: 'month',
    start_date: '',
    end_date: '',
    property_id: '',
  };
  static propertiesList = [];
  static sortConfig = { column: 'property_name', ascending: true };
  static cachedData = {};

  /**
   * Helper: Format ISO date string into readable text.
   */
  static formatDate(dateStr) {
    if (!dateStr) return '—';
    try {
      const [year, month, day] = dateStr.split('-');
      if (!year || !month || !day) return dateStr;
      const d = new Date(parseInt(year, 10), parseInt(month, 10) - 1, parseInt(day, 10));
      return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    } catch (e) {
      return dateStr;
    }
  }

  /**
   * Helper: Format Month string (YYYY-MM) into friendly label.
   */
  static formatMonth(monthStr) {
    if (!monthStr) return '—';
    try {
      const [year, month] = monthStr.split('-');
      const d = new Date(parseInt(year, 10), parseInt(month, 10) - 1, 1);
      return d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' });
    } catch (e) {
      return monthStr;
    }
  }

  /**
   * Helper: Format currency amount with currency code or symbol.
   */
  static formatCurrency(amount, currency = 'INR') {
    const num = parseFloat(amount || 0);
    try {
      return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: currency || 'INR',
        maximumFractionDigits: 2,
      }).format(num);
    } catch (e) {
      return `${currency || '₹'} ${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }
  }

  /**
   * Helper: Format standard numbers.
   */
  static formatNumber(val) {
    const num = parseInt(val, 10);
    return isNaN(num) ? '0' : new Intl.NumberFormat('en-IN').format(num);
  }

  /**
   * Helper: Calculate predefined date ranges.
   */
  static getDateRangePreset(preset) {
    const today = new Date();
    const toIso = (d) => {
      const year = d.getFullYear();
      const month = String(d.getMonth() + 1).padStart(2, '0');
      const day = String(d.getDate()).padStart(2, '0');
      return `${year}-${month}-${day}`;
    };

    const end_date = toIso(today);

    if (preset === 'month') {
      const start = new Date(today.getFullYear(), today.getMonth(), 1);
      return { start_date: toIso(start), end_date };
    }
    if (preset === 'last30') {
      const start = new Date();
      start.setDate(today.getDate() - 30);
      return { start_date: toIso(start), end_date };
    }
    if (preset === 'quarter') {
      const qMonth = Math.floor(today.getMonth() / 3) * 3;
      const start = new Date(today.getFullYear(), qMonth, 1);
      return { start_date: toIso(start), end_date };
    }
    if (preset === 'ytd') {
      const start = new Date(today.getFullYear(), 0, 1);
      return { start_date: toIso(start), end_date };
    }
    if (preset === 'year') {
      const start = new Date();
      start.setFullYear(today.getFullYear() - 1);
      return { start_date: toIso(start), end_date };
    }

    return { start_date: '', end_date: '' };
  }

  /**
   * Main entry point to render the Analytics workspace.
   */
  static async renderDashboard(container) {
    const user = AuthManager.getUser();
    const roles = user?.roles?.map(r => (typeof r === 'string' ? r : r.name)) || [];
    const isAuthorized = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

    if (!isAuthorized) {
      container.innerHTML = `
        <div class="space-y-6 animate-fade-in" role="region" aria-label="Analytics Access Restricted">
          <div>
            <h1 class="text-2xl font-bold text-slate-100 tracking-tight">Analytics & Reports</h1>
            <p class="text-sm text-slate-400 mt-1">Portfolio performance metrics and operational summaries.</p>
          </div>
          <div class="glass-panel p-8 rounded-2xl border border-amber-500/30 bg-amber-500/10 flex flex-col items-center text-center max-w-xl mx-auto my-12">
            <div class="w-14 h-14 rounded-2xl bg-amber-500/20 text-amber-400 flex items-center justify-center mb-4">
              <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/>
              </svg>
            </div>
            <h3 class="text-lg font-bold text-slate-100 mb-2">Access Restricted</h3>
            <p class="text-sm text-slate-300 leading-relaxed">
              Portfolio analytics, financial breakdowns, and performance summaries are reserved for Property Owners, Managers, and Administrators.
            </p>
          </div>
        </div>
      `;
      return;
    }

    // Set initial date range if empty
    if (!this.currentFilters.start_date || !this.currentFilters.end_date) {
      const defaults = this.getDateRangePreset(this.currentFilters.preset || 'month');
      this.currentFilters.start_date = defaults.start_date;
      this.currentFilters.end_date = defaults.end_date;
    }

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in" id="analytics-root-container">
        <!-- Page Title & Header Bar -->
        <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2.5">
              <div class="p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-700 shadow-xs">
                <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/>
                </svg>
              </div>
              <div>
                <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Portfolio Analytics & Reports</h1>
                <p class="text-xs text-slate-500">Financial collections, capacity utilization, maintenance workloads, and property benchmarks.</p>
              </div>
            </div>
          </div>

          <!-- Top Actions: Export CSV & Refresh -->
          <div class="flex items-center gap-2.5 w-full sm:w-auto">
            <button id="btn-analytics-refresh" class="p-2.5 text-slate-500 hover:text-slate-800 bg-white hover:bg-slate-50 border border-slate-200 rounded-xl transition-all shadow-xs" title="Refresh metrics" aria-label="Refresh metrics">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
              </svg>
            </button>
            <button id="btn-export-csv" class="flex-1 sm:flex-none px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center justify-center gap-2 focus:outline-none" aria-label="Export Properties to CSV">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/>
              </svg>
              <span>Export CSV</span>
              <span id="export-spinner" class="hidden">
                <svg class="animate-spin w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
              </span>
            </button>
          </div>
        </div>

        <!-- Filter Controls Bar -->
        <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs space-y-3">
          <div class="flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4">
            <!-- Preset Pills -->
            <div class="flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0" id="filter-presets-group" role="group" aria-label="Date Range Presets">
              <button data-preset="month" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'month' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">This Month</button>
              <button data-preset="last30" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'last30' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">Last 30 Days</button>
              <button data-preset="quarter" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'quarter' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">This Quarter</button>
              <button data-preset="ytd" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'ytd' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">Year to Date</button>
              <button data-preset="year" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'year' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">Past 12 Months</button>
              <button data-preset="custom" class="btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${this.currentFilters.preset === 'custom' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'}">Custom</button>
            </div>

            <!-- Property Filter & Dates -->
            <div class="flex flex-wrap items-center gap-2.5">
              <!-- Property Dropdown -->
              <div class="w-full sm:w-56">
                <select id="analytics-property-select" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-800 text-xs focus:bg-white focus:outline-none focus:border-emerald-500" aria-label="Select Property Filter">
                  <option value="">All Authorized Properties</option>
                </select>
              </div>

              <!-- Date Range Inputs -->
              <div class="flex items-center gap-1.5 w-full sm:w-auto">
                <div class="flex items-center bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5">
                  <label for="filter-start-date" class="text-[10px] uppercase font-bold text-slate-500 mr-2">From</label>
                  <input type="date" id="filter-start-date" value="${this.currentFilters.start_date}" class="bg-transparent text-slate-800 text-xs focus:outline-none" />
                </div>
                <span class="text-slate-400 text-xs">to</span>
                <div class="flex items-center bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5">
                  <label for="filter-end-date" class="text-[10px] uppercase font-bold text-slate-500 mr-2">To</label>
                  <input type="date" id="filter-end-date" value="${this.currentFilters.end_date}" class="bg-transparent text-slate-800 text-xs focus:outline-none" />
                </div>
                <button id="btn-apply-dates" class="px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 transition-colors" title="Apply custom dates">Apply</button>
                <button id="btn-reset-filters" class="p-2 text-slate-400 hover:text-rose-600 hover:bg-slate-100 rounded-xl transition-colors" title="Reset all filters" aria-label="Reset all filters">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
              </div>
            </div>
          </div>
          <!-- Validation Message Area -->
          <div id="analytics-filter-error" class="hidden text-xs text-rose-600 font-medium px-1 flex items-center gap-1.5"></div>
        </div>

        <!-- Navigation Tabs -->
        <div class="bg-white p-1.5 rounded-2xl border border-slate-200/80 shadow-xs flex items-center gap-1 overflow-x-auto" role="tablist" aria-label="Analytics Dashboard Sections">
          <button id="tab-overview" data-tab="overview" role="tab" aria-selected="${this.activeTab === 'overview'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'overview' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"/></svg>
            <span>Executive Overview</span>
          </button>
          <button id="tab-financial" data-tab="financial" role="tab" aria-selected="${this.activeTab === 'financial'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'financial' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
            <span>Financials</span>
          </button>
          <button id="tab-occupancy" data-tab="occupancy" role="tab" aria-selected="${this.activeTab === 'occupancy'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'occupancy' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
            <span>Occupancy & Units</span>
          </button>
          <button id="tab-maintenance" data-tab="maintenance" role="tab" aria-selected="${this.activeTab === 'maintenance'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'maintenance' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
            <span>Maintenance</span>
          </button>
          <button id="tab-properties" data-tab="properties" role="tab" aria-selected="${this.activeTab === 'properties'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'properties' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/></svg>
            <span>Property Benchmarks</span>
          </button>
          <button id="tab-trends" data-tab="trends" role="tab" aria-selected="${this.activeTab === 'trends'}" class="tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all ${this.activeTab === 'trends' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'}">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z"/></svg>
            <span>Monthly Trends</span>
          </button>
        </div>

        <!-- Section Content Area (Dynamic) -->
        <div id="analytics-content-view" class="min-h-[400px]"></div>
      </div>
    `;

    this.bindEvents(container);
    await this.loadPropertiesDropdown(container);
    await this.loadActiveTab(container);
  }

  /**
   * Load authorized properties for filter dropdown.
   */
  static async loadPropertiesDropdown(container) {
    try {
      const res = await APIClient.get('/properties', { limit: 100 });
      const props = APIClient.extractItems(res);
      this.propertiesList = props;

      const select = container.querySelector('#analytics-property-select');
      if (select) {
        select.innerHTML = '<option value="">All Authorized Properties</option>' +
          props.map(p => `<option value="${p.id}" ${this.currentFilters.property_id === p.id ? 'selected' : ''}>${p.name} (${p.city || 'Default'})</option>`).join('');
      }
    } catch (err) {
      // Non-fatal if properties list endpoint fails; continue with empty dropdown
      console.warn('Failed to populate properties filter dropdown:', err);
    }
  }

  /**
   * Wire up all event handlers for filters, tabs, export, and retry.
   */
  static bindEvents(container) {
    // Tab switching
    container.querySelectorAll('.tab-btn').forEach(btn => {
      btn.onclick = () => {
        const tab = btn.dataset.tab;
        if (tab === this.activeTab) return;
        this.activeTab = tab;

        // Update tab styling
        container.querySelectorAll('.tab-btn').forEach(b => {
          b.className = 'tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all text-slate-600 hover:text-slate-900 hover:bg-slate-50';
          b.setAttribute('aria-selected', 'false');
        });
        btn.className = 'tab-btn flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold transition-all bg-emerald-600 text-white shadow-sm';
        btn.setAttribute('aria-selected', 'true');

        this.loadActiveTab(container);
      };
    });

    // Preset buttons
    container.querySelectorAll('.btn-preset').forEach(btn => {
      btn.onclick = () => {
        const preset = btn.dataset.preset;
        this.currentFilters.preset = preset;

        container.querySelectorAll('.btn-preset').forEach(b => {
          b.className = 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all text-slate-600 hover:text-slate-900 hover:bg-slate-100';
        });
        btn.className = 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs';

        if (preset !== 'custom') {
          const range = this.getDateRangePreset(preset);
          this.currentFilters.start_date = range.start_date;
          this.currentFilters.end_date = range.end_date;

          const startInput = container.querySelector('#filter-start-date');
          const endInput = container.querySelector('#filter-end-date');
          if (startInput) startInput.value = range.start_date;
          if (endInput) endInput.value = range.end_date;

          this.clearFilterError(container);
          this.loadActiveTab(container);
        }
      };
    });

    // Custom date inputs
    const startInput = container.querySelector('#filter-start-date');
    const endInput = container.querySelector('#filter-end-date');
    const applyBtn = container.querySelector('#btn-apply-dates');

    if (applyBtn) {
      applyBtn.onclick = () => {
        const sVal = startInput?.value || '';
        const eVal = endInput?.value || '';

        if (!this.validateDates(sVal, eVal, container)) return;

        this.currentFilters.start_date = sVal;
        this.currentFilters.end_date = eVal;
        this.currentFilters.preset = 'custom';

        container.querySelectorAll('.btn-preset').forEach(b => {
          b.className = b.dataset.preset === 'custom'
            ? 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs'
            : 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all text-slate-600 hover:text-slate-900 hover:bg-slate-100';
        });

        this.loadActiveTab(container);
      };
    }

    // Property select
    const propSelect = container.querySelector('#analytics-property-select');
    if (propSelect) {
      propSelect.onchange = (e) => {
        this.currentFilters.property_id = e.target.value || '';
        this.loadActiveTab(container);
      };
    }

    // Reset filters
    const resetBtn = container.querySelector('#btn-reset-filters');
    if (resetBtn) {
      resetBtn.onclick = () => {
        this.currentFilters.property_id = '';
        this.currentFilters.preset = 'month';
        const defaults = this.getDateRangePreset('month');
        this.currentFilters.start_date = defaults.start_date;
        this.currentFilters.end_date = defaults.end_date;

        if (startInput) startInput.value = defaults.start_date;
        if (endInput) endInput.value = defaults.end_date;
        if (propSelect) propSelect.value = '';

        container.querySelectorAll('.btn-preset').forEach(b => {
          b.className = b.dataset.preset === 'month'
            ? 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs'
            : 'btn-preset px-3 py-1.5 rounded-lg text-xs font-semibold transition-all text-slate-600 hover:text-slate-900 hover:bg-slate-100';
        });

        this.clearFilterError(container);
        this.loadActiveTab(container);
        Toast.info('Filters reset to current month');
      };
    }

    // Refresh button
    const refreshBtn = container.querySelector('#btn-analytics-refresh');
    if (refreshBtn) {
      refreshBtn.onclick = () => {
        this.loadActiveTab(container);
        Toast.info('Refreshing analytics data...');
      };
    }

    // Export CSV button
    const exportBtn = container.querySelector('#btn-export-csv');
    if (exportBtn) {
      exportBtn.onclick = () => this.handleExportCSV(container);
    }
  }

  /**
   * Validate user input dates.
   */
  static validateDates(startStr, endStr, container) {
    if (startStr && endStr) {
      if (startStr > endStr) {
        this.showFilterError(container, 'Start date must not be after end date.');
        return false;
      }

      const sDate = new Date(startStr);
      const eDate = new Date(endStr);
      const diffDays = (eDate.getTime() - sDate.getTime()) / (1000 * 3600 * 24);
      if (diffDays > 365 * 5) {
        this.showFilterError(container, 'Reporting period cannot exceed 5 years.');
        return false;
      }
    }
    this.clearFilterError(container);
    return true;
  }

  static showFilterError(container, msg) {
    const errBox = container.querySelector('#analytics-filter-error');
    if (errBox) {
      errBox.innerHTML = `
        <svg class="w-3.5 h-3.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
        <span>${msg}</span>
      `;
      errBox.classList.remove('hidden');
    }
  }

  static clearFilterError(container) {
    const errBox = container.querySelector('#analytics-filter-error');
    if (errBox) {
      errBox.textContent = '';
      errBox.classList.add('hidden');
    }
  }

  /**
   * Handle CSV export with auth preservation and proper browser download.
   */
  static async handleExportCSV(container) {
    const exportBtn = container.querySelector('#btn-export-csv');
    const spinner = container.querySelector('#export-spinner');

    if (exportBtn) exportBtn.disabled = true;
    if (spinner) spinner.classList.remove('hidden');

    try {
      const token = localStorage.getItem('rentmate_token');
      const params = new URLSearchParams();
      if (this.currentFilters.start_date) params.append('start_date', this.currentFilters.start_date);
      if (this.currentFilters.end_date) params.append('end_date', this.currentFilters.end_date);
      if (this.currentFilters.property_id) params.append('property_id', this.currentFilters.property_id);

      const qs = params.toString();
      const exportUrl = `${APIClient.BASE_URL}/analytics/export${qs ? '?' + qs : ''}`;

      const res = await fetch(exportUrl, {
        headers: {
          'Authorization': token ? `Bearer ${token}` : '',
          'Accept': 'text/csv',
        },
      });

      if (!res.ok) {
        if (res.status === 401) {
          window.dispatchEvent(new CustomEvent('auth:unauthorized'));
          return;
        }
        let errMessage = `Export failed with status ${res.status}`;
        try {
          const errData = await res.json();
          errMessage = errData?.error?.message || errMessage;
        } catch (_) {}
        throw new Error(errMessage);
      }

      const blob = await res.blob();
      let filename = `rentmate_analytics_${new Date().toISOString().split('T')[0]}.csv`;
      const disposition = res.headers.get('Content-Disposition');
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename="?([^";]+)"?/);
        if (match && match[1]) filename = match[1];
      }

      const downloadUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = downloadUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(downloadUrl);

      Toast.success(`Successfully exported "${filename}"`);
    } catch (err) {
      Toast.error(err.message || 'Failed to export CSV report.');
    } finally {
      if (exportBtn) exportBtn.disabled = false;
      if (spinner) spinner.classList.add('hidden');
    }
  }

  /**
   * Load data and render the active tab content.
   */
  static async loadActiveTab(container) {
    const content = container.querySelector('#analytics-content-view');
    if (!content) return;

    const reqId = ++this.requestId;
    this.renderLoading(content);

    const queryParams = {};
    if (this.currentFilters.start_date) queryParams.start_date = this.currentFilters.start_date;
    if (this.currentFilters.end_date) queryParams.end_date = this.currentFilters.end_date;
    if (this.currentFilters.property_id) queryParams.property_id = this.currentFilters.property_id;

    try {
      if (this.activeTab === 'overview') {
        const data = await APIClient.get('/analytics/overview', queryParams);
        if (reqId !== this.requestId) return;
        this.renderOverviewTab(content, data);
      } else if (this.activeTab === 'financial') {
        const data = await APIClient.get('/analytics/financial', queryParams);
        if (reqId !== this.requestId) return;
        this.renderFinancialTab(content, data);
      } else if (this.activeTab === 'occupancy') {
        const data = await APIClient.get('/analytics/occupancy', queryParams);
        if (reqId !== this.requestId) return;
        this.renderOccupancyTab(content, data);
      } else if (this.activeTab === 'maintenance') {
        const data = await APIClient.get('/analytics/maintenance', queryParams);
        if (reqId !== this.requestId) return;
        this.renderMaintenanceTab(content, data);
      } else if (this.activeTab === 'properties') {
        const data = await APIClient.get('/analytics/properties', queryParams);
        if (reqId !== this.requestId) return;
        this.renderPropertiesTab(content, data);
      } else if (this.activeTab === 'trends') {
        const data = await APIClient.get('/analytics/trends', queryParams);
        if (reqId !== this.requestId) return;
        this.renderTrendsTab(content, data);
      }
    } catch (err) {
      if (reqId !== this.requestId) return;
      this.renderError(content, err, () => this.loadActiveTab(container));
    }
  }

  /**
   * Render loading skeleton.
   */
  static renderLoading(container) {
    container.innerHTML = `
      <div class="space-y-6 animate-pulse" role="status" aria-label="Loading analytics data">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          ${Array(4).fill(0).map(() => `
            <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
              <div class="h-3.5 bg-slate-100 rounded w-1/3 mb-3"></div>
              <div class="h-7 bg-slate-100 rounded w-2/3 mb-2"></div>
              <div class="h-2.5 bg-slate-100 rounded w-1/2"></div>
            </div>
          `).join('')}
        </div>
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs h-72 flex items-center justify-center">
          <div class="text-center text-slate-500 text-xs flex flex-col items-center gap-2">
            <svg class="animate-spin w-6 h-6 text-emerald-600" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            <span>Aggregating analytics data...</span>
          </div>
        </div>
      </div>
    `;
  }

  /**
   * Render friendly error state with retry.
   */
  static renderError(container, error, onRetry) {
    container.innerHTML = `
      <div class="bg-white p-8 rounded-2xl border border-rose-200 shadow-xs text-center max-w-lg mx-auto my-8 animate-fade-in" role="alert">
        <div class="w-12 h-12 rounded-xl bg-rose-50 text-rose-600 border border-rose-200 flex items-center justify-center mx-auto mb-3">
          <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
        </div>
        <h3 class="text-base font-bold text-slate-900 mb-1">Failed to Load Analytics</h3>
        <p class="text-xs text-slate-500 leading-relaxed mb-4">${error.message || 'An error occurred while fetching analytics metrics.'}</p>
        <button id="btn-analytics-retry" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all inline-flex items-center gap-2">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
          <span>Retry Request</span>
        </button>
      </div>
    `;

    const retryBtn = container.querySelector('#btn-analytics-retry');
    if (retryBtn && onRetry) {
      retryBtn.onclick = onRetry;
    }
  }

  // =========================================================================
  // 1. Overview Tab
  // =========================================================================

  static renderOverviewTab(container, data) {
    const colRate = parseFloat(data.rent_charged_period) > 0
      ? Math.min(100, Math.round((parseFloat(data.rent_collected_period) / parseFloat(data.rent_charged_period)) * 100))
      : 0;

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Period Badge Bar -->
        <div class="flex items-center justify-between text-xs text-slate-600 bg-white px-4 py-2.5 rounded-xl border border-slate-200/80 shadow-xs">
          <span class="flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>Reporting Window: <strong class="text-slate-900">${this.formatDate(data.reporting_period_start)}</strong> — <strong class="text-slate-900">${this.formatDate(data.reporting_period_end)}</strong></span>
          </span>
          <span class="text-slate-500">Portfolio Scope: <strong class="text-slate-700">${data.total_properties} ${data.total_properties === 1 ? 'Property' : 'Properties'}</strong></span>
        </div>

        <!-- Metric Cards Grid -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <!-- Total Capacity & Occupancy -->
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs relative overflow-hidden">
            <div class="flex items-center justify-between text-slate-500 text-xs font-semibold mb-2">
              <span class="uppercase tracking-wider">Occupancy Rate</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${data.occupancy_rate >= 80 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : data.occupancy_rate >= 50 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}">
                ${data.occupancy_rate}%
              </span>
            </div>
            <p class="text-2xl font-bold text-slate-900 tracking-tight">${this.formatNumber(data.occupied_capacity)} <span class="text-xs font-normal text-slate-500">/ ${this.formatNumber(data.total_capacity)} slots</span></p>
            <div class="w-full bg-slate-100 rounded-full h-1.5 mt-3 overflow-hidden">
              <div class="bg-emerald-600 h-1.5 rounded-full transition-all duration-500" style="width: ${Math.min(100, Math.max(0, data.occupancy_rate))}%"></div>
            </div>
            <p class="text-[11px] text-slate-500 mt-2 flex items-center justify-between">
              <span>${this.formatNumber(data.vacant_capacity)} vacant slots</span>
              <span>${this.formatNumber(data.active_tenancies)} active tenancies</span>
            </p>
          </div>

          <!-- Rent Collected in Period -->
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs relative overflow-hidden">
            <div class="flex items-center justify-between text-slate-500 text-xs font-semibold mb-2">
              <span class="uppercase tracking-wider">Rent Collected</span>
              <span class="text-[10px] px-2 py-0.5 rounded-full font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">${colRate}% efficiency</span>
            </div>
            <p class="text-2xl font-bold text-emerald-600 tracking-tight">${this.formatCurrency(data.rent_collected_period)}</p>
            <p class="text-[11px] text-slate-500 mt-3">Of ${this.formatCurrency(data.rent_charged_period)} charged in period</p>
          </div>

          <!-- Outstanding & Overdue Rent -->
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs relative overflow-hidden">
            <div class="flex items-center justify-between text-slate-500 text-xs font-semibold mb-2">
              <span class="uppercase tracking-wider">Outstanding Rent</span>
              <svg class="w-4 h-4 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
            </div>
            <p class="text-2xl font-bold ${parseFloat(data.outstanding_rent) > 0 ? 'text-amber-600' : 'text-slate-800'} tracking-tight">${this.formatCurrency(data.outstanding_rent)}</p>
            <p class="text-[11px] text-slate-500 mt-3 flex items-center justify-between">
              <span>Overdue: <strong class="text-rose-600">${this.formatCurrency(data.overdue_rent)}</strong></span>
            </p>
          </div>

          <!-- Operational Tickets & Compliance -->
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs relative overflow-hidden">
            <div class="flex items-center justify-between text-slate-500 text-xs font-semibold mb-2">
              <span class="uppercase tracking-wider">Operational Health</span>
              <svg class="w-4 h-4 text-sky-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
            </div>
            <div class="flex items-baseline gap-2">
              <p class="text-2xl font-bold text-sky-600 tracking-tight">${this.formatNumber(data.open_maintenance_requests)}</p>
              <span class="text-xs text-slate-500">open tickets</span>
            </div>
            <p class="text-[11px] text-slate-500 mt-3 flex items-center justify-between">
              <span>${this.formatNumber(data.total_active_documents)} active docs</span>
              <span class="${data.documents_expiring_30d > 0 ? 'text-amber-600 font-semibold' : ''}">${this.formatNumber(data.documents_expiring_30d)} expiring</span>
            </p>
          </div>
        </div>

        <!-- Portfolio Structural Breakdown -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <!-- Inventory Scale Card -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
            <h3 class="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
              <span>Portfolio Inventory</span>
            </h3>
            <div class="space-y-3">
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Total Properties</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_properties)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Total Units / Flats</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_units)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Total Rooms</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_rooms)}</span>
              </div>
              <div class="flex items-center justify-between py-2 text-xs">
                <span class="text-slate-500">Total Bed Inventory</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_beds)}</span>
              </div>
            </div>
          </div>

          <!-- Tenancy Pipeline Card -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
            <h3 class="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
              <span>Tenancy Capacity</span>
            </h3>
            <div class="space-y-3">
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Total Rentable Capacity</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_capacity)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Occupied Capacity</span>
                <span class="font-bold text-emerald-600">${this.formatNumber(data.occupied_capacity)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Vacant Slots</span>
                <span class="font-bold text-indigo-600">${this.formatNumber(data.vacant_capacity)}</span>
              </div>
              <div class="flex items-center justify-between py-2 text-xs">
                <span class="text-slate-500">Upcoming Endings (Next 30 Days)</span>
                <span class="font-bold ${data.upcoming_endings_30d > 0 ? 'text-amber-600' : 'text-slate-900'}">${this.formatNumber(data.upcoming_endings_30d)}</span>
              </div>
            </div>
          </div>

          <!-- Document Compliance Card -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
            <h3 class="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <svg class="w-4 h-4 text-violet-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
              <span>Document Compliance</span>
            </h3>
            <div class="space-y-3">
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Total Active Documents</span>
                <span class="font-bold text-slate-900">${this.formatNumber(data.total_active_documents)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Expiring in 30 Days</span>
                <span class="font-bold ${data.documents_expiring_30d > 0 ? 'text-amber-600' : 'text-slate-900'}">${this.formatNumber(data.documents_expiring_30d)}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                <span class="text-slate-500">Expired Documents</span>
                <span class="font-bold ${data.documents_expired > 0 ? 'text-rose-600' : 'text-slate-900'}">${this.formatNumber(data.documents_expired)}</span>
              </div>
              <div class="flex items-center justify-between py-2 text-xs">
                <span class="text-slate-500">Open Maintenance Requests</span>
                <span class="font-bold text-sky-600">${this.formatNumber(data.open_maintenance_requests)}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  // =========================================================================
  // 2. Financial Tab
  // =========================================================================

  static renderFinancialTab(container, data) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Financial Overview Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Rent Charged</span>
            <p class="text-2xl font-bold text-slate-900 mt-1">${this.formatCurrency(data.rent_charged)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Billed during reporting period</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Payments Collected</span>
            <p class="text-2xl font-bold text-emerald-600 mt-1">${this.formatCurrency(data.payments_collected)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Completed payment records</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Outstanding Balance</span>
            <p class="text-2xl font-bold text-amber-600 mt-1">${this.formatCurrency(data.outstanding_balance)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Pending and partial rent charges</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Overdue Balance</span>
            <p class="text-2xl font-bold text-rose-600 mt-1">${this.formatCurrency(data.overdue_balance)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Past due date as of today</p>
          </div>
        </div>

        <!-- Security Deposit Statistics -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <h3 class="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
            <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
            <span>Security Deposit Portfolio</span>
          </h3>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div class="bg-slate-50 p-4 rounded-xl border border-slate-200">
              <span class="text-xs font-semibold text-slate-500 uppercase">Deposits Held</span>
              <p class="text-xl font-bold text-slate-900 mt-1">${this.formatCurrency(data.deposits_held)}</p>
              <p class="text-[10px] text-slate-500 mt-1">Net deposit funds under custody</p>
            </div>
            <div class="bg-slate-50 p-4 rounded-xl border border-slate-200">
              <span class="text-xs font-semibold text-slate-500 uppercase">Deposits Outstanding</span>
              <p class="text-xl font-bold text-amber-600 mt-1">${this.formatCurrency(data.deposits_outstanding)}</p>
              <p class="text-[10px] text-slate-500 mt-1">Agreed deposits awaiting payment</p>
            </div>
            <div class="bg-slate-50 p-4 rounded-xl border border-slate-200">
              <span class="text-xs font-semibold text-slate-500 uppercase">Deposits Collected (Period)</span>
              <p class="text-xl font-bold text-emerald-600 mt-1">${this.formatCurrency(data.deposits_collected_period)}</p>
              <p class="text-[10px] text-slate-500 mt-1">Transactions during period</p>
            </div>
          </div>
        </div>

        <!-- Property-Level Financial Breakdown -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h3 class="text-sm font-bold text-slate-900">Property Financial Performance</h3>
              <p class="text-xs text-slate-500">Collections and balances by individual property</p>
            </div>
          </div>

          ${(!data.property_breakdown || data.property_breakdown.length === 0) ? `
            <div class="text-center py-8 text-slate-500 text-xs">No property financial data available for this range.</div>
          ` : `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs" role="table" aria-label="Property Financial Breakdown">
                <thead class="text-[11px] font-semibold text-slate-500 uppercase bg-slate-50 border-b border-slate-200">
                  <tr>
                    <th scope="col" class="py-3 px-4">Property</th>
                    <th scope="col" class="py-3 px-4">Currency</th>
                    <th scope="col" class="py-3 px-4 text-right">Rent Charged</th>
                    <th scope="col" class="py-3 px-4 text-right">Rent Collected</th>
                    <th scope="col" class="py-3 px-4 text-right">Collection Rate</th>
                    <th scope="col" class="py-3 px-4 text-right">Outstanding</th>
                    <th scope="col" class="py-3 px-4 text-right">Overdue</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-slate-700">
                  ${data.property_breakdown.map(p => {
                    const cCharged = parseFloat(p.rent_charged) || 0;
                    const cCollected = parseFloat(p.rent_collected) || 0;
                    const rate = cCharged > 0 ? Math.min(100, Math.round((cCollected / cCharged) * 100)) : 0;
                    return `
                      <tr class="hover:bg-slate-50/70 transition-colors">
                        <td class="py-3 px-4 font-semibold text-slate-900">${p.property_name}</td>
                        <td class="py-3 px-4"><span class="px-2 py-0.5 rounded bg-slate-100 text-[10px] text-slate-600 font-mono font-semibold">${p.currency}</span></td>
                        <td class="py-3 px-4 text-right font-medium">${this.formatCurrency(p.rent_charged, p.currency)}</td>
                        <td class="py-3 px-4 text-right font-medium text-emerald-600">${this.formatCurrency(p.rent_collected, p.currency)}</td>
                        <td class="py-3 px-4 text-right">
                          <span class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold ${rate >= 90 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : rate >= 70 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}">
                            ${rate}%
                          </span>
                        </td>
                        <td class="py-3 px-4 text-right font-medium text-amber-600">${this.formatCurrency(p.outstanding_amount, p.currency)}</td>
                        <td class="py-3 px-4 text-right font-medium text-rose-600">${this.formatCurrency(p.overdue_amount, p.currency)}</td>
                      </tr>
                    `;
                  }).join('')}
                </tbody>
              </table>
            </div>
          `}
        </div>
      </div>
    `;
  }

  // =========================================================================
  // 3. Occupancy Tab
  // =========================================================================

  static renderOccupancyTab(container, data) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Occupancy Metrics Summary -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Portfolio Capacity</span>
            <p class="text-2xl font-bold text-slate-900 mt-1">${this.formatNumber(data.total_capacity)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Total configured bed/unit slots</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Occupied Slots</span>
            <p class="text-2xl font-bold text-indigo-600 mt-1">${this.formatNumber(data.occupied_capacity)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Active tenant commitments</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Vacant Slots</span>
            <p class="text-2xl font-bold text-emerald-600 mt-1">${this.formatNumber(data.vacant_capacity)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Immediately rentable inventory</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Overall Occupancy Rate</span>
            <p class="text-2xl font-bold ${data.occupancy_rate >= 80 ? 'text-emerald-600' : data.occupancy_rate >= 50 ? 'text-amber-600' : 'text-rose-600'} mt-1">${data.occupancy_rate}%</p>
            <div class="w-full bg-slate-100 rounded-full h-1.5 mt-2 overflow-hidden">
              <div class="bg-emerald-600 h-1.5 rounded-full" style="width: ${Math.min(100, Math.max(0, data.occupancy_rate))}%"></div>
            </div>
          </div>
        </div>

        <!-- Tenancy Activity Dynamics -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center justify-center font-bold">
                +
              </div>
              <div>
                <span class="text-xs font-semibold text-slate-500">New Move-Ins (Period)</span>
                <p class="text-xl font-bold text-slate-900">${this.formatNumber(data.new_tenancies_in_period)}</p>
              </div>
            </div>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 rounded-xl bg-slate-100 text-slate-700 border border-slate-200 flex items-center justify-center font-bold">
                -
              </div>
              <div>
                <span class="text-xs font-semibold text-slate-500">Ended Tenancies (Period)</span>
                <p class="text-xl font-bold text-slate-900">${this.formatNumber(data.ended_tenancies_in_period)}</p>
              </div>
            </div>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 rounded-xl bg-amber-50 text-amber-700 border border-amber-200 flex items-center justify-center font-bold">
                ⏳
              </div>
              <div>
                <span class="text-xs font-semibold text-slate-500">Expiring Next 30 Days</span>
                <p class="text-xl font-bold ${data.upcoming_endings_30d > 0 ? 'text-amber-600' : 'text-slate-900'}">${this.formatNumber(data.upcoming_endings_30d)}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Property Breakdown Table -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <h3 class="text-sm font-bold text-slate-900 mb-4">Capacity Breakdown by Property</h3>

          ${(!data.property_breakdown || data.property_breakdown.length === 0) ? `
            <div class="text-center py-8 text-slate-500 text-xs">No property capacity data available.</div>
          ` : `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs" role="table" aria-label="Property Capacity Breakdown">
                <thead class="text-[11px] font-semibold text-slate-500 uppercase bg-slate-50 border-b border-slate-200">
                  <tr>
                    <th scope="col" class="py-3 px-4">Property</th>
                    <th scope="col" class="py-3 px-4 text-center">Rooms</th>
                    <th scope="col" class="py-3 px-4 text-center">Beds</th>
                    <th scope="col" class="py-3 px-4 text-center">Total Capacity</th>
                    <th scope="col" class="py-3 px-4 text-center">Occupied</th>
                    <th scope="col" class="py-3 px-4 text-center">Vacant</th>
                    <th scope="col" class="py-3 px-4 text-center">Active Tenants</th>
                    <th scope="col" class="py-3 px-4 text-right">Occupancy %</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-slate-700">
                  ${data.property_breakdown.map(p => `
                    <tr class="hover:bg-slate-50/70 transition-colors">
                      <td class="py-3 px-4 font-semibold text-slate-900">${p.property_name}</td>
                      <td class="py-3 px-4 text-center">${this.formatNumber(p.total_rooms)}</td>
                      <td class="py-3 px-4 text-center">${this.formatNumber(p.total_beds)}</td>
                      <td class="py-3 px-4 text-center font-medium">${this.formatNumber(p.total_capacity)}</td>
                      <td class="py-3 px-4 text-center font-medium text-indigo-600">${this.formatNumber(p.occupied_capacity)}</td>
                      <td class="py-3 px-4 text-center font-medium text-emerald-600">${this.formatNumber(p.vacant_capacity)}</td>
                      <td class="py-3 px-4 text-center font-medium">${this.formatNumber(p.active_tenancies)}</td>
                      <td class="py-3 px-4 text-right">
                        ${p.total_capacity === 0 ? `
                          <span class="text-slate-400 text-[10px]">No capacity</span>
                        ` : `
                          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-bold ${p.occupancy_rate >= 80 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : p.occupancy_rate >= 50 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}">
                            ${p.occupancy_rate}%
                          </span>
                        `}
                      </td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          `}
        </div>
      </div>
    `;
  }

  // =========================================================================
  // 4. Maintenance Tab
  // =========================================================================

  static renderMaintenanceTab(container, data) {
    const avgHrsText = data.avg_resolution_hours !== null && data.avg_resolution_hours !== undefined
      ? `${data.avg_resolution_hours} hrs`
      : 'N/A';

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Top Metrics -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Reported in Period</span>
            <p class="text-2xl font-bold text-slate-900 mt-1">${this.formatNumber(data.total_requests_in_period)}</p>
            <p class="text-[11px] text-slate-500 mt-2">New maintenance requests</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Currently Open</span>
            <p class="text-2xl font-bold text-sky-600 mt-1">${this.formatNumber(data.open_requests)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Pending staff action</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Resolved in Period</span>
            <p class="text-2xl font-bold text-emerald-600 mt-1">${this.formatNumber(data.resolved_requests_in_period)}</p>
            <p class="text-[11px] text-slate-500 mt-2">Completed repair tickets</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Avg Resolution Time</span>
            <p class="text-2xl font-bold text-indigo-600 mt-1">${avgHrsText}</p>
            <p class="text-[11px] text-slate-500 mt-2">From report to completion</p>
          </div>
        </div>

        <!-- Distributions: Status & Priority -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <!-- By Status -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
            <h3 class="text-sm font-bold text-slate-900 mb-4">Tickets by Status</h3>
            ${(!data.by_status || data.by_status.length === 0) ? `
              <p class="text-xs text-slate-500 py-6 text-center">No maintenance status data found.</p>
            ` : `
              <div class="space-y-3">
                ${data.by_status.map(s => {
                  const label = s.status.replace(/_/g, ' ');
                  return `
                    <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                      <span class="text-slate-700 font-medium">${label}</span>
                      <span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-700 border border-slate-200">
                        ${this.formatNumber(s.count)}
                      </span>
                    </div>
                  `;
                }).join('')}
              </div>
            `}
          </div>

          <!-- By Priority -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
            <h3 class="text-sm font-bold text-slate-900 mb-4">Tickets by Priority</h3>
            ${(!data.by_priority || data.by_priority.length === 0) ? `
              <p class="text-xs text-slate-500 py-6 text-center">No priority records found.</p>
            ` : `
              <div class="space-y-3">
                ${data.by_priority.map(p => {
                  const prio = p.priority.toUpperCase();
                  let colorClass = 'bg-slate-100 text-slate-700 border-slate-200';
                  if (prio === 'URGENT') colorClass = 'bg-rose-50 text-rose-700 border-rose-200';
                  else if (prio === 'HIGH') colorClass = 'bg-amber-50 text-amber-700 border-amber-200';
                  else if (prio === 'MEDIUM') colorClass = 'bg-sky-50 text-sky-700 border-sky-200';
                  else if (prio === 'LOW') colorClass = 'bg-emerald-50 text-emerald-700 border-emerald-200';

                  return `
                    <div class="flex items-center justify-between py-2 border-b border-slate-100 text-xs">
                      <span class="font-medium text-slate-700">${p.priority}</span>
                      <span class="px-2.5 py-0.5 rounded-full text-xs font-bold border ${colorClass}">
                        ${this.formatNumber(p.count)}
                      </span>
                    </div>
                  `;
                }).join('')}
              </div>
            `}
          </div>
        </div>

        <!-- Property Maintenance Breakdown -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <h3 class="text-sm font-bold text-slate-900 mb-4">Maintenance Workload by Property</h3>

          ${(!data.property_breakdown || data.property_breakdown.length === 0) ? `
            <div class="text-center py-8 text-slate-500 text-xs">No property maintenance records available.</div>
          ` : `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs" role="table" aria-label="Property Maintenance Workload">
                <thead class="text-[11px] font-semibold text-slate-500 uppercase bg-slate-50 border-b border-slate-200">
                  <tr>
                    <th scope="col" class="py-3 px-4">Property</th>
                    <th scope="col" class="py-3 px-4 text-center">Reported in Period</th>
                    <th scope="col" class="py-3 px-4 text-center">Open Requests</th>
                    <th scope="col" class="py-3 px-4 text-center">Resolved in Period</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-slate-700">
                  ${data.property_breakdown.map(p => `
                    <tr class="hover:bg-slate-50/70 transition-colors">
                      <td class="py-3 px-4 font-semibold text-slate-900">${p.property_name}</td>
                      <td class="py-3 px-4 text-center font-medium">${this.formatNumber(p.total_requests)}</td>
                      <td class="py-3 px-4 text-center font-medium text-sky-600">${this.formatNumber(p.open_requests)}</td>
                      <td class="py-3 px-4 text-center font-medium text-emerald-600">${this.formatNumber(p.resolved_requests)}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          `}
        </div>
      </div>
    `;
  }

  // =========================================================================
  // 5. Property Comparison Tab
  // =========================================================================

  static renderPropertiesTab(container, data) {
    let rows = [...(data.rows || [])];

    // Sorting logic
    const { column, ascending } = this.sortConfig;
    rows.sort((a, b) => {
      let valA = a[column];
      let valB = b[column];

      if (['occupancy_rate', 'total_units', 'total_rooms', 'total_capacity', 'occupied_capacity', 'active_tenancies', 'open_maintenance', 'active_documents'].includes(column)) {
        valA = parseFloat(valA) || 0;
        valB = parseFloat(valB) || 0;
      } else if (['rent_charged', 'payments_collected', 'outstanding_rent'].includes(column)) {
        valA = parseFloat(valA) || 0;
        valB = parseFloat(valB) || 0;
      } else {
        valA = String(valA || '').toLowerCase();
        valB = String(valB || '').toLowerCase();
      }

      if (valA < valB) return ascending ? -1 : 1;
      if (valA > valB) return ascending ? 1 : -1;
      return 0;
    });

    const sortIndicator = (col) => {
      if (column !== col) return '<span class="text-slate-400 ml-1">↕</span>';
      return ascending ? '<span class="text-emerald-600 ml-1">▲</span>' : '<span class="text-emerald-600 ml-1">▼</span>';
    };

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <div class="flex items-center justify-between text-xs text-slate-600 bg-white px-4 py-2.5 rounded-xl border border-slate-200/80 shadow-xs">
          <span>Comparing <strong class="text-slate-900">${rows.length}</strong> authorized properties across operational, occupancy, and financial metrics.</span>
          <span class="text-slate-400">Click column header to sort</span>
        </div>

        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          ${rows.length === 0 ? `
            <div class="text-center py-12 text-slate-500 text-xs">No properties available for comparison.</div>
          ` : `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs" role="table" aria-label="Property Benchmarking Comparison">
                <thead class="text-[11px] font-semibold text-slate-500 uppercase bg-slate-50 border-b border-slate-200 select-none">
                  <tr>
                    <th scope="col" class="py-3 px-3 cursor-pointer hover:text-slate-900" data-sort="property_name">Property ${sortIndicator('property_name')}</th>
                    <th scope="col" class="py-3 px-3 cursor-pointer hover:text-slate-900" data-sort="property_type">Type ${sortIndicator('property_type')}</th>
                    <th scope="col" class="py-3 px-3 text-center cursor-pointer hover:text-slate-900" data-sort="total_capacity">Capacity ${sortIndicator('total_capacity')}</th>
                    <th scope="col" class="py-3 px-3 text-center cursor-pointer hover:text-slate-900" data-sort="occupancy_rate">Occupancy ${sortIndicator('occupancy_rate')}</th>
                    <th scope="col" class="py-3 px-3 text-center cursor-pointer hover:text-slate-900" data-sort="active_tenancies">Tenants ${sortIndicator('active_tenancies')}</th>
                    <th scope="col" class="py-3 px-3 text-right cursor-pointer hover:text-slate-900" data-sort="rent_charged">Charged ${sortIndicator('rent_charged')}</th>
                    <th scope="col" class="py-3 px-3 text-right cursor-pointer hover:text-slate-900" data-sort="payments_collected">Collected ${sortIndicator('payments_collected')}</th>
                    <th scope="col" class="py-3 px-3 text-right cursor-pointer hover:text-slate-900" data-sort="outstanding_rent">Outstanding ${sortIndicator('outstanding_rent')}</th>
                    <th scope="col" class="py-3 px-3 text-center cursor-pointer hover:text-slate-900" data-sort="open_maintenance">Maint ${sortIndicator('open_maintenance')}</th>
                    <th scope="col" class="py-3 px-3 text-center cursor-pointer hover:text-slate-900" data-sort="active_documents">Docs ${sortIndicator('active_documents')}</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-slate-700">
                  ${rows.map(r => `
                    <tr class="hover:bg-slate-50/70 transition-colors">
                      <td class="py-3 px-3 font-semibold text-slate-900 truncate max-w-[180px]">${r.property_name}</td>
                      <td class="py-3 px-3"><span class="px-2 py-0.5 rounded bg-slate-100 text-[10px] text-slate-600 font-medium">${r.property_type}</span></td>
                      <td class="py-3 px-3 text-center">${this.formatNumber(r.occupied_capacity)} / ${this.formatNumber(r.total_capacity)}</td>
                      <td class="py-3 px-3 text-center">
                        <span class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold ${r.occupancy_rate >= 80 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : r.occupancy_rate >= 50 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}">
                          ${r.occupancy_rate}%
                        </span>
                      </td>
                      <td class="py-3 px-3 text-center font-medium">${this.formatNumber(r.active_tenancies)}</td>
                      <td class="py-3 px-3 text-right font-medium">${this.formatCurrency(r.rent_charged, r.currency)}</td>
                      <td class="py-3 px-3 text-right font-medium text-emerald-600">${this.formatCurrency(r.payments_collected, r.currency)}</td>
                      <td class="py-3 px-3 text-right font-medium text-amber-600">${this.formatCurrency(r.outstanding_rent, r.currency)}</td>
                      <td class="py-3 px-3 text-center font-medium ${r.open_maintenance > 0 ? 'text-sky-600 font-semibold' : 'text-slate-400'}">${this.formatNumber(r.open_maintenance)}</td>
                      <td class="py-3 px-3 text-center font-medium text-slate-600">${this.formatNumber(r.active_documents)}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          `}
        </div>
      </div>
    `;

    // Bind sorting headers
    container.querySelectorAll('th[data-sort]').forEach(th => {
      th.onclick = () => {
        const col = th.dataset.sort;
        if (this.sortConfig.column === col) {
          this.sortConfig.ascending = !this.sortConfig.ascending;
        } else {
          this.sortConfig.column = col;
          this.sortConfig.ascending = true;
        }
        this.renderPropertiesTab(container, data);
      };
    });
  }

  // =========================================================================
  // 6. Trends Tab
  // =========================================================================

  static renderTrendsTab(container, data) {
    const financials = data.monthly_financials || [];

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <div class="flex items-center justify-between text-xs text-slate-600 bg-white px-4 py-2.5 rounded-xl border border-slate-200/80 shadow-xs">
          <span>Historical Monthly Trend Breakdown: <strong class="text-slate-900">${this.formatDate(data.reporting_period_start)}</strong> — <strong class="text-slate-900">${this.formatDate(data.reporting_period_end)}</strong></span>
          <span class="text-slate-500">${financials.length} Recorded ${financials.length === 1 ? 'Month' : 'Months'}</span>
        </div>

        <!-- SVG Financial Trend Visualizer -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
            <div>
              <h3 class="text-sm font-bold text-slate-900">Monthly Revenue & Collection Dynamics</h3>
              <p class="text-xs text-slate-500">Comparison of billed rent charges, actual collections, and outstanding rent</p>
            </div>
            <!-- Legend -->
            <div class="flex items-center gap-4 text-xs font-semibold">
              <div class="flex items-center gap-1.5">
                <span class="w-3 h-3 rounded-sm bg-indigo-500"></span>
                <span class="text-slate-600">Rent Charged</span>
              </div>
              <div class="flex items-center gap-1.5">
                <span class="w-3 h-3 rounded-sm bg-emerald-500"></span>
                <span class="text-slate-600">Collected</span>
              </div>
              <div class="flex items-center gap-1.5">
                <span class="w-3 h-3 rounded-sm bg-amber-500"></span>
                <span class="text-slate-600">Outstanding</span>
              </div>
            </div>
          </div>

          ${financials.length === 0 ? `
            <div class="py-12 text-center text-slate-500 text-xs">No historical monthly financial points recorded in this period.</div>
          ` : `
            <div class="w-full overflow-x-auto pb-2" id="trend-chart-container">
              ${this.generateTrendChartSvg(financials)}
            </div>
          `}
        </div>

        <!-- Trend Data Table -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
          <h3 class="text-sm font-bold text-slate-900 mb-4">Monthly Financial Records</h3>
          ${financials.length === 0 ? `
            <div class="text-center py-6 text-slate-500 text-xs">No records available.</div>
          ` : `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs" role="table" aria-label="Monthly Financial Records Table">
                <thead class="text-[11px] font-semibold text-slate-500 uppercase bg-slate-50 border-b border-slate-200">
                  <tr>
                    <th scope="col" class="py-3 px-4">Month</th>
                    <th scope="col" class="py-3 px-4 text-right">Rent Charged</th>
                    <th scope="col" class="py-3 px-4 text-right">Rent Collected</th>
                    <th scope="col" class="py-3 px-4 text-right">Outstanding</th>
                    <th scope="col" class="py-3 px-4 text-right">Collection Rate</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-slate-700">
                  ${financials.map(m => {
                    const cCharged = parseFloat(m.rent_charged) || 0;
                    const cCollected = parseFloat(m.rent_collected) || 0;
                    const rate = cCharged > 0 ? Math.min(100, Math.round((cCollected / cCharged) * 100)) : 0;
                    return `
                      <tr class="hover:bg-slate-50/70 transition-colors">
                        <td class="py-3 px-4 font-semibold text-slate-900">${this.formatMonth(m.month)}</td>
                        <td class="py-3 px-4 text-right font-medium text-indigo-600">${this.formatCurrency(m.rent_charged)}</td>
                        <td class="py-3 px-4 text-right font-medium text-emerald-600">${this.formatCurrency(m.rent_collected)}</td>
                        <td class="py-3 px-4 text-right font-medium text-amber-600">${this.formatCurrency(m.outstanding)}</td>
                        <td class="py-3 px-4 text-right">
                          <span class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold ${rate >= 90 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : rate >= 70 ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}">
                            ${rate}%
                          </span>
                        </td>
                      </tr>
                    `;
                  }).join('')}
                </tbody>
              </table>
            </div>
          `}
        </div>
      </div>
    `;
  }

  /**
   * Generate high-fidelity, responsive SVG bar chart for trend time-series.
   */
  static generateTrendChartSvg(months) {
    if (!months || months.length === 0) return '';

    const width = Math.max(680, months.length * 100);
    const height = 280;
    const padding = { top: 25, right: 30, bottom: 45, left: 75 };
    const chartW = width - padding.left - padding.right;
    const chartH = height - padding.top - padding.bottom;

    // Find maximum numeric value across series
    let maxVal = 0;
    months.forEach(m => {
      const c = parseFloat(m.rent_charged) || 0;
      const col = parseFloat(m.rent_collected) || 0;
      const out = parseFloat(m.outstanding) || 0;
      maxVal = Math.max(maxVal, c, col, out);
    });

    if (maxVal === 0) maxVal = 1000;
    // Add 15% headroom
    maxVal = Math.ceil(maxVal * 1.15);

    // Number of horizontal grid lines
    const gridLines = 4;
    const gridYValues = [];
    for (let i = 0; i <= gridLines; i++) {
      gridYValues.push(Math.round((maxVal / gridLines) * i));
    }

    // Bar dimensions
    const groupW = chartW / months.length;
    const barW = Math.max(8, Math.min(22, (groupW - 20) / 3));

    return `
      <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto min-w-[650px] font-sans" role="img" aria-label="Monthly Financial Trends Chart">
        <!-- Background Grid -->
        ${gridYValues.map(val => {
          const y = padding.top + chartH - (val / maxVal) * chartH;
          return `
            <g class="grid-line">
              <line x1="${padding.left}" y1="${y}" x2="${width - padding.right}" y2="${y}" stroke="#334155" stroke-dasharray="3 3" stroke-width="0.75" />
              <text x="${padding.left - 10}" y="${y + 4}" fill="#94a3b8" font-size="10" text-anchor="end">${this.formatCurrency(val).replace(/(\.00|\,00)$/, '')}</text>
            </g>
          `;
        }).join('')}

        <!-- Baseline -->
        <line x1="${padding.left}" y1="${padding.top + chartH}" x2="${width - padding.right}" y2="${padding.top + chartH}" stroke="#475569" stroke-width="1.5" />

        <!-- Bars per Month Group -->
        ${months.map((m, idx) => {
          const groupX = padding.left + idx * groupW;
          const centerX = groupX + groupW / 2;

          const charged = parseFloat(m.rent_charged) || 0;
          const collected = parseFloat(m.rent_collected) || 0;
          const outstanding = parseFloat(m.outstanding) || 0;

          const hCharged = (charged / maxVal) * chartH;
          const hCollected = (collected / maxVal) * chartH;
          const hOutstanding = (outstanding / maxVal) * chartH;

          const yCharged = padding.top + chartH - hCharged;
          const yCollected = padding.top + chartH - hCollected;
          const yOutstanding = padding.top + chartH - hOutstanding;

          const xCharged = centerX - barW * 1.6;
          const xCollected = centerX - barW * 0.5;
          const xOutstanding = centerX + barW * 0.6;

          const monthLabel = this.formatMonth(m.month);

          return `
            <g class="month-group">
              <!-- Charged Bar -->
              <rect x="${xCharged}" y="${yCharged}" width="${barW}" height="${Math.max(2, hCharged)}" rx="3" fill="#6366f1" opacity="0.9" class="transition-all hover:opacity-100">
                <title>${monthLabel} - Charged: ${this.formatCurrency(charged)}</title>
              </rect>

              <!-- Collected Bar -->
              <rect x="${xCollected}" y="${yCollected}" width="${barW}" height="${Math.max(2, hCollected)}" rx="3" fill="#10b981" opacity="0.9" class="transition-all hover:opacity-100">
                <title>${monthLabel} - Collected: ${this.formatCurrency(collected)}</title>
              </rect>

              <!-- Outstanding Bar -->
              <rect x="${xOutstanding}" y="${yOutstanding}" width="${barW}" height="${Math.max(2, hOutstanding)}" rx="3" fill="#f59e0b" opacity="0.9" class="transition-all hover:opacity-100">
                <title>${monthLabel} - Outstanding: ${this.formatCurrency(outstanding)}</title>
              </rect>

              <!-- Month Label -->
              <text x="${centerX}" y="${padding.top + chartH + 20}" fill="#94a3b8" font-size="11" font-weight="600" text-anchor="middle">
                ${monthLabel}
              </text>
            </g>
          `;
        }).join('')}
      </svg>
    `;
  }
}
