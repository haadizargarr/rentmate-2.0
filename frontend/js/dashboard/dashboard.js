import { AuthManager } from '../auth/auth.js';
import { APIClient } from '../api/client.js';
import { PropertyManagerUI } from '../properties/property.js';
import { HierarchyUI } from '../properties/hierarchy.js';
import { TenantManagerUI } from '../tenants/tenant.js';
import { FinanceManagerUI } from '../finance/finance.js';
import { HouseholdManagerUI } from '../households/household.js';
import { ExpenseManagerUI } from '../expenses/expense.js';
import { MaintenanceUI } from '../maintenance/maintenance.js';
import { DocumentUI } from '../documents/document.js';
import { NotificationUI } from '../notifications/notification.js';
import { AnalyticsUI } from '../analytics/analytics.js';
import { RoommateUI } from '../roommates/roommate.js';
import { AIListingUI } from '../properties/ai_listing.js';
import { AIFinanceUI } from '../finance/ai_finance.js';
import { AISupportUI } from '../support/ai_support.js';
import { UserManagementUI } from '../users/user_management.js';
import { RoleManagementUI } from '../roles/role_management.js';
import { SuperAdminUI } from '../superadmin/superadmin.js';

export class DashboardUI {
  static currentView = 'overview';

  static init(container) {
    const target = container || document.querySelector('#app');
    if (!target) return;

    this.renderShell(target);
    try {
      NotificationUI.init();
    } catch (err) {
      console.warn('NotificationUI initialization warning:', err);
    }

    // Listen for safe internal navigation events from notification clicks
    window.addEventListener('rentmate:navigate', (e) => {
      if (e.detail && e.detail.view) {
        this.navigateTo(e.detail.view, e.detail.params || {});
      }
    });

    this.navigateTo('overview').catch(err => {
      console.error('Initial navigation failed, falling back to properties:', err);
      this.navigateTo('properties').catch(e => console.error('Fallback failed:', e));
    });
  }

