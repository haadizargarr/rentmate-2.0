/**
 * Phase 10: In-App Notifications & Alerts UI Module
 *
 * Provides notification bell with live unread badge, interactive notification panel,
 * read/unread transitions, safe internal routing, and periodic background sync.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';

export class NotificationUI {
  static pollTimer = null;
  static activeFilter = 'all'; // 'all' | 'unread'
  static unreadCount = 0;
  static isOpen = false;

  static init() {
    this.bindBellEvents();
    this.refreshUnreadCount();

    // Clear any previous timer and set modest polling interval (45s)
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
    }
    this.pollTimer = setInterval(() => {
      this.refreshUnreadCount();
      if (this.isOpen) {
        this.loadNotificationList();
      }
    }, 45000);
  }

  static destroy() {
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
  }

  static bindBellEvents() {
    const bellBtn = document.querySelector('#btn-notifications-bell');
    const dropdown = document.querySelector('#notification-dropdown');

    if (bellBtn && dropdown) {
      bellBtn.onclick = (e) => {
        e.stopPropagation();
        this.toggleDropdown();
      };

      // Close when clicking outside
      document.addEventListener('click', (e) => {
        if (this.isOpen && !dropdown.contains(e.target) && !bellBtn.contains(e.target)) {
          this.closeDropdown();
        }
      });
    }
  }

  static toggleDropdown() {
    if (this.isOpen) {
      this.closeDropdown();
    } else {
      this.openDropdown();
    }
  }

  static openDropdown() {
    const dropdown = document.querySelector('#notification-dropdown');
    if (!dropdown) return;
    this.isOpen = true;
    dropdown.classList.remove('hidden');
    this.renderDropdownShell(dropdown);
    this.loadNotificationList();
  }

  static closeDropdown() {
    const dropdown = document.querySelector('#notification-dropdown');
    if (!dropdown) return;
    this.isOpen = false;
    dropdown.classList.add('hidden');
  }

  static async refreshUnreadCount() {
    try {
      const res = await APIClient.get('/notifications/unread-count');
      const count = Math.max(0, parseInt(res.unread_count || 0, 10));
      this.unreadCount = count;
      this.updateBadges(count);
    } catch {
      // Background sync errors are silent to avoid spamming toasts
    }
  }

  static updateBadges(count) {
    const bellBadge = document.querySelector('#notification-badge');
    const navBadge = document.querySelector('#nav-notification-badge');

    if (bellBadge) {
      if (count > 0) {
        bellBadge.textContent = count > 99 ? '99+' : count;
        bellBadge.classList.remove('hidden');
      } else {
        bellBadge.classList.add('hidden');
      }
    }

    if (navBadge) {
      if (count > 0) {
        navBadge.textContent = count > 99 ? '99+' : count;
        navBadge.classList.remove('hidden');
      } else {
        navBadge.classList.add('hidden');
      }
    }
  }

  static renderDropdownShell(container) {
    container.innerHTML = `
      <div class="flex flex-col max-h-[500px]">
        <!-- Header -->
        <div class="p-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div class="flex items-center gap-2">
            <h3 class="text-sm font-bold text-slate-900">Notifications</h3>
            <span id="panel-unread-pill" class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 ${this.unreadCount === 0 ? 'hidden' : ''}">
              ${this.unreadCount} unread
            </span>
          </div>
          <button id="btn-mark-all-read" class="text-xs text-emerald-600 hover:text-emerald-700 font-semibold transition-colors disabled:opacity-50">
            Mark all read
          </button>
        </div>

        <!-- Filter tabs -->
        <div class="flex items-center gap-2 px-4 py-2 border-b border-slate-200 bg-slate-50/50 text-xs">
          <button id="tab-notif-all" class="px-2.5 py-1 rounded-lg font-semibold transition-all ${this.activeFilter === 'all' ? 'bg-white text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-500 hover:text-slate-800'}">
            All
          </button>
          <button id="tab-notif-unread" class="px-2.5 py-1 rounded-lg font-semibold transition-all ${this.activeFilter === 'unread' ? 'bg-white text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-500 hover:text-slate-800'}">
            Unread
          </button>
        </div>

        <!-- Notification list body -->
        <div id="notification-items-container" class="overflow-y-auto flex-1 divide-y divide-slate-100 p-1">
          <div class="p-8 text-center text-slate-500 text-xs flex flex-col items-center gap-2">
            <div class="animate-spin w-5 h-5 border-2 border-emerald-600 border-t-transparent rounded-full"></div>
            <span>Loading notifications...</span>
          </div>
        </div>
      </div>
    `;

    // Bind header actions
    container.querySelector('#btn-mark-all-read').onclick = async () => {
      try {
        await APIClient.post('/notifications/mark-all-read', {});
        Toast.success('All notifications marked as read.');
        this.unreadCount = 0;
        this.updateBadges(0);
        this.loadNotificationList();
      } catch (err) {
        Toast.error(err.message || 'Failed to mark all as read.');
      }
    };

    container.querySelector('#tab-notif-all').onclick = () => {
      this.activeFilter = 'all';
      this.renderDropdownShell(container);
      this.loadNotificationList();
    };

    container.querySelector('#tab-notif-unread').onclick = () => {
      this.activeFilter = 'unread';
      this.renderDropdownShell(container);
      this.loadNotificationList();
    };
  }

  static async loadNotificationList() {
    const listContainer = document.querySelector('#notification-items-container');
    if (!listContainer) return;

    try {
      const isReadParam = this.activeFilter === 'unread' ? false : undefined;
      const query = isReadParam !== undefined ? `?is_read=${isReadParam}&limit=25` : '?limit=25';
      const res = await APIClient.get(`/notifications${query}`);

      this.unreadCount = res.unread_count || 0;
      this.updateBadges(this.unreadCount);

      const pill = document.querySelector('#panel-unread-pill');
      if (pill) {
        if (this.unreadCount > 0) {
          pill.textContent = `${this.unreadCount} unread`;
          pill.classList.remove('hidden');
        } else {
          pill.classList.add('hidden');
        }
      }

      if (!res.items || res.items.length === 0) {
        listContainer.innerHTML = `
          <div class="p-8 text-center text-slate-500 text-xs flex flex-col items-center gap-2">
            <div class="w-10 h-10 rounded-2xl bg-slate-50 border border-slate-200 flex items-center justify-center text-slate-400 mb-1">
              <svg class="w-5 h-5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/></svg>
            </div>
            <p class="font-semibold text-slate-800">No notifications</p>
            <p class="text-[11px] text-slate-500">You're all caught up!</p>
          </div>
        `;
        return;
      }

      listContainer.innerHTML = res.items
        .map((item) => this.renderNotificationCard(item))
        .join('');

      this.bindCardEvents(listContainer);
    } catch (err) {
      listContainer.innerHTML = `
        <div class="p-6 text-center text-rose-600 text-xs space-y-2">
          <p>Failed to load notifications.</p>
          <button id="btn-retry-notifs" class="px-3 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold">
            Retry
          </button>
        </div>
      `;
      const retryBtn = listContainer.querySelector('#btn-retry-notifs');
      if (retryBtn) retryBtn.onclick = () => this.loadNotificationList();
    }
  }

  static renderNotificationCard(item) {
    const isUnread = !item.is_read;
    const timeAgo = this.formatRelativeTime(item.created_at);
    const badgeColor = this.getTypeBadgeColor(item.notification_type);

    return `
      <div class="notif-card p-3.5 hover:bg-slate-50/80 transition-colors flex items-start gap-3 cursor-pointer group ${isUnread ? 'bg-emerald-50/30 border-l-2 border-emerald-500' : ''}" data-id="${item.id}" data-route="${item.target_route || ''}" data-read="${item.is_read}">
        <div class="w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${isUnread ? 'bg-emerald-500 ring-4 ring-emerald-100' : 'bg-transparent'}"></div>
        <div class="flex-1 min-w-0 space-y-1">
          <div class="flex items-center justify-between gap-2">
            <span class="text-[10px] font-bold px-1.5 py-0.5 rounded ${badgeColor}">
              ${this.formatTypeLabel(item.notification_type)}
            </span>
            <span class="text-[10px] text-slate-400 font-medium">${timeAgo}</span>
          </div>
          <h4 class="text-xs font-bold text-slate-900 truncate group-hover:text-emerald-700 transition-colors">
            ${this.escapeHtml(item.title)}
          </h4>
          <p class="text-[11px] text-slate-600 line-clamp-2 leading-relaxed">
            ${this.escapeHtml(item.message)}
          </p>
        </div>
        <div class="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
          <button class="btn-toggle-read p-1 text-slate-400 hover:text-emerald-700 rounded hover:bg-slate-100" title="${isUnread ? 'Mark read' : 'Mark unread'}">
            ${isUnread ? '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>' : '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6"/></svg>'}
          </button>
          <button class="btn-dismiss p-1 text-slate-400 hover:text-rose-600 rounded hover:bg-slate-100" title="Dismiss">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
      </div>
    `;
  }

  static bindCardEvents(container) {
    container.querySelectorAll('.notif-card').forEach((card) => {
      const notifId = card.dataset.id;
      const targetRoute = card.dataset.route;
      const isRead = card.dataset.read === 'true';

      // Click card to mark read and navigate
      card.onclick = async (e) => {
        if (e.target.closest('.btn-toggle-read') || e.target.closest('.btn-dismiss')) {
          return;
        }

        if (!isRead) {
          try {
            await APIClient.patch(`/notifications/${notifId}/read`, {});
            this.refreshUnreadCount();
          } catch {
            // Non-critical
          }
        }

        this.closeDropdown();

        // Safe internal destination validation
        const safeRoutes = new Set([
          'properties',
          'tenants',
          'households',
          'expenses',
          'finance',
          'maintenance',
          'documents',
        ]);
        if (targetRoute && safeRoutes.has(targetRoute)) {
          // Dynamic import or window event to avoid circular dependencies
          window.dispatchEvent(
            new CustomEvent('rentmate:navigate', { detail: { view: targetRoute } })
          );
        }
      };

      // Toggle read button
      const toggleReadBtn = card.querySelector('.btn-toggle-read');
      if (toggleReadBtn) {
        toggleReadBtn.onclick = async (e) => {
          e.stopPropagation();
          try {
            const action = isRead ? 'unread' : 'read';
            await APIClient.patch(`/notifications/${notifId}/${action}`, {});
            this.refreshUnreadCount();
            this.loadNotificationList();
          } catch (err) {
            Toast.error(err.message || 'Failed to update notification state.');
          }
        };
      }

      // Dismiss button
      const dismissBtn = card.querySelector('.btn-dismiss');
      if (dismissBtn) {
        dismissBtn.onclick = async (e) => {
          e.stopPropagation();
          try {
            await APIClient.delete(`/notifications/${notifId}`);
            this.refreshUnreadCount();
            this.loadNotificationList();
          } catch (err) {
            Toast.error(err.message || 'Failed to dismiss notification.');
          }
        };
      }
    });
  }

  static formatRelativeTime(dateStr) {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    const now = new Date();
    const diffSecs = Math.floor((now - date) / 1000);

    if (diffSecs < 60) return 'Just now';
    if (diffSecs < 3600) return `${Math.floor(diffSecs / 60)}m ago`;
    if (diffSecs < 86400) return `${Math.floor(diffSecs / 3600)}h ago`;
    if (diffSecs < 604800) return `${Math.floor(diffSecs / 86400)}d ago`;
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  static formatTypeLabel(type) {
    if (!type) return 'Alert';
    return type
      .replace(/_/g, ' ')
      .toLowerCase()
      .replace(/\b\w/g, (c) => c.toUpperCase());
  }

  static getTypeBadgeColor(type) {
    if (type?.startsWith('MAINTENANCE')) {
      return 'bg-amber-50 text-amber-700 border border-amber-200';
    }
    if (type?.startsWith('PAYMENT') || type?.startsWith('RENT')) {
      return 'bg-emerald-50 text-emerald-700 border border-emerald-200';
    }
    if (type?.startsWith('DOCUMENT')) {
      return 'bg-cyan-50 text-cyan-700 border border-cyan-200';
    }
    if (type?.startsWith('HOUSEHOLD') || type?.startsWith('EXPENSE')) {
      return 'bg-violet-50 text-violet-700 border border-violet-200';
    }
    return 'bg-slate-100 text-slate-700 border border-slate-200';
  }

  static escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  static async renderFullView(container) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Notification Center</h1>
            <p class="text-sm text-slate-500 mt-1">View and manage your real-time platform updates and alerts.</p>
          </div>
          <button id="btn-page-mark-all" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold shadow-sm transition-all flex items-center justify-center gap-1.5">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>
            <span>Mark All as Read</span>
          </button>
        </div>

        <div class="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs space-y-4">
          <div class="flex items-center justify-between border-b border-slate-200 pb-4">
            <div class="flex items-center gap-2">
              <button id="page-filter-all" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-all ${this.activeFilter === 'all' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900'}">
                All Updates
              </button>
              <button id="page-filter-unread" class="px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-all ${this.activeFilter === 'unread' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-xs' : 'text-slate-600 hover:text-slate-900'}">
                Unread Only
              </button>
            </div>
            <span id="page-unread-count" class="text-xs text-slate-500 font-medium"></span>
          </div>

          <div id="page-notifs-list" class="divide-y divide-slate-100 min-h-[300px]">
            <div class="py-12 text-center text-slate-400 text-sm animate-pulse">Loading updates...</div>
          </div>
        </div>
      </div>
    `;

    const loadPageItems = async () => {
      const listSlot = container.querySelector('#page-notifs-list');
      const countSlot = container.querySelector('#page-unread-count');
      try {
        const isReadParam = this.activeFilter === 'unread' ? false : undefined;
        const query = isReadParam !== undefined ? `?is_read=${isReadParam}&limit=50` : '?limit=50';
        const res = await APIClient.get(`/notifications${query}`);

        this.unreadCount = res.unread_count || 0;
        this.updateBadges(this.unreadCount);
        if (countSlot) {
          countSlot.textContent = `${this.unreadCount} unread of ${res.total} total`;
        }

        if (!res.items || res.items.length === 0) {
          listSlot.innerHTML = `
            <div class="py-16 text-center text-slate-500 space-y-2">
              <div class="w-12 h-12 rounded-2xl bg-emerald-50 border border-emerald-100 mx-auto flex items-center justify-center text-emerald-600 mb-2">
                <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/></svg>
              </div>
              <p class="font-semibold text-slate-800">No notifications found</p>
              <p class="text-xs text-slate-500">There are no updates matching your current filter.</p>
            </div>
          `;
          return;
        }

        listSlot.innerHTML = res.items.map((item) => this.renderNotificationCard(item)).join('');
        this.bindCardEvents(listSlot);
      } catch (err) {
        listSlot.innerHTML = `<div class="py-8 text-center text-rose-600 text-xs">Failed to load: ${err.message}</div>`;
      }
    };

    container.querySelector('#page-filter-all').onclick = () => {
      this.activeFilter = 'all';
      this.renderFullView(container);
    };

    container.querySelector('#page-filter-unread').onclick = () => {
      this.activeFilter = 'unread';
      this.renderFullView(container);
    };

    container.querySelector('#btn-page-mark-all').onclick = async () => {
      try {
        await APIClient.post('/notifications/mark-all-read', {});
        Toast.success('All notifications marked as read.');
        this.refreshUnreadCount();
        loadPageItems();
      } catch (err) {
        Toast.error(err.message || 'Failed to mark all as read.');
      }
    };

    loadPageItems();
  }
}
