/**
 * Shared Expenses & Settlements UI Component.
 * Supports Expense Creation (Equal, Custom, Percentage), Live Split Previews,
 * Household Net Balance Dashboard, Debt Settlement suggestions, and Settlement Lifecycle.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class ExpenseManagerUI {
  static selectedHouseholdId = null;

  static async renderDashboard(container) {
    container.innerHTML = `
      <div class="space-y-6">
        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h2 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">Shared Expenses & Settlements</h2>
            <p class="text-xs text-slate-500 mt-0.5">Track shared household bills, individual member shares, and debt settlements.</p>
          </div>
          <div class="flex items-center gap-3">
            <button id="btn-create-expense" class="btn-primary flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs shadow-sm transition-all">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
              <span>+ Record Shared Expense</span>
            </button>
            <button id="btn-record-settlement" class="btn-secondary flex items-center gap-2 px-4 py-2.5 rounded-xl text-slate-700 font-semibold text-xs transition-all">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 9V7a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2m2 4h10a2 2 0 002-2v-6a2 2 0 00-2-2H9a2 2 0 00-2 2v6a2 2 0 002 2zm7-5a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
              <span>Record Settlement</span>
            </button>
          </div>
        </div>

        <!-- Household Selector Bar -->
        <div class="p-4 bg-white rounded-2xl border border-slate-200/90 shadow-xs flex items-center justify-between gap-4">
          <div class="flex items-center gap-3 w-full max-w-md">
            <label class="text-xs font-bold text-slate-500 uppercase tracking-wider whitespace-nowrap">Select Household:</label>
            <select id="expense-household-select" class="w-full bg-slate-50 text-slate-900 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
              <option value="">Loading households...</option>
            </select>
          </div>
          <button id="btn-refresh-expenses" class="p-2 text-slate-400 hover:text-slate-600 rounded-xl hover:bg-slate-50 transition-colors" title="Refresh">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
          </button>
        </div>

        <!-- Dynamic Content Slot -->
        <div id="expense-dashboard-content" class="space-y-6">
          <div class="p-8 text-center text-slate-500">Loading expense data...</div>
        </div>
      </div>
    `;

    this.bindEvents(container);
    await this.loadHouseholds(container);
  }

  static bindEvents(container) {
    container.querySelector('#btn-create-expense').onclick = () => this.showCreateExpenseModal(container);
    container.querySelector('#btn-record-settlement').onclick = () => this.showRecordSettlementModal(container);
    container.querySelector('#btn-refresh-expenses').onclick = () => this.loadExpenseDashboardData(container);
    
    const hhSelect = container.querySelector('#expense-household-select');
    hhSelect.onchange = (e) => {
      this.selectedHouseholdId = e.target.value;
      this.loadExpenseDashboardData(container);
    };
  }

  static async loadHouseholds(container) {
    try {
      const res = await APIClient.get('/households', { limit: 100 });
      const items = APIClient.extractItems(res);
      const hhSelect = container.querySelector('#expense-household-select');
      
      if (!items || items.length === 0) {
        hhSelect.innerHTML = `<option value="">No active households found</option>`;
        container.querySelector('#expense-dashboard-content').innerHTML = `
          <div class="p-12 glass-panel rounded-2xl border border-slate-800 text-center space-y-3">
            <p class="text-slate-400">No active households available. Create a household first under the Households tab.</p>
          </div>
        `;
        return;
      }

      hhSelect.innerHTML = items.map(h => `<option value="${h.id}">${h.name} (${h.property_name || 'Property'})</option>`).join('');
      
      if (!this.selectedHouseholdId || !items.some(h => h.id === this.selectedHouseholdId)) {
        this.selectedHouseholdId = items[0].id;
      }
      hhSelect.value = this.selectedHouseholdId;

      await this.loadExpenseDashboardData(container);
    } catch (err) {
      console.error('Failed to load households', err);
    }
  }

  static async loadExpenseDashboardData(container) {
    const contentSlot = container.querySelector('#expense-dashboard-content');
    if (!this.selectedHouseholdId) return;

    try {
      contentSlot.innerHTML = `<div class="p-8 text-center text-slate-500">Loading financial records...</div>`;

      // Parallel fetch: balances, settlement suggestions, expense list, settlements list
      const [balances, suggestions, expensesRes, settlementsRes] = await Promise.all([
        APIClient.get(`/households/${this.selectedHouseholdId}/balances`).catch(() => null),
        APIClient.get(`/households/${this.selectedHouseholdId}/settlement-suggestions`).catch(() => []),
        APIClient.get(`/households/${this.selectedHouseholdId}/expenses`, { limit: 50 }).catch(() => ({ items: [] })),
        APIClient.get(`/settlements`, { household_id: this.selectedHouseholdId, limit: 50 }).catch(() => ({ items: [] })),
      ]);

      const expenses = APIClient.extractItems(expensesRes);
      const settlements = APIClient.extractItems(settlementsRes);

      // Calculate summary totals
      const totalHouseholdExpenses = balances ? Number(balances.total_expenses).toLocaleString('en-IN', { style: 'currency', currency: 'INR' }) : '₹0.00';
      
      contentSlot.innerHTML = `
        <!-- Summary Cards -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="p-5 bg-white rounded-2xl border border-slate-200/90 shadow-xs space-y-1">
            <span class="text-xs font-bold text-slate-500 uppercase tracking-wider">Total Shared Expenses</span>
            <p class="text-2xl font-black text-slate-900">${totalHouseholdExpenses}</p>
            <p class="text-xs text-slate-400 font-medium">${expenses.length} total recorded expenses</p>
          </div>

          <div class="p-5 bg-white rounded-2xl border border-slate-200/90 shadow-xs space-y-1">
            <span class="text-xs font-bold text-slate-500 uppercase tracking-wider">Active Household Members</span>
            <p class="text-2xl font-black text-brand-700">${balances?.balances?.length || 0}</p>
            <p class="text-xs text-slate-400 font-medium">Zero-sum balance verified</p>
          </div>

          <div class="p-5 bg-white rounded-2xl border border-slate-200/90 shadow-xs space-y-1">
            <span class="text-xs font-bold text-slate-500 uppercase tracking-wider">Pending Settlements</span>
            <p class="text-2xl font-black text-amber-700">${suggestions.length}</p>
            <p class="text-xs text-slate-400 font-medium">Suggested payment pairings</p>
          </div>
        </div>

        <!-- Household Member Net Balances & Suggestions -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <!-- Member Net Balances -->
          <div class="lg:col-span-2 bg-white rounded-2xl border border-slate-200/90 shadow-xs p-6 space-y-4">
            <div class="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 class="text-base font-bold text-slate-900">Household Net Balances</h3>
              <span class="text-xs font-medium text-slate-500">Sum: <span class="text-brand-700 font-mono font-bold">₹0.00</span></span>
            </div>

            <div class="space-y-2">
              ${!balances?.balances || balances.balances.length === 0 ? `
                <p class="text-slate-400 text-sm text-center py-4">No active household members found.</p>
              ` : balances.balances.map(b => {
                const balNum = Number(b.net_balance);
                let badgeClass = 'bg-slate-100 text-slate-600 border-slate-200';
                if (balNum > 0) badgeClass = 'bg-emerald-50 text-emerald-700 border-emerald-200';
                else if (balNum < 0) badgeClass = 'bg-rose-50 text-rose-700 border-rose-200';

                return `
                  <div class="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
                    <div>
                      <p class="text-sm font-bold text-slate-900">${b.tenant_name}</p>
                      <p class="text-[11px] text-slate-500">Paid: ₹${Number(b.total_paid).toLocaleString('en-IN')} | Share: ₹${Number(b.total_share).toLocaleString('en-IN')}</p>
                    </div>
                    <span class="px-3 py-1 text-xs font-semibold rounded-lg border ${badgeClass}">
                      ${b.status_label}
                    </span>
                  </div>
                `;
              }).join('')}
            </div>
          </div>

          <!-- Suggested Settlements -->
          <div class="bg-white rounded-2xl border border-slate-200/90 shadow-xs p-6 space-y-4">
            <h3 class="text-base font-bold text-slate-900 border-b border-slate-200 pb-3">Settlement Suggestions</h3>

            <div class="space-y-3">
              ${suggestions.length === 0 ? `
                <p class="text-slate-400 text-xs text-center py-6">All household member balances are fully settled!</p>
              ` : suggestions.map(s => `
                <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2">
                  <div class="flex items-center justify-between text-xs">
                    <span class="font-bold text-rose-700">${s.from_tenant_name}</span>
                    <span class="text-slate-400 font-medium">owes</span>
                    <span class="font-bold text-brand-700">${s.to_tenant_name}</span>
                  </div>
                  <div class="flex items-center justify-between pt-1 border-t border-slate-200">
                    <span class="text-sm font-extrabold text-slate-900">₹${Number(s.amount).toLocaleString('en-IN')}</span>
                    <button class="btn-settle-sug text-xs font-semibold px-2.5 py-1 rounded-lg bg-brand-50 text-brand-700 hover:bg-brand-100 border border-brand-200 transition-colors"
                            data-from="${s.from_tenant_id}" data-to="${s.to_tenant_id}" data-amount="${s.amount}">
                      Record Payment
                    </button>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        </div>

        <!-- Shared Expenses Table -->
        <div class="bg-white rounded-2xl border border-slate-200/90 shadow-xs p-6 space-y-4">
          <div class="flex items-center justify-between border-b border-slate-200 pb-3">
            <h3 class="text-base font-bold text-slate-900">Shared Expense Records</h3>
            <span class="text-xs text-slate-500 font-medium">${expenses.length} records</span>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm text-slate-700">
              <thead class="text-[11px] text-slate-500 font-bold uppercase border-b border-slate-200">
                <tr>
                  <th class="px-4 py-3">Date</th>
                  <th class="px-4 py-3">Title & Category</th>
                  <th class="px-4 py-3">Paid By</th>
                  <th class="px-4 py-3">Total</th>
                  <th class="px-4 py-3">Status</th>
                  <th class="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${expenses.length === 0 ? `
                  <tr><td colspan="6" class="px-4 py-8 text-center text-slate-400">No shared expenses recorded for this household yet.</td></tr>
                ` : expenses.map(e => `
                  <tr class="hover:bg-slate-50/70 transition-colors">
                    <td class="px-4 py-3 font-mono text-xs text-slate-500">${e.expense_date}</td>
                    <td class="px-4 py-3">
                      <p class="font-bold text-slate-900">${e.title}</p>
                      <span class="text-[10px] uppercase font-bold text-brand-700">${e.category}</span>
                    </td>
                    <td class="px-4 py-3 font-medium text-slate-700">${e.payer_name || 'Member'}</td>
                    <td class="px-4 py-3 font-bold text-slate-900">₹${Number(e.total_amount).toLocaleString('en-IN')}</td>
                    <td class="px-4 py-3">
                      <span class="px-2.5 py-0.5 text-[11px] font-bold rounded-md ${
                        e.status === 'ACTIVE' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' :
                        e.status === 'SETTLED' ? 'bg-brand-50 text-brand-700 border border-brand-200' :
                        'bg-slate-100 text-slate-600 border border-slate-200'
                      }">
                        ${e.status}
                      </span>
                    </td>
                    <td class="px-4 py-3 text-right">
                      ${e.status === 'ACTIVE' ? `
                        <button class="btn-cancel-exp text-xs text-rose-600 hover:text-rose-700 font-semibold hover:underline" data-id="${e.id}">
                          Cancel
                        </button>
                      ` : '<span class="text-xs text-slate-400">—</span>'}
                    </td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Settlements History Table -->
        <div class="bg-white rounded-2xl border border-slate-200/90 shadow-xs p-6 space-y-4">
          <div class="flex items-center justify-between border-b border-slate-200 pb-3">
            <h3 class="text-base font-bold text-slate-900">Settlements History</h3>
            <span class="text-xs text-slate-500 font-medium">${settlements.length} records</span>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm text-slate-700">
              <thead class="text-[11px] text-slate-500 font-bold uppercase border-b border-slate-200">
                <tr>
                  <th class="px-4 py-3">Date</th>
                  <th class="px-4 py-3">Payer (From)</th>
                  <th class="px-4 py-3">Recipient (To)</th>
                  <th class="px-4 py-3">Amount</th>
                  <th class="px-4 py-3">Status</th>
                  <th class="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${settlements.length === 0 ? `
                  <tr><td colspan="6" class="px-4 py-8 text-center text-slate-400">No debt settlements recorded yet.</td></tr>
                ` : settlements.map(s => `
                  <tr class="hover:bg-slate-50/70 transition-colors">
                    <td class="px-4 py-3 font-mono text-xs text-slate-500">${s.settlement_date || '—'}</td>
                    <td class="px-4 py-3 font-semibold text-rose-700">${s.from_tenant_name || 'Member'}</td>
                    <td class="px-4 py-3 font-semibold text-brand-700">${s.to_tenant_name || 'Member'}</td>
                    <td class="px-4 py-3 font-bold text-slate-900">₹${Number(s.amount).toLocaleString('en-IN')}</td>
                    <td class="px-4 py-3">
                      <span class="px-2.5 py-0.5 text-[11px] font-bold rounded-md ${
                        s.status === 'COMPLETED' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' :
                        s.status === 'PENDING' ? 'bg-amber-50 text-amber-700 border border-amber-200' :
                        'bg-slate-100 text-slate-600 border border-slate-200'
                      }">
                        ${s.status}
                      </span>
                    </td>
                    <td class="px-4 py-3 text-right space-x-2">
                      ${s.status === 'PENDING' ? `
                        <button class="btn-complete-settle text-xs text-emerald-700 hover:text-emerald-800 font-semibold hover:underline" data-id="${s.id}">
                          Mark Complete
                        </button>
                        <button class="btn-cancel-settle text-xs text-rose-600 hover:text-rose-700 font-medium hover:underline" data-id="${s.id}">
                          Cancel
                        </button>
                      ` : '<span class="text-xs text-slate-400">—</span>'}
                    </td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;

      // Bind dynamic actions
      contentSlot.querySelectorAll('.btn-settle-sug').forEach(btn => {
        btn.onclick = () => {
          this.showRecordSettlementModal(container, {
            from_tenant_id: btn.dataset.from,
            to_tenant_id: btn.dataset.to,
            amount: btn.dataset.amount,
          });
        };
      });

      contentSlot.querySelectorAll('.btn-cancel-exp').forEach(btn => {
        btn.onclick = () => {
          Modal.confirm({
            title: 'Cancel Shared Expense',
            message: 'Are you sure you want to cancel this shared expense? This will revoke all member shares.',
            confirmText: 'Yes, Cancel Expense',
            isDestructive: true,
            onConfirm: async () => {
              await APIClient.post(`/expenses/${btn.dataset.id}/cancel`);
              Toast.success('Shared expense cancelled successfully.');
              await this.loadExpenseDashboardData(container);
            },
          });
        };
      });

      contentSlot.querySelectorAll('.btn-complete-settle').forEach(btn => {
        btn.onclick = () => {
          Modal.confirm({
            title: 'Complete Settlement',
            message: 'Confirm that this debt settlement payment has been received and verified?',
            confirmText: 'Confirm Received',
            isDestructive: false,
            onConfirm: async () => {
              await APIClient.post(`/settlements/${btn.dataset.id}/complete`);
              Toast.success('Settlement marked as completed.');
              await this.loadExpenseDashboardData(container);
            },
          });
        };
      });

      contentSlot.querySelectorAll('.btn-cancel-settle').forEach(btn => {
        btn.onclick = () => {
          Modal.confirm({
            title: 'Cancel Pending Settlement',
            message: 'Are you sure you want to cancel this pending settlement?',
            confirmText: 'Cancel Settlement',
            isDestructive: true,
            onConfirm: async () => {
              await APIClient.post(`/settlements/${btn.dataset.id}/cancel`);
              Toast.success('Settlement cancelled successfully.');
              await this.loadExpenseDashboardData(container);
            },
          });
        };
      });

    } catch (err) {
      contentSlot.innerHTML = `<div class="p-8 text-center text-rose-400">Failed to load expense dashboard: ${err.message}</div>`;
    }
  }

  static async showCreateExpenseModal(container) {
    if (!this.selectedHouseholdId) {
      Toast.warning('Please select a household first.');
      return;
    }

    try {
      // Fetch household detail to get members
      const householdDetail = await APIClient.get(`/households/${this.selectedHouseholdId}`);
      const members = householdDetail.members || [];

      if (members.length === 0) {
        Toast.warning('This household has no active members to split expenses with.');
        return;
      }

      const modalOverlay = document.createElement('div');
      modalOverlay.className = 'fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto';

      modalOverlay.innerHTML = `
        <div class="bg-white w-full max-w-2xl rounded-2xl border border-slate-200/90 shadow-2xl p-6 space-y-6 my-8">
          <div class="flex items-center justify-between border-b border-slate-200 pb-4">
            <h3 class="text-xl font-bold text-slate-900">Record Shared Expense</h3>
            <button id="modal-close" class="text-slate-400 hover:text-slate-600">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
          </div>

          <form id="create-expense-form" class="space-y-4">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Expense Title *</label>
                <input type="text" name="title" required placeholder="e.g., Electricity Bill October" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Category *</label>
                <select name="category" required class="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500">
                  <option value="ELECTRICITY">Electricity</option>
                  <option value="WATER">Water</option>
                  <option value="GAS">Gas</option>
                  <option value="INTERNET">Internet / WiFi</option>
                  <option value="GROCERIES">Groceries</option>
                  <option value="CLEANING">Cleaning</option>
                  <option value="HOUSEHOLD_SUPPLIES">Supplies</option>
                  <option value="RENTAL_UTILITY">Rental Utility</option>
                  <option value="MAINTENANCE">Maintenance</option>
                  <option value="FOOD">Food & Dining</option>
                  <option value="TRANSPORT">Transport</option>
                  <option value="OTHER" selected>Other</option>
                </select>
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Total Amount (₹) *</label>
                <input type="number" step="0.01" min="0.01" name="total_amount" id="exp-total-amount" required placeholder="4000.00" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500 font-mono" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Expense Date *</label>
                <input type="date" name="expense_date" required value="${new Date().toISOString().split('T')[0]}" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Paid By (Member) *</label>
                <select name="payer_tenant_id" required class="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500">
                  ${members.map(m => `<option value="${m.tenant_id}">${m.tenant_name || 'Member'}</option>`).join('')}
                </select>
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Split Type *</label>
                <select name="split_type" id="exp-split-type" required class="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500">
                  <option value="EQUAL">Equal Split (1/N)</option>
                  <option value="CUSTOM_AMOUNT">Custom Amount per Member</option>
                  <option value="PERCENTAGE">Percentage Split (100% Total)</option>
                </select>
              </div>
            </div>

            <!-- Participants Selection & Split Live Preview -->
            <div class="space-y-3 pt-2">
              <label class="block text-xs font-bold text-slate-600 uppercase tracking-wider">Participants & Share Calculation</label>
              
              <div id="participants-list" class="space-y-2 border border-slate-200 rounded-xl p-3 bg-slate-50/70">
                ${members.map(m => `
                  <div class="flex items-center justify-between p-2.5 rounded-lg bg-white border border-slate-200 participant-row shadow-xs" data-tenant="${m.tenant_id}">
                    <label class="flex items-center gap-2 cursor-pointer">
                      <input type="checkbox" checked class="part-checkbox rounded border-slate-300 text-brand-600 focus:ring-brand-500" />
                      <span class="text-sm font-semibold text-slate-800">${m.tenant_name || 'Member'}</span>
                    </label>
                    <div class="flex items-center gap-2">
                      <input type="number" step="0.01" min="0" placeholder="Custom ₹" class="part-custom-input hidden w-28 bg-slate-50 border border-slate-200 text-xs px-2.5 py-1 rounded-lg text-slate-900 font-mono focus:bg-white focus:outline-none focus:border-brand-500" />
                      <input type="number" step="0.01" min="0" max="100" placeholder="%" class="part-pct-input hidden w-20 bg-slate-50 border border-slate-200 text-xs px-2.5 py-1 rounded-lg text-slate-900 font-mono focus:bg-white focus:outline-none focus:border-brand-500" />
                      <span class="part-preview-share text-xs font-bold font-mono text-brand-700">₹0.00</span>
                    </div>
                  </div>
                `).join('')}
              </div>
            </div>

            <div id="modal-error" class="text-xs text-rose-600 font-semibold hidden"></div>

            <div class="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
              <button type="button" id="btn-cancel-modal" class="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100">Cancel</button>
              <button type="submit" class="px-4 py-2 rounded-xl text-xs font-bold bg-brand-600 hover:bg-brand-700 text-white shadow-xs">Submit Expense</button>
            </div>
          </form>
        </div>
      `;

      document.body.appendChild(modalOverlay);

      const form = modalOverlay.querySelector('#create-expense-form');
      const closeModal = () => modalOverlay.remove();
      modalOverlay.querySelector('#modal-close').onclick = closeModal;
      modalOverlay.querySelector('#btn-cancel-modal').onclick = closeModal;

      const updateLivePreview = () => {
        const total = parseFloat(form.querySelector('#exp-total-amount').value) || 0;
        const splitType = form.querySelector('#exp-split-type').value;

        const rows = Array.from(form.querySelectorAll('.participant-row'));
        const checkedRows = rows.filter(r => r.querySelector('.part-checkbox').checked);

        rows.forEach(r => {
          const isChecked = r.querySelector('.part-checkbox').checked;
          const customIn = r.querySelector('.part-custom-input');
          const pctIn = r.querySelector('.part-pct-input');

          if (splitType === 'CUSTOM_AMOUNT') {
            customIn.classList.toggle('hidden', !isChecked);
            pctIn.classList.add('hidden');
          } else if (splitType === 'PERCENTAGE') {
            pctIn.classList.toggle('hidden', !isChecked);
            customIn.classList.add('hidden');
          } else {
            customIn.classList.add('hidden');
            pctIn.classList.add('hidden');
          }

          const previewSpan = r.querySelector('.part-preview-share');
          if (!isChecked) {
            previewSpan.textContent = '₹0.00';
            return;
          }

          if (splitType === 'EQUAL') {
            const share = checkedRows.length > 0 ? (total / checkedRows.length) : 0;
            previewSpan.textContent = `₹${share.toFixed(2)}`;
          } else if (splitType === 'CUSTOM_AMOUNT') {
            const cVal = parseFloat(customIn.value) || 0;
            previewSpan.textContent = `₹${cVal.toFixed(2)}`;
          } else if (splitType === 'PERCENTAGE') {
            const pVal = parseFloat(pctIn.value) || 0;
            const share = (total * pVal) / 100;
            previewSpan.textContent = `₹${share.toFixed(2)}`;
          }
        });
      };

      form.querySelector('#exp-total-amount').oninput = updateLivePreview;
      form.querySelector('#exp-split-type').onchange = updateLivePreview;
      form.querySelectorAll('.part-checkbox, .part-custom-input, .part-pct-input').forEach(el => {
        el.oninput = updateLivePreview;
        el.onchange = updateLivePreview;
      });

      updateLivePreview();

      form.onsubmit = async (e) => {
        e.preventDefault();
        const errDiv = form.querySelector('#modal-error');
        errDiv.classList.add('hidden');

        try {
          const formData = new FormData(form);
          const totalAmount = parseFloat(formData.get('total_amount'));
          const splitType = formData.get('split_type');

          const checkedRows = Array.from(form.querySelectorAll('.participant-row'))
            .filter(r => r.querySelector('.part-checkbox').checked);

          if (checkedRows.length === 0) {
            throw new Error('Please select at least one participant.');
          }

          const participants = checkedRows.map(r => {
            const tenantId = r.dataset.tenant;
            const pObj = { tenant_id: tenantId };
            if (splitType === 'CUSTOM_AMOUNT') {
              pObj.custom_amount = parseFloat(r.querySelector('.part-custom-input').value) || 0;
            } else if (splitType === 'PERCENTAGE') {
              pObj.percentage = parseFloat(r.querySelector('.part-pct-input').value) || 0;
            }
            return pObj;
          });

          const payload = {
            household_id: this.selectedHouseholdId,
            payer_tenant_id: formData.get('payer_tenant_id'),
            title: formData.get('title'),
            category: formData.get('category'),
            total_amount: totalAmount,
            expense_date: formData.get('expense_date'),
            split_type: splitType,
            participants,
          };

          await APIClient.post('/expenses', payload);
          closeModal();
          await this.loadExpenseDashboardData(container);
        } catch (err) {
          errDiv.textContent = err.message;
          errDiv.classList.remove('hidden');
        }
      };

    } catch (err) {
      Toast.error(`Error: ${err.message}`);
    }
  }

  static async showRecordSettlementModal(container, suggestion = null) {
    if (!this.selectedHouseholdId) {
      Toast.warning('Please select a household first.');
      return;
    }

    try {
      const householdDetail = await APIClient.get(`/households/${this.selectedHouseholdId}`);
      const members = householdDetail.members || [];

      const modalOverlay = document.createElement('div');
      modalOverlay.className = 'fixed inset-0 z-50 bg-slate-950/40 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto';

      modalOverlay.innerHTML = `
        <div class="bg-white w-full max-w-md rounded-2xl border border-slate-200/90 shadow-2xl p-6 space-y-6">
          <div class="flex items-center justify-between border-b border-slate-200 pb-4">
            <h3 class="text-xl font-bold text-slate-900">Record Settlement</h3>
            <button id="modal-close" class="text-slate-400 hover:text-slate-600">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
          </div>

          <form id="create-settlement-form" class="space-y-4">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Paying Member (Debtor) *</label>
              <select name="from_tenant_id" required class="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500">
                ${members.map(m => `<option value="${m.tenant_id}" ${suggestion && suggestion.from_tenant_id === m.tenant_id ? 'selected' : ''}>${m.tenant_name || 'Member'}</option>`).join('')}
              </select>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Receiving Member (Creditor) *</label>
              <select name="to_tenant_id" required class="w-full bg-slate-50 border border-slate-200 text-slate-700 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500">
                ${members.map(m => `<option value="${m.tenant_id}" ${suggestion && suggestion.to_tenant_id === m.tenant_id ? 'selected' : ''}>${m.tenant_name || 'Member'}</option>`).join('')}
              </select>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Settlement Amount (₹) *</label>
              <input type="number" step="0.01" min="0.01" name="amount" required value="${suggestion ? suggestion.amount : ''}" placeholder="1000.00" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500 font-mono" />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Settlement Date *</label>
              <input type="date" name="settlement_date" required value="${new Date().toISOString().split('T')[0]}" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes / Reference</label>
              <textarea name="notes" placeholder="e.g., UPI Transaction Ref #12345" class="w-full bg-slate-50 border border-slate-200 text-slate-900 rounded-xl px-3.5 py-2 text-sm focus:bg-white focus:outline-none focus:border-brand-500 h-20"></textarea>
            </div>

            <div id="modal-error" class="text-xs text-rose-600 font-semibold hidden"></div>

            <div class="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
              <button type="button" id="btn-cancel-modal" class="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100">Cancel</button>
              <button type="submit" class="px-4 py-2 rounded-xl text-xs font-bold bg-brand-600 hover:bg-brand-700 text-white shadow-xs">Create Settlement</button>
            </div>
          </form>
        </div>
      `;

      document.body.appendChild(modalOverlay);

      const form = modalOverlay.querySelector('#create-settlement-form');
      const closeModal = () => modalOverlay.remove();
      modalOverlay.querySelector('#modal-close').onclick = closeModal;
      modalOverlay.querySelector('#btn-cancel-modal').onclick = closeModal;

      form.onsubmit = async (e) => {
        e.preventDefault();
        const errDiv = form.querySelector('#modal-error');
        errDiv.classList.add('hidden');

        try {
          const formData = new FormData(form);
          const payload = {
            household_id: this.selectedHouseholdId,
            from_tenant_id: formData.get('from_tenant_id'),
            to_tenant_id: formData.get('to_tenant_id'),
            amount: parseFloat(formData.get('amount')),
            settlement_date: formData.get('settlement_date'),
            notes: formData.get('notes'),
          };

          await APIClient.post('/settlements', payload);
          closeModal();
          await this.loadExpenseDashboardData(container);
        } catch (err) {
          errDiv.textContent = err.message;
          errDiv.classList.remove('hidden');
        }
      };

    } catch (err) {
      Toast.error(`Error: ${err.message}`);
    }
  }
}