  static renderShell(container) {
    let user = null;
    let roleLabel = 'User';

    try {
      if (AuthManager && typeof AuthManager.getUser === 'function') {
        user = AuthManager.getUser();
      }
    } catch (e) {
      console.warn('Could not retrieve user in renderShell:', e);
    }

    try {
      if (user?.roleLabel) {
        roleLabel = user.roleLabel;
      } else if (AuthManager && typeof AuthManager.formatRoleLabel === 'function') {
        roleLabel = AuthManager.formatRoleLabel(user);
      } else if (typeof user?.role === 'string') {
        roleLabel = user.role.charAt(0).toUpperCase() + user.role.slice(1);
      }
    } catch (e) {
      console.warn('Could not determine role label in renderShell, using fallback:', e);
      roleLabel = 'User';
    }

    const isSuperAdmin = user && AuthManager && (AuthManager.hasRole('admin', user) || AuthManager.hasRole('superadmin', user));
    const isOwnerOrAdmin = !user || (AuthManager && typeof AuthManager.isOwnerOrAdmin === 'function' ? AuthManager.isOwnerOrAdmin(user) : false);
    const isStaff = !user || (AuthManager && typeof AuthManager.isOwnerOrManager === 'function' ? AuthManager.isOwnerOrManager(user) : false);
    const canManageRoles =
      isOwnerOrAdmin ||
      (AuthManager && typeof AuthManager.hasPermission === 'function'
        ? AuthManager.hasPermission('roles.view', user)
        : false);
    const canViewAuditLogs =
      isOwnerOrAdmin ||
      (AuthManager && typeof AuthManager.hasPermission === 'function'
        ? AuthManager.hasPermission('audit_logs.view', user)
        : false);
    const canManageDelegatedTenants =
      !isOwnerOrAdmin &&
      (AuthManager && typeof AuthManager.hasPermission === 'function'
        ? AuthManager.hasPermission('tenants.manage_permissions', user) ||
          AuthManager.hasPermission('permissions.delegate', user)
        : AuthManager?.hasRole?.('property_manager', user));

    container.innerHTML = `
      <div class="min-h-screen flex bg-slate-50 text-slate-900">
        <!-- Sidebar Navigation (Desktop) -->
        <aside id="main-sidebar" class="w-64 bg-white border-r border-slate-200 flex flex-col justify-between flex-shrink-0 hidden md:flex z-40">
          <div class="overflow-y-auto">
            <!-- Brand Logo (Clickable Home) -->
            <div id="brand-home" class="p-4 sm:p-5 flex items-center justify-between border-b border-slate-100 cursor-pointer hover:bg-slate-50 transition-colors" role="button" title="Go to Dashboard Overview">
              <div class="flex items-center gap-3">
                <div class="w-8 h-8 rounded-xl bg-emerald-600 flex items-center justify-center text-white shadow-sm shadow-emerald-700/20 flex-shrink-0">
                  <svg class="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
                </div>
                <div>
                  <h1 class="text-sm font-bold text-slate-900 tracking-tight leading-none">RentMate</h1>
                  <span class="text-[10px] font-medium text-slate-400">Commercial SaaS</span>
                </div>
              </div>
              <span class="text-[9px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">PRO</span>
            </div>

            <!-- Categorized Nav Links -->
            <nav class="p-3 space-y-4">
              <!-- Overview Section (BUG-08) -->
              <div>
                <div class="sidebar-section-title">Overview</div>
                <div class="space-y-0.5 mt-1">
                  <button id="nav-overview" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"/></svg>
                    <span>Dashboard Overview</span>
                  </button>
                </div>
              </div>

              <!-- Portfolio Section -->
              <div>
                <div class="sidebar-section-title">${isStaff ? 'Portfolio' : 'My Residence'}</div>
                <div class="space-y-0.5 mt-1">
                  ${isStaff ? `
                  <button id="nav-properties" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
                    <span>Properties</span>
                  </button>
                  <button id="nav-tenants" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
                    <span>Tenants & Leases</span>
                  </button>` : ''}
                  <button id="nav-maintenance" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                    <span>Maintenance</span>
                  </button>
                  <button id="nav-documents" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                    <span>Documents</span>
                  </button>
                </div>
              </div>

              <!-- Financials Section -->
              <div>
                <div class="sidebar-section-title">Financials</div>
                <div class="space-y-0.5 mt-1">
                  <button id="nav-finance" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                    <span>Rent & Billing</span>
                  </button>
                  <button id="nav-expenses" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z"/></svg>
                    <span>Shared Expenses</span>
                  </button>
                  ${isStaff ? `
                  <button id="nav-analytics" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/></svg>
                    <span>Analytics & Reports</span>
                  </button>` : ''}
                </div>
              </div>

              <!-- Community Section -->
              <div>
                <div class="sidebar-section-title">Community</div>
                <div class="space-y-0.5 mt-1">
                  <button id="nav-households" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
                    <span>Households</span>
                  </button>
                  <button id="nav-roommates" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/></svg>
                    <span>Roommate Matcher</span>
                  </button>
                </div>
              </div>

              <!-- AI Copilot Section -->
              <div>
                <div class="sidebar-section-title">AI Copilot</div>
                <div class="space-y-0.5 mt-1">
                  ${isStaff ? `
                  <button id="nav-ai-listing" class="nav-item">
                    <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586zM16 3h5v5M21 3l-7 7"/></svg>
                    <span>Listing Copywriter</span>
                  </button>` : ''}
                  <button id="nav-ai-finance" class="nav-item">
                    <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
                    <span>Finance Advisor</span>
                  </button>
                  <button id="nav-ai-support" class="nav-item">
                    <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18.364 5.636l-3.536 3.536m0 5.656l3.536 3.536M9.172 9.172L5.636 5.636m3.536 9.192l-3.536 3.536M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-5 0a4 4 0 11-8 0 4 4 0 018 0z"/></svg>
                    <span>Rental Support Guide</span>
                  </button>
                </div>
              </div>

              <!-- Administration & System -->
              <div>
                <div class="sidebar-section-title">System</div>
                <div class="space-y-0.5 mt-1">
                  ${isStaff ? `
                  <button id="nav-users" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/></svg>
                    <span>${isOwnerOrAdmin ? 'User Management' : 'Tenant Accounts'}</span>
                  </button>` : ''}
                  ${canManageRoles ? `
                  <button id="nav-roles" class="nav-item">
                    <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
                    <span>Roles & Access</span>
                  </button>` : ''}
                  ${canManageDelegatedTenants ? `
                  <button id="nav-tenant-permissions" class="nav-item">
                    <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
                    <span>Tenant Access</span>
                  </button>` : ''}
                  ${canViewAuditLogs ? `
                  <button id="nav-audit-logs" class="nav-item">
                    <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01"/></svg>
                    <span>Access Activity</span>
                  </button>` : ''}
                  <button id="nav-notifications" class="nav-item justify-between">
                    <div class="flex items-center gap-2.5">
                      <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/></svg>
                      <span>Notifications</span>
                    </div>
                    <span id="nav-notification-badge" class="hidden px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">0</span>
                  </button>
                </div>
              </div>

              ${isSuperAdmin ? `
              <!-- Platform Operator Section -->
              <div>
                <div class="sidebar-section-title text-purple-700">Platform Operator</div>
                <div class="space-y-0.5 mt-1">
                  <button id="nav-superadmin-console" class="nav-item">
                    <svg class="w-4 h-4 text-purple-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>
                    <span>Super Admin Console</span>
                  </button>
                </div>
              </div>` : ''}
            </nav>
          </div>

          <!-- User Footer Profile -->
          <div class="p-3 border-t border-slate-100 bg-slate-50/80">
            <div class="flex items-center justify-between p-2 rounded-xl bg-white border border-slate-200 shadow-sm">
              <div class="flex items-center gap-2.5 min-w-0">
                <div class="w-8 h-8 rounded-lg bg-emerald-100 border border-emerald-200 text-emerald-800 flex items-center justify-center font-bold text-xs flex-shrink-0">
                  ${user?.full_name ? user.full_name.substring(0, 1).toUpperCase() : 'U'}
                </div>
                <div class="min-w-0">
                  <p class="text-xs font-semibold text-slate-800 truncate leading-tight">${user?.full_name || 'User'}</p>
                  <p class="text-[10px] text-slate-500 truncate">${roleLabel}</p>
                </div>
              </div>
              <button id="btn-logout" class="p-1.5 text-slate-400 hover:text-rose-600 transition-colors rounded-lg hover:bg-slate-100" title="Log out">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
              </button>
            </div>
          </div>
        </aside>

        <!-- Main Workspace Area -->
        <main class="flex-1 flex flex-col min-w-0 overflow-y-auto">
          <!-- Top Unified Header Bar -->
          <header class="bg-white/90 backdrop-blur-md px-4 sm:px-6 py-3 border-b border-slate-200 flex items-center justify-between sticky top-0 z-30 shadow-sm">
            <div class="flex items-center gap-3">
              <!-- Mobile Hamburger Toggle -->
              <button id="btn-mobile-sidebar-toggle" class="md:hidden p-2 text-slate-600 hover:text-slate-900 rounded-lg hover:bg-slate-100 focus:outline-none" aria-label="Toggle navigation">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg>
              </button>

              <div id="mobile-brand-home" class="md:hidden flex items-center gap-2 cursor-pointer" role="button" title="Go to Dashboard Overview">
                <div class="w-7 h-7 rounded-lg bg-emerald-600 text-white flex items-center justify-center font-bold text-xs">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
                </div>
                <span class="font-bold text-sm text-slate-900">RentMate</span>
              </div>

              <div class="hidden md:flex items-center gap-2 text-xs text-slate-500">
                <span class="text-slate-400 font-medium">RentMate</span>
                <span>/</span>
                <span id="header-breadcrumb" class="text-slate-800 font-semibold capitalize">Overview</span>
              </div>
            </div>

            <div class="flex items-center gap-2 sm:gap-3">
              <!-- Workspace Switcher -->
              <div id="workspace-switcher-wrapper" class="flex items-center gap-1.5">
                <span class="hidden lg:inline text-[11px] font-semibold text-slate-400">Workspace:</span>
                <select id="select-active-workspace" class="text-xs font-semibold bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-lg py-1 px-2 text-slate-800 shadow-sm focus:outline-none focus:ring-1 focus:ring-emerald-500 cursor-pointer">
                  <option value="">Default Workspace</option>
                </select>
              </div>

              <!-- Role Badge -->
              <span class="hidden sm:inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                ${roleLabel}
              </span>

              <!-- Notification Bell with Popover Dropdown -->
              <div class="relative" id="notification-bell-container">
                <button id="btn-notifications-bell" class="relative p-2 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-xl transition-all focus:outline-none" title="Notifications">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/>
                  </svg>
                  <span id="notification-badge" class="hidden absolute top-1 right-1 min-w-[16px] h-[16px] px-0.5 bg-emerald-600 text-white text-[9px] font-bold rounded-full flex items-center justify-center border border-white">0</span>
                </button>
                <div id="notification-dropdown" class="hidden absolute right-0 mt-3 w-80 sm:w-96 bg-white rounded-2xl shadow-2xl border border-slate-200 p-0 overflow-hidden z-50 animate-fade-in text-slate-900">
                  <!-- Rendered dynamically by NotificationUI -->
                </div>
              </div>

              <button id="btn-mobile-logout" class="md:hidden text-xs text-rose-600 font-semibold hover:underline">Log out</button>
            </div>
          </header>

          <!-- Audited Support Session Banner -->
          <div id="support-session-banner-container"></div>

          <!-- Main Content Slot -->
          <div id="workspace-content" class="p-4 sm:p-6 md:p-8 max-w-7xl w-full mx-auto flex-1"></div>
        </main>
      </div>
    `;

    // Event listeners safely bound
    const bindClick = (selector, handler) => {
      const el = container.querySelector ? container.querySelector(selector) : null;
      if (el) el.onclick = handler;
    };

    // Mobile sidebar toggle binding
    if (typeof container.querySelector === 'function') {
      const mobileToggle = container.querySelector('#btn-mobile-sidebar-toggle');
      const sidebar = container.querySelector('#main-sidebar');
      if (mobileToggle && sidebar) {
        mobileToggle.onclick = () => {
          sidebar.classList.toggle('hidden');
          sidebar.classList.toggle('fixed');
          sidebar.classList.toggle('inset-y-0');
          sidebar.classList.toggle('left-0');
          sidebar.classList.toggle('shadow-2xl');
        };
      }
    }

    bindClick('#brand-home', () => this.navigateTo('overview'));
    bindClick('#mobile-brand-home', () => this.navigateTo('overview'));
    bindClick('#nav-overview', () => this.navigateTo('overview'));
    bindClick('#nav-properties', () => this.navigateTo('properties'));
    bindClick('#nav-ai-listing', () => this.navigateTo('ai-listing'));
    bindClick('#nav-tenants', () => this.navigateTo('tenants'));
    bindClick('#nav-households', () => this.navigateTo('households'));
    bindClick('#nav-roommates', () => this.navigateTo('roommates'));
    bindClick('#nav-expenses', () => this.navigateTo('expenses'));
    bindClick('#nav-finance', () => this.navigateTo('finance'));
    bindClick('#nav-ai-finance', () => this.navigateTo('ai-finance'));
    bindClick('#nav-analytics', () => this.navigateTo('analytics'));
    bindClick('#nav-maintenance', () => this.navigateTo('maintenance'));
    bindClick('#nav-documents', () => this.navigateTo('documents'));
    bindClick('#nav-users', () => this.navigateTo('users'));
    bindClick('#nav-roles', () => this.navigateTo('roles'));
    bindClick('#nav-tenant-permissions', () => this.navigateTo('tenant-permissions'));
    bindClick('#nav-audit-logs', () => this.navigateTo('audit-logs'));
    bindClick('#nav-notifications', () => this.navigateTo('notifications'));
    bindClick('#nav-ai-support', () => this.navigateTo('ai-support'));
    bindClick('#nav-superadmin-console', () => this.navigateTo('superadmin-console'));

    if (container && typeof container.querySelector === 'function') {
      this.initWorkspaceSwitcher(container);
      this.renderSupportSessionBanner(container);
    }

    bindClick('#btn-logout', () => {
      NotificationUI.destroy();
      AuthManager.logout();
    });
    container.querySelector?.('#btn-mobile-logout')?.addEventListener('click', () => {
      NotificationUI.destroy();
      AuthManager.logout();
    });
  }

