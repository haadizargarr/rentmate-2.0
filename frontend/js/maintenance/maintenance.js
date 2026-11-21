/**
 * Maintenance Management UI Component for RentMate.
 * Handles Maintenance Requests, Location Hierarchy, Lifecycle Transitions,
 * Assignments, Internal/Public Notes, and Decimal Cost Tracking.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class MaintenanceUI {
  static currentFilters = {
    search: '',
    status: '',
    priority: '',
    category: '',
    property_id: '',
    page: 1,
    limit: 10,
  };

  static stats = {
    total: 0,
    open: 0,
    in_progress: 0,
    high_or_urgent: 0,
    resolved: 0,
    closed: 0,
  };

  static async renderDashboard(container) {
    const user = AuthManager.getUser();
    const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
    const isManager = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Top Toolbar -->
        <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Maintenance Management</h1>
            <p class="text-sm text-slate-500 mt-1">
              ${isManager ? 'Manage repairs, work orders, staff assignments, and maintenance costs.' : 'Report property issues, track repair status, and view work updates.'}
            </p>
          </div>
          <button id="btn-create-maintenance" class="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-xl shadow-sm transition-all flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            <span>+ Report Issue</span>
          </button>
        </div>

        <!-- Operational Statistics Cards -->
        <div class="grid grid-cols-2 md:grid-cols-5 gap-4" id="maintenance-stats-grid">
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Open</span>
            <p id="stat-open" class="text-2xl font-bold text-sky-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">In Progress</span>
            <p id="stat-progress" class="text-2xl font-bold text-indigo-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">High / Urgent</span>
            <p id="stat-urgent" class="text-2xl font-bold text-rose-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Resolved</span>
            <p id="stat-resolved" class="text-2xl font-bold text-emerald-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total</span>
            <p id="stat-total" class="text-2xl font-bold text-slate-900 mt-1">0</p>
          </div>
        </div>

        <!-- Filter Bar -->
        <div class="bg-white p-4 rounded-2xl flex flex-wrap items-center gap-3 border border-slate-200/80 shadow-xs">
          <div class="flex-1 min-w-[200px]">
            <div class="relative">
              <input type="text" id="filter-maint-search" placeholder="Search title or description..." value="${this.currentFilters.search}"
                class="w-full pl-9 pr-4 py-2 bg-slate-50 text-slate-900 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500 transition-colors" />
              <svg class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
            </div>
          </div>
          <select id="filter-maint-status" class="px-3 py-2 bg-slate-50 text-slate-700 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500">
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="ACKNOWLEDGED">Acknowledged</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="ON_HOLD">On Hold</option>
            <option value="RESOLVED">Resolved</option>
            <option value="CLOSED">Closed</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
          <select id="filter-maint-priority" class="px-3 py-2 bg-slate-50 text-slate-700 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500">
            <option value="">All Priorities</option>
            <option value="LOW">Low</option>
            <option value="MEDIUM">Medium</option>
            <option value="HIGH">High</option>
            <option value="URGENT">Urgent</option>
          </select>
          <select id="filter-maint-category" class="px-3 py-2 bg-slate-50 text-slate-700 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500">
            <option value="">All Categories</option>
            <option value="PLUMBING">Plumbing</option>
            <option value="ELECTRICAL">Electrical</option>
            <option value="HVAC">HVAC</option>
            <option value="APPLIANCE">Appliance</option>
            <option value="INTERNET">Internet</option>
            <option value="FURNITURE">Furniture</option>
            <option value="STRUCTURAL">Structural</option>
            <option value="CLEANING">Cleaning</option>
            <option value="PEST_CONTROL">Pest Control</option>
            <option value="SECURITY">Security</option>
            <option value="WATER">Water</option>
            <option value="GAS">Gas</option>
            <option value="OTHER">Other</option>
          </select>
          <button id="btn-refresh-maint" class="p-2 text-slate-500 hover:text-slate-700 rounded-xl hover:bg-slate-100 transition-colors" title="Refresh">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
          </button>
        </div>

        <!-- Table / Cards List Container -->
        <div id="maintenance-list-container" class="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div class="p-12 text-center text-slate-500">Loading maintenance records...</div>
        </div>

        <!-- Pagination Controls -->
        <div id="maintenance-pagination" class="flex items-center justify-between px-2 text-xs text-slate-500"></div>
      </div>
    `;

    this.bindDashboardEvents(container);
    await Promise.all([
      this.loadStats(container),
      this.loadList(container),
    ]);
  }

  static bindDashboardEvents(container) {
    container.querySelector('#btn-create-maintenance').onclick = () => this.showCreateRequestModal(container);
    container.querySelector('#btn-refresh-maint').onclick = () => {
      this.loadStats(container);
      this.loadList(container);
    };

    const searchInput = container.querySelector('#filter-maint-search');
    let debounceTimer;
    searchInput.oninput = (e) => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        this.currentFilters.search = e.target.value.trim();
        this.currentFilters.page = 1;
        this.loadList(container);
      }, 300);
    };

    container.querySelector('#filter-maint-status').onchange = (e) => {
      this.currentFilters.status = e.target.value;
      this.currentFilters.page = 1;
      this.loadList(container);
    };

    container.querySelector('#filter-maint-priority').onchange = (e) => {
      this.currentFilters.priority = e.target.value;
      this.currentFilters.page = 1;
      this.loadList(container);
    };

    container.querySelector('#filter-maint-category').onchange = (e) => {
      this.currentFilters.category = e.target.value;
      this.currentFilters.page = 1;
      this.loadList(container);
    };
  }

  static async loadStats(container) {
    try {
      const stats = await APIClient.get('/maintenance/stats');
      this.stats = stats;
      const elOpen = container.querySelector('#stat-open');
      const elProg = container.querySelector('#stat-progress');
      const elUrg = container.querySelector('#stat-urgent');
      const elRes = container.querySelector('#stat-resolved');
      const elTot = container.querySelector('#stat-total');

      if (elOpen) elOpen.textContent = stats.open || 0;
      if (elProg) elProg.textContent = stats.in_progress || 0;
      if (elUrg) elUrg.textContent = stats.high_or_urgent || 0;
      if (elRes) elRes.textContent = stats.resolved || 0;
      if (elTot) elTot.textContent = stats.total || 0;
    } catch (err) {
      console.warn('Could not load maintenance stats', err);
    }
  }

  static async loadList(container) {
    const listSlot = container.querySelector('#maintenance-list-container');
    const paginationSlot = container.querySelector('#maintenance-pagination');
    if (!listSlot) return;

    try {
      const params = {
        page: this.currentFilters.page,
        limit: this.currentFilters.limit,
      };
      if (this.currentFilters.search) params.search = this.currentFilters.search;
      if (this.currentFilters.status) params.status = this.currentFilters.status;
      if (this.currentFilters.priority) params.priority = this.currentFilters.priority;
      if (this.currentFilters.category) params.category = this.currentFilters.category;
      if (this.currentFilters.property_id) params.property_id = this.currentFilters.property_id;

      const res = await APIClient.get('/maintenance', params);
      const items = res.items || [];
      const total = res.total || 0;
      const pages = res.pages || 1;

      if (items.length === 0) {
        listSlot.innerHTML = `
          <div class="p-12 text-center space-y-3">
            <div class="w-12 h-12 rounded-2xl bg-emerald-50 border border-emerald-100 text-emerald-600 mx-auto flex items-center justify-center">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/></svg>
            </div>
            <p class="text-slate-800 text-sm font-semibold">No maintenance requests found.</p>
            <p class="text-slate-500 text-xs">Create a request using the "+ Report Issue" button.</p>
          </div>
        `;
        if (paginationSlot) paginationSlot.innerHTML = '';
        return;
      }

      listSlot.innerHTML = `
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th class="py-3 px-4">Issue</th>
                <th class="py-3 px-4">Location</th>
                <th class="py-3 px-4">Priority</th>
                <th class="py-3 px-4">Status</th>
                <th class="py-3 px-4">Assigned To</th>
                <th class="py-3 px-4">Reported</th>
                <th class="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${items.map(item => this.renderTableRow(item)).join('')}
            </tbody>
          </table>
        </div>
      `;

      // Attach row click events
      items.forEach(item => {
        const btn = listSlot.querySelector(`#btn-view-maint-${item.id}`);
        if (btn) {
          btn.onclick = () => this.showDetailModal(item.id, () => {
            this.loadStats(container);
            this.loadList(container);
          });
        }
      });

      // Pagination
      if (paginationSlot) {
        paginationSlot.innerHTML = `
          <span>Showing page ${this.currentFilters.page} of ${pages} (${total} total records)</span>
          <div class="flex items-center gap-2">
            <button id="btn-prev-page" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 disabled:opacity-40 disabled:pointer-events-none transition-colors" ${this.currentFilters.page <= 1 ? 'disabled' : ''}>Previous</button>
            <button id="btn-next-page" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:bg-slate-50 text-slate-700 disabled:opacity-40 disabled:pointer-events-none transition-colors" ${this.currentFilters.page >= pages ? 'disabled' : ''}>Next</button>
          </div>
        `;

        const prevBtn = paginationSlot.querySelector('#btn-prev-page');
        const nextBtn = paginationSlot.querySelector('#btn-next-page');
        if (prevBtn) {
          prevBtn.onclick = () => {
            if (this.currentFilters.page > 1) {
              this.currentFilters.page--;
              this.loadList(container);
            }
          };
        }
        if (nextBtn) {
          nextBtn.onclick = () => {
            if (this.currentFilters.page < pages) {
              this.currentFilters.page++;
              this.loadList(container);
            }
          };
        }
      }
    } catch (err) {
      listSlot.innerHTML = `<div class="p-8 text-center text-rose-600 text-sm">Failed to load maintenance requests: ${err.message}</div>`;
    }
  }

  static renderTableRow(item) {
    const priorityBadge = this.getPriorityBadge(item.priority);
    const statusBadge = this.getStatusBadge(item.status);
    const dateFormatted = new Date(item.reported_at).toLocaleDateString('en-IN', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });

    // Form location hierarchy breadcrumb
    const locationParts = [];
    if (item.property_name) locationParts.push(item.property_name);
    if (item.building_name) locationParts.push(item.building_name);
    if (item.unit_name) locationParts.push(`Unit ${item.unit_name}`);
    if (item.room_number) locationParts.push(`Room ${item.room_number}`);
    if (item.bed_number) locationParts.push(`Bed ${item.bed_number}`);
    const locationString = locationParts.join(' › ') || 'Property level';

    return `
      <tr class="hover:bg-slate-50/70 transition-colors">
        <td class="py-3 px-4">
          <div class="font-medium text-slate-900 text-sm">${this.escapeHTML(item.title)}</div>
          <div class="text-[11px] text-slate-500 mt-0.5 flex items-center gap-2">
            <span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-mono text-[10px] uppercase font-semibold">${item.category}</span>
            <span>by ${this.escapeHTML(item.reported_by_name || 'Reporter')}</span>
          </div>
        </td>
        <td class="py-3 px-4">
          <div class="text-slate-700 font-medium truncate max-w-xs" title="${this.escapeHTML(locationString)}">
            ${this.escapeHTML(locationString)}
          </div>
        </td>
        <td class="py-3 px-4 whitespace-nowrap">${priorityBadge}</td>
        <td class="py-3 px-4 whitespace-nowrap">${statusBadge}</td>
        <td class="py-3 px-4 whitespace-nowrap">
          <div class="text-slate-700">${this.escapeHTML(item.assigned_to_name || 'Unassigned')}</div>
        </td>
        <td class="py-3 px-4 whitespace-nowrap text-slate-500">${dateFormatted}</td>
        <td class="py-3 px-4 whitespace-nowrap text-right">
          <button id="btn-view-maint-${item.id}" class="px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100 text-xs font-semibold border border-emerald-200 transition-colors">
            View Details
          </button>
        </td>
      </tr>
    `;
  }

  static getPriorityBadge(priority) {
    switch (priority) {
      case 'URGENT':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 uppercase tracking-wider">Urgent</span>';
      case 'HIGH':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200 uppercase tracking-wider">High</span>';
      case 'MEDIUM':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-sky-50 text-sky-700 border border-sky-200 uppercase tracking-wider">Medium</span>';
      case 'LOW':
      default:
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700 border border-slate-200 uppercase tracking-wider">Low</span>';
    }
  }

  static getStatusBadge(status) {
    switch (status) {
      case 'OPEN':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-sky-50 text-sky-700 border border-sky-200">Open</span>';
      case 'ACKNOWLEDGED':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">Acknowledged</span>';
      case 'IN_PROGRESS':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-purple-50 text-purple-700 border border-purple-200">In Progress</span>';
      case 'ON_HOLD':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-amber-50 text-amber-700 border border-amber-200">On Hold</span>';
      case 'RESOLVED':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">Resolved</span>';
      case 'CLOSED':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">Closed</span>';
      case 'CANCELLED':
        return '<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">Cancelled</span>';
      default:
        return `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">${status}</span>`;
    }
  }

  static async showDetailModal(requestId, onRefresh) {
    try {
      const item = await APIClient.get(`/maintenance/${requestId}`);
      const user = AuthManager.getUser();
      const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
      const isManager = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

      // Build hierarchy display
      const locDetails = [];
      if (item.property_name) locDetails.push(`Property: ${item.property_name}`);
      if (item.building_name) locDetails.push(`Building: ${item.building_name}`);
      if (item.unit_name) locDetails.push(`Unit: ${item.unit_name}`);
      if (item.room_number) locDetails.push(`Room: ${item.room_number}`);
      if (item.bed_number) locDetails.push(`Bed: ${item.bed_number}`);

      // Valid action buttons based on state transitions
      const actionButtonsHtml = this.buildLifecycleActionsHtml(item, isManager);

      // Financials formatting
      const estFormatted = item.estimated_cost ? `₹${Number(item.estimated_cost).toLocaleString('en-IN', { minimumFractionDigits: 2 })}` : 'Not set';
      const actFormatted = item.actual_cost ? `₹${Number(item.actual_cost).toLocaleString('en-IN', { minimumFractionDigits: 2 })}` : 'Not set';

      const content = `
        <div class="space-y-6 text-sm">
          <!-- Top Badges & Meta -->
          <div class="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div class="space-y-1">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Status & Priority</span>
              <div class="flex items-center gap-2">
                ${this.getStatusBadge(item.status)}
                ${this.getPriorityBadge(item.priority)}
                <span class="px-2.5 py-0.5 rounded-full bg-slate-200/80 text-slate-700 font-mono text-xs uppercase font-semibold">${item.category}</span>
              </div>
            </div>
            <div class="text-right space-y-1">
              <span class="text-xs text-slate-500">Assigned To</span>
              <div class="font-medium text-slate-900 flex items-center justify-end gap-2">
                <span>${this.escapeHTML(item.assigned_to_name || 'Unassigned')}</span>
                ${isManager ? `<button id="btn-reassign-req" class="text-xs text-emerald-600 hover:text-emerald-700 font-semibold hover:underline">Change</button>` : ''}
              </div>
            </div>
          </div>

          <!-- Description -->
          <div class="space-y-1.5">
            <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Description</h4>
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-800 whitespace-pre-wrap leading-relaxed">
              ${this.escapeHTML(item.description)}
            </div>
          </div>

          <!-- Location & Reporter Details -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Location Hierarchy</span>
              <div class="text-xs text-slate-700 space-y-0.5 mt-1">
                ${locDetails.map(l => `<div>• ${this.escapeHTML(l)}</div>`).join('')}
              </div>
            </div>
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Reporter Details</span>
              <div class="text-xs text-slate-700 space-y-0.5 mt-1">
                <div>• Reported by: <strong>${this.escapeHTML(item.reported_by_name || 'User')}</strong></div>
                ${item.tenant_name ? `<div>• Tenant: <strong>${this.escapeHTML(item.tenant_name)}</strong></div>` : ''}
                ${item.household_name ? `<div>• Household: <strong>${this.escapeHTML(item.household_name)}</strong></div>` : ''}
              </div>
            </div>
          </div>

          <!-- Financial Tracking (Estimated / Actual Costs) -->
          <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between">
            <div class="grid grid-cols-2 gap-8">
              <div>
                <span class="text-[11px] text-slate-500 uppercase tracking-wider">Estimated Cost</span>
                <p class="text-base font-bold text-slate-900">${estFormatted}</p>
              </div>
              <div>
                <span class="text-[11px] text-slate-500 uppercase tracking-wider">Actual Cost</span>
                <p class="text-base font-bold text-emerald-600">${actFormatted}</p>
              </div>
            </div>
            ${isManager ? `<button id="btn-edit-costs" class="px-3 py-1.5 rounded-xl bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 border border-slate-200 shadow-xs transition-colors">Edit Costs</button>` : ''}
          </div>

          <!-- Timeline -->
          <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Lifecycle Milestones</h4>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div>
                <span class="text-[10px] text-slate-500 uppercase">Reported</span>
                <p class="text-slate-800 font-medium">${item.reported_at ? new Date(item.reported_at).toLocaleDateString('en-IN') : '—'}</p>
              </div>
              <div>
                <span class="text-[10px] text-slate-500 uppercase">Acknowledged</span>
                <p class="text-slate-800 font-medium">${item.acknowledged_at ? new Date(item.acknowledged_at).toLocaleDateString('en-IN') : '—'}</p>
              </div>
              <div>
                <span class="text-[10px] text-slate-500 uppercase">Started</span>
                <p class="text-slate-800 font-medium">${item.started_at ? new Date(item.started_at).toLocaleDateString('en-IN') : '—'}</p>
              </div>
              <div>
                <span class="text-[10px] text-slate-500 uppercase">Resolved</span>
                <p class="text-slate-800 font-medium">${item.resolved_at ? new Date(item.resolved_at).toLocaleDateString('en-IN') : '—'}</p>
              </div>
            </div>
          </div>

          <!-- Lifecycle Actions Buttons -->
          <div class="space-y-2">
            <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Status Actions</h4>
            <div class="flex flex-wrap items-center gap-2" id="lifecycle-actions-bar">
              ${actionButtonsHtml}
            </div>
          </div>

          <!-- Notes Feed -->
          <div class="space-y-3 pt-2 border-t border-slate-200">
            <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Maintenance Notes & History</h4>
            <div id="notes-feed-container" class="space-y-2 max-h-48 overflow-y-auto pr-1">
              ${this.renderNotesList(item.notes || [])}
            </div>

            <!-- Add Note Form -->
            <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <textarea id="input-new-note" rows="2" placeholder="Write a note about progress, quotes, or updates..."
                class="w-full bg-white border border-slate-200 rounded-lg p-2.5 text-xs text-slate-900 focus:outline-none focus:border-emerald-500"></textarea>
              <div class="flex items-center justify-between">
                ${isManager ? `
                  <label class="flex items-center gap-2 text-xs text-amber-700 cursor-pointer">
                    <input type="checkbox" id="check-is-internal" class="rounded border-slate-300 text-amber-600 focus:ring-0" />
                    <span class="font-medium">Internal note (hidden from tenant)</span>
                  </label>
                ` : '<span></span>'}
                <button id="btn-submit-note" class="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs shadow-xs transition-colors">
                  Add Note
                </button>
              </div>
            </div>
          </div>
        </div>
      `;

      Modal.open({
        title: `Maintenance: ${this.escapeHTML(item.title)}`,
        content,
        cancelText: 'Close',
      });

      // Bind actions
      const actionsBar = document.querySelector('#lifecycle-actions-bar');
      if (actionsBar) {
        actionsBar.querySelectorAll('[data-status]').forEach(btn => {
          btn.onclick = async () => {
            const nextStatus = btn.getAttribute('data-status');
            try {
              await APIClient.post(`/maintenance/${requestId}/status`, { status: nextStatus });
              Toast.success(`Status updated to ${nextStatus}.`);
              Modal.close();
              onRefresh();
            } catch (err) {
              Toast.error(err.message || 'Failed to update status.');
            }
          };
        });

        const cancelBtn = actionsBar.querySelector('#btn-cancel-req');
        if (cancelBtn) {
          cancelBtn.onclick = () => {
            Modal.confirm({
              title: 'Cancel Maintenance Request',
              message: 'Are you sure you want to cancel this maintenance request? This action cannot be undone.',
              confirmText: 'Yes, Cancel Request',
              isDestructive: true,
              onConfirm: async () => {
                await APIClient.post(`/maintenance/${requestId}/cancel`);
                Toast.success('Request cancelled.');
                Modal.close();
                onRefresh();
              },
            });
          };
        }
      }

      // Reassign button
      const reassignBtn = document.querySelector('#btn-reassign-req');
      if (reassignBtn) {
        reassignBtn.onclick = () => {
          this.showAssignModal(item, () => {
            Modal.close();
            this.showDetailModal(requestId, onRefresh);
            onRefresh();
          });
        };
      }

      // Costs button
      const costsBtn = document.querySelector('#btn-edit-costs');
      if (costsBtn) {
        costsBtn.onclick = () => {
          this.showUpdateCostsModal(item, () => {
            Modal.close();
            this.showDetailModal(requestId, onRefresh);
            onRefresh();
          });
        };
      }

      // Note submission
      const noteSubmitBtn = document.querySelector('#btn-submit-note');
      if (noteSubmitBtn) {
        noteSubmitBtn.onclick = async () => {
          const noteText = document.querySelector('#input-new-note')?.value.trim();
          const isInternal = document.querySelector('#check-is-internal')?.checked || false;
          if (!noteText) {
            Toast.error('Please enter note text.');
            return;
          }
          try {
            await APIClient.post(`/maintenance/${requestId}/notes`, {
              note: noteText,
              is_internal: isInternal,
            });
            Toast.success('Note added.');
            Modal.close();
            this.showDetailModal(requestId, onRefresh);
          } catch (err) {
            Toast.error(err.message || 'Failed to add note.');
          }
        };
      }
    } catch (err) {
      Toast.error(err.message || 'Failed to load details.');
    }
  }

  static buildLifecycleActionsHtml(item, isManager) {
    const current = item.status;
    const buttons = [];

    if (isManager) {
      if (current === 'OPEN') {
        buttons.push(`<button data-status="ACKNOWLEDGED" class="px-3.5 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-700 text-white font-semibold text-xs shadow-xs transition-colors">Acknowledge</button>`);
        buttons.push(`<button id="btn-cancel-req" class="px-3.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold text-xs border border-rose-200 transition-colors">Cancel</button>`);
      } else if (current === 'ACKNOWLEDGED') {
        buttons.push(`<button data-status="IN_PROGRESS" class="px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-white font-semibold text-xs shadow-xs transition-colors">Start Work</button>`);
        buttons.push(`<button data-status="ON_HOLD" class="px-3.5 py-1.5 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-700 font-semibold text-xs border border-amber-200 transition-colors">Put On Hold</button>`);
        buttons.push(`<button id="btn-cancel-req" class="px-3.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold text-xs border border-rose-200 transition-colors">Cancel</button>`);
      } else if (current === 'IN_PROGRESS') {
        buttons.push(`<button data-status="RESOLVED" class="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs shadow-xs transition-colors">Mark Resolved</button>`);
        buttons.push(`<button data-status="ON_HOLD" class="px-3.5 py-1.5 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-700 font-semibold text-xs border border-amber-200 transition-colors">Put On Hold</button>`);
        buttons.push(`<button id="btn-cancel-req" class="px-3.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold text-xs border border-rose-200 transition-colors">Cancel</button>`);
      } else if (current === 'ON_HOLD') {
        buttons.push(`<button data-status="IN_PROGRESS" class="px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-white font-semibold text-xs shadow-xs transition-colors">Resume Work</button>`);
        buttons.push(`<button id="btn-cancel-req" class="px-3.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold text-xs border border-rose-200 transition-colors">Cancel</button>`);
      } else if (current === 'RESOLVED') {
        buttons.push(`<button data-status="CLOSED" class="px-3.5 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-800 text-white font-semibold text-xs shadow-xs transition-colors">Close Request</button>`);
        buttons.push(`<button data-status="IN_PROGRESS" class="px-3.5 py-1.5 rounded-lg bg-purple-50 hover:bg-purple-100 text-purple-700 font-semibold text-xs border border-purple-200 transition-colors">Reopen</button>`);
      } else {
        buttons.push(`<span class="text-xs text-slate-500 italic">No further status transitions available.</span>`);
      }
    } else {
      // Tenant: can only cancel if OPEN or ACKNOWLEDGED
      if (current === 'OPEN' || current === 'ACKNOWLEDGED') {
        buttons.push(`<button id="btn-cancel-req" class="px-3.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold text-xs border border-rose-200 transition-colors">Cancel Request</button>`);
      } else {
        buttons.push(`<span class="text-xs text-slate-500 italic">Status updates are managed by property staff.</span>`);
      }
    }

    return buttons.join('');
  }

  static renderNotesList(notes) {
    if (!notes || notes.length === 0) {
      return `<p class="text-xs text-slate-500 italic p-2">No notes recorded yet.</p>`;
    }

    return notes.map(n => `
      <div class="p-3 rounded-lg ${n.is_internal ? 'bg-amber-50/80 border border-amber-200 text-amber-900' : 'bg-slate-50 border border-slate-200 text-slate-800'} text-xs space-y-1">
        <div class="flex items-center justify-between text-[11px] text-slate-500">
          <div class="flex items-center gap-2">
            <strong class="${n.is_internal ? 'text-amber-900' : 'text-slate-800'} font-semibold">${this.escapeHTML(n.author_name || 'Staff')}</strong>
            ${n.is_internal ? '<span class="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[10px] uppercase font-bold border border-amber-200">Internal</span>' : ''}
          </div>
          <span>${new Date(n.created_at).toLocaleString('en-IN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}</span>
        </div>
        <p class="${n.is_internal ? 'text-amber-950' : 'text-slate-700'} leading-relaxed">${this.escapeHTML(n.note)}</p>
      </div>
    `).join('');
  }

  static async showCreateRequestModal(container) {
    const user = AuthManager.getUser();
    const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
    const isManager = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

    if (!isManager) {
      // Simple Tenant Flow: Title, Description, Category, Priority
      // Derive tenancy & property automatically
      this.showTenantCreateModal(container);
    } else {
      // Manager Flow: Cascading selectors for hierarchy & assignments
      this.showManagerCreateModal(container);
    }
  }

  static async showTenantCreateModal(container) {
    // Check if tenant has properties
    try {
      const propRes = await APIClient.get('/properties', { limit: 10 });
      const properties = APIClient.extractItems(propRes);
      if (properties.length === 0) {
        Toast.error('No active property lease found for your account.');
        return;
      }
      const defaultProperty = properties[0];

      const content = `
        <form id="form-tenant-maint" class="space-y-4 text-xs">
          <div class="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 space-y-0.5">
            <p class="font-semibold text-emerald-900">${this.escapeHTML(defaultProperty.name)}</p>
            <p class="text-[11px] text-emerald-700">Request will be linked to your active tenancy on this property.</p>
          </div>

          <div>
            <label class="block text-slate-700 font-semibold mb-1">Issue Title *</label>
            <input type="text" id="maint-title" required placeholder="e.g. Bathroom tap leaking"
              class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 focus:outline-none focus:border-emerald-500 text-xs" />
          </div>

          <div>
            <label class="block text-slate-700 font-semibold mb-1">Problem Description *</label>
            <textarea id="maint-desc" rows="3" required placeholder="Describe the issue in detail..."
              class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 focus:outline-none focus:border-emerald-500 text-xs"></textarea>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-slate-700 font-semibold mb-1">Category</label>
              <select id="maint-category" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="PLUMBING">Plumbing</option>
                <option value="ELECTRICAL">Electrical</option>
                <option value="HVAC">HVAC</option>
                <option value="APPLIANCE">Appliance</option>
                <option value="INTERNET">Internet</option>
                <option value="FURNITURE">Furniture</option>
                <option value="STRUCTURAL">Structural</option>
                <option value="CLEANING">Cleaning</option>
                <option value="PEST_CONTROL">Pest Control</option>
                <option value="SECURITY">Security</option>
                <option value="WATER">Water</option>
                <option value="GAS">Gas</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label class="block text-slate-700 font-semibold mb-1">Urgency / Priority</label>
              <select id="maint-priority" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="LOW">Low</option>
                <option value="MEDIUM" selected>Medium</option>
                <option value="HIGH">High</option>
                <option value="URGENT">Urgent (Safety/Leak/Hazard)</option>
              </select>
            </div>
          </div>
        </form>
      `;

      Modal.open({
        title: 'Report Maintenance Problem',
        content,
        confirmText: 'Submit Request',
        onConfirm: async () => {
          const title = document.querySelector('#maint-title')?.value.trim();
          const description = document.querySelector('#maint-desc')?.value.trim();
          const category = document.querySelector('#maint-category')?.value;
          const priority = document.querySelector('#maint-priority')?.value;

          if (!title || !description) {
            Toast.error('Please enter both a title and description.');
            return;
          }

          try {
            await APIClient.post('/maintenance', {
              property_id: defaultProperty.id,
              title,
              description,
              category,
              priority,
            });
            Toast.success('Maintenance request reported successfully.');
            Modal.close();
            this.loadStats(container);
            this.loadList(container);
          } catch (err) {
            Toast.error(err.message || 'Failed to submit maintenance request.');
          }
        },
      });
    } catch (err) {
      Toast.error(err.message || 'Could not load properties.');
    }
  }

  static async showManagerCreateModal(container) {
    try {
      const propRes = await APIClient.get('/properties', { limit: 100 });
      const properties = APIClient.extractItems(propRes);
      if (properties.length === 0) {
        Toast.error('No properties available. Please create a property first.');
        return;
      }

      const content = `
        <form id="form-mgr-maint" class="space-y-4 text-xs">
          <!-- Property -->
          <div>
            <label class="block text-slate-700 font-semibold mb-1">Property *</label>
            <select id="maint-prop-select" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
              ${properties.map(p => `<option value="${p.id}">${this.escapeHTML(p.name)}</option>`).join('')}
            </select>
          </div>

          <!-- Location Hierarchy (Cascading) -->
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-slate-600 font-medium mb-1">Building (optional)</label>
              <select id="maint-bld-select" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="">None / Entire Property</option>
              </select>
            </div>
            <div>
              <label class="block text-slate-600 font-medium mb-1">Unit (optional)</label>
              <select id="maint-unit-select" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="">None</option>
              </select>
            </div>
          </div>

          <div>
            <label class="block text-slate-700 font-semibold mb-1">Issue Title *</label>
            <input type="text" id="maint-title" required placeholder="e.g. Broken water heater valve"
              class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500" />
          </div>

          <div>
            <label class="block text-slate-700 font-semibold mb-1">Description *</label>
            <textarea id="maint-desc" rows="3" required placeholder="Detailed diagnosis or notes..."
              class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500"></textarea>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-slate-700 font-semibold mb-1">Category</label>
              <select id="maint-category" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="PLUMBING">Plumbing</option>
                <option value="ELECTRICAL">Electrical</option>
                <option value="HVAC">HVAC</option>
                <option value="APPLIANCE">Appliance</option>
                <option value="INTERNET">Internet</option>
                <option value="FURNITURE">Furniture</option>
                <option value="STRUCTURAL">Structural</option>
                <option value="CLEANING">Cleaning</option>
                <option value="PEST_CONTROL">Pest Control</option>
                <option value="SECURITY">Security</option>
                <option value="WATER">Water</option>
                <option value="GAS">Gas</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label class="block text-slate-700 font-semibold mb-1">Priority</label>
              <select id="maint-priority" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
                <option value="LOW">Low</option>
                <option value="MEDIUM" selected>Medium</option>
                <option value="HIGH">High</option>
                <option value="URGENT">Urgent</option>
              </select>
            </div>
          </div>

          <div>
            <label class="block text-slate-700 font-semibold mb-1">Estimated Cost (₹)</label>
            <input type="number" id="maint-est-cost" step="0.01" min="0" placeholder="0.00"
              class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500" />
          </div>
        </form>
      `;

      Modal.open({
        title: 'Create Maintenance Order',
        content,
        confirmText: 'Create Order',
        onConfirm: async () => {
          const propId = document.querySelector('#maint-prop-select')?.value;
          const bldId = document.querySelector('#maint-bld-select')?.value || null;
          const unitId = document.querySelector('#maint-unit-select')?.value || null;
          const title = document.querySelector('#maint-title')?.value.trim();
          const description = document.querySelector('#maint-desc')?.value.trim();
          const category = document.querySelector('#maint-category')?.value;
          const priority = document.querySelector('#maint-priority')?.value;
          const estCostVal = document.querySelector('#maint-est-cost')?.value;

          if (!propId || !title || !description) {
            Toast.error('Please fill in all required fields.');
            return;
          }

          const payload = {
            property_id: propId,
            title,
            description,
            category,
            priority,
          };
          if (bldId) payload.building_id = bldId;
          if (unitId) payload.unit_id = unitId;
          if (estCostVal && Number(estCostVal) >= 0) {
            payload.estimated_cost = Number(estCostVal).toFixed(2);
          }

          try {
            await APIClient.post('/maintenance', payload);
            Toast.success('Maintenance order created.');
            Modal.close();
            this.loadStats(container);
            this.loadList(container);
          } catch (err) {
            Toast.error(err.message || 'Failed to create order.');
          }
        },
      });

      // Load buildings for initial property
      const propSelect = document.querySelector('#maint-prop-select');
      const bldSelect = document.querySelector('#maint-bld-select');
      const unitSelect = document.querySelector('#maint-unit-select');

      const updateHierarchySelectors = async (propertyId) => {
        try {
          const blds = await APIClient.get(`/properties/${propertyId}/buildings`);
          bldSelect.innerHTML = '<option value="">None / Entire Property</option>' +
            blds.map(b => `<option value="${b.id}">${this.escapeHTML(b.name)}</option>`).join('');

          const units = await APIClient.get(`/properties/${propertyId}/units`);
          unitSelect.innerHTML = '<option value="">None</option>' +
            units.map(u => `<option value="${u.id}">${this.escapeHTML(u.number)}</option>`).join('');
        } catch (e) {
          // Keep empty if none
        }
      };

      if (propSelect && properties.length > 0) {
        updateHierarchySelectors(properties[0].id);
        propSelect.onchange = (e) => updateHierarchySelectors(e.target.value);
      }
    } catch (err) {
      Toast.error(err.message || 'Failed to load property hierarchy.');
    }
  }

  static async showAssignModal(item, onDone) {
    const content = `
      <div class="space-y-4 text-xs">
        <p class="text-slate-600">Select an authorized staff member to handle this maintenance request.</p>
        <div>
          <label class="block text-slate-700 font-semibold mb-1">Assignee</label>
          <select id="maint-assignee-select" class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500">
            <option value="">Unassigned (None)</option>
          </select>
        </div>
      </div>
    `;

    Modal.open({
      title: 'Assign Maintenance Request',
      content,
      confirmText: 'Save Assignment',
      onConfirm: async () => {
        const val = document.querySelector('#maint-assignee-select')?.value;
        const assignedId = val ? val : null;
        try {
          await APIClient.post(`/maintenance/${item.id}/assign`, {
            assigned_to_user_id: assignedId,
          });
          Toast.success('Assignment updated.');
          onDone();
        } catch (err) {
          Toast.error(err.message || 'Failed to update assignment.');
        }
      },
    });

    // Populate current user as default quick-assign
    const user = AuthManager.getUser();
    const selectEl = document.querySelector('#maint-assignee-select');
    if (selectEl && user) {
      const opt = document.createElement('option');
      opt.value = user.id;
      opt.textContent = `${user.full_name} (${user.email}) - Current User`;
      if (item.assigned_to_user_id === user.id) opt.selected = true;
      selectEl.appendChild(opt);
    }
  }

  static async showUpdateCostsModal(item, onDone) {
    const estVal = item.estimated_cost ? Number(item.estimated_cost).toFixed(2) : '';
    const actVal = item.actual_cost ? Number(item.actual_cost).toFixed(2) : '';

    const content = `
      <form class="space-y-4 text-xs">
        <div>
          <label class="block text-slate-700 font-semibold mb-1">Estimated Cost (₹)</label>
          <input type="number" id="edit-est-cost" step="0.01" min="0" value="${estVal}" placeholder="0.00"
            class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500" />
        </div>
        <div>
          <label class="block text-slate-700 font-semibold mb-1">Actual Cost (₹)</label>
          <input type="number" id="edit-act-cost" step="0.01" min="0" value="${actVal}" placeholder="0.00"
            class="w-full bg-white border border-slate-200 rounded-xl px-3 py-2 text-slate-900 text-xs focus:outline-none focus:border-emerald-500" />
        </div>
      </form>
    `;

    Modal.open({
      title: 'Update Maintenance Costs',
      content,
      confirmText: 'Save Costs',
      onConfirm: async () => {
        const est = document.querySelector('#edit-est-cost')?.value;
        const act = document.querySelector('#edit-act-cost')?.value;
        const payload = {};
        if (est !== '') payload.estimated_cost = Number(est).toFixed(2);
        if (act !== '') payload.actual_cost = Number(act).toFixed(2);

        try {
          await APIClient.patch(`/maintenance/${item.id}`, payload);
          Toast.success('Costs updated successfully.');
          onDone();
        } catch (err) {
          Toast.error(err.message || 'Failed to update costs.');
        }
      },
    });
  }

  static escapeHTML(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }
}
