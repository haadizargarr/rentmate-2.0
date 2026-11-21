/**
 * Platform Super Admin Console UI
 * Multi-tenant SaaS platform operations and controlled support sessions.
 */

import { APIClient } from '../api/client.js';
import { AuthManager } from '../auth/auth.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class SuperAdminUI {
  static async render(container) {
    if (!container) return;

    container.innerHTML = `
      <div class="space-y-6">
        <!-- Header -->
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-slate-200">
          <div>
            <div class="flex items-center gap-2.5">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-purple-100 text-purple-800 border border-purple-200">SUPER ADMIN</span>
              <h2 class="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">Platform Administration Console</h2>
            </div>
            <p class="text-sm text-slate-500 mt-1">Multi-tenant customer workspaces, aggregate telemetry and audited support access.</p>
          </div>
          <button id="btn-refresh-superadmin" class="btn-secondary self-start sm:self-auto flex items-center gap-1.5 text-xs">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
            Refresh
          </button>
        </div>

        <!-- Telemetry Cards -->
        <div id="superadmin-stats-container" class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
          <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm animate-pulse h-20"></div>
        </div>

        <!-- Active Support Sessions Panel -->
        <div id="superadmin-sessions-panel" class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div class="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between">
            <div class="flex items-center gap-2">
              <div class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping"></div>
              <h3 class="font-bold text-slate-900 text-sm sm:text-base">Active Support Access Sessions</h3>
            </div>
            <span id="badge-active-sessions" class="text-xs font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">0 active</span>
          </div>
          <div id="superadmin-sessions-content" class="p-4 text-xs text-slate-500">
            Checking active support sessions...
          </div>
        </div>

        <!-- Customer Workspaces Directory -->
        <div class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div class="p-4 sm:p-5 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 class="font-bold text-slate-900 text-sm sm:text-base">Customer Workspaces Directory</h3>
              <p class="text-xs text-slate-500 mt-0.5">Isolated customer accounts and organizational data boundaries.</p>
            </div>
            <div class="flex items-center gap-2">
              <input id="input-search-workspaces" type="text" placeholder="Search workspaces..." class="input-text text-xs py-1.5 px-3 w-48 sm:w-64" />
            </div>
          </div>
          <div id="superadmin-workspaces-content" class="overflow-x-auto">
            <div class="p-8 text-center text-slate-400 text-sm">Loading workspaces directory...</div>
          </div>
        </div>
      </div>
    `;

    document.querySelector('#btn-refresh-superadmin')?.addEventListener('click', () => {
      this.loadData();
    });

    document.querySelector('#input-search-workspaces')?.addEventListener('input', (e) => {
      this.filterWorkspaces(e.target.value);
    });

    await this.loadData();
  }

  static allWorkspaces = [];

  static async loadData() {
    await Promise.all([this.loadStats(), this.loadSessions(), this.loadWorkspaces()]);
  }

  static async loadStats() {
    const statsContainer = document.querySelector('#superadmin-stats-container');
    if (!statsContainer) return;

    try {
      const stats = await APIClient.get('/superadmin/stats');
      statsContainer.innerHTML = `
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Total Workspaces</div>
          <div class="text-2xl font-bold text-slate-900 mt-1">${stats.total_workspaces}</div>
          <div class="text-[10px] text-emerald-600 font-medium mt-0.5">${stats.active_workspaces} active</div>
        </div>
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Total Users</div>
          <div class="text-2xl font-bold text-slate-900 mt-1">${stats.total_users}</div>
          <div class="text-[10px] text-slate-400 font-medium mt-0.5">Platform accounts</div>
        </div>
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Properties</div>
          <div class="text-2xl font-bold text-slate-900 mt-1">${stats.total_properties}</div>
          <div class="text-[10px] text-slate-400 font-medium mt-0.5">Across all tenants</div>
        </div>
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Active Leases</div>
          <div class="text-2xl font-bold text-slate-900 mt-1">${stats.total_tenancies}</div>
          <div class="text-[10px] text-emerald-600 font-medium mt-0.5">Contract tenancies</div>
        </div>
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Support Sessions</div>
          <div class="text-2xl font-bold text-purple-600 mt-1">${stats.active_support_sessions}</div>
          <div class="text-[10px] text-purple-600 font-medium mt-0.5">Audited access</div>
        </div>
        <div class="p-4 bg-white rounded-xl border border-slate-200 shadow-sm">
          <div class="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Isolation Mode</div>
          <div class="text-lg font-bold text-emerald-700 mt-1">LOGICAL</div>
          <div class="text-[10px] text-slate-400 font-medium mt-0.5">PostgreSQL RLS-Ready</div>
        </div>
      `;
    } catch (e) {
      statsContainer.innerHTML = `<div class="col-span-full p-4 text-xs text-rose-500 bg-rose-50 rounded-lg">Failed to load platform stats: ${e.message}</div>`;
    }
  }

  static async loadSessions() {
    const sessionsPanel = document.querySelector('#superadmin-sessions-content');
    const badge = document.querySelector('#badge-active-sessions');
    if (!sessionsPanel) return;

    try {
      const sessions = await APIClient.get('/superadmin/support-sessions');
      if (badge) badge.textContent = `${sessions.length} active`;

      if (sessions.length === 0) {
        sessionsPanel.innerHTML = `
          <div class="p-4 text-center text-slate-400 text-xs">
            No active support sessions. Super Admin access to customer workspaces requires launching an explicit, audited support session.
          </div>
        `;
        return;
      }

      sessionsPanel.innerHTML = `
        <div class="divide-y divide-slate-100">
          ${sessions.map(s => {
            const exp = new Date(s.expires_at).toLocaleTimeString();
            return `
              <div class="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50/60 transition-colors">
                <div>
                  <div class="flex items-center gap-2">
                    <span class="font-bold text-slate-900 text-xs sm:text-sm">${s.workspace_name}</span>
                    <span class="px-2 py-0.5 rounded text-[10px] font-bold ${s.is_read_only ? 'bg-amber-100 text-amber-800' : 'bg-rose-100 text-rose-800'}">
                      ${s.is_read_only ? 'READ-ONLY' : 'ELEVATED WRITE'}
                    </span>
                  </div>
                  <div class="text-xs text-slate-600 mt-0.5"><span class="font-medium text-slate-500">Reason:</span> ${s.reason}</div>
                  <div class="text-[10px] text-slate-400 mt-0.5">Expires at ${exp}</div>
                </div>
                <div class="flex items-center gap-2">
                  <button data-session-enter="${s.workspace_id}" data-session-name="${s.workspace_name}" class="btn-primary text-xs py-1 px-3">
                    Enter Workspace
                  </button>
                  <button data-session-terminate="${s.id}" class="btn-secondary text-xs py-1 px-2.5 text-rose-600 hover:bg-rose-50 border-rose-200">
                    Terminate
                  </button>
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `;

      sessionsPanel.querySelectorAll('[data-session-enter]').forEach(btn => {
        btn.addEventListener('click', () => {
          const wsId = btn.getAttribute('data-session-enter');
          const wsName = btn.getAttribute('data-session-name');
          AuthManager.setActiveWorkspace({ id: wsId, name: wsName, role_name: 'support_session' });
          Toast.info(`Entered support session for ${wsName}`);
          window.location.reload();
        });
      });

      sessionsPanel.querySelectorAll('[data-session-terminate]').forEach(btn => {
        btn.addEventListener('click', async () => {
          const sessionId = btn.getAttribute('data-session-terminate');
          try {
            await APIClient.delete(`/superadmin/support-sessions/${sessionId}`);
            Toast.success('Support session terminated.');
            this.loadSessions();
            this.loadStats();
          } catch (e) {
            Toast.error('Could not terminate session: ' + e.message);
          }
        });
      });
    } catch (e) {
      sessionsPanel.innerHTML = `<div class="p-4 text-xs text-rose-500">Could not load support sessions: ${e.message}</div>`;
    }
  }

  static async loadWorkspaces() {
    const container = document.querySelector('#superadmin-workspaces-content');
    if (!container) return;

    try {
      const workspaces = await APIClient.get('/superadmin/workspaces');
      this.allWorkspaces = workspaces;
      this.renderWorkspacesTable(workspaces);
    } catch (e) {
      container.innerHTML = `<div class="p-8 text-center text-xs text-rose-500">Failed to load customer workspaces: ${e.message}</div>`;
    }
  }

  static filterWorkspaces(query) {
    const q = (query || '').toLowerCase().trim();
    if (!q) {
      this.renderWorkspacesTable(this.allWorkspaces);
      return;
    }
    const filtered = this.allWorkspaces.filter(ws =>
      ws.name.toLowerCase().includes(q) ||
      ws.slug.toLowerCase().includes(q)
    );
    this.renderWorkspacesTable(filtered);
  }

  static renderWorkspacesTable(workspaces) {
    const container = document.querySelector('#superadmin-workspaces-content');
    if (!container) return;

    if (!workspaces || workspaces.length === 0) {
      container.innerHTML = `<div class="p-8 text-center text-slate-400 text-xs">No workspaces found matching criteria.</div>`;
      return;
    }

    container.innerHTML = `
      <table class="w-full text-left border-collapse text-xs">
        <thead>
          <tr class="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[10px]">
            <th class="py-3 px-4">Workspace Name</th>
            <th class="py-3 px-4">Slug / Identifier</th>
            <th class="py-3 px-4">Properties</th>
            <th class="py-3 px-4">Members</th>
            <th class="py-3 px-4">Status</th>
            <th class="py-3 px-4">Created Date</th>
            <th class="py-3 px-4 text-right">Actions</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100 text-slate-700">
          ${workspaces.map(ws => `
            <tr class="hover:bg-slate-50/70 transition-colors">
              <td class="py-3 px-4">
                <div class="font-bold text-slate-900">${ws.name}</div>
                <div class="text-[10px] text-slate-400">ID: ${ws.id.substring(0, 8)}...</div>
              </td>
              <td class="py-3 px-4 font-mono text-[11px] text-slate-600">${ws.slug}</td>
              <td class="py-3 px-4 font-semibold text-slate-900">${ws.property_count || 0}</td>
              <td class="py-3 px-4 font-semibold text-slate-900">${ws.member_count || 0}</td>
              <td class="py-3 px-4">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${ws.is_active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600'}">
                  ${ws.is_active ? 'ACTIVE' : 'INACTIVE'}
                </span>
              </td>
              <td class="py-3 px-4 text-slate-500">${new Date(ws.created_at).toLocaleDateString()}</td>
              <td class="py-3 px-4 text-right">
                <button data-launch-support="${ws.id}" data-ws-name="${ws.name}" class="btn-secondary text-[11px] py-1 px-2.5 text-purple-700 hover:bg-purple-50 border-purple-200">
                  Launch Support Session
                </button>
              </td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    `;

    container.querySelectorAll('[data-launch-support]').forEach(btn => {
      btn.addEventListener('click', () => {
        const wsId = btn.getAttribute('data-launch-support');
        const wsName = btn.getAttribute('data-ws-name');
        this.openSupportSessionModal(wsId, wsName);
      });
    });
  }

  static openSupportSessionModal(workspaceId, workspaceName) {
    const modalContent = `
      <form id="form-support-session" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-700 mb-1">Target Customer Workspace</label>
          <input type="text" value="${workspaceName}" disabled class="input-text bg-slate-50 text-slate-500 cursor-not-allowed" />
        </div>

        <div>
          <label for="input-support-reason" class="block text-xs font-semibold text-slate-700 mb-1">
            Reason for Support Access <span class="text-rose-500">*</span>
          </label>
          <textarea id="input-support-reason" rows="3" required minlength="5" placeholder="e.g., Investigating customer billing discrepancy report ticket #4921" class="input-text text-xs"></textarea>
          <p class="text-[10px] text-slate-400 mt-1">This reason is permanently recorded in the platform security audit log.</p>
        </div>

        <div>
          <label for="select-support-duration" class="block text-xs font-semibold text-slate-700 mb-1">Session Duration</label>
          <select id="select-support-duration" class="input-text text-xs">
            <option value="30">30 minutes</option>
            <option value="60" selected>1 hour (Recommended)</option>
            <option value="120">2 hours</option>
            <option value="240">4 hours</option>
          </select>
        </div>

        <div class="p-3 bg-purple-50 rounded-xl border border-purple-100 flex items-start gap-2.5">
          <input id="check-read-only" type="checkbox" checked class="mt-0.5 rounded text-purple-600 focus:ring-purple-500 border-slate-300" />
          <div>
            <label for="check-read-only" class="text-xs font-bold text-purple-900 cursor-pointer">Enforce Read-Only Mode (Default)</label>
            <p class="text-[11px] text-purple-700 mt-0.5">Prevents destructive updates to customer property and tenancy records during diagnosis.</p>
          </div>
        </div>

        <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
          <button type="button" id="btn-cancel-modal" class="btn-secondary text-xs">Cancel</button>
          <button type="submit" id="btn-submit-support" class="btn-primary text-xs bg-purple-600 hover:bg-purple-700 border-purple-600">
            Authorize & Launch Session
          </button>
        </div>
      </form>
    `;

    const modal = Modal.show({
      title: 'Initiate Controlled Support Session',
      body: modalContent,
    });

    document.querySelector('#btn-cancel-modal')?.addEventListener('click', () => {
      Modal.close(modal);
    });

    document.querySelector('#form-support-session')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const reason = document.querySelector('#input-support-reason').value.trim();
      const duration = parseInt(document.querySelector('#select-support-duration').value, 10);
      const isReadOnly = document.querySelector('#check-read-only').checked;

      if (!reason || reason.length < 5) {
        Toast.error('Please provide a specific reason (at least 5 characters).');
        return;
      }

      const submitBtn = document.querySelector('#btn-submit-support');
      if (submitBtn) submitBtn.disabled = true;

      try {
        const session = await APIClient.post('/superadmin/support-sessions', {
          workspace_id: workspaceId,
          reason: reason,
          duration_minutes: duration,
          is_read_only: isReadOnly,
        });

        Modal.close(modal);
        Toast.success(`Support session authorized for ${workspaceName}!`);
        AuthManager.setActiveWorkspace({
          id: workspaceId,
          name: workspaceName,
          role_name: 'support_session',
        });
        window.location.reload();
      } catch (err) {
        Toast.error('Failed to initiate support session: ' + err.message);
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }
}
