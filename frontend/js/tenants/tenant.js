/**
 * Tenant Management UI module for RentMate.
 * Handles Tenant list, search, filter, creation, edit, detail view, and archiving.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';
import { TenancyUI } from './tenancy.js';

export class TenantManagerUI {
  static currentPage = 1;
  static limit = 10;
  static currentSearch = '';
  static currentStatus = '';

  static async renderList(container, onNavigate) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">Tenants</h1>
            <p class="text-xs text-slate-500 mt-0.5">Manage tenant profiles, active leases, and occupancy history.</p>
          </div>
          <button id="btn-create-tenant" class="px-4 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            <span>Add Tenant</span>
          </button>
        </div>

        <!-- Filters Bar -->
        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col md:flex-row gap-3 justify-between items-center">
          <div class="w-full md:w-80 relative">
            <input type="text" id="input-search-tenant" placeholder="Search by name, email, phone..." value="${this.currentSearch}"
              class="w-full pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 placeholder-slate-400 text-xs focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            <svg class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
          </div>

          <div class="flex items-center gap-2 w-full md:w-auto">
            <select id="select-status-tenant" class="px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
              <option value="" ${this.currentStatus === '' ? 'selected' : ''}>All Statuses</option>
              <option value="ACTIVE" ${this.currentStatus === 'ACTIVE' ? 'selected' : ''}>Active</option>
              <option value="INACTIVE" ${this.currentStatus === 'INACTIVE' ? 'selected' : ''}>Inactive</option>
              <option value="ARCHIVED" ${this.currentStatus === 'ARCHIVED' ? 'selected' : ''}>Archived</option>
            </select>
          </div>
        </div>

        <!-- Tenant Cards Container -->
        <div id="tenants-list-container" class="space-y-3">
          <div class="py-12 text-center text-slate-400">
            <svg class="animate-spin w-6 h-6 text-brand-600 mx-auto mb-2" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            <p class="text-xs">Loading tenants...</p>
          </div>
        </div>

        <!-- Pagination -->
        <div id="tenants-pagination" class="flex items-center justify-between pt-2"></div>
      </div>
    `;

    // Event listeners
    container.querySelector('#btn-create-tenant').onclick = () => this.openCreateModal(() => this.loadTenants(container, onNavigate));

    const searchInput = container.querySelector('#input-search-tenant');
    let searchTimeout;
    searchInput.oninput = (e) => {
      clearTimeout(searchTimeout);
      this.currentSearch = e.target.value;
      this.currentPage = 1;
      searchTimeout = setTimeout(() => this.loadTenants(container, onNavigate), 300);
    };

    const statusSelect = container.querySelector('#select-status-tenant');
    statusSelect.onchange = (e) => {
      this.currentStatus = e.target.value;
      this.currentPage = 1;
      this.loadTenants(container, onNavigate);
    };

    await this.loadTenants(container, onNavigate);
  }

  static async loadTenants(container, onNavigate) {
    const listContainer = container.querySelector('#tenants-list-container');
    const paginationContainer = container.querySelector('#tenants-pagination');

    try {
      const query = {
        page: this.currentPage,
        limit: this.limit,
      };
      if (this.currentSearch) {
        query.search = this.currentSearch;
        query.q = this.currentSearch;
      }
      if (this.currentStatus) query.status = this.currentStatus;

      const res = await APIClient.get('/tenants', query);
      const items = APIClient.extractItems(res);
      const pagination = res?.meta || res?.pagination || { page: 1, total_pages: 1, total: items.length };

      if (!items || items.length === 0) {
        listContainer.innerHTML = `
          <div class="bg-white p-12 rounded-2xl text-center border border-slate-200/90 shadow-xs">
            <svg class="w-12 h-12 text-slate-300 mx-auto mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
            <h3 class="text-base font-bold text-slate-900 mb-1">No Tenants Found</h3>
            <p class="text-xs text-slate-500 max-w-sm mx-auto mb-4">No tenant profiles match your filter options. Add a tenant to get started.</p>
          </div>
        `;
        paginationContainer.innerHTML = '';
        return;
      }

      listContainer.innerHTML = items.map(tenant => this.renderTenantCard(tenant)).join('');

      // Bind events on tenant cards
      items.forEach(tenant => {
        const card = listContainer.querySelector(`[data-tenant-id="${tenant.id}"]`);
        if (!card) return;

        card.querySelector('.btn-view-tenant').onclick = () => this.openTenantDetails(tenant.id, () => this.loadTenants(container, onNavigate));
        card.querySelector('.btn-edit-tenant').onclick = () => this.openEditModal(tenant, () => this.loadTenants(container, onNavigate));
        card.querySelector('.btn-archive-tenant')?.addEventListener('click', () => this.archiveTenant(tenant.id, () => this.loadTenants(container, onNavigate)));
        card.querySelector('.btn-assign-tenancy')?.addEventListener('click', () => TenancyUI.openAssignModal(tenant.id, null, () => this.loadTenants(container, onNavigate)));
      });

      // Render Pagination
      this.renderPagination(paginationContainer, pagination, (newPage) => {
        this.currentPage = newPage;
        this.loadTenants(container, onNavigate);
      });

    } catch (err) {
      listContainer.innerHTML = `<div class="p-6 text-center text-rose-600 text-xs font-semibold">Failed to load tenants: ${err.message}</div>`;
    }
  }

  static renderTenantCard(tenant) {
    const isArchived = tenant.status === 'ARCHIVED';
    const statusBadge = tenant.status === 'ACTIVE'
      ? 'badge-active'
      : tenant.status === 'INACTIVE'
      ? 'badge-inactive'
      : 'badge-archived';

    const currentTenancy = tenant.current_tenancy;

    return `
      <div data-tenant-id="${tenant.id}" class="bg-white p-5 rounded-2xl border border-slate-200/90 hover:border-slate-300 shadow-xs hover:shadow-sm transition-all flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div class="flex items-start gap-3.5 min-w-0">
          <div class="w-11 h-11 rounded-full bg-brand-50 border border-brand-200/80 text-brand-700 flex items-center justify-center font-extrabold text-sm flex-shrink-0 shadow-xs">
            ${tenant.first_name.substring(0, 1).toUpperCase()}${tenant.last_name.substring(0, 1).toUpperCase()}
          </div>
          <div class="min-w-0 space-y-1">
            <div class="flex items-center gap-2 flex-wrap">
              <h3 class="text-sm font-bold text-slate-900">${tenant.full_name}</h3>
              <span class="badge ${statusBadge}">${tenant.status}</span>
            </div>
            <div class="flex items-center gap-4 text-xs text-slate-500 flex-wrap font-normal">
              <span class="flex items-center gap-1.5">
                <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/></svg>
                ${tenant.email}
              </span>
              ${tenant.phone ? `
                <span class="flex items-center gap-1.5">
                  <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z"/></svg>
                  ${tenant.phone}
                </span>
              ` : ''}
            </div>

            <!-- Current Tenancy Badge -->
            ${currentTenancy ? `
              <div class="pt-1.5 flex items-center gap-2">
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-brand-50 border border-brand-200/80 text-[11px] font-semibold text-brand-700">
                  <svg class="w-3 h-3 text-brand-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
                  ${currentTenancy.location_summary || currentTenancy.property_name || 'Assigned'}
                </span>
                <span class="text-[11px] text-slate-500 font-medium">₹${currentTenancy.monthly_rent}/mo</span>
              </div>
            ` : `
              <div class="pt-1.5">
                <span class="text-[11px] text-slate-400 italic font-medium">No active tenancy</span>
              </div>
            `}
          </div>
        </div>

        <!-- Action buttons -->
        <div class="flex items-center gap-2 self-end md:self-center">
          <button class="btn-view-tenant btn-secondary !text-xs !py-1.5 !px-3">
            View Details
          </button>
          ${!currentTenancy && !isArchived ? `
            <button class="btn-assign-tenancy px-3 py-1.5 bg-brand-50 hover:bg-brand-100 text-brand-700 text-xs font-semibold rounded-lg border border-brand-200 transition-colors">
              + Assign Lease
            </button>
          ` : ''}
          <button class="btn-edit-tenant p-2 text-slate-400 hover:text-slate-600 transition-colors rounded-lg hover:bg-slate-50" title="Edit Tenant">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
          </button>
          ${!isArchived ? `
            <button class="btn-archive-tenant p-2 text-slate-400 hover:text-rose-600 transition-colors rounded-lg hover:bg-rose-50" title="Archive Tenant">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 8h14M5 8a2 2 0 01-2-2V5a2 2 0 012-2h14a2 2 0 012 2v1a2 2 0 01-2 2M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4"/></svg>
            </button>
          ` : ''}
        </div>
      </div>
    `;
  }

  static renderPagination(container, pagination, onPageChange) {
    if (!pagination || pagination.total_pages <= 1) {
      container.innerHTML = '';
      return;
    }

    container.innerHTML = `
      <div class="text-xs text-slate-400">
        Showing Page <span class="font-bold text-slate-200">${pagination.page}</span> of <span class="font-bold text-slate-200">${pagination.total_pages}</span> (${pagination.total} tenants)
      </div>
      <div class="flex items-center gap-2">
        <button id="btn-prev-page" ${pagination.page <= 1 ? 'disabled class="opacity-50 cursor-not-allowed px-3 py-1.5 bg-slate-900 border border-slate-800 text-slate-500 rounded-lg text-xs"' : 'class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs transition-colors"'}>Previous</button>
        <button id="btn-next-page" ${pagination.page >= pagination.total_pages ? 'disabled class="opacity-50 cursor-not-allowed px-3 py-1.5 bg-slate-900 border border-slate-800 text-slate-500 rounded-lg text-xs"' : 'class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs transition-colors"'}>Next</button>
      </div>
    `;

    const prevBtn = container.querySelector('#btn-prev-page');
    const nextBtn = container.querySelector('#btn-next-page');

    if (prevBtn && pagination.page > 1) {
      prevBtn.onclick = () => onPageChange(pagination.page - 1);
    }
    if (nextBtn && pagination.page < pagination.total_pages) {
      nextBtn.onclick = () => onPageChange(pagination.page + 1);
    }
  }

  static openCreateModal(onSuccess) {
    Modal.open({
      title: 'Add New Tenant',
      content: `
        <form id="form-create-tenant" class="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">First Name *</label>
              <input type="text" name="first_name" required placeholder="John"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Last Name *</label>
              <input type="text" name="last_name" required placeholder="Doe"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Email Address *</label>
              <input type="email" name="email" required placeholder="john.doe@example.com"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Phone Number</label>
              <input type="tel" name="phone" placeholder="+91-9876543210"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Date of Birth</label>
              <input type="date" name="date_of_birth"
                class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Gender</label>
              <select name="gender" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                <option value="">Not Specified</option>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">ID Number</label>
              <input type="text" name="identification_number" placeholder="Aadhaar/Pass"
                class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
          </div>

          <!-- Emergency Contact -->
          <div class="pt-2 border-t border-slate-200">
            <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider mb-2">Emergency Contact</h4>
            <div class="grid grid-cols-3 gap-3">
              <div>
                <input type="text" name="emergency_contact_name" placeholder="Contact Name"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
              <div>
                <input type="tel" name="emergency_contact_phone" placeholder="Contact Phone"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
              <div>
                <input type="text" name="emergency_contact_relationship" placeholder="Relationship"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes / Internal Remarks</label>
            <textarea name="notes" rows="2" placeholder="Additional details..."
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"></textarea>
          </div>
        </form>
      `,
      confirmText: 'Create Tenant',
      onConfirm: async () => {
        const form = document.querySelector('#form-create-tenant');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());

        // Trim text inputs and sanitize empty strings to null
        Object.keys(payload).forEach(key => {
          if (typeof payload[key] === 'string') {
            payload[key] = payload[key].trim();
          }
          if (payload[key] === '') payload[key] = null;
        });

        await APIClient.post('/tenants', payload);
        Toast.success('Tenant profile created successfully!');
        if (onSuccess) await onSuccess();
      },
    });
  }

  static openEditModal(tenant, onSuccess) {
    Modal.open({
      title: `Edit Tenant: ${tenant.full_name}`,
      content: `
        <form id="form-edit-tenant" class="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">First Name *</label>
              <input type="text" name="first_name" required value="${tenant.first_name}"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Last Name *</label>
              <input type="text" name="last_name" required value="${tenant.last_name}"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
          </div>

          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Email Address *</label>
              <input type="email" name="email" required value="${tenant.email}"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Phone Number</label>
              <input type="tel" name="phone" value="${tenant.phone || ''}"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Date of Birth</label>
              <input type="date" name="date_of_birth" value="${tenant.date_of_birth || ''}"
                class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Gender</label>
              <select name="gender" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                <option value="" ${!tenant.gender ? 'selected' : ''}>Not Specified</option>
                <option value="Male" ${tenant.gender === 'Male' ? 'selected' : ''}>Male</option>
                <option value="Female" ${tenant.gender === 'Female' ? 'selected' : ''}>Female</option>
                <option value="Other" ${tenant.gender === 'Other' ? 'selected' : ''}>Other</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Status</label>
              <select name="status" class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                <option value="ACTIVE" ${tenant.status === 'ACTIVE' ? 'selected' : ''}>Active</option>
                <option value="INACTIVE" ${tenant.status === 'INACTIVE' ? 'selected' : ''}>Inactive</option>
                <option value="ARCHIVED" ${tenant.status === 'ARCHIVED' ? 'selected' : ''}>Archived</option>
              </select>
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">ID Number</label>
            <input type="text" name="identification_number" value="${tenant.identification_number || ''}"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
          </div>

          <!-- Emergency Contact -->
          <div class="pt-2 border-t border-slate-200">
            <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider mb-2">Emergency Contact</h4>
            <div class="grid grid-cols-3 gap-3">
              <div>
                <input type="text" name="emergency_contact_name" value="${tenant.emergency_contact_name || ''}" placeholder="Contact Name"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
              <div>
                <input type="tel" name="emergency_contact_phone" value="${tenant.emergency_contact_phone || ''}" placeholder="Contact Phone"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
              <div>
                <input type="text" name="emergency_contact_relationship" value="${tenant.emergency_contact_relationship || ''}" placeholder="Relationship"
                  class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-brand-500" />
              </div>
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes / Remarks</label>
            <textarea name="notes" rows="2"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">${tenant.notes || ''}</textarea>
          </div>
        </form>
      `,
      confirmText: 'Save Changes',
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-tenant');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());

        Object.keys(payload).forEach(key => {
          if (typeof payload[key] === 'string') {
            payload[key] = payload[key].trim();
          }
          if (payload[key] === '') payload[key] = null;
        });

        await APIClient.patch(`/tenants/${tenant.id}`, payload);
        Toast.success('Tenant profile updated successfully!');
        if (onSuccess) await onSuccess();
      },
    });
  }

  static async openTenantDetails(tenantId, reloadList) {
    try {
      const [tenant, history] = await Promise.all([
        APIClient.get(`/tenants/${tenantId}`),
        APIClient.get(`/tenants/${tenantId}/tenancies`),
      ]);

      const currentTenancy = tenant.current_tenancy;

      Modal.open({
        title: `Tenant Profile: ${tenant.full_name}`,
        content: `
          <div class="space-y-6 max-h-[75vh] overflow-y-auto pr-1">
            <!-- Profile Header -->
            <div class="bg-slate-50 p-4 rounded-xl border border-slate-200/80 flex items-center justify-between gap-4">
              <div>
                <div class="flex items-center gap-2 mb-1">
                  <h3 class="text-base font-bold text-slate-900">${tenant.full_name}</h3>
                  <span class="badge ${tenant.status === 'ACTIVE' ? 'badge-active' : 'badge-inactive'}">${tenant.status}</span>
                </div>
                <div class="text-xs text-slate-500 flex items-center gap-3 flex-wrap">
                  <span>${tenant.email}</span>
                  <span>•</span>
                  <span>${tenant.phone || 'No phone'}</span>
                  <span>•</span>
                  <span>DOB: ${tenant.date_of_birth || 'N/A'}</span>
                </div>
              </div>

              ${currentTenancy ? `
                <button id="btn-transfer-tenant" class="px-3 py-1.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-xs transition-all flex items-center gap-1.5">
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4"/></svg>
                  <span>Transfer Unit</span>
                </button>
              ` : `
                <button id="btn-assign-tenant" class="px-3 py-1.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-xs transition-all flex items-center gap-1">
                  + Assign Lease
                </button>
              `}
            </div>

            <!-- Emergency Contact & ID -->
            <div class="grid grid-cols-2 gap-4">
              <div class="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <span class="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Emergency Contact</span>
                <p class="text-xs font-semibold text-slate-800">${tenant.emergency_contact_name || 'None'}</p>
                <p class="text-[11px] text-slate-500">${tenant.emergency_contact_phone || ''} (${tenant.emergency_contact_relationship || 'No relationship'})</p>
              </div>
              <div class="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-1">
                <span class="text-[10px] font-bold text-slate-500 uppercase tracking-wider">ID Reference</span>
                <p class="text-xs font-semibold text-slate-800">${tenant.identification_number || 'N/A'}</p>
                <p class="text-[11px] text-slate-500">Gender: ${tenant.gender || 'Not specified'}</p>
              </div>
            </div>

            <!-- Current Tenancy Section -->
            <div class="space-y-2">
              <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider">Current Lease / Occupancy</h4>
              ${currentTenancy ? `
                <div class="p-4 rounded-xl border border-brand-200/80 bg-brand-50/40 space-y-3">
                  <div class="flex items-center justify-between">
                    <div>
                      <div class="text-sm font-bold text-brand-800">${currentTenancy.location_summary || currentTenancy.property_name}</div>
                      <div class="text-xs text-slate-500">Lease Start: ${currentTenancy.start_date} ${currentTenancy.end_date ? `to ${currentTenancy.end_date}` : '(Ongoing)'}</div>
                    </div>
                    <div class="text-right">
                      <div class="text-sm font-extrabold text-slate-900">₹${currentTenancy.monthly_rent}/mo</div>
                      <div class="text-[11px] text-slate-500">Deposit: ₹${currentTenancy.security_deposit}</div>
                    </div>
                  </div>

                  <div class="pt-2 border-t border-brand-200/60 flex items-center justify-end gap-2">
                    <button id="btn-end-tenancy" class="px-2.5 py-1 bg-white hover:bg-rose-50 text-rose-700 text-xs font-medium rounded-lg border border-rose-200 transition-colors">
                      End Tenancy
                    </button>
                  </div>
                </div>
              ` : `
                <div class="p-4 bg-slate-50 rounded-xl border border-slate-200 text-center text-xs text-slate-400 italic">
                  Tenant currently has no active lease assignment.
                </div>
              `}
            </div>

            <!-- Tenancy History -->
            <div class="space-y-2">
              <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider">Lease & Tenancy History (${history.length})</h4>
              ${history.length > 0 ? `
                <div class="space-y-2">
                  ${history.map(t => `
                    <div class="p-3 bg-slate-50 rounded-xl border border-slate-200 flex items-center justify-between text-xs">
                      <div>
                        <div class="font-semibold text-slate-800">${t.location_summary || t.property_name}</div>
                        <div class="text-[11px] text-slate-500">${t.start_date} → ${t.end_date || 'Present'}</div>
                      </div>
                      <div class="text-right">
                        <span class="badge ${t.status === 'ACTIVE' ? 'badge-active' : t.status === 'ENDED' ? 'badge-inactive' : 'badge-archived'}">${t.status}</span>
                        <div class="text-[11px] text-slate-500 font-medium mt-1">₹${t.monthly_rent}/mo</div>
                      </div>
                    </div>
                  `).join('')}
                </div>
              ` : `
                <div class="text-xs text-slate-400 italic p-3 text-center bg-slate-50 rounded-xl border border-slate-200">No past tenancies recorded.</div>
              `}
            </div>
          </div>
        `,
        confirmText: 'Close',
        onConfirm: () => {},
      });

      // Bind modal buttons
      const transferBtn = document.querySelector('#btn-transfer-tenant');
      const assignBtn = document.querySelector('#btn-assign-tenant');
      const endBtn = document.querySelector('#btn-end-tenancy');

      if (transferBtn && currentTenancy) {
        transferBtn.onclick = () => {
          Modal.close();
          TenancyUI.openTransferModal(currentTenancy, reloadList);
        };
      }

      if (assignBtn) {
        assignBtn.onclick = () => {
          Modal.close();
          TenancyUI.openAssignModal(tenant.id, null, reloadList);
        };
      }

      if (endBtn && currentTenancy) {
        endBtn.onclick = () => {
          Modal.close();
          TenancyUI.openEndModal(currentTenancy.id, reloadList);
        };
      }

    } catch (err) {
      Toast.error(`Failed to load tenant profile: ${err.message}`);
    }
  }

  static archiveTenant(tenantId, reload) {
    Modal.confirm({
      title: 'Archive Tenant',
      message: 'Are you sure you want to archive this tenant? Tenant records and historical tenancies will be preserved.',
      confirmText: 'Archive Tenant',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.delete(`/tenants/${tenantId}`);
        Toast.success('Tenant archived.');
        reload();
      },
    });
  }
}
