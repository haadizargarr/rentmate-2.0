/**
 * Households & Roommates Management UI module for RentMate (Phase 6).
 * Handles shared-living households, member rosters, primary member assignments, and location context.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';
import { AuthManager } from '../auth/auth.js';

export class HouseholdManagerUI {
  static currentPage = 1;
  static limit = 10;
  static currentSearch = '';
  static currentStatus = '';
  static currentPropertyId = '';

  static getStatusBadge(status) {
    if (status === 'ACTIVE') {
      return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> Active
      </span>`;
    }
    return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-500 border border-slate-200">
      Archived
    </span>`;
  }

  static getRoleBadge(role) {
    if (role === 'PRIMARY') {
      return `<span class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-md text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200">
        👑 Primary Member
      </span>`;
    }
    return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">
      Member
    </span>`;
  }

  static async renderList(container, onNavigate) {
    const user = AuthManager.getUser();
    const isOwnerOrManager = AuthManager.isOwnerOrManager(user);

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">Households & Roommates</h1>
            <p class="text-xs text-slate-500 mt-0.5">Manage shared-living groups, roommate rosters, primary contacts, and property locations.</p>
          </div>
          ${
            isOwnerOrManager
              ? `<button id="btn-create-household" class="px-4 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center justify-center gap-2">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                  <span>Create Household</span>
                </button>`
              : ''
          }
        </div>

        <!-- Filters Bar -->
        <div class="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-xs flex flex-col md:flex-row gap-3 justify-between items-center">
          <div class="w-full md:w-80 relative">
            <input type="text" id="input-search-household" placeholder="Search household name, description..." value="${this.currentSearch}"
              class="w-full pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 placeholder-slate-400 text-xs focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            <svg class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
          </div>

          <div class="flex items-center gap-2 w-full md:w-auto">
            <select id="select-status-household" class="px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
              <option value="" ${this.currentStatus === '' ? 'selected' : ''}>All Statuses</option>
              <option value="ACTIVE" ${this.currentStatus === 'ACTIVE' ? 'selected' : ''}>Active</option>
              <option value="ARCHIVED" ${this.currentStatus === 'ARCHIVED' ? 'selected' : ''}>Archived</option>
            </select>

            <select id="select-property-household" class="px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500 min-w-[160px]">
              <option value="">All Properties</option>
            </select>
          </div>
        </div>

        <!-- Household Cards Grid -->
        <div id="households-grid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <div class="col-span-full py-12 text-center text-slate-400">Loading households...</div>
        </div>

        <!-- Pagination Footer -->
        <div id="households-pagination" class="flex items-center justify-between pt-4 border-t border-slate-200"></div>
      </div>
    `;

    this.bindListEvents(container, onNavigate);
    await this.loadPropertyFilter();
    await this.fetchAndRenderHouseholds(container, onNavigate);
  }

  static async loadPropertyFilter() {
    const select = document.querySelector('#select-property-household');
    if (!select) return;

    try {
      const res = await APIClient.get('/properties', { limit: 100 });
      const props = APIClient.extractItems(res);
      let html = '<option value="">All Properties</option>';
      props.forEach((p) => {
        html += `<option value="${p.id}" ${this.currentPropertyId === p.id ? 'selected' : ''}>${p.name}</option>`;
      });
      select.innerHTML = html;
    } catch (err) {
      console.warn('Failed to load property filter options', err);
    }
  }

  static bindListEvents(container, onNavigate) {
    const searchInput = container.querySelector('#input-search-household');
    const statusSelect = container.querySelector('#select-status-household');
    const propSelect = container.querySelector('#select-property-household');
    const createBtn = container.querySelector('#btn-create-household');

    let debounceTimer;
    if (searchInput) {
      searchInput.oninput = (e) => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
          this.currentSearch = e.target.value.trim();
          this.currentPage = 1;
          this.fetchAndRenderHouseholds(container, onNavigate);
        }, 300);
      };
    }

    if (statusSelect) {
      statusSelect.onchange = (e) => {
        this.currentStatus = e.target.value;
        this.currentPage = 1;
        this.fetchAndRenderHouseholds(container, onNavigate);
      };
    }

    if (propSelect) {
      propSelect.onchange = (e) => {
        this.currentPropertyId = e.target.value;
        this.currentPage = 1;
        this.fetchAndRenderHouseholds(container, onNavigate);
      };
    }

    if (createBtn) {
      createBtn.onclick = () => this.showCreateHouseholdModal(container, onNavigate);
    }
  }

  static async fetchAndRenderHouseholds(container, onNavigate) {
    const grid = container.querySelector('#households-grid');
    const pagination = container.querySelector('#households-pagination');
    if (!grid) return;

    try {
      const params = {
        page: this.currentPage,
        limit: this.limit,
      };
      if (this.currentSearch) params.search = this.currentSearch;
      if (this.currentStatus) params.status = this.currentStatus;
      if (this.currentPropertyId) params.property_id = this.currentPropertyId;

      const res = await APIClient.get('/households', params);
      const items = res.items || [];
      const total = res.total || 0;
      const pages = res.pages || 1;

      if (items.length === 0) {
        grid.innerHTML = `
          <div class="col-span-full bg-white p-12 rounded-3xl border border-slate-200/90 shadow-xs text-center space-y-3">
            <div class="w-12 h-12 rounded-2xl bg-brand-50 text-brand-700 flex items-center justify-center mx-auto text-xl font-bold">🏠</div>
            <h3 class="text-base font-bold text-slate-900">No Households Found</h3>
            <p class="text-xs text-slate-500 max-w-sm mx-auto">Create a household group to assign roommates and track shared living arrangements.</p>
          </div>
        `;
        pagination.innerHTML = '';
        return;
      }

      grid.innerHTML = items
        .map((h) => {
          const locParts = [h.property_name];
          if (h.building_name) locParts.push(h.building_name);
          if (h.unit_name) locParts.push(`Unit ${h.unit_name}`);
          if (h.room_number) locParts.push(`Room ${h.room_number}`);
          const locationStr = locParts.join(' → ');

          return `
            <div class="bg-white p-6 rounded-2xl border border-slate-200/90 hover:border-slate-300 shadow-xs hover:shadow-sm transition-all flex flex-col justify-between space-y-5 group">
              <div class="space-y-3">
                <div class="flex items-start justify-between gap-2">
                  <div>
                    <h3 class="text-base font-bold text-slate-900 group-hover:text-brand-700 transition-colors">${h.name}</h3>
                    <p class="text-[11px] text-slate-500 truncate mt-0.5">${h.description || 'Shared roommate household'}</p>
                  </div>
                  ${this.getStatusBadge(h.status)}
                </div>

                <!-- Location Badge -->
                <div class="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-700 flex items-center gap-2">
                  <svg class="w-4 h-4 text-brand-600 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                  <span class="truncate font-medium">${locationStr}</span>
                </div>
              </div>

              <!-- Stats & Primary Member Footer -->
              <div class="pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                <div>
                  <span class="text-[10px] text-slate-400 font-bold uppercase tracking-wider block">Members</span>
                  <span class="font-bold text-slate-800">${h.active_member_count} Active Member(s)</span>
                </div>
                <button data-view-household="${h.id}" class="px-3.5 py-1.5 bg-brand-50 hover:bg-brand-100 text-brand-700 rounded-xl border border-brand-200 transition-all font-semibold flex items-center gap-1 shadow-xs">
                  <span>Manage</span>
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
                </button>
              </div>
            </div>
          `;
        })
        .join('');

      // Pagination UI
      pagination.innerHTML = `
        <span class="text-xs text-slate-500 font-medium">Showing page ${this.currentPage} of ${pages} (${total} total)</span>
        <div class="flex items-center gap-2">
          <button id="btn-prev-page" ${this.currentPage <= 1 ? 'disabled' : ''} class="px-3 py-1.5 bg-white border border-slate-200 text-slate-700 rounded-lg text-xs font-semibold disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors shadow-xs">Previous</button>
          <button id="btn-next-page" ${this.currentPage >= pages ? 'disabled' : ''} class="px-3 py-1.5 bg-white border border-slate-200 text-slate-700 rounded-lg text-xs font-semibold disabled:opacity-50 disabled:cursor-not-allowed hover:bg-slate-50 transition-colors shadow-xs">Next</button>
        </div>
      `;

      pagination.querySelector('#btn-prev-page').onclick = () => {
        if (this.currentPage > 1) {
          this.currentPage--;
          this.fetchAndRenderHouseholds(container, onNavigate);
        }
      };

      pagination.querySelector('#btn-next-page').onclick = () => {
        if (this.currentPage < pages) {
          this.currentPage++;
          this.fetchAndRenderHouseholds(container, onNavigate);
        }
      };

      grid.querySelectorAll('[data-view-household]').forEach((btn) => {
        btn.onclick = () => this.renderDetail(container, btn.getAttribute('data-view-household'), () => this.renderList(container, onNavigate));
      });
    } catch (err) {
      grid.innerHTML = `<div class="col-span-full p-4 glass-panel rounded-2xl border border-rose-900/50 text-rose-400 text-xs text-center">Failed to load households: ${err.message}</div>`;
    }
  }

  // ==========================================
  // HOUSEHOLD DETAIL VIEW
  // ==========================================

  static async renderDetail(container, householdId, onBack) {
    const user = AuthManager.getUser();
    const isOwnerOrManager = AuthManager.isOwnerOrManager(user);

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Back Header -->
        <div class="flex items-center justify-between">
          <button id="btn-back-households" class="flex items-center gap-2 text-xs font-semibold text-slate-500 hover:text-slate-900 transition-colors">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18"/></svg>
            <span>Back to Households</span>
          </button>
          ${
            isOwnerOrManager
              ? `<div class="flex items-center gap-2">
                  <button id="btn-add-member" class="px-3.5 py-2 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center gap-1.5">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z"/></svg>
                    <span>Add Roommate</span>
                  </button>
                  <button id="btn-archive-household" class="px-3 py-2 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-xl transition-all font-semibold text-xs flex items-center gap-1.5">
                    <span>Archive Household</span>
                  </button>
                </div>`
              : ''
          }
        </div>

        <!-- Household Info Banner -->
        <div id="household-banner" class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
          <div class="py-6 text-center text-slate-400">Loading household details...</div>
        </div>

        <!-- Roommates Roster Table -->
        <div class="bg-white p-6 rounded-2xl border border-slate-200/90 shadow-xs space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-base font-bold text-slate-900">Roommates Roster</h2>
            <span class="text-xs text-slate-500 font-medium" id="members-count">Loading...</span>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead>
                <tr class="border-b border-slate-200 text-slate-500 font-bold uppercase tracking-wider text-[11px]">
                  <th class="py-3 px-3">Roommate Name</th>
                  <th class="py-3 px-3">Contact Email & Phone</th>
                  <th class="py-3 px-3">Role</th>
                  <th class="py-3 px-3">Status</th>
                  <th class="py-3 px-3">Joined Date</th>
                  <th class="py-3 px-3">Notes</th>
                  ${isOwnerOrManager ? `<th class="py-3 px-3 text-right">Actions</th>` : ''}
                </tr>
              </thead>
              <tbody id="members-table-body" class="divide-y divide-slate-100 text-slate-700">
                <tr><td colspan="7" class="py-8 text-center text-slate-400">Loading members...</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    container.querySelector('#btn-back-households').onclick = () => onBack();

    try {
      const h = await APIClient.get(`/households/${householdId}`);

      const banner = container.querySelector('#household-banner');
      const tbody = container.querySelector('#members-table-body');
      const countEl = container.querySelector('#members-count');

      const locParts = [h.property_name];
      if (h.building_name) locParts.push(h.building_name);
      if (h.unit_name) locParts.push(`Unit ${h.unit_name}`);
      if (h.room_number) locParts.push(`Room ${h.room_number}`);
      const locationStr = locParts.join(' → ');

      banner.innerHTML = `
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div class="space-y-1">
            <div class="flex items-center gap-3">
              <h1 class="text-xl font-bold text-slate-900">${h.name}</h1>
              ${this.getStatusBadge(h.status)}
            </div>
            <p class="text-xs text-slate-500">${h.description || 'No description provided.'}</p>
            <div class="text-xs text-brand-700 font-semibold pt-1 flex items-center gap-1.5">
              <svg class="w-4 h-4 text-brand-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
              <span>${locationStr}</span>
            </div>
          </div>
          <div class="flex items-center gap-4 bg-slate-50 p-4 rounded-xl border border-slate-200 text-center">
            <div>
              <span class="text-[10px] uppercase font-bold text-slate-500">Active Members</span>
              <div class="text-lg font-extrabold text-slate-900">${h.active_member_count}</div>
            </div>
            <div class="w-px h-8 bg-slate-200"></div>
            <div>
              <span class="text-[10px] uppercase font-bold text-slate-500">Primary Contact</span>
              <div class="text-xs font-bold text-amber-800 mt-0.5">${h.primary_member ? h.primary_member.tenant_name : 'Not Assigned'}</div>
            </div>
          </div>
        </div>
      `;

      const btnAddMember = container.querySelector('#btn-add-member');
      if (btnAddMember) {
        btnAddMember.onclick = () => this.showAddMemberModal(container, h, onBack);
      }

      const btnArchive = container.querySelector('#btn-archive-household');
      if (btnArchive) {
        btnArchive.onclick = () => this.confirmArchiveHousehold(container, h, onBack);
      }

      const members = h.members || [];
      countEl.textContent = `${members.length} record(s)`;

      if (members.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-500">No roommates added to this household yet.</td></tr>`;
        return;
      }

      tbody.innerHTML = members
        .map((m) => {
          const joinedStr = m.joined_at ? new Date(m.joined_at).toLocaleDateString() : 'N/A';
          const isEnded = m.status === 'ENDED';
          const canEnd = isOwnerOrManager && !isEnded && h.status === 'ACTIVE';
          const canMakePrimary = isOwnerOrManager && !isEnded && m.role !== 'PRIMARY' && h.status === 'ACTIVE';

          return `
            <tr class="hover:bg-slate-900/40 transition-colors">
              <td class="py-3 px-3 font-semibold text-slate-200">${m.tenant_name || 'Tenant #' + m.tenant_id}</td>
              <td class="py-3 px-3 text-slate-300">
                <div>${m.tenant_email || '—'}</div>
                <div class="text-[10px] text-slate-500">${m.tenant_phone || ''}</div>
              </td>
              <td class="py-3 px-3">${this.getRoleBadge(m.role)}</td>
              <td class="py-3 px-3">
                ${
                  isEnded
                    ? `<span class="px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-500/15 text-rose-400 border border-rose-500/30">Ended</span>`
                    : `<span class="px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">Active</span>`
                }
              </td>
              <td class="py-3 px-3 text-slate-400 font-mono">${joinedStr}${m.left_at ? ' (Left: ' + new Date(m.left_at).toLocaleDateString() + ')' : ''}</td>
              <td class="py-3 px-3 text-slate-400">${m.notes || '—'}</td>
              ${
                isOwnerOrManager
                  ? `<td class="py-3 px-3 text-right space-x-1">
                      ${
                        canMakePrimary
                          ? `<button data-make-primary="${m.id}" class="px-2 py-1 bg-amber-600/20 hover:bg-amber-600 text-amber-300 hover:text-white rounded-lg transition-colors font-semibold text-[11px]">Make Primary</button>`
                          : ''
                      }
                      ${
                        canEnd
                          ? `<button data-end-member="${m.id}" class="px-2 py-1 bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white rounded-lg transition-colors text-[11px]">End</button>`
                          : ''
                      }
                    </td>`
                  : ''
              }
            </tr>
          `;
        })
        .join('');

      tbody.querySelectorAll('[data-make-primary]').forEach((btn) => {
        btn.onclick = () => this.makePrimaryMember(container, householdId, btn.getAttribute('data-make-primary'), onBack);
      });

      tbody.querySelectorAll('[data-end-member]').forEach((btn) => {
        btn.onclick = () => this.confirmEndMembership(container, householdId, btn.getAttribute('data-end-member'), onBack);
      });
    } catch (err) {
      Toast.error(`Failed to load household details: ${err.message}`);
    }
  }

  // ==========================================
  // MODALS
  // ==========================================

  static async showCreateHouseholdModal(container, onNavigate) {
    try {
      const res = await APIClient.get('/properties', { limit: 100 });
      const props = APIClient.extractItems(res);

      if (props.length === 0) {
        Toast.warning('Please create a property before creating a household.');
        return;
      }

      const content = document.createElement('div');
      content.innerHTML = `
        <form id="form-create-household" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Household Name</label>
            <input type="text" name="name" required placeholder="Apartment A101 Roommates" class="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500" />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Description (Optional)</label>
            <input type="text" name="description" placeholder="Shared apartment household for 3 tenants" class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500" />
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Property</label>
            <select name="property_id" id="modal-prop-select" required class="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500">
              ${props.map((p) => `<option value="${p.id}">${p.name}</option>`).join('')}
            </select>
          </div>
        </form>
      `;

      Modal.open({
        title: 'Create Household Group',
        content,
        confirmText: 'Create Household',
        onConfirm: async () => {
          const form = content.querySelector('#form-create-household');
          const formData = new FormData(form);
          const payload = {
            name: formData.get('name'),
            description: formData.get('description') || null,
            property_id: formData.get('property_id'),
          };

          await APIClient.post('/households', payload);
          Toast.success('Household created successfully!');
          await this.fetchAndRenderHouseholds(container, onNavigate);
        },
      });
    } catch (err) {
      Toast.error(`Failed to prepare create modal: ${err.message}`);
    }
  }

  static async showAddMemberModal(container, household, onBack) {
    try {
      const res = await APIClient.get('/tenants', { limit: 100 });
      const tenants = APIClient.extractItems(res);

      if (tenants.length === 0) {
        Toast.warning('No tenant profiles found. Please create a tenant profile first.');
        return;
      }

      const content = document.createElement('div');
      content.innerHTML = `
        <form id="form-add-member" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Select Tenant</label>
            <select name="tenant_id" required class="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500">
              ${tenants.map((t) => `<option value="${t.id}">${t.first_name} ${t.last_name} (${t.email})</option>`).join('')}
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Membership Role</label>
            <select name="role" required class="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500">
              <option value="MEMBER">Normal Roommate / Member</option>
              <option value="PRIMARY">Primary Member (Main Contact)</option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-400 uppercase tracking-wider mb-1">Notes / Relationship (Optional)</label>
            <input type="text" name="notes" placeholder="Lease signatory, primary contact" class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-indigo-500" />
          </div>
        </form>
      `;

      Modal.open({
        title: `Add Roommate to ${household.name}`,
        content,
        confirmText: 'Add Roommate',
        onConfirm: async () => {
          const form = content.querySelector('#form-add-member');
          const formData = new FormData(form);
          const payload = {
            tenant_id: formData.get('tenant_id'),
            role: formData.get('role'),
            notes: formData.get('notes') || null,
          };

          await APIClient.post(`/households/${household.id}/members`, payload);
          Toast.success('Roommate added to household!');
          await this.renderDetail(container, household.id, onBack);
        },
      });
    } catch (err) {
      Toast.error(`Failed to prepare add member modal: ${err.message}`);
    }
  }

  static async makePrimaryMember(container, householdId, membershipId, onBack) {
    try {
      await APIClient.patch(`/households/${householdId}/members/${membershipId}`, {
        role: 'PRIMARY',
      });
      Toast.success('Primary member role transferred successfully!');
      await this.renderDetail(container, householdId, onBack);
    } catch (err) {
      Toast.error(`Failed to update primary role: ${err.message}`);
    }
  }

  static confirmEndMembership(container, householdId, membershipId, onBack) {
    Modal.confirm({
      title: 'End Household Membership',
      message: 'Are you sure you want to end this roommate\'s active membership? Their historical record will be preserved.',
      confirmText: 'End Membership',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.post(`/households/${householdId}/members/${membershipId}/end`);
        Toast.success('Roommate membership ended.');
        await this.renderDetail(container, householdId, onBack);
      },
    });
  }

  static confirmArchiveHousehold(container, household, onBack) {
    Modal.confirm({
      title: 'Archive Household Group',
      message: `Are you sure you want to archive "${household.name}"? This will end all active roommate memberships and mark the group as archived.`,
      confirmText: 'Archive Household',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.post(`/households/${household.id}/archive`);
        Toast.success('Household archived successfully!');
        await this.renderDetail(container, household.id, onBack);
      },
    });
  }
}
