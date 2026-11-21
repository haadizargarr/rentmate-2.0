/**
 * Financial Management UI Module for RentMate (Phase 5).
 * Handles Rent Charges, Payments, Receipts, Security Deposits, and Financial Summaries.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';
import { AuthManager } from '../auth/auth.js';

export class FinanceManagerUI {
  static activeTab = 'charges'; // 'charges' | 'payments' | 'deposits'
  static currentTenancyId = '';
  static currentPropertyId = '';
  static startDateFilter = '';
  static endDateFilter = '';

  static formatCurrency(amount) {
    const num = parseFloat(amount || 0);
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 2,
    }).format(num);
  }

  static getStatusBadge(status) {
    const map = {
      PAID: { bg: 'bg-emerald-50 text-emerald-700 border-emerald-200', icon: '✓' },
      PARTIALLY_PAID: { bg: 'bg-amber-50 text-amber-700 border-amber-200', icon: '◒' },
      PENDING: { bg: 'bg-sky-50 text-sky-700 border-sky-200', icon: '⏳' },
      OVERDUE: { bg: 'bg-rose-50 text-rose-700 border-rose-200 animate-pulse', icon: '⚠️' },
      CANCELLED: { bg: 'bg-slate-100 text-slate-500 border-slate-200', icon: '✕' },

      COMPLETED: { bg: 'bg-emerald-50 text-emerald-700 border-emerald-200', icon: '✓' },
      FAILED: { bg: 'bg-rose-50 text-rose-700 border-rose-200', icon: '✕' },
      REVERSED: { bg: 'bg-purple-50 text-purple-700 border-purple-200', icon: '↩' },

      HELD: { bg: 'bg-emerald-50 text-emerald-700 border-emerald-200', icon: '🛡️' },
      DUE: { bg: 'bg-amber-50 text-amber-700 border-amber-200', icon: '⚠️' },
      NOT_DUE: { bg: 'bg-slate-100 text-slate-600 border-slate-200', icon: '⏳' },
      PARTIALLY_REFUNDED: { bg: 'bg-sky-50 text-sky-700 border-sky-200', icon: '↩' },
      REFUNDED: { bg: 'bg-sky-50 text-sky-700 border-sky-200', icon: '↩' },
      RETAINED: { bg: 'bg-rose-50 text-rose-700 border-rose-200', icon: '🔒' },
    };

    const cfg = map[status] || { bg: 'bg-slate-100 text-slate-600 border-slate-200', icon: '' };
    return `<span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cfg.bg}">
      <span>${cfg.icon}</span>
      <span>${status.replace('_', ' ')}</span>
    </span>`;
  }

  static async renderDashboard(container) {
    const user = AuthManager.getUser();
    const isOwnerOrManager = AuthManager.isOwnerOrManager(user);

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">Finance & Rent Management</h1>
            <p class="text-xs text-slate-500 mt-0.5">Track rent charges, payments, outstanding balances, receipts, and security deposits.</p>
          </div>
          <div class="flex items-center gap-2">
            <button id="btn-open-ai-finance" class="btn-secondary !text-xs !py-2 !px-3.5 flex items-center gap-1.5" title="Open AI Rental & Expense Assistant">
              <svg class="w-4 h-4 text-brand-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
              <span>Ask AI Assistant</span>
            </button>
          ${
            isOwnerOrManager
              ? `
                  <button id="btn-create-charge" class="px-3.5 py-2 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center gap-1.5">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                    <span>Create Rent Charge</span>
                  </button>
                  <button id="btn-record-payment" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center gap-1.5">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 9V7a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2m2 4h10a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2zm7-5a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
                    <span>Record Payment</span>
                  </button>`
              : ''
          }
          </div>
        </div>

        <!-- Summary Metrics Grid -->
        <div id="finance-summary-grid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs animate-pulse">
            <div class="h-4 bg-slate-100 rounded w-1/2 mb-2"></div>
            <div class="h-6 bg-slate-100 rounded w-3/4"></div>
          </div>
        </div>

        <!-- Filter & Nav Tabs -->
        <div class="bg-white p-3 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col lg:flex-row gap-3 justify-between items-center">
          <div class="flex items-center gap-1 bg-slate-100/80 p-1 rounded-xl border border-slate-200/60 w-full lg:w-auto">
            <button id="tab-charges" class="flex-1 lg:flex-none px-4 py-2 rounded-lg text-xs font-semibold transition-all">Rent Charges</button>
            <button id="tab-payments" class="flex-1 lg:flex-none px-4 py-2 rounded-lg text-xs font-semibold transition-all">Payments & Receipts</button>
            <button id="tab-deposits" class="flex-1 lg:flex-none px-4 py-2 rounded-lg text-xs font-semibold transition-all">Security Deposits</button>
          </div>

          <!-- Selectors & Date Filter -->
          <div class="flex flex-wrap items-center gap-2 w-full lg:w-auto">
            ${
              isOwnerOrManager
                ? `<select id="select-finance-property-filter" class="px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                     <option value="">All Properties</option>
                   </select>`
                : ''
            }
            <select id="select-tenancy-filter" class="px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
              <option value="">All Active Tenancies</option>
            </select>
            <div class="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs">
              <span class="text-[10px] uppercase font-bold text-slate-400">Date:</span>
              <input type="date" id="input-finance-start-date" class="bg-transparent border-0 text-slate-700 text-xs focus:outline-none" title="Filter from date" value="${this.startDateFilter || ''}" />
              <span class="text-slate-400">to</span>
              <input type="date" id="input-finance-end-date" class="bg-transparent border-0 text-slate-700 text-xs focus:outline-none" title="Filter to date" value="${this.endDateFilter || ''}" />
              ${(this.startDateFilter || this.endDateFilter) ? `<button id="btn-clear-finance-dates" class="text-rose-500 hover:text-rose-700 p-0.5 text-xs font-bold" title="Clear date filter">✕</button>` : ''}
            </div>
          </div>
        </div>

        <!-- Tab Content Workspace -->
        <div id="finance-tab-content"></div>
      </div>
    `;

    // Bind events immediately so buttons respond without delay, then load data
    this.bindDashboardEvents(container);
    await this.loadPropertyOptions();
    await this.loadTenancyOptions();
    await this.loadSummaryMetrics();
    await this.renderActiveTabContent();
  }

  static async loadPropertyOptions() {
    const select = document.querySelector('#select-finance-property-filter');
    if (!select) return;

    try {
      const res = await APIClient.get('/properties', { limit: 100 });
      const properties = APIClient.extractItems(res);

      let html = '<option value="">All Properties</option>';
      properties.forEach((p) => {
        html += `<option value="${p.id}" ${this.currentPropertyId === p.id ? 'selected' : ''}>${p.name}</option>`;
      });
      select.innerHTML = html;
      select.value = this.currentPropertyId;
    } catch (err) {
      console.warn('Unable to load property options for finance filter', err);
    }
  }

  static async loadTenancyOptions() {
    const select = document.querySelector('#select-tenancy-filter');
    if (!select) return;

    try {
      const user = AuthManager.getUser();
      const params = { limit: 100 };
      if (this.currentPropertyId) params.property_id = this.currentPropertyId;
      if (AuthManager.isTenant(user)) {
        params.tenant_id = user.tenant_profile_id || user.id;
      }

      const res = await APIClient.get('/tenancies', params);
      const tenancies = APIClient.extractItems(res);

      let html = '<option value="">All Tenancies</option>';
      tenancies.forEach((t) => {
        const title = t.tenant_name ? `${t.tenant_name} (${t.property_name || 'Tenancy #' + t.id})` : `Tenancy #${t.id}`;
        html += `<option value="${t.id}" ${this.currentTenancyId === t.id ? 'selected' : ''}>${title}</option>`;
      });
      select.innerHTML = html;
      select.value = this.currentTenancyId;
    } catch (err) {
      console.warn('Unable to load tenancy options', err);
    }
  }

  static async loadSummaryMetrics() {
    const grid = document.querySelector('#finance-summary-grid');
    if (!grid) return;

    try {
      const user = AuthManager.getUser();
      const params = {};
      if (this.currentPropertyId) params.property_id = this.currentPropertyId;
      if (this.currentTenancyId) params.tenancy_id = this.currentTenancyId;
      if (AuthManager.isTenant(user) && user.tenant_profile_id) {
        params.tenant_id = user.tenant_profile_id;
      }

      const summary = await APIClient.get('/finance/summary', params);

      const totalCharged = summary.total_rent_charged ?? 0;
      const totalPaid = summary.total_rent_paid ?? summary.total_payments_received ?? 0;
      const totalOutstanding = summary.total_outstanding ?? summary.outstanding_rent_balance ?? 0;
      const totalOverdue = summary.total_overdue ?? summary.overdue_rent_balance ?? 0;
      const depositHeld = summary.deposit_held ?? 0;
      const depositAgreed = summary.deposit_agreed ?? 0;

      grid.innerHTML = `
        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col justify-between">
          <p class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Total Charged</p>
          <div class="mt-2 flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-slate-900">${this.formatCurrency(totalCharged)}</span>
            <span class="text-xs text-slate-400 font-medium">Billed Rent</span>
          </div>
        </div>

        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col justify-between">
          <p class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Payments Received</p>
          <div class="mt-2 flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-emerald-600">${this.formatCurrency(totalPaid)}</span>
            <span class="text-xs text-emerald-600/80 font-medium">Collected</span>
          </div>
        </div>

        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col justify-between">
          <p class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Outstanding Balance</p>
          <div class="mt-2 flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-amber-600">${this.formatCurrency(totalOutstanding)}</span>
            <span class="text-xs text-amber-600/80 font-medium">Pending Due</span>
          </div>
        </div>

        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col justify-between">
          <p class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Overdue Balance</p>
          <div class="mt-2 flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-rose-600">${this.formatCurrency(totalOverdue)}</span>
            <span class="text-xs text-rose-600/80 font-medium">${summary.overdue_charges_count ? summary.overdue_charges_count + ' overdue' : 'Action Required'}</span>
          </div>
        </div>

        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col justify-between">
          <p class="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Security Deposit Held</p>
          <div class="mt-2 flex items-baseline justify-between">
            <span class="text-xl font-extrabold text-brand-600">${this.formatCurrency(depositHeld)}</span>
            <span class="text-xs text-slate-500 font-medium">Agreed: ${this.formatCurrency(depositAgreed)}</span>
          </div>
        </div>
      `;
    } catch (err) {
      grid.innerHTML = `<div class="col-span-full p-4 bg-white rounded-2xl border border-rose-200 text-rose-600 text-xs font-semibold">Failed to load financial metrics: ${err.message}</div>`;
    }
  }

  static bindDashboardEvents(container) {
    const btnTabCharges = container.querySelector('#tab-charges');
    const btnTabPayments = container.querySelector('#tab-payments');
    const btnTabDeposits = container.querySelector('#tab-deposits');
    const selectProperty = container.querySelector('#select-finance-property-filter');
    const selectTenancy = container.querySelector('#select-tenancy-filter');
    const inputStartDate = container.querySelector('#input-finance-start-date');
    const inputEndDate = container.querySelector('#input-finance-end-date');
    const btnClearDates = container.querySelector('#btn-clear-finance-dates');

    const updateTabStyles = () => {
      [btnTabCharges, btnTabPayments, btnTabDeposits].forEach((btn) => {
        if (!btn) return;
        btn.className = 'flex-1 lg:flex-none px-4 py-2 rounded-lg text-xs font-semibold transition-all text-slate-600 hover:text-slate-900';
      });

      const activeBtn = container.querySelector(`#tab-${this.activeTab}`);
      if (activeBtn) {
        activeBtn.className = 'flex-1 lg:flex-none px-4 py-2 rounded-lg text-xs font-semibold transition-all bg-brand-600 text-white shadow-xs';
      }
    };

    updateTabStyles();

    if (btnTabCharges) {
      btnTabCharges.onclick = async () => {
        this.activeTab = 'charges';
        updateTabStyles();
        await this.renderActiveTabContent();
      };
    }

    if (btnTabPayments) {
      btnTabPayments.onclick = async () => {
        this.activeTab = 'payments';
        updateTabStyles();
        await this.renderActiveTabContent();
      };
    }

    if (btnTabDeposits) {
      btnTabDeposits.onclick = async () => {
        this.activeTab = 'deposits';
        updateTabStyles();
        await this.renderActiveTabContent();
      };
    }

    if (selectProperty) {
      selectProperty.onchange = async (e) => {
        this.currentPropertyId = e.target.value;
        this.currentTenancyId = '';
        await this.loadTenancyOptions();
        await this.loadSummaryMetrics();
        await this.renderActiveTabContent();
      };
    }

    if (selectTenancy) {
      selectTenancy.onchange = async (e) => {
        this.currentTenancyId = e.target.value;
        await this.loadSummaryMetrics();
        await this.renderActiveTabContent();
      };
    }

    if (inputStartDate) {
      inputStartDate.onchange = async (e) => {
        this.startDateFilter = e.target.value;
        await this.renderActiveTabContent();
      };
    }

    if (inputEndDate) {
      inputEndDate.onchange = async (e) => {
        this.endDateFilter = e.target.value;
        await this.renderActiveTabContent();
      };
    }

    if (btnClearDates) {
      btnClearDates.onclick = async () => {
        this.startDateFilter = '';
        this.endDateFilter = '';
        if (inputStartDate) inputStartDate.value = '';
        if (inputEndDate) inputEndDate.value = '';
        btnClearDates.style.display = 'none';
        await this.renderActiveTabContent();
      };
    }

    const btnOpenAIFinance = container.querySelector('#btn-open-ai-finance');
    if (btnOpenAIFinance) {
      btnOpenAIFinance.onclick = () => {
        window.dispatchEvent(new CustomEvent('rentmate:navigate', { detail: { view: 'ai-finance' } }));
      };
    }

    const btnCreateCharge = container.querySelector('#btn-create-charge');
    if (btnCreateCharge) {
      btnCreateCharge.onclick = () => this.showCreateChargeModal();
    }

    const btnRecordPayment = container.querySelector('#btn-record-payment');
    if (btnRecordPayment) {
      btnRecordPayment.onclick = () => this.showRecordPaymentModal();
    }
  }

  static async renderActiveTabContent() {
    const tabContent = document.querySelector('#finance-tab-content');
    if (!tabContent) return;

    if (this.activeTab === 'charges') {
      await this.renderChargesTab(tabContent);
    } else if (this.activeTab === 'payments') {
      await this.renderPaymentsTab(tabContent);
    } else if (this.activeTab === 'deposits') {
      await this.renderDepositsTab(tabContent);
    }
  }

  // ==========================================
  // RENT CHARGES TAB
  // ==========================================

  static async renderChargesTab(container) {
    container.innerHTML = `
      <div class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
        <div class="flex items-center justify-between">
          <h2 class="text-base font-bold text-slate-900">Rent Charges</h2>
          <span class="text-xs text-slate-500 font-medium" id="charges-count">Loading...</span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead>
              <tr class="border-b border-slate-200 text-slate-500 font-bold uppercase tracking-wider text-[11px]">
                <th class="py-3 px-3">Tenancy / Tenant</th>
                <th class="py-3 px-3">Billing Period</th>
                <th class="py-3 px-3">Due Date</th>
                <th class="py-3 px-3 text-right">Amount</th>
                <th class="py-3 px-3 text-right">Paid</th>
                <th class="py-3 px-3 text-right">Outstanding</th>
                <th class="py-3 px-3 text-center">Status</th>
                <th class="py-3 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody id="charges-table-body" class="divide-y divide-slate-100 text-slate-700">
              <tr><td colspan="8" class="py-8 text-center text-slate-400">Loading rent charges...</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    `;

    try {
      const user = AuthManager.getUser();
      const isOwnerOrManager = AuthManager.isOwnerOrManager(user);
      const params = { limit: 100 };
      if (this.currentPropertyId) params.property_id = this.currentPropertyId;
      if (this.currentTenancyId) params.tenancy_id = this.currentTenancyId;
      if (AuthManager.isTenant(user) && user.tenant_profile_id) params.tenant_id = user.tenant_profile_id;

      const res = await APIClient.get('/rent-charges', params);
      let charges = APIClient.extractItems(res);

      if (this.startDateFilter) {
        charges = charges.filter((c) => {
          const d = c.billing_period_start || c.due_date;
          return d && d.slice(0, 10) >= this.startDateFilter;
        });
      }
      if (this.endDateFilter) {
        charges = charges.filter((c) => {
          const d = c.billing_period_end || c.due_date;
          return d && d.slice(0, 10) <= this.endDateFilter;
        });
      }

      const tbody = container.querySelector('#charges-table-body');
      const countEl = container.querySelector('#charges-count');
      countEl.textContent = `${charges.length} record(s)`;

      if (charges.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-slate-400">No rent charges found.</td></tr>`;
        return;
      }

      tbody.innerHTML = charges
        .map((c) => {
          const start = c.billing_period_start ? new Date(c.billing_period_start).toLocaleDateString() : 'N/A';
          const end = c.billing_period_end ? new Date(c.billing_period_end).toLocaleDateString() : 'N/A';
          const dueDate = c.due_date ? new Date(c.due_date).toLocaleDateString() : 'N/A';
          const canCancel = isOwnerOrManager && c.status !== 'CANCELLED' && c.status !== 'PAID' && parseFloat(c.paid_amount || 0) === 0;
          const canPay = isOwnerOrManager && c.status !== 'CANCELLED' && c.status !== 'PAID';

          return `
            <tr class="hover:bg-slate-50/70 transition-colors">
              <td class="py-3 px-3 font-semibold text-slate-900">
                ${c.tenant_name ? `${c.tenant_name}` : `Tenancy #${c.tenancy_id}`}
                <div class="text-[10px] text-slate-400 font-normal">${c.property_name || 'Property'}</div>
              </td>
              <td class="py-3 px-3 text-slate-600 font-mono text-[11px]">${start} → ${end}</td>
              <td class="py-3 px-3 text-slate-600">${dueDate}</td>
              <td class="py-3 px-3 text-right font-bold text-slate-900">${this.formatCurrency(c.amount)}</td>
              <td class="py-3 px-3 text-right font-semibold text-brand-700">${this.formatCurrency(c.paid_amount)}</td>
              <td class="py-3 px-3 text-right font-semibold text-amber-700">${this.formatCurrency(c.outstanding_amount ?? c.outstanding_balance ?? 0)}</td>
              <td class="py-3 px-3 text-center">${this.getStatusBadge(c.status)}</td>
              <td class="py-3 px-3 text-right space-x-1">
                ${
                  canPay
                    ? `<button data-pay-charge="${c.id}" class="px-2.5 py-1 bg-emerald-50 hover:bg-emerald-600 text-emerald-700 hover:text-white rounded-lg border border-emerald-200 transition-colors font-semibold text-xs">Pay</button>`
                    : ''
                }
                ${
                  canCancel
                    ? `<button data-cancel-charge="${c.id}" class="px-2.5 py-1 bg-rose-50 hover:bg-rose-600 text-rose-700 hover:text-white rounded-lg border border-rose-200 transition-colors text-xs font-semibold">Cancel</button>`
                    : ''
                }
              </td>
            </tr>
          `;
        })
        .join('');

      // Bind action handlers
      tbody.querySelectorAll('[data-pay-charge]').forEach((btn) => {
        btn.onclick = () => this.showRecordPaymentModal(btn.getAttribute('data-pay-charge'));
      });

      tbody.querySelectorAll('[data-cancel-charge]').forEach((btn) => {
        btn.onclick = () => this.confirmCancelCharge(btn.getAttribute('data-cancel-charge'));
      });
    } catch (err) {
      container.querySelector('#charges-table-body').innerHTML = `
        <tr><td colspan="8" class="py-4 text-center text-rose-600 font-semibold">Error loading charges: ${err.message}</td></tr>
      `;
    }
  }

  // ==========================================
  // PAYMENTS TAB
  // ==========================================

  static async renderPaymentsTab(container) {
    container.innerHTML = `
      <div class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
        <div class="flex items-center justify-between">
          <h2 class="text-base font-bold text-slate-900">Payment History & Receipts</h2>
          <span class="text-xs text-slate-500 font-medium" id="payments-count">Loading...</span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead>
              <tr class="border-b border-slate-200 text-slate-500 font-bold uppercase tracking-wider text-[11px]">
                <th class="py-3 px-3">Reference / Receipt #</th>
                <th class="py-3 px-3">Tenant / Charge</th>
                <th class="py-3 px-3">Payment Date</th>
                <th class="py-3 px-3">Method</th>
                <th class="py-3 px-3 text-right">Amount</th>
                <th class="py-3 px-3 text-center">Status</th>
                <th class="py-3 px-3 text-right">Receipt</th>
              </tr>
            </thead>
            <tbody id="payments-table-body" class="divide-y divide-slate-100 text-slate-700">
              <tr><td colspan="7" class="py-8 text-center text-slate-400">Loading payment records...</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    `;

    try {
      const user = AuthManager.getUser();
      const params = { limit: 100 };
      if (this.currentPropertyId) params.property_id = this.currentPropertyId;
      if (this.currentTenancyId) params.tenancy_id = this.currentTenancyId;
      if (AuthManager.isTenant(user) && user.tenant_profile_id) params.tenant_id = user.tenant_profile_id;

      const res = await APIClient.get('/payments', params);
      let payments = APIClient.extractItems(res);

      if (this.startDateFilter) {
        payments = payments.filter((p) => p.payment_date && p.payment_date.slice(0, 10) >= this.startDateFilter);
      }
      if (this.endDateFilter) {
        payments = payments.filter((p) => p.payment_date && p.payment_date.slice(0, 10) <= this.endDateFilter);
      }

      const tbody = container.querySelector('#payments-table-body');
      const countEl = container.querySelector('#payments-count');
      countEl.textContent = `${payments.length} record(s)`;

      if (payments.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400">No payment history found.</td></tr>`;
        return;
      }

      tbody.innerHTML = payments
        .map((p) => {
          const payDate = p.payment_date ? new Date(p.payment_date).toLocaleDateString() : 'N/A';
          return `
            <tr class="hover:bg-slate-50/70 transition-colors">
              <td class="py-3 px-3 font-mono text-brand-700 font-semibold">${p.reference_number || 'N/A'}</td>
              <td class="py-3 px-3 font-medium text-slate-900">
                ${p.tenant_name ? `${p.tenant_name}` : `Tenancy #${p.tenancy_id}`}
                <div class="text-[10px] text-slate-400">Charge #${p.rent_charge_id}</div>
              </td>
              <td class="py-3 px-3 text-slate-600">${payDate}</td>
              <td class="py-3 px-3 text-slate-700 font-medium">${p.payment_method}</td>
              <td class="py-3 px-3 text-right font-extrabold text-brand-700">${this.formatCurrency(p.amount)}</td>
              <td class="py-3 px-3 text-center">${this.getStatusBadge(p.status)}</td>
              <td class="py-3 px-3 text-right">
                <button data-view-receipt="${p.id}" class="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg border border-slate-200 transition-colors font-semibold text-xs flex items-center justify-end gap-1 ml-auto">
                  <svg class="w-3.5 h-3.5 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                  <span>Receipt</span>
                </button>
              </td>
            </tr>
          `;
        })
        .join('');

      tbody.querySelectorAll('[data-view-receipt]').forEach((btn) => {
        btn.onclick = () => this.showReceiptModal(btn.getAttribute('data-view-receipt'));
      });
    } catch (err) {
      container.querySelector('#payments-table-body').innerHTML = `
        <tr><td colspan="7" class="py-4 text-center text-rose-400">Error loading payments: ${err.message}</td></tr>
      `;
    }
  }

  // ==========================================
  // DEPOSITS TAB
  // ==========================================

  static async renderDepositsTab(container) {
    const user = AuthManager.getUser();
    const isOwnerOrManager = AuthManager.isOwnerOrManager(user);

    container.innerHTML = `
      <div class="space-y-6">
        <div class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 class="text-base font-bold text-slate-900">Security Deposit Summary</h2>
              <p class="text-xs text-slate-500">Agreed deposit, payments received, refunds, and retained amounts.</p>
            </div>
            ${
              isOwnerOrManager && this.currentTenancyId
                ? `<button id="btn-deposit-txn" class="px-3.5 py-2 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center gap-1.5">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                    <span>Record Deposit Action</span>
                  </button>`
                : ''
            }
          </div>

          <div id="deposit-summary-box" class="p-4 bg-slate-50 rounded-xl border border-slate-200/80">
            <p class="text-xs text-slate-400 text-center py-4">Please select a specific tenancy from the dropdown to view detailed security deposit status.</p>
          </div>
        </div>

        <div class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
          <h3 class="text-sm font-bold text-slate-900">Deposit Transaction History</h3>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead>
                <tr class="border-b border-slate-200 text-slate-500 font-bold uppercase tracking-wider text-[11px]">
                  <th class="py-3 px-3">Date</th>
                  <th class="py-3 px-3">Type</th>
                  <th class="py-3 px-3 text-right">Amount</th>
                  <th class="py-3 px-3">Notes</th>
                </tr>
              </thead>
              <tbody id="deposit-history-tbody" class="divide-y divide-slate-100 text-slate-700">
                <tr><td colspan="4" class="py-6 text-center text-slate-400">Select a tenancy to view history.</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    if (!this.currentTenancyId) return;

    try {
      const depInfo = await APIClient.get(`/deposits/tenancy/${this.currentTenancyId}`);
      const summaryBox = container.querySelector('#deposit-summary-box');
      const historyTbody = container.querySelector('#deposit-history-tbody');

      const agreed = depInfo.agreed_deposit ?? depInfo.security_deposit_expected ?? 0;
      const received = depInfo.total_received ?? depInfo.security_deposit_received ?? 0;
      const refunded = depInfo.total_refunded ?? depInfo.security_deposit_refunded ?? 0;
      const retained = depInfo.total_retained ?? depInfo.security_deposit_retained ?? 0;
      const held = depInfo.current_held ?? (Number(received) - Number(refunded) - Number(retained));

      summaryBox.innerHTML = `
        <div class="grid grid-cols-2 sm:grid-cols-6 gap-3 text-center">
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Agreed Deposit</span>
            <div class="text-base font-extrabold text-slate-900 mt-1">${this.formatCurrency(agreed)}</div>
          </div>
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Received</span>
            <div class="text-base font-extrabold text-emerald-700 mt-1">${this.formatCurrency(received)}</div>
          </div>
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Current Held</span>
            <div class="text-base font-extrabold text-brand-700 mt-1">${this.formatCurrency(held)}</div>
          </div>
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Refunded</span>
            <div class="text-base font-extrabold text-sky-700 mt-1">${this.formatCurrency(refunded)}</div>
          </div>
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Retained</span>
            <div class="text-base font-extrabold text-rose-700 mt-1">${this.formatCurrency(retained)}</div>
          </div>
          <div>
            <span class="text-[10px] uppercase tracking-wider font-bold text-slate-500">Status</span>
            <div class="mt-1">${this.getStatusBadge(depInfo.status || 'HELD')}</div>
          </div>
        </div>
      `;

      const txns = depInfo.transactions || [];
      if (txns.length === 0) {
        historyTbody.innerHTML = `<tr><td colspan="4" class="py-6 text-center text-slate-400">No deposit transactions recorded yet.</td></tr>`;
      } else {
        historyTbody.innerHTML = txns
          .map((t) => {
            const dateStr = t.transaction_date ? new Date(t.transaction_date).toLocaleDateString() : 'N/A';
            return `
              <tr class="hover:bg-slate-50/70 transition-colors">
                <td class="py-3 px-3 text-slate-600 font-mono">${dateStr}</td>
                <td class="py-3 px-3 font-semibold text-slate-900">${t.transaction_type}</td>
                <td class="py-3 px-3 text-right font-bold text-brand-700">${this.formatCurrency(t.amount)}</td>
                <td class="py-3 px-3 text-slate-500">${t.notes || '—'}</td>
              </tr>
            `;
          })
          .join('');
      }

      const btnDepositTxn = container.querySelector('#btn-deposit-txn');
      if (btnDepositTxn) {
        btnDepositTxn.onclick = () => this.showDepositTransactionModal(depInfo);
      }
    } catch (err) {
      Toast.error(`Failed to load deposit info: ${err.message}`);
    }
  }

  // ==========================================
  // MODALS
  // ==========================================

  static async showCreateChargeModal() {
    try {
      const res = await APIClient.get('/tenancies', { limit: 100 });
      const tenancies = APIClient.extractItems(res);

      if (tenancies.length === 0) {
        Toast.warning('No active tenancies found. Please create a tenancy first.');
        return;
      }

      const today = new Date().toISOString().split('T')[0];
      const monthStart = new Date(new Date().getFullYear(), new Date().getMonth(), 1).toISOString().split('T')[0];
      const monthEnd = new Date(new Date().getFullYear(), new Date().getMonth() + 1, 0).toISOString().split('T')[0];

      const content = document.createElement('div');
      content.innerHTML = `
        <form id="form-create-charge" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Tenancy</label>
            <select name="tenancy_id" id="modal-tenancy-select" required class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">
              ${tenancies
                .map(
                  (t) =>
                    `<option value="${t.id}" data-rent="${t.monthly_rent || t.rent_amount || 0}">${t.tenant_name ? t.tenant_name : 'Tenancy #' + t.id} — Rent: ₹${t.monthly_rent || t.rent_amount || 0}/mo</option>`
                )
                .join('')}
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Billing Period Start</label>
              <input type="date" name="billing_period_start" value="${monthStart}" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Billing Period End</label>
              <input type="date" name="billing_period_end" value="${monthEnd}" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Due Date</label>
              <input type="date" name="due_date" value="${today}" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Rent Amount (₹)</label>
              <input type="number" step="0.01" min="1" name="amount" id="modal-charge-amount" required placeholder="15000" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Description / Note</label>
            <input type="text" name="description" placeholder="Monthly rent for Jan 2027" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
          </div>
        </form>
      `;

      // Auto-set charge amount when tenancy selected
      const tenancySelect = content.querySelector('#modal-tenancy-select');
      const amountInput = content.querySelector('#modal-charge-amount');
      const updateAmount = () => {
        const selected = tenancySelect.options[tenancySelect.selectedIndex];
        if (selected) {
          amountInput.value = selected.getAttribute('data-rent') || '';
        }
      };
      tenancySelect.onchange = updateAmount;
      updateAmount();

      Modal.open({
        title: 'Create Rent Charge',
        content,
        confirmText: 'Generate Charge',
        onConfirm: async () => {
          const form = content.querySelector('#form-create-charge');
          const formData = new FormData(form);
          const payload = {
            tenancy_id: formData.get('tenancy_id'),
            billing_period_start: formData.get('billing_period_start'),
            billing_period_end: formData.get('billing_period_end'),
            due_date: formData.get('due_date'),
            amount: parseFloat(formData.get('amount')),
            description: formData.get('description') || null,
          };

          await APIClient.post('/rent-charges', payload);
          Toast.success('Rent charge created successfully!');
          await this.loadSummaryMetrics();
          await this.renderActiveTabContent();
        },
      });
    } catch (err) {
      Toast.error(`Failed to prepare rent charge modal: ${err.message}`);
    }
  }

  static async showRecordPaymentModal(preselectedChargeId = null) {
    try {
      const res = await APIClient.get('/rent-charges', { limit: 100 });
      const charges = APIClient.extractItems(res).filter((c) => c.status !== 'PAID' && c.status !== 'CANCELLED');

      if (charges.length === 0) {
        Toast.warning('No outstanding rent charges available for payment.');
        return;
      }

      const today = new Date().toISOString().split('T')[0];

      const content = document.createElement('div');
      content.innerHTML = `
        <form id="form-record-payment" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Select Rent Charge</label>
            <select name="rent_charge_id" id="modal-payment-charge-select" required class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">
              ${charges
                .map((c) => {
                  const selected = preselectedChargeId && String(preselectedChargeId) === String(c.id) ? 'selected' : '';
                  const due = c.outstanding_balance ?? c.outstanding_amount ?? c.amount;
                  return `<option value="${c.id}" ${selected} data-outstanding="${due}" data-tenancy-id="${c.tenancy_id}">Charge for ${c.tenant_name || 'Tenancy #' + c.tenancy_id} — Due: ₹${due}</option>`;
                })
                .join('')}
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Payment Amount (₹)</label>
              <input type="number" step="0.01" min="1" name="amount" id="modal-payment-amount" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Payment Method</label>
              <select name="payment_method" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                <option value="BANK_TRANSFER">Bank Transfer</option>
                <option value="CASH">Cash</option>
                <option value="CARD">Card</option>
                <option value="ONLINE">Online</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Payment Date</label>
              <input type="date" name="payment_date" value="${today}" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Reference # (Optional)</label>
              <input type="text" name="reference_number" placeholder="TXN-987654" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes</label>
            <input type="text" name="notes" placeholder="Partial payment via GPay" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
          </div>
        </form>
      `;

      const chargeSelect = content.querySelector('#modal-payment-charge-select');
      const amtInput = content.querySelector('#modal-payment-amount');

      const updatePaymentAmt = () => {
        const opt = chargeSelect.options[chargeSelect.selectedIndex];
        if (opt) amtInput.value = opt.getAttribute('data-outstanding') || '';
      };
      chargeSelect.onchange = updatePaymentAmt;
      updatePaymentAmt();

      Modal.open({
        title: 'Record Payment',
        content,
        confirmText: 'Record Payment',
        onConfirm: async () => {
          const form = content.querySelector('#form-record-payment');
          const formData = new FormData(form);
          const selectedOption = chargeSelect.options[chargeSelect.selectedIndex];
          const tenancyId = selectedOption?.getAttribute('data-tenancy-id');
          const rentChargeId = formData.get('rent_charge_id');

          const payload = {
            tenancy_id: tenancyId,
            rent_charge_id: rentChargeId || null,
            amount: parseFloat(formData.get('amount')),
            payment_method: formData.get('payment_method'),
            payment_date: formData.get('payment_date'),
            reference_number: formData.get('reference_number') || null,
            notes: formData.get('notes') || null,
          };

          await APIClient.post('/payments', payload);
          Toast.success('Payment recorded successfully!');
          await this.loadSummaryMetrics();
          await this.renderActiveTabContent();
        },
      });
    } catch (err) {
      Toast.error(`Failed to load payment form: ${err.message}`);
    }
  }

  static async showDepositTransactionModal(depInfo) {
    const today = new Date().toISOString().split('T')[0];

    const content = document.createElement('div');
    content.innerHTML = `
      <form id="form-deposit-txn" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Transaction Type</label>
          <select name="transaction_type" required class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
            <option value="PAYMENT">Deposit Payment Received</option>
            <option value="REFUND">Deposit Refunded</option>
            <option value="RETENTION">Deposit Retained (Deduction)</option>
          </select>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Amount (₹)</label>
            <input type="number" step="0.01" min="1" name="amount" required placeholder="5000" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Transaction Date</label>
            <input type="date" name="transaction_date" value="${today}" required class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
          </div>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes / Reason</label>
          <input type="text" name="notes" placeholder="Security deposit received upon move-in" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
        </div>
      </form>
    `;

    Modal.open({
      title: `Record Deposit Action (Tenancy #${depInfo.tenancy_id})`,
      content,
      confirmText: 'Record Action',
      onConfirm: async () => {
        const form = content.querySelector('#form-deposit-txn');
        const formData = new FormData(form);
        const payload = {
          tenancy_id: depInfo.tenancy_id,
          transaction_type: formData.get('transaction_type'),
          amount: parseFloat(formData.get('amount')),
          transaction_date: formData.get('transaction_date'),
          notes: formData.get('notes') || null,
        };

        await APIClient.post('/deposits', payload);
        Toast.success('Deposit transaction recorded successfully!');
        await this.loadSummaryMetrics();
        await this.renderActiveTabContent();
      },
    });
  }

  static async showReceiptModal(paymentId) {
    try {
      const receipt = await APIClient.get(`/payments/${paymentId}/receipt`);
      const payDate = receipt.payment_date ? new Date(receipt.payment_date).toLocaleDateString() : 'N/A';

      const content = document.createElement('div');
      content.className = 'space-y-6 p-2';
      content.innerHTML = `
        <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-6">
          <!-- Receipt Header -->
          <div class="flex items-center justify-between border-b border-slate-200 pb-4">
            <div>
              <div class="text-xs uppercase font-extrabold text-brand-700 tracking-widest">OFFICIAL PAYMENT RECEIPT</div>
              <div class="text-lg font-mono font-bold text-slate-900 mt-0.5">${receipt.receipt_number}</div>
            </div>
            <div class="text-right">
              ${this.getStatusBadge(receipt.status)}
              <div class="text-[11px] text-slate-500 mt-1">${payDate}</div>
            </div>
          </div>

          <!-- Billing Info -->
          <div class="grid grid-cols-2 gap-4 text-xs">
            <div>
              <span class="text-slate-500 uppercase text-[10px] font-bold tracking-wider">Tenant</span>
              <p class="font-bold text-slate-900 mt-0.5">${receipt.tenant_name || 'Tenant #' + receipt.tenant_id}</p>
            </div>
            <div>
              <span class="text-slate-500 uppercase text-[10px] font-bold tracking-wider">Property</span>
              <p class="font-bold text-slate-900 mt-0.5">${receipt.property_name || 'Property'}</p>
            </div>
          </div>

          <!-- Financial Details Box -->
          <div class="bg-slate-50 rounded-xl p-4 border border-slate-200 space-y-2 text-xs">
            <div class="flex justify-between text-slate-600">
              <span>Billing Period</span>
              <span class="font-mono text-slate-800">${receipt.billing_period || 'N/A'}</span>
            </div>
            <div class="flex justify-between text-slate-600">
              <span>Payment Method</span>
              <span class="font-semibold text-slate-800">${receipt.payment_method}</span>
            </div>
            ${
              receipt.reference_number
                ? `<div class="flex justify-between text-slate-600">
                    <span>Reference #</span>
                    <span class="font-mono text-brand-700 font-bold">${receipt.reference_number}</span>
                  </div>`
                : ''
            }
            <div class="border-t border-slate-200 pt-2 flex justify-between items-center text-sm font-bold text-slate-900">
              <span>Amount Paid</span>
              <span class="text-brand-700 text-base font-extrabold">${this.formatCurrency(receipt.amount)}</span>
            </div>
          </div>

          ${
            receipt.notes
              ? `<div class="text-xs text-slate-500 italic">Notes: ${receipt.notes}</div>`
              : ''
          }

          <div class="text-[10px] text-center text-slate-400 border-t border-slate-100 pt-3">
            Thank you for your payment. Generated electronically by RentMate.
          </div>
        </div>
      `;

      Modal.open({
        title: 'Payment Receipt',
        content,
        cancelText: 'Close',
        confirmText: 'Print Receipt',
        onConfirm: async () => {
          window.print();
        },
      });
    } catch (err) {
      Toast.error(`Failed to fetch receipt: ${err.message}`);
    }
  }

  static confirmCancelCharge(chargeId) {
    Modal.confirm({
      title: 'Cancel Rent Charge',
      message: `Are you sure you want to cancel rent charge #${chargeId}? Cancelled charges cannot accept payments.`,
      confirmText: 'Cancel Charge',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.post(`/rent-charges/${chargeId}/cancel`);
        Toast.success('Rent charge cancelled successfully!');
        await this.loadSummaryMetrics();
        await this.renderActiveTabContent();
      },
    });
  }
}