  static async initWorkspaceSwitcher(container) {
    const select = container.querySelector('#select-active-workspace');
    if (!select) return;

    try {
      const workspaces = await APIClient.get('/workspaces/my-workspaces');
      if (!workspaces || workspaces.length === 0) {
        select.innerHTML = `<option value="">Default Portfolio</option>`;
        return;
      }

      const activeWsId = localStorage.getItem('rentmate_active_workspace_id');
      select.innerHTML = workspaces.map(ws => `
        <option value="${ws.id}" ${ws.id === activeWsId ? 'selected' : ''}>
          ${ws.name} (${ws.role_name || 'Member'})
        </option>
      `).join('');

      select.onchange = async () => {
        const targetId = select.value;
        if (!targetId) return;
        try {
          const res = await APIClient.post('/workspaces/switch', { workspace_id: targetId });
          AuthManager.setActiveWorkspace(res.workspace);
          window.location.reload();
        } catch (e) {
          alert('Could not switch workspace: ' + e.message);
        }
      };
    } catch (e) {
      console.warn('Could not populate workspace switcher:', e);
    }
  }

  static renderSupportSessionBanner(container) {
    const bannerBox = container.querySelector('#support-session-banner-container');
    if (!bannerBox) return;

    const activeWs = AuthManager.getActiveWorkspace();
    if (activeWs && activeWs.role_name === 'support_session') {
      bannerBox.innerHTML = `
        <div class="bg-purple-900 text-white px-4 py-2.5 text-xs flex items-center justify-between shadow-md border-b border-purple-800 animate-fade-in">
          <div class="flex items-center gap-2">
            <span class="px-2 py-0.5 rounded bg-purple-700 font-bold uppercase tracking-wider text-[10px]">Support Session</span>
            <span>Audited support access active in customer workspace <strong>${activeWs.name}</strong>.</span>
          </div>
          <button id="btn-exit-support-session" class="px-3 py-1 rounded bg-white text-purple-900 font-bold text-xs hover:bg-purple-100 transition-colors shadow-sm">
            Exit Support Session
          </button>
        </div>
      `;

      bannerBox.querySelector('#btn-exit-support-session')?.addEventListener('click', () => {
        AuthManager.setActiveWorkspace(null);
        window.location.reload();
      });
    } else {
      bannerBox.innerHTML = '';
    }
  }

