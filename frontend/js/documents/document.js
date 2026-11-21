/**
 * Documents & Agreements UI Component for RentMate (Phase 9).
 * Handles document upload, secure streaming download, category filtering,
 * role-aware visibility, staff verification lifecycle, expiry tracking,
 * soft archival, and audit history inspection.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class DocumentUI {
  static currentFilters = {
    search: '',
    category: '',
    verification_status: '',
    property_id: '',
    include_archived: false,
    page: 1,
    limit: 10,
  };

  static stats = {
    total: 0,
    pending_verification: 0,
    verified: 0,
    rejected: 0,
    expired: 0,
    archived: 0,
  };

  static formatBytes(bytes) {
    if (!bytes || bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
  }

  static formatDate(dtStr) {
    if (!dtStr) return '—';
    try {
      const d = new Date(dtStr);
      return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
    } catch {
      return dtStr;
    }
  }

  static formatDateTime(dtStr) {
    if (!dtStr) return '—';
    try {
      const d = new Date(dtStr);
      return d.toLocaleString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return dtStr;
    }
  }

  static getCategoryBadge(category) {
    const labels = {
      RENTAL_AGREEMENT: { text: 'Rental Agreement', color: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
      TENANCY_CONTRACT: { text: 'Tenancy Contract', color: 'bg-purple-50 text-purple-700 border-purple-200' },
      TENANT_IDENTIFICATION: { text: 'Tenant ID', color: 'bg-cyan-50 text-cyan-700 border-cyan-200' },
      PROPERTY_DOCUMENT: { text: 'Property Doc', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
      MOVE_IN_INSPECTION: { text: 'Move-in Inspection', color: 'bg-teal-50 text-teal-700 border-teal-200' },
      MOVE_OUT_INSPECTION: { text: 'Move-out Inspection', color: 'bg-slate-100 text-slate-700 border-slate-200' },
      UTILITY_BILL: { text: 'Utility Bill', color: 'bg-amber-50 text-amber-700 border-amber-200' },
      PAYMENT_RECEIPT: { text: 'Payment Receipt', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
      MAINTENANCE_INVOICE: { text: 'Maint. Invoice', color: 'bg-orange-50 text-orange-700 border-orange-200' },
      MAINTENANCE_EVIDENCE: { text: 'Maint. Evidence', color: 'bg-rose-50 text-rose-700 border-rose-200' },
      HOUSEHOLD_DOCUMENT: { text: 'Household Doc', color: 'bg-violet-50 text-violet-700 border-violet-200' },
      OTHER: { text: 'Other', color: 'bg-slate-100 text-slate-700 border-slate-200' },
    };
    const c = labels[category] || labels.OTHER;
    return `<span class="px-2.5 py-0.5 text-[11px] font-semibold rounded-full border ${c.color}">${c.text}</span>`;
  }

  static getVerificationBadge(status) {
    switch (status) {
      case 'VERIFIED':
        return `<span class="px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
          <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>
          Verified
        </span>`;
      case 'PENDING':
        return `<span class="px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-amber-50 text-amber-700 border border-amber-200 flex items-center gap-1">
          <svg class="w-3 h-3 animate-pulse" fill="none" stroke="currentColor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>
          Pending
        </span>`;
      case 'REJECTED':
        return `<span class="px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-rose-50 text-rose-700 border border-rose-200 flex items-center gap-1">
          <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          Rejected
        </span>`;
      case 'NOT_REQUIRED':
      default:
        return `<span class="px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-slate-100 text-slate-600 border border-slate-200">
          Not Required
        </span>`;
    }
  }

  static async renderDashboard(container) {
    const user = AuthManager.getUser();
    const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
    const isStaff = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Top Toolbar -->
        <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Documents & Agreements</h1>
            <p class="text-sm text-slate-500 mt-1">
              ${isStaff
                ? 'Manage rental contracts, tenant identity proofs, invoices, and verification workflows.'
                : 'Access your rental agreements, receipts, identity documents, and maintenance files.'}
            </p>
          </div>
          <button id="btn-upload-document" class="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-xl shadow-sm transition-all flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12"/></svg>
            <span>+ Upload Document</span>
          </button>
        </div>

        <!-- Operational Statistics Cards -->
        <div class="grid grid-cols-2 md:grid-cols-6 gap-3" id="doc-stats-grid">
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Total</span>
            <p id="stat-total" class="text-2xl font-bold text-slate-900 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Pending</span>
            <p id="stat-pending" class="text-2xl font-bold text-amber-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Verified</span>
            <p id="stat-verified" class="text-2xl font-bold text-emerald-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Rejected</span>
            <p id="stat-rejected" class="text-2xl font-bold text-rose-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Expired</span>
            <p id="stat-expired" class="text-2xl font-bold text-red-600 mt-1">0</p>
          </div>
          <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-xs">
            <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Archived</span>
            <p id="stat-archived" class="text-2xl font-bold text-slate-500 mt-1">0</p>
          </div>
        </div>

        <!-- Filter Bar -->
        <div class="bg-white p-4 rounded-2xl flex flex-wrap items-center gap-3 border border-slate-200/80 shadow-xs">
          <div class="flex-1 min-w-[220px]">
            <div class="relative">
              <input type="text" id="filter-doc-search" placeholder="Search by title, filename, description..." value="${this.currentFilters.search}"
                class="w-full pl-9 pr-4 py-2 bg-slate-50 text-slate-800 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500 transition-colors" />
              <svg class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
            </div>
          </div>
          <select id="filter-doc-category" class="px-3 py-2 bg-slate-50 text-slate-700 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500">
            <option value="">All Categories</option>
            <option value="RENTAL_AGREEMENT">Rental Agreement</option>
            <option value="TENANCY_CONTRACT">Tenancy Contract</option>
            <option value="TENANT_IDENTIFICATION">Tenant ID</option>
            <option value="PROPERTY_DOCUMENT">Property Document</option>
            <option value="MOVE_IN_INSPECTION">Move-in Inspection</option>
            <option value="MOVE_OUT_INSPECTION">Move-out Inspection</option>
            <option value="UTILITY_BILL">Utility Bill</option>
            <option value="PAYMENT_RECEIPT">Payment Receipt</option>
            <option value="MAINTENANCE_INVOICE">Maintenance Invoice</option>
            <option value="MAINTENANCE_EVIDENCE">Maintenance Evidence</option>
            <option value="HOUSEHOLD_DOCUMENT">Household Document</option>
            <option value="OTHER">Other</option>
          </select>
          <select id="filter-doc-status" class="px-3 py-2 bg-slate-50 text-slate-700 text-xs rounded-xl border border-slate-200 focus:bg-white focus:outline-none focus:border-emerald-500">
            <option value="">All Verifications</option>
            <option value="PENDING">Pending</option>
            <option value="VERIFIED">Verified</option>
            <option value="REJECTED">Rejected</option>
            <option value="NOT_REQUIRED">Not Required</option>
          </select>
          ${isStaff ? `
            <label class="flex items-center gap-2 text-xs text-slate-700 cursor-pointer select-none px-2.5 py-1.5 bg-slate-50 rounded-xl border border-slate-200">
              <input type="checkbox" id="filter-doc-archived" ${this.currentFilters.include_archived ? 'checked' : ''} class="rounded text-emerald-600 focus:ring-0 border-slate-300" />
              <span>Include Archived</span>
            </label>
          ` : ''}
          <button id="btn-doc-reset-filters" class="px-3.5 py-2 text-xs font-semibold text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors">
            Reset
          </button>
        </div>

        <!-- Documents Table Container -->
        <div id="documents-table-container" class="bg-white rounded-2xl border border-slate-200/80 overflow-hidden shadow-xs">
          <div class="p-12 text-center text-slate-500">Loading documents...</div>
        </div>

        <!-- Pagination Controls -->
        <div id="documents-pagination-container" class="flex items-center justify-between text-xs text-slate-500 px-2 py-1"></div>
      </div>
    `;

    this.bindDashboardEvents(container, isStaff);
    await Promise.all([this.loadStats(), this.loadDocuments()]);
  }

  static bindDashboardEvents(container, isStaff) {
    container.querySelector('#btn-upload-document').onclick = () => this.openUploadModal();

    const searchInput = container.querySelector('#filter-doc-search');
    let debounceTimer;
    searchInput.oninput = (e) => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        this.currentFilters.search = e.target.value.trim();
        this.currentFilters.page = 1;
        this.loadDocuments();
      }, 350);
    };

    container.querySelector('#filter-doc-category').onchange = (e) => {
      this.currentFilters.category = e.target.value;
      this.currentFilters.page = 1;
      this.loadDocuments();
    };

    container.querySelector('#filter-doc-status').onchange = (e) => {
      this.currentFilters.verification_status = e.target.value;
      this.currentFilters.page = 1;
      this.loadDocuments();
    };

    if (isStaff) {
      const archBox = container.querySelector('#filter-doc-archived');
      if (archBox) {
        archBox.onchange = (e) => {
          this.currentFilters.include_archived = e.target.checked;
          this.currentFilters.page = 1;
          this.loadDocuments();
        };
      }
    }

    container.querySelector('#btn-doc-reset-filters').onclick = () => {
      this.currentFilters.search = '';
      this.currentFilters.category = '';
      this.currentFilters.verification_status = '';
      this.currentFilters.include_archived = false;
      this.currentFilters.page = 1;
      container.querySelector('#filter-doc-search').value = '';
      container.querySelector('#filter-doc-category').value = '';
      container.querySelector('#filter-doc-status').value = '';
      const arch = container.querySelector('#filter-doc-archived');
      if (arch) arch.checked = false;
      this.loadDocuments();
    };
  }

  static async loadStats() {
    try {
      const stats = await APIClient.get('/documents/stats', {
        property_id: this.currentFilters.property_id || undefined,
      });
      document.querySelector('#stat-total').innerText = stats.total ?? 0;
      document.querySelector('#stat-pending').innerText = stats.pending_verification ?? 0;
      document.querySelector('#stat-verified').innerText = stats.verified ?? 0;
      document.querySelector('#stat-rejected').innerText = stats.rejected ?? 0;
      document.querySelector('#stat-expired').innerText = stats.expired ?? 0;
      document.querySelector('#stat-archived').innerText = stats.archived ?? 0;
    } catch (err) {
      console.warn('Failed to load document stats:', err);
    }
  }

  static async loadDocuments() {
    const tableContainer = document.querySelector('#documents-table-container');
    const paginationContainer = document.querySelector('#documents-pagination-container');
    if (!tableContainer) return;

    tableContainer.innerHTML = `
      <div class="p-12 text-center text-slate-400 flex flex-col items-center justify-center gap-3">
        <svg class="animate-spin w-6 h-6 text-indigo-500" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
        <span>Loading documents...</span>
      </div>
    `;

    try {
      const res = await APIClient.get('/documents', {
        search: this.currentFilters.search || undefined,
        category: this.currentFilters.category || undefined,
        verification_status: this.currentFilters.verification_status || undefined,
        property_id: this.currentFilters.property_id || undefined,
        include_archived: this.currentFilters.include_archived || false,
        page: this.currentFilters.page,
        limit: this.currentFilters.limit,
      });

      const items = res.items || [];
      const total = res.total || 0;
      const pages = res.pages || 0;

      if (items.length === 0) {
        tableContainer.innerHTML = `
          <div class="p-16 text-center space-y-3">
            <div class="w-12 h-12 rounded-2xl bg-emerald-50 border border-emerald-100 mx-auto flex items-center justify-center text-emerald-600">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
            </div>
            <h3 class="text-sm font-semibold text-slate-800">No documents found</h3>
            <p class="text-xs text-slate-500 max-w-sm mx-auto">No records match your criteria. Upload a new document or adjust your search filters.</p>
          </div>
        `;
        paginationContainer.innerHTML = '';
        return;
      }

      const user = AuthManager.getUser();
      const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
      const isStaff = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

      tableContainer.innerHTML = `
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                <th class="px-5 py-3.5">Document</th>
                <th class="px-4 py-3.5">Category</th>
                <th class="px-4 py-3.5">Linked Entity</th>
                <th class="px-4 py-3.5">File Details</th>
                <th class="px-4 py-3.5">Status</th>
                <th class="px-4 py-3.5">Expiry</th>
                <th class="px-5 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 text-xs text-slate-700">
              ${items.map(doc => `
                <tr class="hover:bg-slate-50/70 transition-colors ${doc.is_archived ? 'opacity-60 bg-slate-50/40' : ''}">
                  <td class="px-5 py-3.5">
                    <div class="font-semibold text-slate-900 flex items-center gap-2">
                      <span class="truncate max-w-[220px]">${doc.title}</span>
                      ${doc.is_archived ? '<span class="px-2 py-0.5 rounded text-[10px] bg-slate-100 text-slate-500 font-mono">Archived</span>' : ''}
                    </div>
                    <div class="text-[11px] text-slate-400 font-mono truncate max-w-[220px] mt-0.5">${doc.original_filename}</div>
                  </td>
                  <td class="px-4 py-3.5 whitespace-nowrap">
                    ${this.getCategoryBadge(doc.category)}
                  </td>
                  <td class="px-4 py-3.5">
                    ${doc.property_name ? `<div class="font-medium text-slate-800 truncate max-w-[160px]">${doc.property_name}</div>` : ''}
                    ${doc.tenant_name ? `<div class="text-[11px] text-slate-500 truncate max-w-[160px]">Tenant: ${doc.tenant_name}</div>` : ''}
                    ${doc.maintenance_title ? `<div class="text-[11px] text-emerald-600 truncate max-w-[160px]">Maint: ${doc.maintenance_title}</div>` : ''}
                    ${!doc.property_name && !doc.tenant_name && !doc.maintenance_title ? '<span class="text-slate-400">—</span>' : ''}
                  </td>
                  <td class="px-4 py-3.5 whitespace-nowrap">
                    <span class="font-mono text-slate-700 font-medium">${this.formatBytes(doc.file_size_bytes)}</span>
                    <span class="text-slate-400 text-[10px] block uppercase font-mono">${doc.file_extension}</span>
                  </td>
                  <td class="px-4 py-3.5 whitespace-nowrap">
                    ${this.getVerificationBadge(doc.verification_status)}
                  </td>
                  <td class="px-4 py-3.5 whitespace-nowrap">
                    ${doc.expiry_date ? `
                      <span class="${doc.is_expired ? 'text-rose-600 font-bold flex items-center gap-1' : 'text-slate-600'}">
                        ${this.formatDate(doc.expiry_date)}
                        ${doc.is_expired ? '<span class="px-1.5 py-0.5 text-[9px] rounded bg-rose-50 text-rose-700 font-bold border border-rose-200">EXPIRED</span>' : ''}
                      </span>
                    ` : '<span class="text-slate-400">—</span>'}
                  </td>
                  <td class="px-5 py-3.5 text-right whitespace-nowrap">
                    <div class="flex items-center justify-end gap-1.5">
                      <!-- Download button -->
                      <button data-action="download" data-id="${doc.id}" data-filename="${doc.original_filename}" class="p-1.5 text-slate-600 hover:text-emerald-700 bg-slate-100 hover:bg-emerald-50 rounded-lg border border-slate-200/60 transition-colors" title="Download File">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                      </button>

                      <!-- View Details / History button -->
                      <button data-action="view" data-id="${doc.id}" class="p-1.5 text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 rounded-lg border border-slate-200/60 transition-colors" title="View Details">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/></svg>
                      </button>

                      <!-- Quick verify button for staff -->
                      ${isStaff && doc.verification_status === 'PENDING' && !doc.is_archived ? `
                        <button data-action="quick-verify" data-id="${doc.id}" class="p-1.5 text-emerald-700 hover:text-emerald-800 bg-emerald-50 hover:bg-emerald-100 rounded-lg border border-emerald-200 transition-colors" title="Verify Document">
                          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>
                        </button>
                      ` : ''}

                      <!-- Archive / Restore button for staff -->
                      ${isStaff ? (doc.is_archived ? `
                        <button data-action="restore" data-id="${doc.id}" class="p-1.5 text-amber-700 hover:text-amber-800 bg-amber-50 hover:bg-amber-100 rounded-lg border border-amber-200 transition-colors" title="Restore Document">
                          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
                        </button>
                      ` : `
                        <button data-action="archive" data-id="${doc.id}" class="p-1.5 text-slate-400 hover:text-rose-600 bg-slate-100 hover:bg-rose-50 rounded-lg border border-slate-200/60 transition-colors" title="Archive Document">
                          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 8h14M5 8a2 2 0 110-4h14a2 2 0 110 4M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4"/></svg>
                        </button>
                      `) : ''}
                    </div>
                  </td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      `;

      // Pagination UI
      paginationContainer.innerHTML = `
        <div>Showing ${items.length} of ${total} documents</div>
        <div class="flex items-center gap-2">
          <button id="btn-page-prev" ${this.currentFilters.page <= 1 ? 'disabled' : ''} class="px-3 py-1.5 bg-white border border-slate-200 rounded-lg text-slate-700 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors shadow-xs">
            Previous
          </button>
          <span>Page ${this.currentFilters.page} of ${pages || 1}</span>
          <button id="btn-page-next" ${this.currentFilters.page >= pages ? 'disabled' : ''} class="px-3 py-1.5 bg-white border border-slate-200 rounded-lg text-slate-700 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors shadow-xs">
            Next
          </button>
        </div>
      `;

      const prevBtn = paginationContainer.querySelector('#btn-page-prev');
      const nextBtn = paginationContainer.querySelector('#btn-page-next');
      if (prevBtn) {
        prevBtn.onclick = () => {
          if (this.currentFilters.page > 1) {
            this.currentFilters.page -= 1;
            this.loadDocuments();
          }
        };
      }
      if (nextBtn) {
        nextBtn.onclick = () => {
          if (this.currentFilters.page < pages) {
            this.currentFilters.page += 1;
            this.loadDocuments();
          }
        };
      }

      this.bindTableActionEvents(tableContainer);
    } catch (err) {
      console.error('Failed to load documents:', err);
      tableContainer.innerHTML = `
        <div class="p-12 text-center text-rose-400 space-y-2">
          <p class="font-semibold">Failed to load documents</p>
          <p class="text-xs text-slate-500">${err.message || 'Please check your connection and try again.'}</p>
        </div>
      `;
    }
  }

  static bindTableActionEvents(container) {
    container.querySelectorAll('button[data-action]').forEach(btn => {
      btn.onclick = async (e) => {
        e.stopPropagation();
        const action = btn.dataset.action;
        const id = btn.dataset.id;
        const filename = btn.dataset.filename;

        if (action === 'download') {
          await this.downloadDocument(id, filename);
        } else if (action === 'view') {
          await this.openDetailModal(id);
        } else if (action === 'quick-verify') {
          await this.quickVerify(id);
        } else if (action === 'archive') {
          await this.archiveDocument(id);
        } else if (action === 'restore') {
          await this.restoreDocument(id);
        }
      };
    });
  }

  static async downloadDocument(documentId, filename = 'document') {
    try {
      Toast.info('Initiating secure file download...');
      const token = localStorage.getItem('rentmate_token');
      const res = await fetch(`/api/v1/documents/${documentId}/download`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!res.ok) {
        throw new Error('Download failed. You may not be authorized to access this file.');
      }

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      a.remove();
      Toast.success('File downloaded successfully.');
    } catch (err) {
      Toast.error(err.message || 'Failed to download document.');
    }
  }

  static async quickVerify(documentId) {
    try {
      await APIClient.post(`/documents/${documentId}/verify`, { notes: 'Verified via quick action' });
      Toast.success('Document marked as verified.');
      await Promise.all([this.loadStats(), this.loadDocuments()]);
    } catch (err) {
      Toast.error(err.message || 'Failed to verify document.');
    }
  }

  static async archiveDocument(documentId) {
    Modal.open({
      title: 'Archive Document',
      content: `
        <div class="space-y-3">
          <p class="text-sm text-slate-300">Are you sure you want to archive this document?</p>
          <p class="text-xs text-slate-400">The file and historical records will be preserved, but it will be hidden from standard active views.</p>
        </div>
      `,
      confirmText: 'Archive',
      isDestructive: true,
      onConfirm: async () => {
        try {
          await APIClient.post(`/documents/${documentId}/archive`);
          Toast.success('Document archived.');
          Modal.close();
          await Promise.all([this.loadStats(), this.loadDocuments()]);
        } catch (err) {
          Toast.error(err.message || 'Failed to archive document.');
        }
      },
    });
  }

  static async restoreDocument(documentId) {
    try {
      await APIClient.post(`/documents/${documentId}/restore`);
      Toast.success('Document restored from archive.');
      await Promise.all([this.loadStats(), this.loadDocuments()]);
    } catch (err) {
      Toast.error(err.message || 'Failed to restore document.');
    }
  }

  static async openUploadModal() {
    const user = AuthManager.getUser();
    const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
    const isStaff = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

    let properties = [];
    if (isStaff) {
      try {
        const propRes = await APIClient.get('/properties');
        properties = APIClient.extractItems(propRes);
      } catch (err) {
        console.warn('Could not load properties for modal:', err);
      }
    }

    Modal.open({
      title: 'Upload Document',
      content: `
        <form id="form-upload-document" class="space-y-4">
          <!-- File Picker -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">File <span class="text-rose-500">*</span></label>
            <input type="file" id="upload-file-input" required accept=".pdf,.png,.jpg,.jpeg,.txt"
              class="w-full text-xs text-slate-600 file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-emerald-600 file:text-white hover:file:bg-emerald-700 cursor-pointer bg-slate-50 p-2 rounded-xl border border-slate-200" />
            <p class="text-[11px] text-slate-500 mt-1">Accepted formats: PDF, PNG, JPG, JPEG, TXT (Max 10 MB).</p>
          </div>

          <!-- Document Title -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Title <span class="text-rose-500">*</span></label>
            <input type="text" id="upload-doc-title" required placeholder="e.g. Master Lease Agreement 2026"
              class="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500 placeholder-slate-400" />
          </div>

          <!-- Category -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Category</label>
            <select id="upload-doc-category" class="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500">
              <option value="OTHER">Other Rental Document</option>
              <option value="RENTAL_AGREEMENT">Rental Agreement</option>
              <option value="TENANCY_CONTRACT">Tenancy Contract</option>
              <option value="TENANT_IDENTIFICATION">Tenant Identification Proof</option>
              <option value="PROPERTY_DOCUMENT">Property Ownership / Governance</option>
              <option value="MOVE_IN_INSPECTION">Move-in Inspection</option>
              <option value="MOVE_OUT_INSPECTION">Move-out Inspection</option>
              <option value="UTILITY_BILL">Utility Bill</option>
              <option value="PAYMENT_RECEIPT">Payment Receipt</option>
              <option value="MAINTENANCE_INVOICE">Maintenance Invoice</option>
              <option value="MAINTENANCE_EVIDENCE">Maintenance Photo / Evidence</option>
              <option value="HOUSEHOLD_DOCUMENT">Household Document</option>
            </select>
          </div>

          <!-- Property (if staff) -->
          ${isStaff ? `
            <div>
              <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Related Property</label>
              <select id="upload-doc-property" class="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500">
                <option value="">— Not Property Specific —</option>
                ${properties.map(p => `<option value="${p.id}">${p.name} (${p.city || ''})</option>`).join('')}
              </select>
            </div>
          ` : ''}

          <!-- Visibility -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Visibility</label>
            <select id="upload-doc-visibility" class="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500">
              <option value="AUTHORIZED_PARTIES">Authorized Parties (Directly Associated)</option>
              <option value="TENANT_VISIBLE">Tenant Visible (Property Tenants)</option>
              ${isStaff ? '<option value="OWNER_MANAGER_ONLY">Owner & Managers Only (Internal)</option>' : ''}
            </select>
          </div>

          <!-- Expiry Date -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Expiry Date (Optional)</label>
            <input type="date" id="upload-doc-expiry"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500" />
          </div>

          <!-- Description -->
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Description</label>
            <textarea id="upload-doc-desc" rows="2" placeholder="Optional notes or context about this document..."
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500 placeholder-slate-400"></textarea>
          </div>
        </form>
      `,
      confirmText: 'Upload',
      onConfirm: async () => {
        const fileInput = document.querySelector('#upload-file-input');
        const titleInput = document.querySelector('#upload-doc-title');
        const categorySelect = document.querySelector('#upload-doc-category');
        const propSelect = document.querySelector('#upload-doc-property');
        const visSelect = document.querySelector('#upload-doc-visibility');
        const expiryInput = document.querySelector('#upload-doc-expiry');
        const descInput = document.querySelector('#upload-doc-desc');

        if (!fileInput?.files?.[0]) {
          Toast.error('Please select a file to upload.');
          return;
        }

        const title = titleInput?.value?.trim();
        if (!title) {
          Toast.error('Document title is required.');
          return;
        }

        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        formData.append('title', title);
        formData.append('category', categorySelect?.value || 'OTHER');
        formData.append('visibility', visSelect?.value || 'AUTHORIZED_PARTIES');
        if (descInput?.value?.trim()) {
          formData.append('description', descInput.value.trim());
        }
        if (propSelect?.value) {
          formData.append('property_id', propSelect.value);
        }
        if (expiryInput?.value) {
          formData.append('expiry_date', expiryInput.value);
        }

        try {
          Toast.info('Uploading document...');
          await APIClient.postFormData('/documents', formData);
          Toast.success('Document uploaded successfully.');
          Modal.close();
          await Promise.all([this.loadStats(), this.loadDocuments()]);
        } catch (err) {
          Toast.error(err.message || 'Failed to upload document.');
        }
      },
    });
  }

  static async openDetailModal(documentId) {
    try {
      const doc = await APIClient.get(`/documents/${documentId}`);
      const user = AuthManager.getUser();
      const roles = user?.roles?.map(r => typeof r === 'string' ? r : r.name) || [];
      const isStaff = roles.some(r => ['admin', 'property_owner', 'property_manager'].includes(r));

      Modal.open({
        title: doc.title,
        content: `
          <div class="space-y-6">
            <!-- Header Status Summary -->
            <div class="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div class="flex items-center gap-2">
                ${this.getCategoryBadge(doc.category)}
                ${this.getVerificationBadge(doc.verification_status)}
              </div>
              <div class="text-[11px] font-mono text-slate-500 font-semibold">
                ${this.formatBytes(doc.file_size_bytes)} (${doc.file_extension})
              </div>
            </div>

            <!-- Description -->
            ${doc.description ? `
              <div>
                <span class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider block mb-1">Description</span>
                <p class="text-xs text-slate-700 bg-slate-50 p-3 rounded-xl border border-slate-200 leading-relaxed">${doc.description}</p>
              </div>
            ` : ''}

            <!-- Key Metadata Grid -->
            <div class="grid grid-cols-2 gap-3 text-xs">
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">Original Filename</span>
                <span class="font-mono text-slate-900 truncate block mt-0.5 font-medium">${doc.original_filename}</span>
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">MIME Type</span>
                <span class="font-mono text-slate-900 block mt-0.5 font-medium">${doc.mime_type}</span>
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">Uploaded At</span>
                <span class="text-slate-900 block mt-0.5 font-medium">${this.formatDateTime(doc.created_at)}</span>
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">Uploaded By</span>
                <span class="text-slate-900 block mt-0.5 font-medium">${doc.uploaded_by_name || 'User'}</span>
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">Expiry Date</span>
                <span class="text-slate-900 block mt-0.5 font-medium ${doc.is_expired ? 'text-rose-600 font-bold' : ''}">
                  ${doc.expiry_date ? `${this.formatDate(doc.expiry_date)} ${doc.is_expired ? '(EXPIRED)' : ''}` : 'None'}
                </span>
              </div>
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <span class="text-[10px] text-slate-500 uppercase font-semibold block">Visibility</span>
                <span class="text-slate-900 block mt-0.5 font-medium">${doc.visibility}</span>
              </div>
            </div>

            <!-- Verification Info if Verified -->
            ${doc.verified_at ? `
              <div class="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs space-y-1">
                <span class="font-semibold text-emerald-800 block">Verification Audit Record</span>
                <p class="text-emerald-900">Verified by <strong class="text-emerald-700">${doc.verified_by_name || 'Staff'}</strong> on ${this.formatDateTime(doc.verified_at)}</p>
              </div>
            ` : ''}

            <!-- Primary Action Buttons -->
            <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200">
              <button id="modal-doc-download" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl flex items-center gap-1.5 shadow-sm transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                <span>Download File</span>
              </button>

              ${isStaff && doc.verification_status === 'PENDING' && !doc.is_archived ? `
                <button id="modal-doc-verify" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl flex items-center gap-1 shadow-sm transition-colors">
                  <span>Verify</span>
                </button>
                <button id="modal-doc-reject" class="px-3.5 py-2 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-xl flex items-center gap-1 shadow-sm transition-colors">
                  <span>Reject</span>
                </button>
              ` : ''}

              ${isStaff && !doc.is_archived ? `
                <button id="modal-doc-archive" class="px-3 py-2 bg-slate-100 hover:bg-rose-50 text-slate-600 hover:text-rose-700 text-xs font-medium rounded-xl border border-slate-200 transition-colors ml-auto">
                  Archive
                </button>
              ` : ''}
            </div>

            <!-- Audit History Timeline -->
            <div class="pt-2">
              <h4 class="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Audit History Trail</h4>
              <div class="space-y-2.5 max-h-48 overflow-y-auto">
                ${(doc.history || []).map(h => `
                  <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-[11px] space-y-1">
                    <div class="flex items-center justify-between">
                      <span class="font-bold text-slate-800">${h.action}</span>
                      <span class="text-slate-500 font-mono">${this.formatDateTime(h.created_at)}</span>
                    </div>
                    ${h.details ? `<p class="text-slate-600 font-mono text-[10px]">${h.details}</p>` : ''}
                    <div class="text-[10px] text-slate-500">Actor: ${h.actor_name || 'System User'}</div>
                  </div>
                `).join('')}
              </div>
            </div>
          </div>
        `,
        confirmText: 'Close',
        onConfirm: () => Modal.close(),
      });

      // Bind modal buttons
      const dlBtn = document.querySelector('#modal-doc-download');
      if (dlBtn) dlBtn.onclick = () => this.downloadDocument(doc.id, doc.original_filename);

      const verifyBtn = document.querySelector('#modal-doc-verify');
      if (verifyBtn) {
        verifyBtn.onclick = async () => {
          Modal.close();
          await this.promptVerify(doc.id);
        };
      }

      const rejectBtn = document.querySelector('#modal-doc-reject');
      if (rejectBtn) {
        rejectBtn.onclick = async () => {
          Modal.close();
          await this.promptReject(doc.id);
        };
      }

      const archiveBtn = document.querySelector('#modal-doc-archive');
      if (archiveBtn) {
        archiveBtn.onclick = async () => {
          Modal.close();
          await this.archiveDocument(doc.id);
        };
      }
    } catch (err) {
      Toast.error(err.message || 'Failed to open document details.');
    }
  }

  static async promptVerify(documentId) {
    Modal.open({
      title: 'Verify Document',
      content: `
        <div class="space-y-3">
          <p class="text-xs text-slate-600">Confirm verification of this document. An audit record with your name and timestamp will be logged.</p>
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Optional Notes</label>
            <input type="text" id="verify-notes-input" placeholder="e.g. Identity and signatures matched"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500" />
          </div>
        </div>
      `,
      confirmText: 'Confirm Verification',
      onConfirm: async () => {
        const notes = document.querySelector('#verify-notes-input')?.value?.trim();
        try {
          await APIClient.post(`/documents/${documentId}/verify`, { notes });
          Toast.success('Document marked as verified.');
          Modal.close();
          await Promise.all([this.loadStats(), this.loadDocuments()]);
        } catch (err) {
          Toast.error(err.message || 'Failed to verify document.');
        }
      },
    });
  }

  static async promptReject(documentId) {
    Modal.open({
      title: 'Reject Document',
      content: `
        <div class="space-y-3">
          <p class="text-xs text-slate-600">Specify why this document is rejected so the uploader can correct and re-submit.</p>
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Rejection Reason <span class="text-rose-500">*</span></label>
            <textarea id="reject-reason-input" required rows="2" placeholder="e.g. Expired ID card or missing signature"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-xs focus:bg-white focus:outline-none focus:border-emerald-500"></textarea>
          </div>
        </div>
      `,
      confirmText: 'Reject Document',
      isDestructive: true,
      onConfirm: async () => {
        const reason = document.querySelector('#reject-reason-input')?.value?.trim();
        if (!reason) {
          Toast.error('A rejection reason is required.');
          return;
        }
        try {
          await APIClient.post(`/documents/${documentId}/reject`, { reason });
          Toast.success('Document marked as rejected.');
          Modal.close();
          await Promise.all([this.loadStats(), this.loadDocuments()]);
        } catch (err) {
          Toast.error(err.message || 'Failed to reject document.');
        }
      },
    });
  }
}
