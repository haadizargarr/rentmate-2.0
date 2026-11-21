/**
 * User Management & Account Invitations UI Module for RentMate.
 *
 * Clear user terminology (Phase 15.7):
 * - Navigation section: "User Management"
 * - Page heading: "Users"
 * - Individual records: "Users"
 * - Invitation action: "Invite User"
 * - Subtitle: "Manage the people who have access to your RentMate workspace."
 * - Simple search and filters for role, property, and account status.
 * - Clean, scannable table with Name, Email, Role, Assigned Property, Account Status, and simple actions:
 *   View Profile, Edit Access, Deactivate/Activate.
 * - Technical permissions hidden behind an optional collapsible "Advanced Access" section.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { RoleManagementUI } from '../roles/role_management.js';
import { Modal } from '../shared/modal.js';
import { Toast } from '../shared/toast.js';

export class UserManagementUI {
  static activeTab = 'users'; // 'users' | 'invitations'
  static filters = { search: '', role: '', property: '', status: '' };
  static usersCache = [];
  static invitationsCache = [];
  static propertiesCache = [];
  static rolesCache = [];

  static escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  static renderRoleBadges(roles = []) {
    if (!Array.isArray(roles) || roles.length === 0) {
      return '<span class="inline-flex items-center px-2 py-0.5 text-[11px] font-semibold rounded-full bg-slate-100 text-slate-700 border border-slate-200">User</span>';
    }
    const styles = {
      admin: 'bg-rose-50 text-rose-700 border-rose-200',
      property_owner: 'bg-emerald-50 text-emerald-800 border-emerald-200',
      senior_property_manager: 'bg-teal-50 text-teal-800 border-teal-200',
      property_manager: 'bg-amber-50 text-amber-800 border-amber-200',
      tenant: 'bg-sky-50 text-sky-700 border-sky-200',
      limited_tenant: 'bg-slate-100 text-slate-700 border-slate-200',
      roommate: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    };
    return roles
      .map((r) => {
        const name = (typeof r === 'string' ? r : r.name || '').toLowerCase();
        const label = AuthManager.formatRoleLabel(name);
        const cls = styles[name] || 'bg-slate-100 text-slate-700 border-slate-200';
        return `<span class="inline-flex items-center px-2.5 py-0.5 text-[11px] font-semibold rounded-full border ${cls}">${this.escapeHtml(label)}</span>`;
      })
      .join(' ');
  }

  static renderStatusBadge(isActive) {
    if (isActive) {
      return `<span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> Active
      </span>`;
    }
    return `<span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-semibold rounded-full bg-rose-50 text-rose-700 border border-rose-200">
      <span class="w-1.5 h-1.5 rounded-full bg-rose-500"></span> Inactive
    </span>`;
  }

  static renderInviteStatusBadge(status) {
    const map = {
      PENDING: 'bg-amber-50 text-amber-700 border-amber-200',
      ACCEPTED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      REVOKED: 'bg-rose-50 text-rose-700 border-rose-200',
      EXPIRED: 'bg-slate-100 text-slate-600 border-slate-200',
    };
    const cls = map[status] || map.EXPIRED;
    return `<span class="inline-flex items-center px-2.5 py-0.5 text-[11px] font-semibold rounded-full border ${cls}">${this.escapeHtml(status)}</span>`;
  }

  static getInitials(name) {
    if (!name) return 'U';
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  }

  static async renderDashboard(container) {
    const currentUser = AuthManager.getUser();
    const isOwnerOrAdmin = AuthManager.isOwnerOrAdmin(currentUser);
    const isManager = !isOwnerOrAdmin && AuthManager.hasRole('property_manager', currentUser);

    if (!isOwnerOrAdmin && !isManager) {
      container.innerHTML = `
        <div class="bg-white p-10 rounded-2xl border border-slate-200 shadow-sm text-center space-y-3 animate-fade-in" id="users-access-restricted">
          <div class="w-12 h-12 mx-auto rounded-2xl bg-rose-50 border border-rose-200 text-rose-600 flex items-center justify-center">
            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"/></svg>
          </div>
          <h2 class="text-lg font-bold text-slate-900">Access Restricted</h2>
          <p class="text-sm text-slate-500 max-w-md mx-auto">User management is available to Property Owners and authorized Property Managers.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in" id="user-management-root">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">${isOwnerOrAdmin ? 'Users' : 'Tenant Accounts & Invitations'}</h1>
            <p class="text-xs text-slate-500 mt-1">
              ${
                isOwnerOrAdmin
                  ? 'Manage the people who have access to your RentMate workspace.'
                  : 'Invite or manage tenant accounts for properties you manage.'
              }
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2.5">
            <button id="btn-create-user" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 font-semibold text-xs rounded-xl shadow-sm transition-all flex items-center gap-1.5">
              <svg class="w-4 h-4 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z"/></svg>
              <span>+ Create Direct Account</span>
            </button>
            <button id="btn-invite-user" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm shadow-emerald-600/20 transition-all flex items-center gap-2">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
              <span>+ Invite User</span>
            </button>
          </div>
        </div>

        <!-- KPI Summary Strip -->
        <div id="users-kpi-strip" class="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Total Users</p>
            <p id="kpi-users-total" class="text-2xl font-bold text-slate-900 mt-1">—</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Active Accounts</p>
            <p id="kpi-users-active" class="text-2xl font-bold text-emerald-600 mt-1">—</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Property Managers</p>
            <p id="kpi-users-managers" class="text-2xl font-bold text-amber-600 mt-1">—</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Pending Invitations</p>
            <p id="kpi-users-invites" class="text-2xl font-bold text-teal-600 mt-1">—</p>
          </div>
        </div>

        <!-- Tabs & Filters Bar -->
        <div class="bg-white p-3 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div class="flex items-center gap-1 bg-slate-100 p-1 rounded-xl self-start">
            <button id="tab-users-list" class="px-4 py-2 rounded-lg text-xs font-semibold transition-all ${this.activeTab === 'users' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}">
              Users Directory
            </button>
            <button id="tab-users-invites" class="px-4 py-2 rounded-lg text-xs font-semibold transition-all ${this.activeTab === 'invitations' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}">
              Pending Invitations
            </button>
          </div>

          <div id="users-filters-bar" class="flex flex-wrap items-center gap-2 ${this.activeTab === 'users' ? '' : 'hidden'}">
            <input type="text" id="input-search-users" value="${this.escapeHtml(this.filters.search)}" placeholder="Search users..."
              class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500 w-48 placeholder-slate-400" />

            ${
              isOwnerOrAdmin
                ? `<select id="select-filter-role" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-slate-700 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
                    <option value="">All Roles</option>
                    <option value="property_owner" ${this.filters.role === 'property_owner' ? 'selected' : ''}>Property Owner</option>
                    <option value="property_manager" ${this.filters.role === 'property_manager' ? 'selected' : ''}>Property Manager</option>
                    <option value="tenant" ${this.filters.role === 'tenant' ? 'selected' : ''}>Tenant</option>
                  </select>`
                : ''
            }

            <select id="select-filter-property" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-slate-700 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
              <option value="">All Properties</option>
              ${this.propertiesCache.map((p) => `<option value="${p.id}" ${this.filters.property === p.id ? 'selected' : ''}>${this.escapeHtml(p.name)}</option>`).join('')}
            </select>

            <select id="select-filter-status" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-slate-700 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
              <option value="">All Statuses</option>
              <option value="active" ${this.filters.status === 'active' ? 'selected' : ''}>Active</option>
              <option value="inactive" ${this.filters.status === 'inactive' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
        </div>

        <!-- Main Workspace Content -->
        <div id="user-management-content">
          <div class="py-12 text-center text-slate-400 text-xs">Loading team records...</div>
        </div>
      </div>
    `;

    this.bindEvents(container, isOwnerOrAdmin);
    await this.loadAllData(container, isOwnerOrAdmin);
  }

  static bindEvents(container, isOwnerOrAdmin) {
    container.querySelector('#btn-create-user')?.addEventListener('click', () => {
      this.openCreateUserModal(isOwnerOrAdmin, () => this.loadAllData(container, isOwnerOrAdmin));
    });

    container.querySelector('#btn-invite-user')?.addEventListener('click', () => {
      this.openInviteUserModal(isOwnerOrAdmin, () => this.loadAllData(container, isOwnerOrAdmin));
    });

    container.querySelector('#tab-users-list')?.addEventListener('click', () => {
      this.activeTab = 'users';
      this.updateTabStyles(container);
      this.renderActiveTab(container, isOwnerOrAdmin);
    });

    container.querySelector('#tab-users-invites')?.addEventListener('click', () => {
      this.activeTab = 'invitations';
      this.updateTabStyles(container);
      this.renderActiveTab(container, isOwnerOrAdmin);
    });

    let searchTimer;
    container.querySelector('#input-search-users')?.addEventListener('input', (e) => {
      clearTimeout(searchTimer);
      this.filters.search = e.target.value;
      searchTimer = setTimeout(() => this.loadAllData(container, isOwnerOrAdmin), 250);
    });

    container.querySelector('#select-filter-role')?.addEventListener('change', (e) => {
      this.filters.role = e.target.value;
      this.loadAllData(container, isOwnerOrAdmin);
    });

    container.querySelector('#select-filter-property')?.addEventListener('change', (e) => {
      this.filters.property = e.target.value;
      this.loadAllData(container, isOwnerOrAdmin);
    });

    container.querySelector('#select-filter-status')?.addEventListener('change', (e) => {
      this.filters.status = e.target.value;
      this.loadAllData(container, isOwnerOrAdmin);
    });
  }

  static updateTabStyles(container) {
    const usersBtn = container.querySelector('#tab-users-list');
    const invitesBtn = container.querySelector('#tab-users-invites');
    const filtersBar = container.querySelector('#users-filters-bar');
    if (usersBtn) {
      usersBtn.className = `px-4 py-2 rounded-lg text-xs font-semibold transition-all ${
        this.activeTab === 'users' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
      }`;
    }
    if (invitesBtn) {
      invitesBtn.className = `px-4 py-2 rounded-lg text-xs font-semibold transition-all ${
        this.activeTab === 'invitations' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
      }`;
    }
    if (filtersBar) {
      filtersBar.classList.toggle('hidden', this.activeTab !== 'users');
    }
  }

  static async loadAllData(container, isOwnerOrAdmin) {
    try {
      const userParams = { limit: 100 };
      if (this.filters.search) userParams.search = this.filters.search;
      if (this.filters.role) userParams.role = this.filters.role;
      if (this.filters.status === 'active') userParams.is_active = 'true';
      if (this.filters.status === 'inactive') userParams.is_active = 'false';

      const [usersResp, invitesResp, propsResp, rolesResp] = await Promise.all([
        APIClient.get('/users', userParams),
        APIClient.get('/users/invitations'),
        APIClient.get('/properties', { limit: 100 }).catch(() => ({ data: [] })),
        APIClient.get('/rbac/roles', { include_inactive: false }).catch(() => []),
      ]);

      let items = APIClient.extractItems(usersResp);

      // Client-side property filter if selected
      if (this.filters.property) {
        items = items.filter((u) => {
          const roleNames = (u.roles || []).map((r) => (typeof r === 'string' ? r : r.name));
          if (roleNames.includes('admin') || roleNames.includes('property_owner')) return true;
          return (u.assigned_properties || []).some((p) => p.id === this.filters.property);
        });
      }

      this.usersCache = items;
      this.invitationsCache = Array.isArray(invitesResp) ? invitesResp : APIClient.extractItems(invitesResp);
      this.propertiesCache = APIClient.extractItems(propsResp);
      this.rolesCache = Array.isArray(rolesResp) ? rolesResp : [];

      // Update property select options if newly loaded
      const propSelect = container.querySelector('#select-filter-property');
      if (propSelect && propSelect.options.length <= 1 && this.propertiesCache.length > 0) {
        const curVal = this.filters.property;
        propSelect.innerHTML = `<option value="">All Properties</option>${this.propertiesCache
          .map((p) => `<option value="${p.id}" ${curVal === p.id ? 'selected' : ''}>${this.escapeHtml(p.name)}</option>`)
          .join('')}`;
      }

      const totalEl = container.querySelector('#kpi-users-total');
      const activeEl = container.querySelector('#kpi-users-active');
      const managersEl = container.querySelector('#kpi-users-managers');
      const invitesEl = container.querySelector('#kpi-users-invites');

      if (totalEl) totalEl.textContent = String(this.usersCache.length);
      if (activeEl) activeEl.textContent = String(this.usersCache.filter((u) => u.is_active).length);
      if (managersEl) {
        managersEl.textContent = String(
          this.usersCache.filter((u) => (u.roles || []).some((r) => (r.name || r) === 'property_manager')).length
        );
      }
      if (invitesEl) {
        invitesEl.textContent = String(this.invitationsCache.filter((i) => i.status === 'PENDING').length);
      }

      this.renderActiveTab(container, isOwnerOrAdmin);
    } catch (err) {
      const slot = container.querySelector('#user-management-content');
      if (slot) {
        slot.innerHTML = `<div class="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">Failed to load users: ${this.escapeHtml(err.message)}</div>`;
      }
    }
  }

  static renderActiveTab(container, isOwnerOrAdmin) {
    const slot = container.querySelector('#user-management-content');
    if (!slot) return;

    if (this.activeTab === 'invitations') {
      this.renderInvitationsList(slot, container, isOwnerOrAdmin);
    } else {
      this.renderUsersTable(slot, container, isOwnerOrAdmin);
    }
  }

  static renderUsersTable(slot, container, isOwnerOrAdmin) {
    const currentUser = AuthManager.getUser();

    if (!this.usersCache.length) {
      slot.innerHTML = `
        <div class="bg-white p-10 rounded-2xl border border-slate-200/80 shadow-sm text-center space-y-2">
          <p class="text-sm font-semibold text-slate-800">No users match your filter</p>
          <p class="text-xs text-slate-500">Click "+ Invite User" to add a new manager or tenant.</p>
        </div>
      `;
      return;
    }

    slot.innerHTML = `
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-50/80 border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px] font-semibold">
              <tr>
                <th class="py-3.5 px-4">User</th>
                <th class="py-3.5 px-4">Role</th>
                <th class="py-3.5 px-4">Assigned Property</th>
                <th class="py-3.5 px-4">Status</th>
                <th class="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${this.usersCache
                .map((u) => {
                  const isSelf = currentUser && u.id === currentUser.id;
                  const roleNames = (u.roles || []).map((r) => (typeof r === 'string' ? r : r.name));
                  const isAdminOrOwnerRow = roleNames.includes('admin') || roleNames.includes('property_owner');
                  const initials = this.getInitials(u.full_name);

                  let propsHtml;
                  if (isAdminOrOwnerRow) {
                    propsHtml = '<span class="inline-flex items-center px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-medium">All Properties</span>';
                  } else if (u.assigned_properties && u.assigned_properties.length > 0) {
                    propsHtml = u.assigned_properties
                      .map(
                        (p) =>
                          `<span class="inline-block px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 text-slate-700 text-[11px] mr-1 mb-0.5">${this.escapeHtml(p.name)}</span>`
                      )
                      .join('');
                  } else {
                    propsHtml = '<span class="text-slate-400 font-normal">None Assigned</span>';
                  }

                  return `
                    <tr class="hover:bg-slate-50/60 transition-colors" data-user-row="${u.id}">
                      <td class="py-3.5 px-4">
                        <div class="flex items-center gap-3">
                          <div class="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 text-slate-700 font-bold text-xs flex items-center justify-center shrink-0">
                            ${initials}
                          </div>
                          <div>
                            <div class="font-semibold text-slate-900 flex items-center gap-1.5">
                              <span>${this.escapeHtml(u.full_name)}</span>
                              ${isSelf ? '<span class="text-[10px] text-emerald-600 font-semibold bg-emerald-50 px-1.5 py-0.2 rounded border border-emerald-200">You</span>' : ''}
                            </div>
                            <div class="text-slate-500 text-[11px]">${this.escapeHtml(u.email)}</div>
                            ${u.phone ? `<div class="text-slate-400 text-[10px]">${this.escapeHtml(u.phone)}</div>` : ''}
                          </div>
                        </div>
                      </td>
                      <td class="py-3.5 px-4">${this.renderRoleBadges(u.roles)}</td>
                      <td class="py-3.5 px-4">${propsHtml}</td>
                      <td class="py-3.5 px-4">${this.renderStatusBadge(u.is_active)}</td>
                      <td class="py-3.5 px-4 text-right">
                        <div class="inline-flex flex-wrap items-center justify-end gap-1.5">
                          <button class="btn-view-profile px-2.5 py-1 rounded-lg bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 font-semibold text-[11px] shadow-sm transition-colors" data-user-id="${u.id}">
                            View Profile
                          </button>
                          ${
                            isOwnerOrAdmin
                              ? `<button class="btn-user-access btn-edit-access px-2.5 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 font-semibold text-[11px] transition-colors" data-user-id="${u.id}">
                                  Edit Access
                                </button>`
                              : ''
                          }
                          ${
                            !isSelf && isOwnerOrAdmin && !isAdminOrOwnerRow
                              ? `<button class="btn-toggle-active px-2.5 py-1 rounded-lg ${
                                  u.is_active
                                    ? 'bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200'
                                    : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200'
                                } font-semibold text-[11px] transition-colors" data-user-id="${u.id}" data-next-active="${!u.is_active}">
                                  ${u.is_active ? 'Deactivate' : 'Activate'}
                                </button>`
                              : ''
                          }
                        </div>
                      </td>
                    </tr>
                  `;
                })
                .join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    slot.querySelectorAll('.btn-view-profile').forEach((btn) => {
      btn.addEventListener('click', () => {
        const user = this.usersCache.find((x) => x.id === btn.dataset.userId);
        if (user) {
          this.openViewProfileModal(user, isOwnerOrAdmin, () => this.loadAllData(container, isOwnerOrAdmin));
        }
      });
    });

    slot.querySelectorAll('.btn-user-access, .btn-edit-access').forEach((btn) => {
      btn.addEventListener('click', () => {
        const user = this.usersCache.find((x) => x.id === btn.dataset.userId);
        if (user) {
          this.openEditAccessModal(user, isOwnerOrAdmin, () => this.loadAllData(container, isOwnerOrAdmin));
        }
      });
    });

    slot.querySelectorAll('.btn-toggle-active').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const userId = btn.dataset.userId;
        const nextActive = btn.dataset.nextActive === 'true';
        try {
          await APIClient.patch(`/users/${userId}`, { is_active: nextActive });
          Toast.success(nextActive ? 'Account activated.' : 'Account deactivated.');
          await this.loadAllData(container, isOwnerOrAdmin);
        } catch (err) {
          Toast.error(err.message || 'Could not update account status.');
        }
      });
    });
  }

  static renderInvitationsList(slot, container, isOwnerOrAdmin) {
    if (!this.invitationsCache.length) {
      slot.innerHTML = `
        <div class="bg-white p-10 rounded-2xl border border-slate-200/80 shadow-sm text-center space-y-2">
          <p class="text-sm font-semibold text-slate-800">No invitations sent yet</p>
          <p class="text-xs text-slate-500">Click "+ Invite User" to send a secure onboarding invitation link.</p>
        </div>
      `;
      return;
    }

    slot.innerHTML = `
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-50/80 border-b border-slate-200 text-slate-500 uppercase tracking-wider text-[11px] font-semibold">
              <tr>
                <th class="py-3.5 px-4">Invitee</th>
                <th class="py-3.5 px-4">Role</th>
                <th class="py-3.5 px-4">Assigned Property</th>
                <th class="py-3.5 px-4">Status</th>
                <th class="py-3.5 px-4">Expires</th>
                <th class="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              ${this.invitationsCache
                .map((inv) => {
                  const expText = inv.expires_at ? new Date(inv.expires_at).toLocaleDateString() : '—';
                  return `
                    <tr class="hover:bg-slate-50/60 transition-colors">
                      <td class="py-3.5 px-4">
                        <div class="font-semibold text-slate-900">${this.escapeHtml(inv.full_name)}</div>
                        <div class="text-slate-500 text-[11px]">${this.escapeHtml(inv.email)}</div>
                      </td>
                      <td class="py-3.5 px-4">${this.renderRoleBadges([inv.role_name])}</td>
                      <td class="py-3.5 px-4 text-slate-700">${inv.property_name ? this.escapeHtml(inv.property_name) : '<span class="text-slate-400">—</span>'}</td>
                      <td class="py-3.5 px-4">${this.renderInviteStatusBadge(inv.status)}</td>
                      <td class="py-3.5 px-4 text-slate-500">${expText}</td>
                      <td class="py-3.5 px-4 text-right">
                        ${
                          inv.status === 'PENDING'
                            ? `<button class="btn-revoke-invite px-2.5 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-semibold text-[11px] transition-colors" data-invite-id="${inv.id}">Revoke</button>`
                            : '<span class="text-slate-400">—</span>'
                        }
                      </td>
                    </tr>
                  `;
                })
                .join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;

    slot.querySelectorAll('.btn-revoke-invite').forEach((btn) => {
      btn.addEventListener('click', async () => {
        try {
          await APIClient.delete(`/users/invitations/${btn.dataset.inviteId}`);
          Toast.success('Invitation revoked.');
          await this.loadAllData(container, isOwnerOrAdmin);
        } catch (err) {
          Toast.error(err.message || 'Could not revoke invitation.');
        }
      });
    });
  }

  // ---------------------------------------------------------------------------
  // 1. Guided 4-Step Invitation Experience
  // ---------------------------------------------------------------------------

  static openInviteUserModal(isOwnerOrAdmin, onSuccess, prefill = {}) {
    let currentStep = 1;
    const totalSteps = 4;

    const roleDefinitions = [
      {
        id: 'property_manager',
        title: 'Property Manager',
        badge: 'Management',
        desc: 'Handles day-to-day property operations, tenants, occupancy and maintenance within assigned properties.',
        ownerOnly: true,
      },
      {
        id: 'tenant',
        title: 'Tenant',
        badge: 'Resident',
        desc: 'Accesses personal tenancy information, rent charges, payments and relevant property services.',
        ownerOnly: false,
      },
    ];

    const availableRoles = isOwnerOrAdmin ? roleDefinitions : roleDefinitions.filter((r) => !r.ownerOnly);

    // Initial state
    const state = {
      full_name: prefill.full_name || '',
      email: prefill.email || '',
      phone: prefill.phone || '',
      role: prefill.role || (isOwnerOrAdmin ? 'property_manager' : 'tenant'),
      property_id: prefill.property_id || '',
      tenant_id: prefill.tenant_id || '',
      expires_in_days: 7,
    };

    const renderWizard = () => {
      const stepIndicator = `
        <div class="mb-5 pb-4 border-b border-slate-100 flex items-center justify-between">
          <div class="flex items-center gap-2">
            ${[1, 2, 3, 4]
              .map((step) => {
                const isCurrent = step === currentStep;
                const isDone = step < currentStep;
                return `
                  <div class="flex items-center gap-1.5">
                    <div class="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                      isCurrent
                        ? 'bg-emerald-600 text-white shadow-sm'
                        : isDone
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-slate-100 text-slate-400'
                    }">
                      ${isDone ? '✓' : step}
                    </div>
                    <span class="text-xs font-medium ${isCurrent ? 'text-slate-900 font-semibold' : 'text-slate-400'} hidden sm:inline">
                      ${step === 1 ? 'Details' : step === 2 ? 'Role' : step === 3 ? 'Property' : 'Review'}
                    </span>
                    ${step < totalSteps ? '<span class="text-slate-300 text-xs mx-1">›</span>' : ''}
                  </div>
                `;
              })
              .join('')}
          </div>
          <span class="text-xs text-slate-400">Step ${currentStep} of ${totalSteps}</span>
        </div>
      `;

      let stepBody = '';

      if (currentStep === 1) {
        stepBody = `
          <div class="space-y-4 animate-fade-in">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Full Name *</label>
              <input type="text" id="wizard-name" value="${this.escapeHtml(state.full_name)}" required placeholder="e.g. Priya Sharma"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Email Address *</label>
              <input type="email" id="wizard-email" value="${this.escapeHtml(state.email)}" required placeholder="user@example.com"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
              <p class="text-[11px] text-slate-400 mt-1">An invitation link will be generated for this email to set up their password securely.</p>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Phone Number (Optional)</label>
              <input type="tel" id="wizard-phone" value="${this.escapeHtml(state.phone)}" placeholder="+91-9876543210"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
          </div>
        `;
      } else if (currentStep === 2) {
        stepBody = `
          <div class="space-y-3 animate-fade-in">
            <p class="text-xs text-slate-600 mb-2">Choose what level of access this person needs:</p>
            ${availableRoles
              .map((r) => {
                const isSelected = state.role === r.id;
                return `
                  <label class="flex items-start gap-3 p-3.5 rounded-xl border cursor-pointer transition-all ${
                    isSelected
                      ? 'border-emerald-500 bg-emerald-50/40 shadow-sm'
                      : 'border-slate-200 bg-white hover:border-slate-300'
                  }">
                    <input type="radio" name="wizard-role" value="${r.id}" ${isSelected ? 'checked' : ''} class="mt-1 text-emerald-600 focus:ring-emerald-500" />
                    <div class="min-w-0 flex-1">
                      <div class="flex items-center justify-between">
                        <span class="font-bold text-slate-900 text-xs">${r.title}</span>
                        <span class="text-[10px] font-semibold px-2 py-0.5 rounded-full ${isSelected ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'}">${r.badge}</span>
                      </div>
                      <p class="text-[11px] text-slate-500 mt-1 leading-relaxed">${r.desc}</p>
                    </div>
                  </label>
                `;
              })
              .join('')}
          </div>
        `;
      } else if (currentStep === 3) {
        const propOptions = this.propertiesCache
          .map(
            (p) => `
            <label class="flex items-center justify-between p-3 rounded-xl border cursor-pointer transition-all ${
              state.property_id === p.id
                ? 'border-emerald-500 bg-emerald-50/40 shadow-sm'
                : 'border-slate-200 bg-white hover:border-slate-300'
            }">
              <div class="flex items-center gap-2.5">
                <input type="radio" name="wizard-property" value="${p.id}" ${state.property_id === p.id ? 'checked' : ''} class="text-emerald-600 focus:ring-emerald-500" />
                <span class="text-xs font-semibold text-slate-900">${this.escapeHtml(p.name)}</span>
              </div>
              <span class="text-[11px] text-slate-500">${this.escapeHtml(p.city || '')}</span>
            </label>
          `
          )
          .join('');

        stepBody = `
          <div class="space-y-3 animate-fade-in">
            <p class="text-xs text-slate-600">Select which property this user should be connected to:</p>
            <div class="space-y-2 max-h-56 overflow-y-auto">
              <label class="flex items-center justify-between p-3 rounded-xl border cursor-pointer transition-all ${
                !state.property_id
                  ? 'border-emerald-500 bg-emerald-50/40 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }">
                <div class="flex items-center gap-2.5">
                  <input type="radio" name="wizard-property" value="" ${!state.property_id ? 'checked' : ''} class="text-emerald-600 focus:ring-emerald-500" />
                  <span class="text-xs font-semibold text-slate-900">None / General Workspace</span>
                </div>
                <span class="text-[11px] text-slate-400">Unrestricted</span>
              </label>
              ${propOptions || '<p class="text-xs text-slate-400 p-2">No properties created yet.</p>'}
            </div>
            <div class="pt-2">
              <label class="block text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-1">Invitation Link Valid For</label>
              <select id="wizard-expiry" class="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-xs">
                <option value="3" ${state.expires_in_days === 3 ? 'selected' : ''}>3 Days</option>
                <option value="7" ${state.expires_in_days === 7 ? 'selected' : ''}>7 Days (Recommended)</option>
                <option value="14" ${state.expires_in_days === 14 ? 'selected' : ''}>14 Days</option>
                <option value="30" ${state.expires_in_days === 30 ? 'selected' : ''}>30 Days</option>
              </select>
            </div>
          </div>
        `;
      } else if (currentStep === 4) {
        const propName = this.propertiesCache.find((p) => p.id === state.property_id)?.name || 'General Workspace (None)';
        const roleLabel = AuthManager.formatRoleLabel(state.role);

        stepBody = `
          <div class="space-y-4 animate-fade-in">
            <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <h3 class="text-xs font-bold uppercase tracking-wider text-slate-500">Invitation Summary</h3>
              <div class="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <span class="text-slate-400 block text-[11px]">Name:</span>
                  <span class="font-bold text-slate-900">${this.escapeHtml(state.full_name)}</span>
                </div>
                <div>
                  <span class="text-slate-400 block text-[11px]">Email:</span>
                  <span class="font-bold text-slate-900">${this.escapeHtml(state.email)}</span>
                </div>
                <div>
                  <span class="text-slate-400 block text-[11px]">Role:</span>
                  <span class="font-bold text-emerald-700">${this.escapeHtml(roleLabel)}</span>
                </div>
                <div>
                  <span class="text-slate-400 block text-[11px]">Property:</span>
                  <span class="font-bold text-slate-900">${this.escapeHtml(propName)}</span>
                </div>
              </div>
              <div class="pt-2 border-t border-slate-200 text-[11px] text-slate-500">
                A single-use link valid for <strong>${state.expires_in_days} days</strong> will be generated. The invitee will set their own password upon clicking.
              </div>
            </div>
          </div>
        `;
      }

      const footerButtons = `
        <div class="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between">
          <div>
            ${
              currentStep > 1
                ? `<button type="button" id="wizard-btn-prev" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 text-xs font-semibold rounded-xl transition-all shadow-sm">‹ Back</button>`
                : ''
            }
          </div>
          <div class="flex items-center gap-2">
            <button type="button" id="wizard-btn-cancel" class="px-3.5 py-2 text-slate-500 hover:text-slate-700 text-xs font-semibold">Cancel</button>
            ${
              currentStep < totalSteps
                ? `<button type="button" id="wizard-btn-next" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-sm shadow-emerald-600/20 transition-all">Next Step ›</button>`
                : `<button type="button" id="wizard-btn-submit" class="px-5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-sm shadow-emerald-600/20 transition-all">Send Invitation</button>`
            }
          </div>
        </div>
      `;

      return stepIndicator + stepBody + footerButtons;
    };

    Modal.open({
      title: isOwnerOrAdmin ? 'Invite User' : 'Invite Tenant',
      cancelText: '',
      confirmText: '',
      content: `<div id="wizard-container">${renderWizard()}</div>`,
    });

    const bindWizardEvents = () => {
      const containerEl = document.querySelector('#wizard-container');
      if (!containerEl) return;

      containerEl.querySelector('#wizard-btn-cancel')?.addEventListener('click', () => Modal.close());

      containerEl.querySelector('#wizard-btn-prev')?.addEventListener('click', () => {
        if (currentStep > 1) {
          currentStep--;
          containerEl.innerHTML = renderWizard();
          bindWizardEvents();
        }
      });

      containerEl.querySelector('#wizard-btn-next')?.addEventListener('click', () => {
        // Validate Step 1
        if (currentStep === 1) {
          const nameInput = containerEl.querySelector('#wizard-name');
          const emailInput = containerEl.querySelector('#wizard-email');
          const phoneInput = containerEl.querySelector('#wizard-phone');

          if (!nameInput?.value.trim()) {
            Toast.error('Please enter the person\'s name.');
            nameInput?.focus();
            return;
          }
          if (!emailInput?.value.trim() || !emailInput.checkValidity()) {
            Toast.error('Please enter a valid email address.');
            emailInput?.focus();
            return;
          }
          state.full_name = nameInput.value.trim();
          state.email = emailInput.value.trim();
          state.phone = phoneInput ? phoneInput.value.trim() : '';
        } else if (currentStep === 2) {
          const selectedRole = containerEl.querySelector('input[name="wizard-role"]:checked');
          if (selectedRole) {
            state.role = selectedRole.value;
          }
        } else if (currentStep === 3) {
          const selectedProp = containerEl.querySelector('input[name="wizard-property"]:checked');
          state.property_id = selectedProp ? selectedProp.value : '';
          const expirySelect = containerEl.querySelector('#wizard-expiry');
          if (expirySelect) {
            state.expires_in_days = parseInt(expirySelect.value, 10);
          }
        }

        currentStep++;
        containerEl.innerHTML = renderWizard();
        bindWizardEvents();
      });

      containerEl.querySelector('#wizard-btn-submit')?.addEventListener('click', async () => {
        try {
          const payload = {
            full_name: state.full_name,
            email: state.email,
            phone: state.phone || null,
            role: state.role,
            property_id: state.property_id || null,
            tenant_id: state.tenant_id || null,
            expires_in_days: state.expires_in_days,
          };
          const resp = await APIClient.post('/users/invitations', payload);
          Modal.close();
          Toast.success(`Invitation created for ${payload.email}!`);
          if (onSuccess) await onSuccess();

          // Display shareable link modal
          setTimeout(() => this.showInviteLinkModal(resp), 120);
        } catch (err) {
          Toast.error(err.message || 'Could not send invitation.');
        }
      });
    };

    bindWizardEvents();
  }

  static showInviteLinkModal(resp) {
    const fullUrl = `${window.location.origin}${resp.invite_url}`;
    Modal.open({
      title: 'Invitation Link Ready',
      cancelText: 'Done',
      content: `
        <div class="space-y-4" id="invite-link-result">
          <div class="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
            Invitation created for <strong>${this.escapeHtml(resp.invitation?.email || '')}</strong>
            (${this.escapeHtml(AuthManager.formatRoleLabel(resp.invitation?.role_name || ''))}).
            This link is single-use and expires on ${new Date(resp.invitation?.expires_at).toLocaleDateString()}.
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-wider text-slate-600 mb-1">Onboarding Link</label>
            <div class="flex items-center gap-2">
              <input type="text" id="input-generated-invite-url" readonly value="${this.escapeHtml(fullUrl)}"
                class="flex-1 px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-emerald-700 font-mono text-xs" />
              <button type="button" id="btn-copy-invite-url" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-sm transition-all">Copy Link</button>
            </div>
          </div>

          <div>
            <label class="block text-[11px] font-semibold uppercase tracking-wider text-slate-600 mb-1">Invitation Code / Token</label>
            <div class="flex items-center gap-2">
              <input type="text" id="input-generated-invite-token" readonly value="${this.escapeHtml(resp.invite_token)}"
                class="flex-1 px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-800 font-mono text-xs" />
              <button type="button" id="btn-copy-invite-token" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 shadow-sm transition-all">Copy</button>
            </div>
          </div>
        </div>
      `,
    });

    document.querySelector('#btn-copy-invite-url')?.addEventListener('click', () => {
      navigator.clipboard?.writeText(fullUrl).then(() => Toast.success('Invitation link copied!'));
    });
    document.querySelector('#btn-copy-invite-token')?.addEventListener('click', () => {
      navigator.clipboard?.writeText(resp.invite_token).then(() => Toast.success('Invitation token copied!'));
    });
  }

  // ---------------------------------------------------------------------------
  // 2. View Profile & User Details Modal
  // ---------------------------------------------------------------------------

  static openViewProfileModal(user, isOwnerOrAdmin, onSuccess) {
    const initials = this.getInitials(user.full_name);
    const roleNames = (user.roles || []).map((r) => (typeof r === 'string' ? r : r.name));
    const isAdminOrOwner = roleNames.includes('admin') || roleNames.includes('property_owner');

    const propsHtml = isAdminOrOwner
      ? '<span class="inline-flex items-center px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-semibold">Unrestricted Access (All Properties)</span>'
      : user.assigned_properties && user.assigned_properties.length > 0
      ? user.assigned_properties
          .map(
            (p) =>
              `<span class="inline-block px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 text-slate-800 text-xs mr-1 mb-1 font-medium">${this.escapeHtml(p.name)}</span>`
          )
          .join('')
      : '<span class="text-slate-400 text-xs">No specific property assigned.</span>';

    Modal.open({
      title: 'User Profile',
      cancelText: 'Close',
      content: `
        <div class="space-y-5" id="user-profile-modal-root">
          <!-- Member Header -->
          <div class="flex items-center gap-3.5 p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div class="w-12 h-12 rounded-full bg-emerald-600 text-white font-bold text-base flex items-center justify-center shadow-sm">
              ${initials}
            </div>
            <div class="min-w-0 flex-1">
              <h2 class="text-base font-bold text-slate-900 leading-tight">${this.escapeHtml(user.full_name)}</h2>
              <p class="text-xs text-slate-500">${this.escapeHtml(user.email)}</p>
              <div class="flex flex-wrap items-center gap-1.5 mt-2">
                ${this.renderRoleBadges(user.roles)}
                ${this.renderStatusBadge(user.is_active)}
              </div>
            </div>
          </div>

          <!-- Contact & Information -->
          <div class="grid grid-cols-2 gap-3 text-xs">
            <div class="p-3 rounded-xl bg-white border border-slate-200 shadow-xs">
              <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-0.5">Phone</span>
              <span class="font-medium text-slate-800">${this.escapeHtml(user.phone || '—')}</span>
            </div>
            <div class="p-3 rounded-xl bg-white border border-slate-200 shadow-xs">
              <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 block mb-0.5">Account Status</span>
              <span class="font-medium ${user.is_active ? 'text-emerald-700' : 'text-rose-700'}">${user.is_active ? 'Active' : 'Deactivated'}</span>
            </div>
          </div>

          <!-- Assigned Properties -->
          <div>
            <h3 class="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Assigned Properties</h3>
            <div class="p-3 rounded-xl bg-white border border-slate-200 shadow-xs">${propsHtml}</div>
          </div>

          <!-- Actions -->
          ${
            isOwnerOrAdmin
              ? `<div class="pt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100">
                  <button type="button" id="btn-modal-edit-access" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold shadow-sm transition-all">
                    Edit Role & Property Access
                  </button>
                  <button type="button" id="btn-modal-advanced-access" class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200/70 text-slate-700 text-xs font-semibold transition-all">
                    Advanced Access Overrides...
                  </button>
                </div>`
              : ''
          }
        </div>
      `,
    });

    document.querySelector('#btn-modal-edit-access')?.addEventListener('click', () => {
      Modal.close();
      this.openEditAccessModal(user, isOwnerOrAdmin, onSuccess);
    });

    document.querySelector('#btn-modal-advanced-access')?.addEventListener('click', () => {
      Modal.close();
      RoleManagementUI.openUserAccessModal(user.id, onSuccess);
    });
  }

  // ---------------------------------------------------------------------------
  // 3. Edit Access Modal (Role & Property Assignment)
  // ---------------------------------------------------------------------------

  static openEditAccessModal(user, isOwnerOrAdmin, onSuccess) {
    const primaryRole = AuthManager.getPrimaryRole(user);
    const assignedIds = new Set((user.assigned_properties || []).map((p) => p.id));

    const propertyChecks = this.propertiesCache
      .map(
        (p) => `
        <label class="flex items-center justify-between p-2.5 rounded-xl border cursor-pointer hover:bg-slate-50 transition-colors ${
          assignedIds.has(p.id) ? 'border-emerald-500 bg-emerald-50/20' : 'border-slate-200'
        }">
          <div class="flex items-center gap-2">
            <input type="checkbox" name="edit_property_ids" value="${p.id}" ${assignedIds.has(p.id) ? 'checked' : ''}
              class="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500" />
            <span class="text-xs font-medium text-slate-900">${this.escapeHtml(p.name)}</span>
          </div>
          <span class="text-[11px] text-slate-400">${this.escapeHtml(p.city || '')}</span>
        </label>
      `
      )
      .join('');

    Modal.open({
      title: `Edit Access — ${this.escapeHtml(user.full_name)}`,
      confirmText: 'Save Access',
      content: `
        <form id="form-edit-access" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Assigned Role</label>
            <select name="role" class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-slate-900 text-xs focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
              <option value="property_manager" ${primaryRole === 'property_manager' ? 'selected' : ''}>Property Manager (Daily Operations)</option>
              <option value="tenant" ${primaryRole === 'tenant' ? 'selected' : ''}>Tenant (Resident Access)</option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Assigned Properties</label>
            <p class="text-[11px] text-slate-400 mb-2">Select which properties this user is authorized to manage or view:</p>
            <div class="space-y-1.5 max-h-52 overflow-y-auto p-1">
              ${propertyChecks || '<p class="text-xs text-slate-400">No properties available.</p>'}
            </div>
          </div>
        </form>
      `,
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-access');
        const formData = new FormData(form);
        const newRole = formData.get('role');
        const newPropertyIds = formData.getAll('edit_property_ids').filter(Boolean);

        await Promise.all([
          APIClient.patch(`/users/${user.id}`, { role: newRole }),
          APIClient.put(`/users/${user.id}/properties`, { property_ids: newPropertyIds }),
        ]);

        Toast.success(`Access updated for ${user.full_name}.`);
        if (onSuccess) await onSuccess();
      },
    });
  }

  // ---------------------------------------------------------------------------
  // 4. Create Direct Account Modal (Secondary)
  // ---------------------------------------------------------------------------

  static openCreateUserModal(isOwnerOrAdmin, onSuccess) {
    const propertyOptions = this.propertiesCache
      .map(
        (p) => `
          <label class="flex items-center gap-2 text-xs text-slate-700 cursor-pointer py-1">
            <input type="checkbox" name="property_ids" value="${p.id}" class="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500" />
            <span>${this.escapeHtml(p.name)}</span>
          </label>
        `
      )
      .join('');

    const dynamicRoles = (this.rolesCache || []).filter((r) => {
      if (!r.is_active) return false;
      if (isOwnerOrAdmin) return r.name !== 'admin' && !r.is_protected;
      return r.can_be_delegated && r.category === 'TENANT';
    });

    const roleOptionsHtml =
      dynamicRoles.length > 0
        ? dynamicRoles
            .map(
              (r) =>
                `<option value="${this.escapeHtml(r.name)}" ${
                  (!isOwnerOrAdmin && r.name === 'tenant') || (isOwnerOrAdmin && r.name === 'property_manager')
                    ? 'selected'
                    : ''
                }>${this.escapeHtml(r.display_name || AuthManager.formatRoleLabel(r.name))}</option>`
            )
            .join('')
        : `${isOwnerOrAdmin ? '<option value="property_manager">Property Manager</option>' : ''}<option value="tenant" ${!isOwnerOrAdmin ? 'selected' : ''}>Tenant</option>`;

    Modal.open({
      title: isOwnerOrAdmin ? 'Create Account Directly' : 'Create Tenant Account',
      confirmText: 'Create Account',
      content: `
        <form id="form-create-user" class="space-y-4">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Full Name *</label>
              <input type="text" name="full_name" required placeholder="e.g. Priya Sharma"
                class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Role *</label>
              <select name="role" class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
                ${roleOptionsHtml}
              </select>
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Email Address *</label>
              <input type="email" name="email" required placeholder="user@example.com"
                class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Phone</label>
              <input type="tel" name="phone" placeholder="+91-9876543210"
                class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
          </div>

          <div>
            <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Initial Password *</label>
            <input type="password" name="password" required minlength="8" placeholder="Min 8 chars (A-Z, a-z, 0-9)"
              class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            <p class="text-[11px] text-slate-400 mt-1">Must include uppercase, lowercase, and a number.</p>
          </div>

          ${
            propertyOptions
              ? `<div>
                  <label class="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1">Assign Properties (Optional)</label>
                  <div class="max-h-32 overflow-y-auto p-2.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                    ${propertyOptions}
                  </div>
                </div>`
              : ''
          }
        </form>
      `,
      onConfirm: async () => {
        const form = document.querySelector('#form-create-user');
        if (!form.checkValidity()) {
          form.reportValidity();
          throw new Error('Please complete all required fields.');
        }
        const formData = new FormData(form);
        const propertyIds = formData.getAll('property_ids').filter(Boolean);
        const payload = {
          full_name: (formData.get('full_name') || '').trim(),
          email: (formData.get('email') || '').trim(),
          phone: (formData.get('phone') || '').trim() || null,
          role: formData.get('role'),
          password: formData.get('password'),
          property_ids: propertyIds,
        };
        await APIClient.post('/users', payload);
        Toast.success(`Account created for ${payload.email}!`);
        if (onSuccess) await onSuccess();
      },
    });
  }
}

export default UserManagementUI;
