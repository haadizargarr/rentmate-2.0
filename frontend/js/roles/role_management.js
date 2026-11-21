/**
 * Roles & Access (Role Management, Progressive Disclosure Permissions,
 * Simplified Overrides, Delegation Policy & Access Activity UI).
 *
 * Phase 15.6 Simplified UX:
 * - Clear primary heading: "Roles & Access"
 * - Clear explanation: "Control what different people can see and do in your RentMate workspace."
 * - Attractive role cards with clear capability summaries and member counts.
 * - Progressive disclosure: 12 collapsible categories with search and simple CRUD terminology.
 * - Simple 3-state overrides: "Inherit from Role", "Allow", "Restrict".
 * - Understandable manager delegation policy.
 * - "Access Activity" with human-readable event descriptions.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { Modal } from '../shared/modal.js';
import { Toast } from '../shared/toast.js';

export class RoleManagementUI {
  static activeTab = 'roles'; // 'roles' | 'matrix' | 'delegation' | 'audit'
  static rolesCache = [];
  static permissionGroupsCache = [];
  static delegationCache = [];
  static auditCache = [];
  static selectedRoleId = null;
  static selectedRoleDetail = null;
  static matrixSearch = '';
  static matrixCategoryFilter = '';
  static auditActionFilter = '';
  static managerTenantsCache = [];
  static selectedManagerTenantId = null;
  static selectedManagerTenantAccess = null;
  static delegatableRolesCache = [];

  // Map 29 backend modules into the 12 user-friendly categories requested in Phase 15.6
  static CATEGORY_MAPPING = {
    'properties': 'Properties',
    'buildings': 'Properties',
    'units': 'Units and Rooms',
    'rooms': 'Units and Rooms',
    'beds': 'Units and Rooms',
    'tenants': 'Tenants',
    'tenancies': 'Tenants',
    'rent_charges': 'Rent and Payments',
    'payments': 'Rent and Payments',
    'deposits': 'Deposits',
    'shared_expenses': 'Expenses and Settlements',
    'settlements': 'Expenses and Settlements',
    'maintenance': 'Maintenance',
    'documents': 'Documents',
    'households': 'Households and Roommates',
    'roommate_preferences': 'Households and Roommates',
    'ai_roommates': 'Households and Roommates',
    'analytics': 'Analytics and Reports',
    'reports': 'Analytics and Reports',
    'ai_listing': 'Analytics and Reports',
    'ai_finance': 'Analytics and Reports',
    'ai_support': 'Analytics and Reports',
    'users': 'User Management',
    'roles': 'Settings and Administration',
    'permissions': 'Settings and Administration',
    'delegation': 'Settings and Administration',
    'audit_logs': 'Settings and Administration',
    'system_settings': 'Settings and Administration',
    'dashboard': 'Settings and Administration',
    'notifications': 'Settings and Administration',
  };

  static CATEGORY_ORDER = [
    'Properties',
    'Units and Rooms',
    'Tenants',
    'Rent and Payments',
    'Deposits',
    'Expenses and Settlements',
    'Maintenance',
    'Documents',
    'Households and Roommates',
    'Analytics and Reports',
    'User Management',
    'Settings and Administration',
  ];

  static ROLE_DESCRIPTIONS = {
    admin: 'System administrator with unrestricted operational authority across all platform resources.',
    property_owner: 'Full control over the workspace, properties, users and financial operations.',
    senior_property_manager: 'Manages assigned properties and supervises property management operations within delegated access.',
    property_manager: 'Handles day-to-day property operations, tenants, occupancy and maintenance within assigned permissions.',
    tenant: 'Accesses personal tenancy information, rent charges, payments and relevant property services.',
    limited_tenant: 'Restricted resident access: view lease information, rent charges and payment status.',
    roommate: 'Accesses permitted household and shared-expense functionality.',
  };

  static ROLE_CAPABILITIES = {
    admin: [
      'Unrestricted platform-wide control',
      'Manage all properties, users and roles',
      'Full financial and reporting authority',
      'Access audit logs and security settings',
    ],
    property_owner: [
      'Full property, unit and bed configuration',
      'Complete financial, billing and deposit authority',
      'User accounts and role permissions management',
      'Executive reports and compliance records',
    ],
    senior_property_manager: [
      'Supervise assigned properties & hierarchy',
      'Oversee tenant tenancies & onboarding',
      'Approve maintenance work orders & costs',
      'Monitor rent charges & view receipts',
    ],
    property_manager: [
      'Manage assigned properties, units & beds',
      'Tenant onboarding and lease tracking',
      'Maintenance request triage & work orders',
      'View rent charges & collection status',
    ],
    tenant: [
      'View personal lease & rent charges',
      'Submit rent payments & upload receipts',
      'Create and track maintenance requests',
      'Participate in shared household expenses',
    ],
    limited_tenant: [
      'View personal lease and tenancy terms',
      'View assigned rent charges and balance',
      'View payment history and receipts',
    ],
    roommate: [
      'View household roommate roster',
      'Log shared household expenses',
      'Calculate & settle expense balances',
      'Living habits compatibility matching',
    ],
  };

  static escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  static renderCategoryBadge(category) {
    const map = {
      SYSTEM: 'bg-rose-50 text-rose-700 border-rose-200',
      MANAGEMENT: 'bg-amber-50 text-amber-800 border-amber-200',
      TENANT: 'bg-teal-50 text-teal-700 border-teal-200',
      CUSTOM: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    };
    const cls = map[category] || 'bg-slate-100 text-slate-700 border-slate-200';
    return `<span class="inline-flex items-center px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full border ${cls}">${this.escapeHtml(category)}</span>`;
  }

  static renderSourceBadge(source) {
    if (!source || source === 'NONE') {
      return '<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-slate-100 text-slate-600 border border-slate-200">Not Granted</span>';
    }
    if (source === 'PROTECTED_SYSTEM') {
      return '<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-rose-50 text-rose-700 border border-rose-200">Protected System</span>';
    }
    if (source === 'OVERRIDE_ALLOW') {
      return '<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">Override: Allow</span>';
    }
    if (source === 'OVERRIDE_DENY') {
      return '<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-rose-50 text-rose-700 border border-rose-200">Override: Deny</span>';
    }
    if (source.startsWith('ROLE:')) {
      const roleLabel = source.slice(5);
      return `<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">Role: ${this.escapeHtml(roleLabel)}</span>`;
    }
    return `<span class="px-2 py-0.5 text-[10px] font-semibold rounded-full bg-slate-100 text-slate-700 border border-slate-200">${this.escapeHtml(source)}</span>`;
  }

  static renderAuditActionBadge(action) {
    if (action === 'UNAUTHORIZED_ESCALATION_ATTEMPT') {
      return `<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-rose-500/20 text-rose-700 border border-rose-300">Unauthorized Attempt</span>`;
    }
    if (action.includes('DELETED') || action.includes('DENY') || action.includes('RESTRICT')) {
      return `<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-rose-50 text-rose-700 border border-rose-200">${this.escapeHtml(this.humanizeAction(action))}</span>`;
    }
    if (action.includes('RESET') || action.includes('DELEGATION')) {
      return `<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-amber-50 text-amber-700 border border-amber-200">${this.escapeHtml(this.humanizeAction(action))}</span>`;
    }
    return `<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">${this.escapeHtml(this.humanizeAction(action))}</span>`;
  }

  static humanizeAction(action) {
    const map = {
      ROLE_CREATED: 'Role Created',
      ROLE_UPDATED: 'Role Updated',
      ROLE_ACTIVATED: 'Role Activated',
      ROLE_DEACTIVATED: 'Role Deactivated',
      ROLE_DUPLICATED: 'Role Cloned',
      ROLE_DELETED: 'Role Deleted',
      ROLE_PERMISSIONS_UPDATED: 'Role Permissions Updated',
      USER_ROLE_ASSIGNED: 'User Role Assigned',
      USER_ROLES_UPDATED: 'User Roles Updated',
      USER_PROPERTIES_UPDATED: 'Property Scope Updated',
      USER_PROPERTY_ACCESS_UPDATED: 'Property Scope Updated',
      USER_OVERRIDE_SET: 'Permission Override Adjusted',
      USER_OVERRIDES_RESET: 'User Overrides Restored to Default',
      OVERRIDE_ALLOW: 'Permission Granted',
      OVERRIDE_DENY: 'Permission Restricted',
      OVERRIDES_RESET: 'Permissions Restored to Role',
      DELEGATION_POLICY_UPDATED: 'Delegation Policy Changed',
      UNAUTHORIZED_ESCALATION_ATTEMPT: 'Unauthorized Escalation Blocked',
    };
    return map[action] || action.replace(/_/g, ' ');
  }

  static formatDateTime(iso) {
    if (!iso) return '—';
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  }

  // ---------------------------------------------------------------------------
  // Owner Full Roles & Access Dashboard
  // ---------------------------------------------------------------------------

  static async renderDashboard(container, initialTab = 'roles') {
    const user = AuthManager.getUser();
    const canViewRoles = AuthManager.isOwnerOrAdmin(user) || AuthManager.hasPermission('roles.view', user);
    if (!canViewRoles) {
      container.innerHTML = `
        <div class="bg-white p-10 rounded-2xl border border-slate-200 shadow-sm text-center space-y-3 animate-fade-in" id="rbac-access-restricted">
          <div class="w-12 h-12 mx-auto rounded-2xl bg-rose-50 border border-rose-200 text-rose-600 flex items-center justify-center">
            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"/></svg>
          </div>
          <h2 class="text-lg font-bold text-slate-900">Access Restricted</h2>
          <p class="text-sm text-slate-500 max-w-md mx-auto">Roles and access control settings are restricted to Property Owners and Administrators.</p>
        </div>
      `;
      return;
    }

    this.activeTab = initialTab || 'roles';

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in" id="role-management-root">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Roles & Access</h1>
            <p class="text-xs text-slate-500 mt-1">
              Control what different people can see and do in your RentMate workspace.
            </p>
          </div>
          <div class="flex items-center gap-2.5">
            <button id="btn-rbac-refresh" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 font-semibold text-xs rounded-xl shadow-sm transition-all">
              Refresh
            </button>
            <button id="btn-create-custom-role" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm shadow-emerald-600/20 transition-all flex items-center gap-2">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
              <span>+ Create Custom Role</span>
            </button>
          </div>
        </div>

        <!-- KPI Strip -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-4" id="rbac-kpi-strip">
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Configured Roles</p>
            <p id="kpi-rbac-total-roles" class="text-2xl font-bold text-slate-900 mt-1">—</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Custom Roles</p>
            <p id="kpi-rbac-custom-roles" class="text-2xl font-bold text-emerald-600 mt-1">—</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Permission Categories</p>
            <p id="kpi-rbac-modules" class="text-2xl font-bold text-teal-600 mt-1">12</p>
          </div>
          <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Access Activity</p>
            <p id="kpi-rbac-audits" class="text-2xl font-bold text-amber-600 mt-1">—</p>
          </div>
        </div>

        <!-- Tabs Bar -->
        <div class="bg-slate-100 p-1.5 rounded-2xl flex flex-wrap items-center gap-1.5">
          <button id="tab-rbac-roles" data-tab="roles" class="rbac-tab-btn px-4 py-2 rounded-xl text-xs font-semibold transition-all">
            Roles Overview
          </button>
          <button id="tab-rbac-matrix" data-tab="matrix" class="rbac-tab-btn px-4 py-2 rounded-xl text-xs font-semibold transition-all">
            Advanced Permissions
          </button>
          <button id="tab-rbac-delegation" data-tab="delegation" class="rbac-tab-btn px-4 py-2 rounded-xl text-xs font-semibold transition-all">
            Manager Delegation
          </button>
          <button id="tab-rbac-audit" data-tab="audit" class="rbac-tab-btn px-4 py-2 rounded-xl text-xs font-semibold transition-all">
            Access Activity
          </button>
        </div>

        <!-- Tab Workspace -->
        <div id="rbac-tab-content">
          <div class="py-12 text-center text-slate-400 text-xs">Loading roles and access configuration...</div>
        </div>
      </div>
    `;

    this.bindDashboardShellEvents(container);
    this.updateTabStyles(container);
    await this.loadOwnerData(container);
  }

  static bindDashboardShellEvents(container) {
    container.querySelectorAll('.rbac-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.activeTab = btn.dataset.tab;
        this.updateTabStyles(container);
        this.renderActiveOwnerTab(container);
      });
    });

    container.querySelector('#btn-create-custom-role')?.addEventListener('click', () => {
      this.openCreateRoleModal(container);
    });

    container.querySelector('#btn-rbac-refresh')?.addEventListener('click', async () => {
      await this.loadOwnerData(container);
      Toast.info('Roles and access configuration refreshed.');
    });
  }

  static updateTabStyles(container) {
    container.querySelectorAll('.rbac-tab-btn').forEach((btn) => {
      const isActive = btn.dataset.tab === this.activeTab;
      btn.className = `rbac-tab-btn px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
        isActive
          ? 'bg-emerald-600 text-white shadow-sm'
          : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/60'
      }`;
    });
  }

  static async loadOwnerData(container) {
    try {
      const [roles, groups, delegation, audits] = await Promise.all([
        APIClient.get('/rbac/roles', { include_inactive: true }),
        APIClient.get('/rbac/permissions'),
        APIClient.get('/rbac/delegation-policy'),
        APIClient.get('/rbac/audit-logs', { limit: 100 }),
      ]);

      this.rolesCache = Array.isArray(roles) ? roles : [];
      this.permissionGroupsCache = Array.isArray(groups) ? groups : [];
      this.delegationCache = Array.isArray(delegation) ? delegation : [];
      this.auditCache = Array.isArray(audits?.data) ? audits.data : [];

      if (!this.selectedRoleId && this.rolesCache.length > 0) {
        const preferred =
          this.rolesCache.find((r) => r.name === 'property_manager') || this.rolesCache[0];
        this.selectedRoleId = preferred.id;
      }

      const customCount = this.rolesCache.filter((r) => !r.is_system).length;
      const setEl = (sel, val) => {
        const el = container.querySelector(sel);
        if (el) el.textContent = String(val);
      };
      setEl('#kpi-rbac-total-roles', this.rolesCache.length);
      setEl('#kpi-rbac-custom-roles', customCount);
      setEl('#kpi-rbac-modules', '12');
      setEl('#kpi-rbac-audits', audits?.total ?? this.auditCache.length);

      await this.renderActiveOwnerTab(container);
    } catch (err) {
      Toast.error(err.message || 'Failed to load roles and access data.');
      const slot = container.querySelector('#rbac-tab-content');
      if (slot) {
        slot.innerHTML = `<div class="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">${this.escapeHtml(err.message || 'Error loading access control data.')}</div>`;
      }
    }
  }

  static async renderActiveOwnerTab(container) {
    const slot = container.querySelector('#rbac-tab-content');
    if (!slot) return;

    if (this.activeTab === 'roles') {
      this.renderRolesOverviewTab(slot, container);
    } else if (this.activeTab === 'matrix') {
      await this.renderPermissionMatrixTab(slot, container);
    } else if (this.activeTab === 'delegation') {
      this.renderDelegationPolicyTab(slot, container);
    } else if (this.activeTab === 'audit') {
      this.renderAuditLogsTab(slot, container);
    }
  }

  // ---------------------------------------------------------------------------
  // Tab 1: Roles Overview (Attractive Role Cards)
  // ---------------------------------------------------------------------------

  static renderRolesOverviewTab(slot, rootContainer) {
    if (!this.rolesCache.length) {
      slot.innerHTML = `<div class="bg-white p-8 rounded-2xl border border-slate-200/80 shadow-sm text-center text-slate-500 text-xs">No roles configured.</div>`;
      return;
    }

    const cardsHtml = this.rolesCache
      .map((r) => {
        const roleKey = r.name.toLowerCase();
        const friendlyDesc = this.ROLE_DESCRIPTIONS[roleKey] || r.description || 'Custom workspace role with specific configured permissions.';
        const capabilities = this.ROLE_CAPABILITIES[roleKey] || [
          `${r.permissions_count} individual access permissions granted`,
          r.can_be_delegated ? 'Can be delegated by Property Managers' : 'Restricted to direct Owner assignment',
          r.is_active ? 'Active role available across workspace' : 'Deactivated role',
        ];

        const statusBadge = r.is_protected
          ? '<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-rose-50 text-rose-700 border border-rose-200">Protected System</span>'
          : r.is_active
            ? '<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">Active</span>'
            : '<span class="px-2 py-0.5 text-[10px] font-bold rounded-full bg-slate-100 text-slate-500 border border-slate-200">Inactive</span>';

        return `
          <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm hover:shadow-md hover:border-slate-300 transition-all flex flex-col justify-between p-5" data-role-row="${this.escapeHtml(r.name)}">
            <div>
              <!-- Card Header -->
              <div class="flex items-start justify-between gap-2 mb-2">
                <div>
                  <h3 class="text-sm font-bold text-slate-900 leading-snug">${this.escapeHtml(r.display_name || r.name)}</h3>
                  <div class="flex items-center gap-1.5 mt-1">
                    ${this.renderCategoryBadge(r.category)}
                    ${statusBadge}
                  </div>
                </div>
                <div class="text-right shrink-0">
                  <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl bg-slate-50 border border-slate-200 text-slate-700 text-xs font-semibold">
                    <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
                    <span>${r.assigned_users_count} ${r.assigned_users_count === 1 ? 'member' : 'members'}</span>
                  </span>
                </div>
              </div>

              <!-- Friendly Description -->
              <p class="text-xs text-slate-500 mt-2 mb-4 leading-relaxed">${this.escapeHtml(friendlyDesc)}</p>

              <!-- Main Capabilities -->
              <div class="space-y-1.5 pt-3 border-t border-slate-100">
                <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">Key Capabilities</span>
                ${capabilities
                  .map(
                    (cap) => `
                    <div class="flex items-start gap-2 text-xs text-slate-700">
                      <span class="text-emerald-500 font-bold shrink-0 mt-0.5">✓</span>
                      <span class="leading-tight">${this.escapeHtml(cap)}</span>
                    </div>
                  `
                  )
                  .join('')}
              </div>
            </div>

            <!-- Card Actions -->
            <div class="mt-5 pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
              <button class="btn-role-matrix px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 transition-colors flex items-center gap-1.5" data-role-id="${r.id}">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                <span>Permissions (${r.permissions_count})</span>
              </button>

              <div class="flex items-center gap-1.5">
                ${
                  !r.is_protected
                    ? `<button class="btn-role-edit p-1.5 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors" data-role-id="${r.id}" title="Edit Name & Description">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
                      </button>`
                    : ''
                }
                <button class="btn-role-duplicate p-1.5 rounded-lg text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-colors" data-role-id="${r.id}" title="Duplicate as Template">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                </button>
                ${
                  !r.is_system
                    ? `<button class="btn-role-delete p-1.5 rounded-lg text-rose-500 hover:text-rose-700 hover:bg-rose-50 transition-colors ${
                        r.assigned_users_count > 0 ? 'opacity-40 cursor-not-allowed' : ''
                      }" data-role-id="${r.id}" title="${
                        r.assigned_users_count > 0 ? 'Reassign users before deleting' : 'Delete role'
                      }">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                      </button>`
                    : ''
                }
              </div>
            </div>
          </div>
        `;
      })
      .join('');

    slot.innerHTML = `
      <div class="space-y-4" id="rbac-roles-table-panel">
        <div class="flex items-center justify-between">
          <p class="text-xs text-slate-500">Click <strong>Permissions</strong> on any role to view or adjust its specific capabilities.</p>
          <span class="text-xs text-slate-400">${this.rolesCache.length} roles active</span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          ${cardsHtml}
        </div>
      </div>
    `;

    slot.querySelectorAll('.btn-role-matrix').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.selectedRoleId = btn.dataset.roleId;
        this.activeTab = 'matrix';
        this.updateTabStyles(rootContainer);
        this.renderActiveOwnerTab(rootContainer);
      });
    });

    slot.querySelectorAll('.btn-role-edit').forEach((btn) => {
      btn.addEventListener('click', () => {
        const role = this.rolesCache.find((r) => r.id === btn.dataset.roleId);
        if (role) this.openEditRoleModal(role, rootContainer);
      });
    });

    slot.querySelectorAll('.btn-role-duplicate').forEach((btn) => {
      btn.addEventListener('click', () => {
        const role = this.rolesCache.find((r) => r.id === btn.dataset.roleId);
        if (role) this.openDuplicateRoleModal(role, rootContainer);
      });
    });

    slot.querySelectorAll('.btn-role-delete').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const roleId = btn.dataset.roleId;
        const role = this.rolesCache.find((r) => r.id === roleId);
        if (role && role.assigned_users_count > 0) {
          Toast.error('Please reassign all users before deleting this role.');
          return;
        }
        try {
          await APIClient.delete(`/rbac/roles/${roleId}`);
          Toast.success('Custom role deleted.');
          if (this.selectedRoleId === roleId) this.selectedRoleId = null;
          await this.loadOwnerData(rootContainer);
        } catch (err) {
          Toast.error(err.message || 'Cannot delete role.');
        }
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Tab 2: Advanced Permissions (12 Collapsible Categories)
  // ---------------------------------------------------------------------------

  static async renderPermissionMatrixTab(slot, rootContainer) {
    if (!this.rolesCache.length) {
      slot.innerHTML = `<div class="p-8 text-center text-slate-500 text-xs">No roles available.</div>`;
      return;
    }

    if (!this.selectedRoleId) {
      this.selectedRoleId = this.rolesCache[0].id;
    }

    slot.innerHTML = `<div class="py-10 text-center text-slate-400 text-xs">Loading role permissions...</div>`;

    try {
      this.selectedRoleDetail = await APIClient.get(`/rbac/roles/${this.selectedRoleId}`);
    } catch (err) {
      slot.innerHTML = `<div class="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">${this.escapeHtml(err.message || 'Could not load role details.')}</div>`;
      return;
    }

    const detail = this.selectedRoleDetail;
    const checkedSet = new Set(detail.permission_codes || []);
    const isReadOnly = detail.name === 'admin';

    const roleOptions = this.rolesCache
      .map(
        (r) =>
          `<option value="${r.id}" ${r.id === detail.id ? 'selected' : ''}>${this.escapeHtml(r.display_name || r.name)} (${r.permissions_count} perms, ${r.assigned_users_count} users)</option>`
      )
      .join('');

    // Group the raw permissions from permissionGroupsCache into the 12 friendly categories
    const categoryMap = new Map();
    this.CATEGORY_ORDER.forEach((cat) => categoryMap.set(cat, []));

    (this.permissionGroupsCache || []).forEach((grp) => {
      const catName = this.CATEGORY_MAPPING[grp.module] || 'Settings and Administration';
      if (!categoryMap.has(catName)) {
        categoryMap.set(catName, []);
      }
      categoryMap.get(catName).push(...(grp.permissions || []));
    });

    slot.innerHTML = `
      <div class="space-y-4" id="rbac-permission-matrix-panel">
        <!-- Matrix Controls Bar -->
        <div class="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-sm space-y-3">
          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div class="flex flex-wrap items-center gap-3">
              <div>
                <label class="block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1">Editing Role</label>
                <select id="select-matrix-role" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500 min-w-[240px]">
                  ${roleOptions}
                </select>
              </div>
              <div>
                <label class="block text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1">Search Permissions</label>
                <input type="text" id="input-matrix-search" value="${this.escapeHtml(this.matrixSearch)}" placeholder="Search e.g. payments, edit..."
                  class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500 w-52 placeholder-slate-400" />
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-2 self-end">
              <input type="text" id="input-matrix-reason" placeholder="Audit note (optional)..."
                class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500 w-48 placeholder-slate-400" ${isReadOnly ? 'disabled' : ''} />
              <button id="btn-save-role-permissions" ${isReadOnly ? 'disabled' : ''}
                class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white font-semibold text-xs rounded-xl shadow-sm shadow-emerald-600/20 transition-all">
                Save Role Permissions (<span id="matrix-selected-count">${checkedSet.size}</span>)
              </button>
            </div>
          </div>

          <!-- Dynamic Propagation Banner -->
          ${
            isReadOnly
              ? `<div class="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                  <strong>Protected System Role:</strong> Superadmin retains unrestricted platform-wide permissions and cannot be reduced.
                </div>`
              : `<div class="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex flex-wrap items-center justify-between gap-2">
                  <span><strong>Automatic Propagation:</strong> Saving permissions for <strong>${this.escapeHtml(detail.display_name || detail.name)}</strong> immediately updates access for all <strong>${detail.assigned_users_count}</strong> assigned user(s).</span>
                  <span class="text-[11px] text-emerald-700 font-medium">${detail.assigned_users_count} user(s) currently assigned</span>
                </div>`
          }
        </div>

        <!-- 12 Collapsible Categories Section -->
        <div id="rbac-categories-accordion" class="space-y-3"></div>
      </div>
    `;

    const renderAccordion = () => {
      const accordionEl = slot.querySelector('#rbac-categories-accordion');
      if (!accordionEl) return;
      const q = (this.matrixSearch || '').trim().toLowerCase();

      const html = this.CATEGORY_ORDER.map((catName) => {
        const allPerms = categoryMap.get(catName) || [];
        const matchingPerms = allPerms.filter(
          (p) =>
            !q ||
            p.code.toLowerCase().includes(q) ||
            p.label.toLowerCase().includes(q) ||
            (p.description || '').toLowerCase().includes(q)
        );

        if (!matchingPerms.length) return '';

        const enabledInCat = allPerms.filter((p) => checkedSet.has(p.code)).length;

        const itemsHtml = matchingPerms
          .map((p) => {
            const isChecked = checkedSet.has(p.code);
            return `
              <label class="flex items-start gap-2.5 p-2.5 rounded-xl hover:bg-slate-50 cursor-pointer transition-colors border border-transparent hover:border-slate-200">
                <input type="checkbox" class="rbac-perm-checkbox mt-0.5 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                  data-perm-code="${this.escapeHtml(p.code)}" ${isChecked ? 'checked' : ''} ${isReadOnly ? 'disabled' : ''} />
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <span class="text-xs font-semibold text-slate-900">${this.escapeHtml(p.label)}</span>
                    <code class="text-[10px] px-1.5 py-0.2 rounded bg-slate-100 text-slate-500 font-mono">${this.escapeHtml(p.code)}</code>
                    ${p.is_protected ? '<span class="text-[9px] font-bold uppercase px-1.5 py-0.2 rounded bg-rose-50 text-rose-700 border border-rose-200">Protected</span>' : ''}
                    ${p.is_tenant_applicable ? '<span class="text-[9px] font-bold uppercase px-1.5 py-0.2 rounded bg-teal-50 text-teal-700 border border-teal-200">Resident Portal</span>' : ''}
                  </div>
                  ${p.description ? `<p class="text-[11px] text-slate-500 mt-0.5 leading-relaxed">${this.escapeHtml(p.description)}</p>` : ''}
                </div>
              </label>
            `;
          })
          .join('');

        return `
          <details class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden group" open data-category="${this.escapeHtml(catName)}">
            <summary class="px-5 py-3.5 bg-slate-50/80 hover:bg-slate-100/60 cursor-pointer flex items-center justify-between gap-3 border-b border-slate-100 select-none transition-colors">
              <div class="flex items-center gap-2.5">
                <span class="text-slate-400 group-open:rotate-90 transition-transform text-xs">▶</span>
                <span class="text-xs font-bold text-slate-900">${this.escapeHtml(catName)}</span>
              </div>
              <div class="flex items-center gap-2">
                <span class="text-[11px] font-semibold px-2 py-0.5 rounded-full ${enabledInCat > 0 ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-500'}">
                  ${enabledInCat} of ${allPerms.length} enabled
                </span>
                ${
                  !isReadOnly
                    ? `<div class="flex items-center gap-1 ml-2">
                        <button type="button" class="btn-cat-enable-all px-2 py-0.5 text-[10px] font-semibold rounded bg-white hover:bg-slate-50 text-emerald-700 border border-slate-200 shadow-xs" data-category="${this.escapeHtml(catName)}">Enable All</button>
                        <button type="button" class="btn-cat-clear-all px-2 py-0.5 text-[10px] font-semibold rounded bg-white hover:bg-slate-50 text-slate-500 border border-slate-200 shadow-xs" data-category="${this.escapeHtml(catName)}">Clear</button>
                      </div>`
                    : ''
                }
              </div>
            </summary>
            <div class="p-3 grid grid-cols-1 md:grid-cols-2 gap-1">${itemsHtml}</div>
          </details>
        `;
      }).filter(Boolean).join('');

      accordionEl.innerHTML = html || `<div class="p-8 text-center text-slate-500 text-xs">No permissions match your search query.</div>`;

      const updateCount = () => {
        const countEl = slot.querySelector('#matrix-selected-count');
        if (countEl) countEl.textContent = String(checkedSet.size);
      };

      accordionEl.querySelectorAll('.rbac-perm-checkbox').forEach((cb) => {
        cb.addEventListener('change', () => {
          if (cb.checked) checkedSet.add(cb.dataset.permCode);
          else checkedSet.delete(cb.dataset.permCode);
          updateCount();
        });
      });

      accordionEl.querySelectorAll('.btn-cat-enable-all').forEach((btn) => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          const perms = categoryMap.get(btn.dataset.category) || [];
          perms.forEach((p) => checkedSet.add(p.code));
          updateCount();
          renderAccordion();
        });
      });

      accordionEl.querySelectorAll('.btn-cat-clear-all').forEach((btn) => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          const perms = categoryMap.get(btn.dataset.category) || [];
          perms.forEach((p) => checkedSet.delete(p.code));
          updateCount();
          renderAccordion();
        });
      });
    };

    renderAccordion();

    slot.querySelector('#select-matrix-role')?.addEventListener('change', async (e) => {
      this.selectedRoleId = e.target.value;
      await this.renderPermissionMatrixTab(slot, rootContainer);
    });

    slot.querySelector('#input-matrix-search')?.addEventListener('input', (e) => {
      this.matrixSearch = e.target.value;
      renderAccordion();
    });

    slot.querySelector('#btn-save-role-permissions')?.addEventListener('click', async () => {
      const reason = slot.querySelector('#input-matrix-reason')?.value?.trim() || 'Updated via Roles & Access screen';
      try {
        await APIClient.put(`/rbac/roles/${detail.id}/permissions`, {
          permission_codes: Array.from(checkedSet),
          reason,
        });
        Toast.success(`Permissions saved for ${detail.display_name || detail.name}. Changes active immediately.`);
        await AuthManager.refreshPermissions();
        await this.loadOwnerData(rootContainer);
      } catch (err) {
        Toast.error(err.message || 'Could not update role permissions.');
      }
    });
  }

  // ---------------------------------------------------------------------------
  // Tab 3: Simplified Property Manager Delegation Policy
  // ---------------------------------------------------------------------------

  static renderDelegationPolicyTab(slot, rootContainer) {
    const items = this.delegationCache || [];
    const policyMap = new Map(items.map((i) => [i.code, i.can_manager_manage]));

    const delegatableItems = items.filter((i) => !i.is_protected);
    const lockedItems = items.filter((i) => i.is_protected);

    const delegatableRows = delegatableItems
      .map((item) => {
        const canManage = !!policyMap.get(item.code);
        return `
          <tr class="border-t border-slate-100 hover:bg-slate-50/60 transition-colors">
            <td class="px-4 py-3">
              <div class="text-xs font-semibold text-slate-900">${this.escapeHtml(item.label)}</div>
              <div class="text-[11px] text-slate-500">${this.escapeHtml(item.description || '')}</div>
            </td>
            <td class="px-4 py-3">
              <span class="text-xs text-slate-600 capitalize">${this.escapeHtml(item.module.replace(/_/g, ' '))}</span>
            </td>
            <td class="px-4 py-3 text-right">
              <label class="inline-flex items-center gap-2 cursor-pointer select-none">
                <input type="checkbox" class="delegation-toggle rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                  data-perm-code="${this.escapeHtml(item.code)}" ${canManage ? 'checked' : ''} />
                <span class="text-xs font-semibold ${canManage ? 'text-emerald-700' : 'text-slate-400'}">
                  ${canManage ? 'Manager May Adjust' : 'Owner Only'}
                </span>
              </label>
            </td>
          </tr>
        `;
      })
      .join('');

    const lockedCards = lockedItems
      .map(
        (i) => `
        <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs flex items-center justify-between gap-2">
          <div>
            <span class="font-medium text-slate-800">${this.escapeHtml(i.label)}</span>
            <span class="text-[10px] text-slate-400 block">${this.escapeHtml(i.description || i.code)}</span>
          </div>
          <span class="shrink-0 text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200">Locked to Owner</span>
        </div>
      `
      )
      .join('');

    slot.innerHTML = `
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden" id="rbac-delegation-panel">
        <div class="p-5 border-b border-slate-200 space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 class="text-sm font-bold text-slate-900">Property Manager Delegation Policy</h2>
              <p class="text-[11px] text-slate-500 mt-0.5">
                Define which tenant-level permissions Property Managers can grant or edit for residents in their assigned properties.
              </p>
            </div>
            <div class="flex items-center gap-2">
              <input type="text" id="input-delegation-reason" placeholder="Audit note (optional)..."
                class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 w-48 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
              <button id="btn-save-delegation" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm shadow-emerald-600/20 transition-all">
                Save Delegation Policy
              </button>
            </div>
          </div>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <th class="px-4 py-3">Resident Permission</th>
                <th class="px-4 py-3">Category</th>
                <th class="px-4 py-3 text-right">Manager Delegation</th>
              </tr>
            </thead>
            <tbody>${delegatableRows}</tbody>
          </table>
        </div>

        <!-- Permanently Locked Owner Permissions -->
        <div class="p-5 bg-slate-50/50 border-t border-slate-200 space-y-3">
          <h3 class="text-xs font-bold uppercase tracking-wider text-rose-700">Protected System Permissions (Owner Only)</h3>
          <p class="text-[11px] text-slate-500">Financial deletions, role alterations, and system configuration are permanently restricted to the Owner and cannot be delegated.</p>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">${lockedCards}</div>
        </div>
      </div>
    `;

    slot.querySelectorAll('.delegation-toggle').forEach((cb) => {
      cb.addEventListener('change', () => {
        policyMap.set(cb.dataset.permCode, cb.checked);
        const labelSpan = cb.parentElement?.querySelector('span');
        if (labelSpan) {
          labelSpan.textContent = cb.checked ? 'Manager May Adjust' : 'Owner Only';
          labelSpan.className = `text-xs font-semibold ${cb.checked ? 'text-emerald-700' : 'text-slate-400'}`;
        }
      });
    });

    slot.querySelector('#btn-save-delegation')?.addEventListener('click', async () => {
      const reason = slot.querySelector('#input-delegation-reason')?.value?.trim() || null;
      const payloadItems = items
        .filter((i) => !i.is_protected)
        .map((i) => ({
          permission_code: i.code,
          can_manager_manage: !!policyMap.get(i.code),
        }));
      try {
        await APIClient.put('/rbac/delegation-policy', { items: payloadItems, reason });
        Toast.success('Property Manager delegation policy updated.');
        await this.loadOwnerData(rootContainer);
      } catch (err) {
        Toast.error(err.message || 'Could not update delegation policy.');
      }
    });
  }

  // ---------------------------------------------------------------------------
  // Tab 4: Access Activity (Human-Readable Audit Log)
  // ---------------------------------------------------------------------------

  static renderAuditChangeDetails(log) {
    if (!log) return '<div class="text-slate-500 text-xs">No activity details available.</div>';

    const action = log.action || 'UNKNOWN_ACTION';
    const actionLabel = this.humanizeAction(action);
    const actorEmail = this.escapeHtml(log.actor_email || 'System');
    const targetType = this.escapeHtml(log.target_type || 'Entity');
    const targetLabel = this.escapeHtml(log.target_label || log.target_id || 'System Record');
    const timestamp = this.formatDateTime(log.created_at);
    const reasonText = log.reason ? this.escapeHtml(log.reason) : null;
    const prev = log.previous_value || {};
    const curr = log.new_value || {};

    // Generate Plain-English Practical Explanation
    let explanation = '';
    let comparisonHtml = '';

    if (action === 'USER_OVERRIDE_SET') {
      const permCode = curr.permission || prev.permission || 'permission';
      const prevEff = prev.effect;
      const currEff = curr.effect;
      const prevBadge = prevEff === 'ALLOW'
        ? '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">Explicitly Allowed</span>'
        : prevEff === 'DENY'
        ? '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 border border-rose-300">Explicitly Denied</span>'
        : '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">Role Default</span>';

      const currBadge = currEff === 'ALLOW'
        ? '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">Explicitly Allowed</span>'
        : currEff === 'DENY'
        ? '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 border border-rose-300">Explicitly Denied</span>'
        : '<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">Restored to Default</span>';

      explanation = `Individual user override for <span class="font-semibold text-slate-900">${this.escapeHtml(permCode)}</span> was changed from <strong>${prevEff || 'default'}</strong> to <strong>${currEff || 'default'}</strong>.`;

      comparisonHtml = `
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 bg-slate-50/80 rounded-2xl border border-slate-200">
          <div class="p-3 bg-white rounded-xl border border-slate-200/80 shadow-xs">
            <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-1.5">Previous Access</span>
            <div class="flex items-center gap-2">${prevBadge}</div>
            <p class="text-[11px] text-slate-500 mt-2">State before modification</p>
          </div>
          <div class="p-3 bg-white rounded-xl border border-emerald-200/80 shadow-xs bg-emerald-50/20">
            <span class="text-[10px] font-bold text-emerald-600 uppercase tracking-wider block mb-1.5">New Effective Access</span>
            <div class="flex items-center gap-2">${currBadge}</div>
            <p class="text-[11px] text-slate-600 mt-2 font-medium">Applied instantly across workspace</p>
          </div>
        </div>
      `;
    } else if (action === 'USER_ROLE_ASSIGNED' || action === 'USER_ROLES_UPDATED') {
      const prevRoles = Array.isArray(prev.roles) ? prev.roles : [];
      const newRoles = Array.isArray(curr.roles) ? curr.roles : [];
      const added = newRoles.filter((r) => !prevRoles.includes(r));
      const removed = prevRoles.filter((r) => !newRoles.includes(r));

      explanation = `User assigned roles were updated. ${
        added.length ? `Added: <strong>${this.escapeHtml(added.join(', '))}</strong>. ` : ''
      }${
        removed.length ? `Removed: <strong>${this.escapeHtml(removed.join(', '))}</strong>.` : ''
      }`;

      const prevPills = prevRoles.length
        ? prevRoles.map((r) => `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">${this.escapeHtml(r)}</span>`).join(' ')
        : '<span class="text-xs text-slate-400 italic">No roles assigned</span>';

      const newPills = newRoles.length
        ? newRoles.map((r) => {
            const isNew = added.includes(r);
            return `<span class="px-2.5 py-1 rounded-full text-xs font-semibold ${isNew ? 'bg-emerald-100 text-emerald-800 border border-emerald-300' : 'bg-slate-100 text-slate-700 border border-slate-200'}">${isNew ? '+ ' : ''}${this.escapeHtml(r)}</span>`;
          }).join(' ')
        : '<span class="text-xs text-slate-400 italic">No roles assigned</span>';

      comparisonHtml = `
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 bg-slate-50/80 rounded-2xl border border-slate-200">
          <div class="p-3 bg-white rounded-xl border border-slate-200/80 shadow-xs">
            <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-2">Previous Roles</span>
            <div class="flex flex-wrap gap-1.5">${prevPills}</div>
          </div>
          <div class="p-3 bg-white rounded-xl border border-emerald-200/80 shadow-xs bg-emerald-50/20">
            <span class="text-[10px] font-bold text-emerald-600 uppercase tracking-wider block mb-2">New Assigned Roles</span>
            <div class="flex flex-wrap gap-1.5">${newPills}</div>
          </div>
        </div>
      `;
    } else if (action === 'ROLE_PERMISSIONS_UPDATED') {
      const added = Array.isArray(curr.added) ? curr.added : [];
      const removed = Array.isArray(prev.removed) ? prev.removed : [];
      const prevCount = prev.permissions_count ?? '—';
      const newCount = curr.permissions_count ?? '—';

      explanation = `Role permissions updated. Permissions count adjusted from <strong>${prevCount}</strong> to <strong>${newCount}</strong>.`;

      const addedHtml = added.length
        ? added.map((p) => `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">+ ${this.escapeHtml(p)}</span>`).join(' ')
        : '<span class="text-xs text-slate-400 italic">None added</span>';

      const removedHtml = removed.length
        ? removed.map((p) => `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-rose-100 text-rose-800 border border-rose-300 line-through">- ${this.escapeHtml(p)}</span>`).join(' ')
        : '<span class="text-xs text-slate-400 italic">None removed</span>';

      comparisonHtml = `
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 bg-slate-50/80 rounded-2xl border border-slate-200">
          <div class="p-3 bg-white rounded-xl border border-rose-200/80 shadow-xs bg-rose-50/20">
            <span class="text-[10px] font-bold text-rose-600 uppercase tracking-wider block mb-2">Permissions Removed (${removed.length})</span>
            <div class="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto">${removedHtml}</div>
          </div>
          <div class="p-3 bg-white rounded-xl border border-emerald-200/80 shadow-xs bg-emerald-50/20">
            <span class="text-[10px] font-bold text-emerald-600 uppercase tracking-wider block mb-2">Permissions Added (${added.length})</span>
            <div class="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto">${addedHtml}</div>
          </div>
        </div>
      `;
    } else if (action === 'ROLE_CREATED') {
      const perms = Array.isArray(curr.permissions) ? curr.permissions : [];
      explanation = `New role <strong>${this.escapeHtml(curr.display_name || curr.name || targetLabel)}</strong> was created with <strong>${perms.length}</strong> active permissions.`;
      const permPills = perms.map((p) => `<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">${this.escapeHtml(p)}</span>`).join(' ');
      comparisonHtml = `
        <div class="p-4 bg-slate-50/80 rounded-2xl border border-slate-200 space-y-3">
          <div class="grid grid-cols-2 gap-2 text-xs">
            <div><span class="text-slate-400">Identifier:</span> <span class="font-mono text-slate-700 font-bold">${this.escapeHtml(curr.name || '—')}</span></div>
            <div><span class="text-slate-400">Category:</span> <span class="font-bold text-slate-700">${this.escapeHtml(curr.category || 'CUSTOM')}</span></div>
          </div>
          <div>
            <span class="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-2">Initial Capabilities (${perms.length})</span>
            <div class="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto">${permPills || '<span class="text-slate-400 text-xs italic">No permissions</span>'}</div>
          </div>
        </div>
      `;
    } else if (action === 'ROLE_DUPLICATED') {
      explanation = `Role was cloned from base template <strong>${this.escapeHtml(prev.source_role || 'source')}</strong>.`;
      comparisonHtml = `
        <div class="p-4 bg-slate-50/80 rounded-2xl border border-slate-200 text-xs space-y-2">
          <div><span class="text-slate-400">Source Template:</span> <span class="font-semibold text-slate-800">${this.escapeHtml(prev.source_role || '—')}</span></div>
          <div><span class="text-slate-400">New Role Name:</span> <span class="font-semibold text-emerald-700">${this.escapeHtml(curr.name || targetLabel)}</span></div>
          <div><span class="text-slate-400">Copied Permissions:</span> <span class="font-semibold text-slate-800">${curr.permissions_count || 0} permissions</span></div>
        </div>
      `;
    } else if (action === 'ROLE_DELETED') {
      explanation = `Role <strong>${this.escapeHtml(prev.display_name || prev.name || targetLabel)}</strong> was permanently deleted from the workspace.`;
      comparisonHtml = `
        <div class="p-4 bg-rose-50/60 rounded-2xl border border-rose-200 text-xs text-rose-800 space-y-1">
          <div class="font-semibold">Role Deleted: ${this.escapeHtml(prev.name || targetLabel)}</div>
          <p class="text-[11px] text-rose-700">Any users formerly holding this role had their access revoked or reverted to remaining assigned roles.</p>
        </div>
      `;
    } else if (action === 'USER_OVERRIDES_RESET') {
      explanation = `All custom permission overrides for <strong>${targetLabel}</strong> were revoked. Access now strictly follows assigned roles.`;
      comparisonHtml = `
        <div class="p-4 bg-amber-50/60 rounded-2xl border border-amber-200 text-xs text-amber-800 space-y-1">
          <div class="font-semibold">Custom Overrides Cleared</div>
          <p class="text-[11px] text-amber-700">User access is now 100% synchronized with their assigned role templates.</p>
        </div>
      `;
    } else if (action === 'DELEGATION_POLICY_UPDATED') {
      explanation = `Manager delegation policies were updated by workspace owner.`;
      const changes = Array.isArray(curr.changes) ? curr.changes : [];
      const changeRows = changes.length
        ? changes.map((c) => `
            <tr class="border-t border-slate-100 text-xs">
              <td class="px-3 py-2 font-medium text-slate-800">${this.escapeHtml(c.role_name || c.role || 'Role')}</td>
              <td class="px-3 py-2 text-slate-500">${c.previous ? 'Managers May Adjust' : 'Owner Only'}</td>
              <td class="px-3 py-2 font-bold text-emerald-700">${c.new ? 'Managers May Adjust' : 'Owner Only'}</td>
            </tr>
          `).join('')
        : '<tr><td colspan="3" class="p-3 text-center text-slate-400">Policy settings adjusted</td></tr>';

      comparisonHtml = `
        <div class="p-3 bg-slate-50/80 rounded-2xl border border-slate-200 overflow-x-auto">
          <table class="w-full text-left">
            <thead>
              <tr class="text-[10px] uppercase font-bold text-slate-400 border-b border-slate-200">
                <th class="px-3 py-1.5">Role</th>
                <th class="px-3 py-1.5">Previous Authority</th>
                <th class="px-3 py-1.5">New Authority</th>
              </tr>
            </thead>
            <tbody>${changeRows}</tbody>
          </table>
        </div>
      `;
    } else if (action === 'UNAUTHORIZED_ESCALATION_ATTEMPT') {
      explanation = `Security alert: An unauthorized privilege escalation attempt was blocked by the authorization engine.`;
      comparisonHtml = `
        <div class="p-4 bg-rose-50 rounded-2xl border border-rose-300 text-rose-900 space-y-2">
          <div class="flex items-center gap-2 font-bold text-sm text-rose-700">
            <svg class="w-5 h-5 text-rose-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
            Security Violation Prevented
          </div>
          <p class="text-xs text-rose-800 leading-relaxed">
            The requesting account lacked the required administrative authority to execute this change. No changes were committed to database records.
          </p>
          ${curr.attempted_role ? `<div class="text-xs font-semibold">Attempted Role: <span class="font-mono text-rose-700">${this.escapeHtml(curr.attempted_role)}</span></div>` : ''}
          ${curr.attempted_permission ? `<div class="text-xs font-semibold">Attempted Permission: <span class="font-mono text-rose-700">${this.escapeHtml(curr.attempted_permission)}</span></div>` : ''}
        </div>
      `;
    } else {
      explanation = `Activity recorded for ${targetType.toLowerCase()} <strong>${targetLabel}</strong>.`;
      const allKeys = Array.from(new Set([...Object.keys(prev), ...Object.keys(curr)])).filter(k => k !== 'password' && k !== 'hashed_password');
      if (allKeys.length) {
        const rows = allKeys.map(k => `
          <tr class="border-t border-slate-100 text-xs">
            <td class="px-3 py-2 font-mono text-[11px] text-slate-500">${this.escapeHtml(k)}</td>
            <td class="px-3 py-2 text-slate-600">${this.escapeHtml(String(prev[k] ?? '—'))}</td>
            <td class="px-3 py-2 font-semibold text-slate-900">${this.escapeHtml(String(curr[k] ?? '—'))}</td>
          </tr>
        `).join('');
        comparisonHtml = `
          <div class="bg-slate-50/80 rounded-2xl border border-slate-200 overflow-x-auto">
            <table class="w-full text-left">
              <thead>
                <tr class="text-[10px] uppercase font-bold text-slate-400 border-b border-slate-200">
                  <th class="px-3 py-2">Field</th>
                  <th class="px-3 py-2">Previous</th>
                  <th class="px-3 py-2">New</th>
                </tr>
              </thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        `;
      }
    }

    return `
      <div class="space-y-4 text-slate-700">
        <!-- Overview summary banner -->
        <div class="p-3.5 bg-emerald-50/50 rounded-2xl border border-emerald-100 flex items-start gap-3">
          <div class="w-8 h-8 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-sm mt-0.5">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
          </div>
          <div class="text-xs leading-relaxed text-slate-700">
            <div class="font-bold text-slate-900 text-sm mb-0.5">${this.escapeHtml(actionLabel)}</div>
            <div>${explanation}</div>
          </div>
        </div>

        <!-- 4-Grid Key Metadata -->
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 p-3.5 bg-slate-50 rounded-2xl border border-slate-200 text-xs">
          <div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-0.5">Performed By</span>
            <span class="font-semibold text-slate-900 truncate block" title="${actorEmail}">${actorEmail}</span>
          </div>
          <div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-0.5">Target</span>
            <div class="flex items-center gap-1.5 truncate">
              <span class="px-1.5 py-0.5 text-[9px] font-bold uppercase rounded bg-slate-200 text-slate-700">${targetType}</span>
              <span class="font-semibold text-slate-900 truncate" title="${targetLabel}">${targetLabel}</span>
            </div>
          </div>
          <div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-0.5">Date & Time</span>
            <span class="font-medium text-slate-800 block">${timestamp}</span>
          </div>
          <div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-0.5">Reason / Note</span>
            <span class="text-slate-600 italic block truncate" title="${reasonText || 'None'}">${reasonText || '—'}</span>
          </div>
        </div>

        <!-- Before / After Humanized Comparison -->
        <div>
          <h4 class="text-xs font-bold text-slate-900 mb-2 flex items-center gap-2">
            <span>Change Details</span>
            <span class="text-[10px] font-normal text-slate-400">(Human-Readable Summary)</span>
          </h4>
          ${comparisonHtml}
        </div>

        <!-- Collapsible Technical Details (Raw Payload) -->
        <details class="border border-slate-200 rounded-2xl overflow-hidden text-xs bg-slate-50/60 group">
          <summary class="px-4 py-2.5 font-semibold text-slate-600 cursor-pointer hover:bg-slate-100/80 flex items-center justify-between transition-colors select-none">
            <span class="flex items-center gap-2">
              <svg class="w-3.5 h-3.5 text-slate-400 group-open:rotate-90 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
              <span>Technical Details (Raw Payload)</span>
            </span>
            <span class="text-[10px] text-slate-400 font-normal">Click to toggle JSON</span>
          </summary>
          <div class="p-3 border-t border-slate-200 bg-slate-900 text-slate-200 text-[10px] font-mono overflow-x-auto space-y-3">
            <div>
              <span class="text-slate-400 font-bold block mb-1">previous_value:</span>
              <pre class="bg-slate-950 p-2.5 rounded-lg border border-slate-800 text-slate-300 overflow-x-auto">${this.escapeHtml(JSON.stringify(prev, null, 2))}</pre>
            </div>
            <div>
              <span class="text-slate-400 font-bold block mb-1">new_value:</span>
              <pre class="bg-slate-950 p-2.5 rounded-lg border border-slate-800 text-emerald-400 overflow-x-auto">${this.escapeHtml(JSON.stringify(curr, null, 2))}</pre>
            </div>
          </div>
        </details>
      </div>
    `;
  }

  static renderAuditLogsTab(slot, rootContainer) {
    const filter = this.auditActionFilter || '';
    const filtered = this.auditCache.filter((log) => !filter || log.action === filter);

    const uniqueActions = Array.from(new Set(this.auditCache.map((l) => l.action))).sort();
    const actionOptions = uniqueActions
      .map(
        (a) =>
          `<option value="${this.escapeHtml(a)}" ${filter === a ? 'selected' : ''}>${this.escapeHtml(this.humanizeAction(a))}</option>`
      )
      .join('');

    const rows = filtered.length
      ? filtered
          .map(
            (log, idx) => `
          <tr class="border-t border-slate-100 hover:bg-slate-50/60 text-xs transition-colors">
            <td class="px-4 py-3 text-[11px] text-slate-500 whitespace-nowrap">${this.escapeHtml(this.formatDateTime(log.created_at))}</td>
            <td class="px-4 py-3 font-medium text-slate-800">${this.escapeHtml(log.actor_email)}</td>
            <td class="px-4 py-3">${this.renderAuditActionBadge(log.action)}</td>
            <td class="px-4 py-3">
              <span class="text-[10px] uppercase font-bold text-slate-400">${this.escapeHtml(log.target_type)}</span>
              <div class="text-xs text-slate-700 font-semibold">${this.escapeHtml(log.target_label || log.target_id || '—')}</div>
            </td>
            <td class="px-4 py-3 text-[11px] text-slate-600 max-w-xs">${this.escapeHtml(log.reason || '—')}</td>
            <td class="px-4 py-3 text-right">
              <button type="button" class="btn-audit-detail text-emerald-700 hover:text-emerald-800 font-semibold text-[11px]" data-log-idx="${idx}">
                View Change
              </button>
            </td>
          </tr>
        `
          )
          .join('')
      : `<tr><td colspan="6" class="px-4 py-8 text-center text-slate-500 text-xs">No activity records recorded yet.</td></tr>`;

    slot.innerHTML = `
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden" id="rbac-audit-logs-panel">
        <div class="p-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-bold text-slate-900">Access Activity Log</h2>
            <p class="text-[11px] text-slate-500">A permanent, tamper-resistant history of all role changes, permission adjustments, and security events.</p>
          </div>
          <select id="select-audit-action" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
            <option value="">All Events (${this.auditCache.length})</option>
            ${actionOptions}
          </select>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <th class="px-4 py-3">Timestamp</th>
                <th class="px-4 py-3">Performed By</th>
                <th class="px-4 py-3">Event</th>
                <th class="px-4 py-3">Target</th>
                <th class="px-4 py-3">Reason / Note</th>
                <th class="px-4 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </div>
    `;

    slot.querySelector('#select-audit-action')?.addEventListener('change', (e) => {
      this.auditActionFilter = e.target.value;
      this.renderAuditLogsTab(slot, rootContainer);
    });

    slot.querySelectorAll('.btn-audit-detail').forEach((btn) => {
      btn.addEventListener('click', () => {
        const idx = parseInt(btn.dataset.logIdx, 10);
        const log = filtered[idx];
        if (!log) return;

        Modal.open({
          title: `Activity Details: ${this.humanizeAction(log.action)}`,
          maxWidth: 'max-w-2xl',
          cancelText: 'Close',
          content: this.renderAuditChangeDetails(log),
        });
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Create Custom Role Wizard (5 Steps / Template Workflow)
  // ---------------------------------------------------------------------------

  static openCreateRoleModal(rootContainer) {
    const templates = [
      {
        id: 'property_manager',
        title: 'Property Manager Template',
        badge: 'Operations',
        desc: 'Operational management across properties, units, tenants, maintenance, and basic reporting.',
        preset: [
          'dashboard.view', 'properties.view', 'properties.edit', 'units.view', 'units.edit',
          'tenants.view', 'tenancies.view', 'maintenance.view', 'maintenance.edit', 'analytics.view'
        ],
      },
      {
        id: 'finance_assistant',
        title: 'Finance Assistant Template',
        badge: 'Billing & Accounting',
        desc: 'Focus on rent charges, recording payments, handling security deposits, and financial analytics.',
        preset: [
          'dashboard.view', 'properties.view', 'rent_charges.view', 'rent_charges.create',
          'payments.view', 'payments.create', 'deposits.view', 'analytics.view'
        ],
      },
      {
        id: 'maintenance_coordinator',
        title: 'Maintenance Coordinator Template',
        badge: 'Facilities',
        desc: 'Dedicated triage for maintenance requests, dispatching work orders, and tracking costs.',
        preset: [
          'dashboard.view', 'properties.view', 'units.view', 'tenants.view',
          'maintenance.view', 'maintenance.edit', 'maintenance.costs_edit'
        ],
      },
      {
        id: 'blank',
        title: 'Custom Starter (Blank)',
        badge: 'Custom',
        desc: 'Start with clean baseline access and configure permissions manually.',
        preset: ['dashboard.view', 'properties.view'],
      },
    ];

    let selectedTemplateId = 'property_manager';

    const renderForm = () => `
      <form id="form-create-custom-role" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Role Name *</label>
          <input type="text" id="input-role-display-name" required minlength="2" placeholder="e.g. Leasing Specialist"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Short Description</label>
          <textarea id="input-role-description" rows="2" placeholder="Briefly describe what this role does..."
            class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500"></textarea>
        </div>

        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Choose a Starting Template</label>
          <div class="space-y-2">
            ${templates
              .map((t) => {
                const isChecked = t.id === selectedTemplateId;
                return `
                  <label class="flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
                    isChecked
                      ? 'border-emerald-500 bg-emerald-50/40 shadow-xs'
                      : 'border-slate-200 bg-white hover:border-slate-300'
                  }">
                    <input type="radio" name="role_template" value="${t.id}" ${isChecked ? 'checked' : ''} class="mt-1 text-emerald-600 focus:ring-emerald-500" />
                    <div class="min-w-0 flex-1">
                      <div class="flex items-center justify-between">
                        <span class="text-xs font-bold text-slate-900">${t.title}</span>
                        <span class="text-[10px] font-semibold px-2 py-0.5 rounded-full ${isChecked ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'}">${t.badge}</span>
                      </div>
                      <p class="text-[11px] text-slate-500 mt-0.5">${t.desc}</p>
                    </div>
                  </label>
                `;
              })
              .join('')}
          </div>
        </div>

        <div class="pt-2 flex items-center justify-between">
          <label class="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input type="checkbox" id="chk-role-delegatable" class="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500" />
            <span>Allow Property Managers to assign this role</span>
          </label>
        </div>
      </form>
    `;

    Modal.open({
      title: 'Create Custom Role',
      content: renderForm(),
      confirmText: 'Create Role',
      maxWidth: 'max-w-lg',
      onConfirm: async () => {
        const form = document.querySelector('#form-create-custom-role');
        const displayName = form.querySelector('#input-role-display-name')?.value?.trim();
        const description = form.querySelector('#input-role-description')?.value?.trim() || null;
        const canBeDelegated = !!form.querySelector('#chk-role-delegatable')?.checked;
        const chosenTemplate = form.querySelector('input[name="role_template"]:checked')?.value || 'property_manager';

        if (!displayName) {
          Toast.error('Please enter a role name.');
          throw new Error('Name required');
        }

        const templateObj = templates.find((t) => t.id === chosenTemplate);
        const presetCodes = templateObj ? templateObj.preset : ['dashboard.view'];

        try {
          const created = await APIClient.post('/rbac/roles', {
            display_name: displayName,
            description,
            category: 'CUSTOM',
            can_be_delegated: canBeDelegated,
            permission_codes: presetCodes,
            reason: 'Created via Roles & Access screen',
          });
          Toast.success(`Role "${created.display_name}" created.`);
          RoleManagementUI.selectedRoleId = created.id;
          await RoleManagementUI.loadOwnerData(rootContainer);
        } catch (err) {
          Toast.error(err.message || 'Could not create role.');
          throw err;
        }
      },
    });

    document.querySelectorAll('input[name="role_template"]').forEach((radio) => {
      radio.addEventListener('change', (e) => {
        selectedTemplateId = e.target.value;
      });
    });
  }

  static openEditRoleModal(role, rootContainer) {
    Modal.open({
      title: `Edit Role — ${role.display_name || role.name}`,
      confirmText: 'Save Changes',
      content: `
        <form id="form-edit-role" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Display Name *</label>
            <input type="text" id="input-edit-role-name" required value="${this.escapeHtml(role.display_name || role.name)}"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Description</label>
            <textarea id="input-edit-role-desc" rows="3" class="w-full px-3.5 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">${this.escapeHtml(role.description || '')}</textarea>
          </div>
        </form>
      `,
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-role');
        const displayName = form.querySelector('#input-edit-role-name')?.value?.trim();
        const description = form.querySelector('#input-edit-role-desc')?.value?.trim() || null;
        if (!displayName) {
          Toast.error('Please enter a display name.');
          throw new Error('Name required');
        }
        await APIClient.patch(`/rbac/roles/${role.id}`, {
          display_name: displayName,
          description,
          reason: 'Updated role information via Roles & Access',
        });
        Toast.success('Role updated.');
        await RoleManagementUI.loadOwnerData(rootContainer);
      },
    });
  }

  static openDuplicateRoleModal(role, rootContainer) {
    Modal.open({
      title: 'Duplicate Role as Template',
      confirmText: 'Duplicate Role',
      content: `
        <form id="form-dup-role" class="space-y-4">
          <p class="text-xs text-slate-500">Creates a new custom role copying all <strong>${role.permissions_count}</strong> permissions from <strong>${this.escapeHtml(role.display_name || role.name)}</strong>.</p>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">New Role Name *</label>
            <input type="text" id="input-dup-role-name" required value="${this.escapeHtml(role.display_name || role.name)} Copy"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
          </div>
        </form>
      `,
      onConfirm: async () => {
        const form = document.querySelector('#form-dup-role');
        const displayName = form.querySelector('#input-dup-role-name')?.value?.trim();
        if (!displayName) {
          Toast.error('Please enter a role name.');
          throw new Error('Name required');
        }
        const created = await APIClient.post(`/rbac/roles/${role.id}/duplicate`, {
          display_name: displayName,
          reason: `Duplicated from ${role.name}`,
        });
        Toast.success(`Role "${created.display_name}" created.`);
        RoleManagementUI.selectedRoleId = created.id;
        await RoleManagementUI.loadOwnerData(rootContainer);
      },
    });
  }

  // ---------------------------------------------------------------------------
  // 5. Individual Access Overrides (Inherit / Allow / Restrict)
  // ---------------------------------------------------------------------------

  static async openUserAccessModal(userId, onUpdated = null) {
    Modal.open({
      title: 'Individual Access & Overrides',
      content: '<div class="py-10 text-center text-slate-400 text-xs">Loading user access profile...</div>',
      cancelText: 'Close',
      maxWidth: 'max-w-3xl',
    });
    const overlay = Modal.container;

    const renderModalBody = async () => {
      try {
        const [access, allRoles] = await Promise.all([
          APIClient.get(`/rbac/users/${userId}/access`),
          APIClient.get('/rbac/roles', { include_inactive: false }),
        ]);

        const assignedRoleIds = new Set((access.roles || []).map((r) => r.id));
        const overrideMap = new Map((access.overrides || []).map((o) => [o.permission_code, o.effect]));

        const roleChecks = (allRoles || [])
          .filter((r) => r.name !== 'admin' || assignedRoleIds.has(r.id))
          .map(
            (r) => `
            <label class="flex items-center gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer hover:border-emerald-300 transition-colors">
              <input type="checkbox" class="user-role-checkbox shrink-0 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                value="${r.id}" ${assignedRoleIds.has(r.id) ? 'checked' : ''} ${r.name === 'admin' ? 'disabled' : ''} />
              <div class="min-w-0 flex-1">
                <div class="text-xs font-semibold text-slate-900 truncate">${this.escapeHtml(r.display_name || r.name)}</div>
                <div class="text-[10px] text-slate-500 truncate">${r.permissions_count} permissions</div>
              </div>
            </label>
          `
          )
          .join('');

        const containerTarget = overlay.querySelector('#modal-body-content') || overlay;

        const buildPermRows = (filterText = '', overridesOnly = false) => {
          const q = filterText.trim().toLowerCase();
          return (access.effective_permissions || [])
            .filter((p) => {
              if (overridesOnly && !overrideMap.has(p.code)) return false;
              if (!q) return true;
              return (
                p.code.toLowerCase().includes(q) ||
                p.label.toLowerCase().includes(q) ||
                p.module.toLowerCase().includes(q)
              );
            })
            .map((p) => {
              const currentOv = overrideMap.get(p.code) || '';
              return `
                <tr class="border-t border-slate-100 text-xs hover:bg-slate-50/60 transition-colors">
                  <td class="px-3.5 py-2.5">
                    <div class="font-semibold text-slate-900">${this.escapeHtml(p.label)}</div>
                    <code class="text-[10px] text-slate-400 font-mono">${this.escapeHtml(p.code)}</code>
                  </td>
                  <td class="px-3.5 py-2.5">
                    ${
                      p.granted
                        ? '<span class="inline-flex items-center px-2 py-0.5 text-[10px] font-bold rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">Permitted</span>'
                        : '<span class="inline-flex items-center px-2 py-0.5 text-[10px] font-bold rounded-full bg-slate-100 text-slate-500 border border-slate-200">Restricted</span>'
                    }
                  </td>
                  <td class="px-3.5 py-2.5">${this.renderSourceBadge(p.source)}</td>
                  <td class="px-3.5 py-2.5 text-right">
                    ${
                      access.is_superadmin
                        ? '<span class="text-[10px] font-semibold text-rose-700 bg-rose-50 px-2 py-0.5 rounded-full border border-rose-200">Protected Superadmin</span>'
                        : `<div class="inline-flex rounded-xl border border-slate-200 overflow-hidden text-[11px] font-semibold shadow-xs">
                            <button type="button" class="btn-user-ov px-2.5 py-1 ${currentOv === '' ? 'bg-slate-700 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'}" data-perm="${this.escapeHtml(p.code)}" data-effect="">
                              Inherit from Role
                            </button>
                            <button type="button" class="btn-user-ov px-2.5 py-1 ${currentOv === 'ALLOW' ? 'bg-emerald-600 text-white' : 'bg-white text-emerald-700 hover:bg-emerald-50'}" data-perm="${this.escapeHtml(p.code)}" data-effect="ALLOW">
                              Allow
                            </button>
                            <button type="button" class="btn-user-ov px-2.5 py-1 ${currentOv === 'DENY' ? 'bg-rose-600 text-white' : 'bg-white text-rose-700 hover:bg-rose-50'}" data-perm="${this.escapeHtml(p.code)}" data-effect="DENY">
                              Restrict
                            </button>
                          </div>`
                    }
                  </td>
                </tr>
              `;
            })
            .join('');
        };

        containerTarget.innerHTML = `
          <div class="space-y-5" id="user-access-modal-content">
            <!-- User Header & Explanatory Banner -->
            <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 class="text-sm font-bold text-slate-900">${this.escapeHtml(access.full_name)}</h3>
                  <p class="text-xs text-slate-500">${this.escapeHtml(access.email)} • <strong>${access.effective_permission_codes.length}</strong> active permissions (${access.overrides.length} custom override${access.overrides.length === 1 ? '' : 's'})</p>
                </div>
                ${
                  access.overrides.length > 0 && !access.is_superadmin
                    ? `<button type="button" id="btn-reset-user-overrides" class="px-3 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 text-xs font-semibold shadow-xs transition-all">
                        Restore Role Defaults
                      </button>`
                    : ''
                }
              </div>

              <!-- Helpful Explanation Banner -->
              <div class="p-3 bg-white rounded-xl border border-slate-200 text-xs text-slate-600 space-y-1">
                <div><strong>Inherit from Role:</strong> Uses the standard permission assigned to their role.</div>
                <div><strong>Allow:</strong> Grants an additional permission specifically for this individual.</div>
                <div><strong>Restrict:</strong> Blocks access for this user even if their role permits it.</div>
              </div>
            </div>

            <!-- Role Assignment -->
            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <h4 class="text-xs font-bold uppercase tracking-wider text-slate-600">Assigned Roles</h4>
                ${
                  !access.is_superadmin
                    ? `<button type="button" id="btn-save-user-roles" class="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold shadow-sm shadow-emerald-600/20 transition-all">Save Assigned Roles</button>`
                    : '<span class="text-[11px] text-rose-700 font-semibold">Protected Superadmin</span>'
                }
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">${roleChecks}</div>
            </div>

            <!-- Individual Permissions & Overrides -->
            <div class="space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <h4 class="text-xs font-bold uppercase tracking-wider text-slate-600">Individual Permission Overrides</h4>
                <div class="flex items-center gap-2">
                  <label class="flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer">
                    <input type="checkbox" id="chk-modal-overrides-only" class="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500" />
                    <span>Show overrides only</span>
                  </label>
                  <input type="text" id="input-modal-perm-search" placeholder="Filter permissions..."
                    class="px-2.5 py-1.5 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 w-44 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
                </div>
              </div>
              <div class="border border-slate-200 rounded-xl overflow-hidden max-h-72 overflow-y-auto">
                <table class="w-full text-left border-collapse">
                  <thead class="sticky top-0 bg-slate-50 text-[10px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                    <tr>
                      <th class="px-3.5 py-2">Capability</th>
                      <th class="px-3.5 py-2">Effective Access</th>
                      <th class="px-3.5 py-2">Origin</th>
                      <th class="px-3.5 py-2 text-right">Individual Override</th>
                    </tr>
                  </thead>
                  <tbody id="tbody-user-effective-perms">${buildPermRows()}</tbody>
                </table>
              </div>
            </div>
          </div>
        `;

        const bindOverrideButtons = () => {
          containerTarget.querySelectorAll('.btn-user-ov').forEach((btn) => {
            btn.addEventListener('click', async () => {
              const code = btn.dataset.perm;
              const effect = btn.dataset.effect || null;
              try {
                await APIClient.put(`/rbac/users/${userId}/overrides`, {
                  permission_code: code,
                  effect,
                  reason: effect ? `Set ${effect} override via UI` : 'Restored to role default',
                });
                Toast.success(effect ? `Updated individual override for ${code}.` : `Restored ${code} to role default.`);
                if (typeof onUpdated === 'function') onUpdated();
                await renderModalBody();
              } catch (err) {
                Toast.error(err.message || 'Could not update individual override.');
              }
            });
          });
        };

        const refreshTable = () => {
          const tbody = containerTarget.querySelector('#tbody-user-effective-perms');
          const searchVal = containerTarget.querySelector('#input-modal-perm-search')?.value || '';
          const ovOnly = !!containerTarget.querySelector('#chk-modal-overrides-only')?.checked;
          if (tbody) {
            tbody.innerHTML = buildPermRows(searchVal, ovOnly);
            bindOverrideButtons();
          }
        };

        bindOverrideButtons();

        containerTarget.querySelector('#input-modal-perm-search')?.addEventListener('input', refreshTable);
        containerTarget.querySelector('#chk-modal-overrides-only')?.addEventListener('change', refreshTable);

        containerTarget.querySelector('#btn-save-user-roles')?.addEventListener('click', async () => {
          const selectedIds = Array.from(
            containerTarget.querySelectorAll('.user-role-checkbox:checked')
          ).map((cb) => cb.value);
          if (!selectedIds.length) {
            Toast.error('Please select at least one role.');
            return;
          }
          try {
            await APIClient.put(`/rbac/users/${userId}/roles`, {
              role_ids: selectedIds,
              reason: 'Updated roles via Individual Access screen',
            });
            Toast.success('Assigned roles updated.');
            if (typeof onUpdated === 'function') onUpdated();
            await renderModalBody();
          } catch (err) {
            Toast.error(err.message || 'Could not update roles.');
          }
        });

        containerTarget.querySelector('#btn-reset-user-overrides')?.addEventListener('click', async () => {
          try {
            await APIClient.delete(`/rbac/users/${userId}/overrides`);
            Toast.success('All overrides cleared — user restored to role defaults.');
            if (typeof onUpdated === 'function') onUpdated();
            await renderModalBody();
          } catch (err) {
            Toast.error(err.message || 'Could not restore role defaults.');
          }
        });
      } catch (err) {
        Toast.error(err.message || 'Failed to load user access profile.');
      }
    };

    await renderModalBody();
  }

  // ---------------------------------------------------------------------------
  // Dedicated Property Manager Screen: Delegated Tenant Permissions
  // ---------------------------------------------------------------------------

  static async renderManagerTenantPermissions(container) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in" id="manager-tenant-permissions-root">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Tenant Access (Delegated Control)</h1>
            <p class="text-xs text-slate-500 mt-1">
              Manage Owner-approved tenant roles and permissions for residents in your assigned properties. Financial and system administration permissions remain restricted to the Property Owner.
            </p>
          </div>
          <button id="btn-mgr-refresh-tenants" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 rounded-xl text-xs font-semibold shadow-sm transition-all">
            Refresh
          </button>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <!-- Left: Managed Tenants List -->
          <div class="lg:col-span-4 bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden flex flex-col">
            <div class="p-3.5 border-b border-slate-200 space-y-2">
              <h2 class="text-xs font-bold uppercase tracking-wider text-slate-600">Residents in Assigned Properties</h2>
              <input type="text" id="input-mgr-tenant-search" placeholder="Search resident..."
                class="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            </div>
            <div id="mgr-tenants-list" class="divide-y divide-slate-100 max-h-[520px] overflow-y-auto">
              <div class="p-6 text-center text-slate-400 text-xs">Loading residents...</div>
            </div>
          </div>

          <!-- Right: Selected Tenant Editable vs Locked Permissions -->
          <div class="lg:col-span-8 space-y-4" id="mgr-tenant-detail-slot">
            <div class="bg-white p-10 rounded-2xl border border-slate-200/80 shadow-sm text-center text-slate-500 text-xs">
              Select a resident from the left to view or adjust their delegated access.
            </div>
          </div>
        </div>
      </div>
    `;

    container.querySelector('#btn-mgr-refresh-tenants')?.addEventListener('click', () => {
      this.loadManagerTenants(container);
    });

    await this.loadManagerTenants(container);
  }

  static async loadManagerTenants(container) {
    try {
      const [tenants, roles] = await Promise.all([
        APIClient.get('/rbac/manager/tenants'),
        APIClient.get('/rbac/roles', { include_inactive: false }),
      ]);
      this.managerTenantsCache = Array.isArray(tenants) ? tenants : [];
      this.delegatableRolesCache = (Array.isArray(roles) ? roles : []).filter((r) => r.can_be_delegated);

      if (!this.selectedManagerTenantId && this.managerTenantsCache.length > 0) {
        this.selectedManagerTenantId = this.managerTenantsCache[0].user_id;
      }

      this.renderManagerTenantsList(container, '');
      container.querySelector('#input-mgr-tenant-search')?.addEventListener('input', (e) => {
        this.renderManagerTenantsList(container, e.target.value);
      });

      if (this.selectedManagerTenantId) {
        await this.loadManagerTenantDetail(container, this.selectedManagerTenantId);
      }
    } catch (err) {
      Toast.error(err.message || 'Could not load managed residents.');
      const listEl = container.querySelector('#mgr-tenants-list');
      if (listEl) {
        listEl.innerHTML = `<div class="p-5 text-xs text-rose-700 bg-rose-50">${this.escapeHtml(err.message || 'Access denied.')}</div>`;
      }
    }
  }

  static renderManagerTenantsList(container, searchText = '') {
    const listEl = container.querySelector('#mgr-tenants-list');
    if (!listEl) return;
    const q = searchText.trim().toLowerCase();
    const filtered = this.managerTenantsCache.filter(
      (t) => !q || t.full_name.toLowerCase().includes(q) || t.email.toLowerCase().includes(q)
    );

    if (!filtered.length) {
      listEl.innerHTML = `<div class="p-6 text-center text-slate-500 text-xs">No residents found in your assigned properties.</div>`;
      return;
    }

    listEl.innerHTML = filtered
      .map((t) => {
        const isSel = t.user_id === this.selectedManagerTenantId;
        return `
          <button type="button" class="mgr-tenant-item w-full text-left p-3.5 transition-colors ${
            isSel ? 'bg-emerald-50/70 border-l-4 border-emerald-600' : 'hover:bg-slate-50/60'
          }" data-tenant-user-id="${t.user_id}">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-bold text-slate-900">${this.escapeHtml(t.full_name)}</span>
              <span class="text-[10px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">${this.escapeHtml(t.role_display_names.join(', ') || 'Tenant')}</span>
            </div>
            <div class="text-[11px] text-slate-500 mt-0.5">${this.escapeHtml(t.email)}</div>
            <div class="flex items-center justify-between mt-1.5 text-[10px] text-slate-400">
              <span>${this.escapeHtml((t.property_names || []).join(', ') || 'Assigned Property')}</span>
              ${t.overrides_count > 0 ? `<span class="text-amber-700 font-semibold bg-amber-50 px-1.5 py-0.5 rounded border border-amber-200">${t.overrides_count} override(s)</span>` : ''}
            </div>
          </button>
        `;
      })
      .join('');

    listEl.querySelectorAll('.mgr-tenant-item').forEach((btn) => {
      btn.addEventListener('click', async () => {
        this.selectedManagerTenantId = btn.dataset.tenantUserId;
        this.renderManagerTenantsList(container, searchText);
        await this.loadManagerTenantDetail(container, this.selectedManagerTenantId);
      });
    });
  }

  static async loadManagerTenantDetail(container, tenantUserId) {
    const slot = container.querySelector('#mgr-tenant-detail-slot');
    if (!slot) return;
    slot.innerHTML = `<div class="bg-white p-8 rounded-2xl border border-slate-200/80 shadow-sm text-center text-slate-400 text-xs">Loading resident permissions...</div>`;

    try {
      const access = await APIClient.get(`/rbac/manager/tenants/${tenantUserId}/access`);
      this.selectedManagerTenantAccess = access;

      const editablePerms = (access.effective_permissions || []).filter((p) => p.can_manager_edit);
      const lockedPerms = (access.effective_permissions || []).filter(
        (p) => !p.can_manager_edit && (p.is_tenant_applicable || p.is_protected)
      );

      const overrideMap = new Map((access.overrides || []).map((o) => [o.permission_code, o.effect]));
      const pendingOverrides = new Map();
      const currentRoleId = access.roles?.[0]?.id || '';

      const roleOpts = this.delegatableRolesCache
        .map(
          (r) =>
            `<option value="${r.id}" ${r.id === currentRoleId ? 'selected' : ''}>${this.escapeHtml(r.display_name || r.name)}</option>`
        )
        .join('');

      const editableRows = editablePerms.length
        ? editablePerms
            .map((p) => {
              const cur = overrideMap.get(p.code) || '';
              return `
                <tr class="border-t border-slate-100 text-xs hover:bg-slate-50/60 transition-colors" data-delegated-perm="${this.escapeHtml(p.code)}">
                  <td class="px-4 py-3">
                    <div class="font-semibold text-slate-900">${this.escapeHtml(p.label)}</div>
                    <code class="text-[10px] text-slate-500 font-mono">${this.escapeHtml(p.code)}</code>
                  </td>
                  <td class="px-4 py-3">${this.renderSourceBadge(p.source)}</td>
                  <td class="px-4 py-3 text-right">
                    <select class="mgr-perm-select px-2.5 py-1.5 bg-white border border-slate-200 rounded-lg text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" data-perm="${this.escapeHtml(p.code)}">
                      <option value="" ${cur === '' ? 'selected' : ''}>Role Default (${p.granted && !cur ? 'Permitted' : 'Inherit'})</option>
                      <option value="ALLOW" ${cur === 'ALLOW' ? 'selected' : ''}>Allow</option>
                      <option value="DENY" ${cur === 'DENY' ? 'selected' : ''}>Restrict</option>
                    </select>
                  </td>
                </tr>
              `;
            })
            .join('')
        : `<tr><td colspan="3" class="px-4 py-6 text-center text-slate-500 text-xs">No permissions are currently delegated for manager adjustment by the Owner.</td></tr>`;

      const lockedRows = lockedPerms
        .slice(0, 14)
        .map(
          (p) => `
          <div class="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs">
            <div>
              <span class="font-medium text-slate-800">${this.escapeHtml(p.label)}</span>
              <code class="ml-1.5 text-[10px] text-slate-500 font-mono">${this.escapeHtml(p.code)}</code>
            </div>
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
              Locked to Owner
            </span>
          </div>
        `
        )
        .join('');

      slot.innerHTML = `
        <div class="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-5" id="mgr-tenant-access-panel">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 pb-4">
            <div>
              <h2 class="text-base font-bold text-slate-900">${this.escapeHtml(access.full_name)}</h2>
              <p class="text-xs text-slate-500">${this.escapeHtml(access.email)}</p>
            </div>
            <div class="flex items-center gap-2">
              <label class="text-[11px] font-semibold text-slate-600">Resident Role:</label>
              <select id="select-mgr-tenant-role" class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500">
                ${roleOpts}
              </select>
            </div>
          </div>

          <!-- Delegated Permissions -->
          <div class="space-y-2">
            <h3 class="text-xs font-bold uppercase tracking-wider text-emerald-700">Delegated Permissions (Manager-Adjustable)</h3>
            <div class="border border-slate-200 rounded-xl overflow-hidden">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="bg-slate-50/80 text-[10px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                    <th class="px-4 py-2.5">Permission</th>
                    <th class="px-4 py-2.5">Current Source</th>
                    <th class="px-4 py-2.5 text-right">Adjustment</th>
                  </tr>
                </thead>
                <tbody>${editableRows}</tbody>
              </table>
            </div>
          </div>

          <!-- Save Bar -->
          <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-2 pt-2">
            <input type="text" id="input-mgr-tenant-reason" placeholder="Audit note..."
              class="px-3 py-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-900 sm:w-64 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/20 focus:border-emerald-500" />
            <button type="button" id="btn-save-manager-tenant-access" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-sm shadow-emerald-600/20 transition-all">
              Save Resident Access
            </button>
          </div>

          <!-- Protected / Locked Permissions -->
          <div class="space-y-2 pt-3 border-t border-slate-200">
            <h3 class="text-xs font-bold uppercase tracking-wider text-rose-700">Protected / View-Only Permissions (Owner-Controlled)</h3>
            <p class="text-[11px] text-slate-500">These permissions cannot be modified by Property Managers. Unauthorized alteration attempts are automatically blocked and logged.</p>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">${lockedRows}</div>
          </div>
        </div>
      `;

      slot.querySelectorAll('.mgr-perm-select').forEach((sel) => {
        sel.addEventListener('change', () => {
          pendingOverrides.set(sel.dataset.perm, sel.value || null);
        });
      });

      slot.querySelector('#btn-save-manager-tenant-access')?.addEventListener('click', async () => {
        const selectedRoleId = slot.querySelector('#select-mgr-tenant-role')?.value || null;
        const reason = slot.querySelector('#input-mgr-tenant-reason')?.value?.trim() || 'Updated via Manager Tenant Permissions screen';
        const overridesPayload = Array.from(pendingOverrides.entries()).map(([code, effect]) => ({
          permission_code: code,
          effect,
          reason,
        }));

        try {
          await APIClient.put(`/rbac/manager/tenants/${tenantUserId}/access`, {
            role_id: selectedRoleId && selectedRoleId !== currentRoleId ? selectedRoleId : null,
            overrides: overridesPayload,
            reason,
          });
          Toast.success(`Updated access for ${access.full_name}.`);
          await this.loadManagerTenants(container);
        } catch (err) {
          Toast.error(err.message || 'Permission change rejected by backend policy.');
        }
      });
    } catch (err) {
      slot.innerHTML = `<div class="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">${this.escapeHtml(err.message || 'Could not load resident access.')}</div>`;
    }
  }
}

export default RoleManagementUI;