  static async navigateTo(viewName, params = {}) {
    this.currentView = viewName;
    const workspace = document.querySelector('#workspace-content');
    if (!workspace) return;

    // Update breadcrumb
    const breadcrumb = document.querySelector('#header-breadcrumb');
    if (breadcrumb) {
      const titles = {
        'overview': 'Portfolio Overview',
        'properties': 'Properties',
        'property-detail': 'Property Details',
        'tenants': 'Tenants',
        'tenant-detail': 'Tenant Profile',
        'finance': 'Rent & Billing',
        'expenses': 'Shared Expenses',
        'households': 'Households',
        'roommates': 'Roommate Matcher',
        'ai-listing': 'Listing Copywriter',
        'ai-finance': 'Finance Advisor',
        'ai-support': 'Rental Support Guide',
        'analytics': 'Analytics & Reports',
        'maintenance': 'Maintenance Requests',
        'documents': 'Documents',
        'users': 'User Management',
        'roles': 'Roles & Access',
        'tenant-permissions': 'Tenant Access (Delegated)',
        'audit-logs': 'Access Activity',
        'notifications': 'Notifications',
        'superadmin-console': 'Platform Administration Console',
        'superadmin': 'Platform Administration Console',
      };
      breadcrumb.textContent = titles[viewName] || viewName.replace(/-/g, ' ');
    }

    // Update active nav styling
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.classList.remove('active');
    });

    const activeBtn = document.querySelector(`#nav-${viewName}`);
    if (activeBtn) {
      activeBtn.classList.add('active');
    }

    if (viewName === 'overview') {
      await this.renderOverview(workspace);
    } else if (viewName === 'properties') {
      await PropertyManagerUI.renderList(workspace, (propertyId) => {
        this.navigateTo('property-detail', { propertyId });
      });
    } else if (viewName === 'ai-listing') {
      await AIListingUI.renderDashboard(workspace, params.propertyId);
    } else if (viewName === 'property-detail') {
      await HierarchyUI.renderDetail(workspace, params.propertyId, () => {
        this.navigateTo('properties');
      });
    } else if (viewName === 'tenants') {
      await TenantManagerUI.renderList(workspace, (tenantId) => {
        this.navigateTo('tenant-detail', { tenantId });
      });
    } else if (viewName === 'household-detail') {
      await HouseholdManagerUI.renderDetail(workspace, params.householdId, () => {
        this.navigateTo('households');
      });
    } else if (viewName === 'households') {
      await HouseholdManagerUI.renderList(workspace, (householdId) => {
        this.navigateTo('household-detail', { householdId });
      });
    } else if (viewName === 'roommates') {
      await RoommateUI.renderDashboard(workspace);
    } else if (viewName === 'expenses') {
      await ExpenseManagerUI.renderDashboard(workspace);
    } else if (viewName === 'finance') {
      await FinanceManagerUI.renderDashboard(workspace);
    } else if (viewName === 'ai-finance') {
      await AIFinanceUI.renderDashboard(workspace);
    } else if (viewName === 'analytics') {
      await AnalyticsUI.renderDashboard(workspace);
    } else if (viewName === 'maintenance') {
      await MaintenanceUI.renderDashboard(workspace);
    } else if (viewName === 'documents') {
      await DocumentUI.renderDashboard(workspace);
    } else if (viewName === 'users') {
      await UserManagementUI.renderDashboard(workspace);
    } else if (viewName === 'roles') {
      await RoleManagementUI.renderDashboard(workspace, params.tab || 'roles');
    } else if (viewName === 'tenant-permissions') {
      await RoleManagementUI.renderManagerTenantPermissions(workspace);
    } else if (viewName === 'audit-logs') {
      await RoleManagementUI.renderDashboard(workspace, 'audit');
    } else if (viewName === 'notifications') {
      await NotificationUI.renderFullView(workspace);
    } else if (viewName === 'ai-support') {
      await AISupportUI.renderDashboard(workspace);
    } else if (viewName === 'superadmin-console' || viewName === 'superadmin') {
      await SuperAdminUI.render(workspace);
    }
  }

  static async renderOverview(workspace) {
    let user = null;
    try {
      if (AuthManager && typeof AuthManager.getUser === 'function') {
        user = AuthManager.getUser();
      }
    } catch (e) {
      console.warn('Could not get user for overview:', e);
    }

    const isSuperAdmin = user && (AuthManager.hasRole('admin', user) || AuthManager.hasRole('superadmin', user));
    const activeWs = AuthManager.getActiveWorkspace();

    if (isSuperAdmin && (!activeWs || activeWs.role_name !== 'support_session')) {
      await SuperAdminUI.render(workspace);
      return;
    }

    const isStaff = !user || (AuthManager && typeof AuthManager.isOwnerOrManager === 'function' ? AuthManager.isOwnerOrManager(user) : false);

    // Pure Tenant Portal Overview (BUG-19: avoids 403 calls to owner/manager analytics & properties)
    if (user && !isStaff) {
      const tenantName = user.full_name || 'Tenant';
      workspace.innerHTML = `
        <div class="space-y-6 animate-fade-in" id="tenant-overview-dashboard">
          <div class="bg-white p-6 sm:p-8 rounded-2xl border border-slate-200 shadow-card">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div>
                <span class="inline-block text-xs font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 mb-2">Tenant Portal</span>
                <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 mb-2">Welcome back, ${tenantName}</h1>
                <p class="text-sm text-slate-600 max-w-xl">View your rent statements and receipts, track shared household expenses, report maintenance issues, and manage your roommate preferences.</p>
              </div>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover transition-all flex flex-col justify-between space-y-4">
              <div>
                <div class="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 flex items-center justify-center mb-3">
                  <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                </div>
                <h3 class="text-base font-bold text-slate-900 mb-1">My Rent & Receipts</h3>
                <p class="text-xs text-slate-500 leading-relaxed">Check rent charges, payment history, receipts, and security deposit status.</p>
              </div>
              <button id="btn-tenant-goto-finance" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 shadow-sm transition-colors flex items-center justify-center gap-1.5">
                <span>Open Rent & Billing</span>
                <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
              </button>
            </div>

            <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover transition-all flex flex-col justify-between space-y-4">
              <div>
                <div class="w-10 h-10 rounded-xl bg-amber-50 border border-amber-200 text-amber-700 flex items-center justify-center mb-3">
                  <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                </div>
                <h3 class="text-base font-bold text-slate-900 mb-1">Maintenance Requests</h3>
                <p class="text-xs text-slate-500 leading-relaxed">Report property issues and track active repair work orders.</p>
              </div>
              <button id="btn-tenant-goto-maintenance" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 shadow-sm transition-colors flex items-center justify-center gap-1.5">
                <span>Open Maintenance</span>
                <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
              </button>
            </div>

            <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover transition-all flex flex-col justify-between space-y-4">
              <div>
                <div class="w-10 h-10 rounded-xl bg-sky-50 border border-sky-200 text-sky-700 flex items-center justify-center mb-3">
                  <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/></svg>
                </div>
                <h3 class="text-base font-bold text-slate-900 mb-1">Roommate & Shared Bills</h3>
                <p class="text-xs text-slate-500 leading-relaxed">Manage living preferences, consent controls, and shared household expenses.</p>
              </div>
              <button id="btn-tenant-goto-roommates" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 shadow-sm transition-colors flex items-center justify-center gap-1.5">
                <span>Open Roommates</span>
                <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
              </button>
            </div>
          </div>
        </div>
      `;

      workspace.querySelector('#btn-tenant-goto-finance')?.addEventListener('click', () => this.navigateTo('finance'));
      workspace.querySelector('#btn-tenant-goto-maintenance')?.addEventListener('click', () => this.navigateTo('maintenance'));
      workspace.querySelector('#btn-tenant-goto-roommates')?.addEventListener('click', () => this.navigateTo('roommates'));
      return;
    }

    workspace.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <div class="py-16 text-center text-slate-500">
          <svg class="animate-spin w-8 h-8 text-emerald-600 mx-auto mb-3" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
          <p class="text-sm font-medium">Loading portfolio overview...</p>
        </div>
      </div>
    `;

    let stats = {
      total_properties: 0,
      total_buildings: 0,
      total_units: 0,
      total_rooms: 0,
      total_beds: 0,
      total_capacity: 0,
      occupancy_rate: 0,
      active_tenancies: 0,
      rent_charged_period: 0,
      rent_collected_period: 0,
      outstanding_rent: 0,
      open_maintenance_requests: 0,
    };

    try {
      const overviewData = await APIClient.get('/analytics/overview');
      if (overviewData) {
        stats = { ...stats, ...overviewData };
      }
    } catch (e) {
      try {
        const propData = await APIClient.get('/properties?limit=100');
        const items = propData?.data || (Array.isArray(propData) ? propData : []);
        stats.total_properties = items.length;
        items.forEach(p => {
          stats.total_buildings += (p.buildings_count || 0);
          stats.total_units += (p.units_count || 0);
          stats.total_rooms += (p.rooms_count || 0);
          stats.total_beds += (p.beds_count || 0);
        });
      } catch (err) {
        console.warn('Could not load fallback property counts:', err);
      }
    }

    // Abort rendering overview if user already navigated to another section (BUG-20)
    if (this.currentView !== 'overview') {
      return;
    }

    const userName = user?.full_name || 'Property Owner';

    workspace.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Welcome Hero -->
        <div class="bg-white p-6 sm:p-8 rounded-2xl border border-slate-200 shadow-card relative overflow-hidden">
          <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div>
              <div class="flex items-center gap-2 mb-2">
                <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">Portfolio Hub</span>
              </div>
              <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight mb-2">Welcome back, ${userName}</h1>
              <p class="text-sm text-slate-600 max-w-xl">Monitor your real estate portfolio, oversee units and rooms hierarchy, manage tenancies, and track rent collection.</p>
            </div>
            <div class="flex flex-wrap items-center gap-3">
              <button id="btn-overview-add-property" class="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl transition-all shadow-md shadow-emerald-700/20 flex items-center gap-2">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                <span>Add Property</span>
              </button>
              <button id="btn-overview-view-properties" class="px-4 py-2.5 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl transition-all border border-slate-300 shadow-sm flex items-center gap-2">
                <span>View Portfolio</span>
                <svg class="w-4 h-4 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
              </button>
            </div>
          </div>
        </div>

        <!-- KPI Metrics Grid -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <!-- Properties & Buildings -->
          <div id="card-kpi-properties" class="bg-white p-5 rounded-2xl border border-slate-200 shadow-card hover:border-slate-300 hover:shadow-card-hover space-y-2 cursor-pointer transition-all group" role="button" tabindex="0" title="View Properties">
            <div class="flex items-center justify-between">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Properties</span>
              <div class="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center group-hover:bg-emerald-100 transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
              </div>
            </div>
            <div class="text-3xl font-extrabold text-slate-900">${stats.total_properties}</div>
            <div class="text-xs text-slate-500 font-medium">${stats.total_buildings} Buildings across portfolio</div>
          </div>

          <!-- Units & Apartments -->
          <div id="card-kpi-units" class="bg-white p-5 rounded-2xl border border-slate-200 shadow-card hover:border-slate-300 hover:shadow-card-hover space-y-2 cursor-pointer transition-all group" role="button" tabindex="0" title="View Units">
            <div class="flex items-center justify-between">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Units / Flats</span>
              <div class="w-8 h-8 rounded-lg bg-teal-50 text-teal-700 flex items-center justify-center group-hover:bg-teal-100 transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
              </div>
            </div>
            <div class="text-3xl font-extrabold text-slate-900">${stats.total_units}</div>
            <div class="text-xs text-slate-500 font-medium">Total apartment units</div>
          </div>

          <!-- Rooms & Beds -->
          <div id="card-kpi-rooms" class="bg-white p-5 rounded-2xl border border-slate-200 shadow-card hover:border-slate-300 hover:shadow-card-hover space-y-2 cursor-pointer transition-all group" role="button" tabindex="0" title="View Rooms & Beds">
            <div class="flex items-center justify-between">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Rooms & Beds</span>
              <div class="w-8 h-8 rounded-lg bg-sky-50 text-sky-700 flex items-center justify-center group-hover:bg-sky-100 transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 14v3m4-3v3m4-3v3M3 21h18M3 10h18M3 7l9-4 9 4M4 10h16v11H4V10z"/></svg>
              </div>
            </div>
            <div class="text-3xl font-extrabold text-slate-900">${stats.total_rooms} <span class="text-sm font-normal text-slate-500">Rooms</span></div>
            <div class="text-xs text-slate-500 font-medium">${stats.total_beds} Beds • ${stats.total_capacity || stats.total_rooms} Capacity</div>
          </div>

          <!-- Occupancy & Leases -->
          <div id="card-kpi-occupancy" class="bg-white p-5 rounded-2xl border border-slate-200 shadow-card hover:border-slate-300 hover:shadow-card-hover space-y-2 cursor-pointer transition-all group" role="button" tabindex="0" title="View Occupancy Analytics">
            <div class="flex items-center justify-between">
              <span class="text-xs font-semibold text-slate-500 uppercase tracking-wider">Occupancy</span>
              <div class="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center group-hover:bg-emerald-100 transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              </div>
            </div>
            <div class="text-3xl font-extrabold text-slate-900">${stats.occupancy_rate || 0}%</div>
            <div class="flex items-center justify-between text-xs text-slate-500 font-medium">
              <span>${stats.active_tenancies || 0} Active tenancies</span>
              <span class="text-emerald-700 group-hover:translate-x-0.5 transition-transform flex items-center gap-1 font-semibold text-[11px]">View Occupancy &rarr;</span>
            </div>
          </div>
        </div>

        <!-- Quick Access Hub -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
          <!-- Property Hierarchy Management -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover flex flex-col justify-between space-y-4 transition-all">
            <div>
              <div class="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-700 mb-3">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
              </div>
              <h3 class="text-base font-bold text-slate-900 mb-1">Properties & Hierarchy</h3>
              <p class="text-xs text-slate-500 leading-relaxed">Configure buildings, apartment units, rooms, and bed spaces with real-time occupancy status.</p>
            </div>
            <button id="btn-card-goto-properties" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl transition-colors flex items-center justify-center gap-1.5 border border-slate-200 shadow-sm">
              <span>Manage Properties</span>
              <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
            </button>
          </div>

          <!-- Tenants & Leases -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover flex flex-col justify-between space-y-4 transition-all">
            <div>
              <div class="w-10 h-10 rounded-xl bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-700 mb-3">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"/></svg>
              </div>
              <h3 class="text-base font-bold text-slate-900 mb-1">Tenants & Leases</h3>
              <p class="text-xs text-slate-500 leading-relaxed">Register new tenants, assign rooms or beds, track active leases, and manage move-ins / move-outs.</p>
            </div>
            <button id="btn-card-goto-tenants" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl transition-colors flex items-center justify-center gap-1.5 border border-slate-200 shadow-sm">
              <span>Manage Tenants</span>
              <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
            </button>
          </div>

          <!-- Rent & Billing -->
          <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:shadow-card-hover flex flex-col justify-between space-y-4 transition-all">
            <div>
              <div class="w-10 h-10 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-700 mb-3">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              </div>
              <h3 class="text-base font-bold text-slate-900 mb-1">Rent & Billing</h3>
              <p class="text-xs text-slate-500 leading-relaxed">Generate recurring rent charges, record tenant payments, manage security deposits, and view receipts.</p>
            </div>
            <button id="btn-card-goto-finance" class="w-full py-2.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-semibold rounded-xl transition-colors flex items-center justify-center gap-1.5 border border-slate-200 shadow-sm">
              <span>View Financials</span>
              <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
            </button>
          </div>
        </div>
      </div>
    `;

    // Bind action events safely
    workspace.querySelector('#btn-overview-add-property')?.addEventListener('click', () => {
      PropertyManagerUI.openCreateModal(() => this.renderOverview(workspace));
    });
    workspace.querySelector('#btn-overview-view-properties')?.addEventListener('click', () => {
      this.navigateTo('properties');
    });
    workspace.querySelector('#btn-card-goto-properties')?.addEventListener('click', () => {
      this.navigateTo('properties');
    });
    workspace.querySelector('#btn-card-goto-tenants')?.addEventListener('click', () => {
      this.navigateTo('tenants');
    });
    workspace.querySelector('#btn-card-goto-finance')?.addEventListener('click', () => {
      this.navigateTo('finance');
    });

    // KPI card shortcut navigation (BUG-17)
    workspace.querySelector('#card-kpi-properties')?.addEventListener('click', () => {
      this.navigateTo('properties');
    });
    workspace.querySelector('#card-kpi-units')?.addEventListener('click', () => {
      this.navigateTo('properties');
    });
    workspace.querySelector('#card-kpi-rooms')?.addEventListener('click', () => {
      this.navigateTo('properties');
    });
    workspace.querySelector('#card-kpi-occupancy')?.addEventListener('click', () => {
      try {
        AnalyticsUI.activeTab = 'occupancy';
      } catch (e) {
        console.warn('Could not set Analytics active tab:', e);
      }
      this.navigateTo('analytics');
    });
  }
}

