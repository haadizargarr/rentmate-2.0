/**
 * Script to capture Phase 15.6 UX screenshots of simplified Team Members & Roles & Access.
 */
import fs from 'node:fs';
import path from 'node:path';

const EVIDENCE_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence/phase_15_6';
const BASE_URL = 'http://127.0.0.1:8000';

class CDPTarget {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.idCounter = 1;
    this.pending = new Map();
    this.consoleErrors = [];
  }

  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((resolve, reject) => {
      this.ws.onopen = resolve;
      this.ws.onerror = reject;
    });
    this.ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.id && this.pending.has(data.id)) {
        const { resolve, reject } = this.pending.get(data.id);
        this.pending.delete(data.id);
        if (data.error) reject(new Error(JSON.stringify(data.error)));
        else resolve(data.result);
      } else if (data.method === 'Runtime.consoleAPICalled' && data.params.type === 'error') {
        const text = data.params.args.map((a) => a.value || a.description || '').join(' ');
        this.consoleErrors.push(text);
      } else if (data.method === 'Log.entryAdded' && data.params.entry.level === 'error') {
        this.consoleErrors.push(data.params.entry.text);
      }
    };
  }

  send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = this.idCounter++;
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async enablePage(width = 1440, height = 900, mobile = false) {
    await this.send('Page.enable');
    await this.send('Runtime.enable');
    await this.send('Log.enable');
    await this.send('Network.enable');
    await this.send('Network.setCacheDisabled', { cacheDisabled: true });
    await this.send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor: 1,
      mobile,
    });
  }

  async evaluate(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression: `(() => { ${expression} })()`,
      returnByValue: true,
      awaitPromise: true,
    });
    if (res.exceptionDetails) {
      throw new Error(`Eval error: ${JSON.stringify(res.exceptionDetails)}`);
    }
    return res.result ? res.result.value : null;
  }

  async waitFor(predicateExpr, timeoutMs = 15000, intervalMs = 200) {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const val = await this.evaluate(`return !!(${predicateExpr});`);
      if (val) return val;
      await new Promise((r) => setTimeout(r, intervalMs));
    }
    throw new Error(`Timeout waiting for: ${predicateExpr}`);
  }

  async screenshot(filename) {
    const { data } = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    const fullPath = path.join(EVIDENCE_DIR, filename);
    fs.writeFileSync(fullPath, Buffer.from(data, 'base64'));
    console.log(`  [Phase 15.6 Captured] ${filename}`);
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function openFreshTab(width = 1440, height = 900, mobile = false) {
  const res = await fetch('http://127.0.0.1:9222/json/new?' + encodeURIComponent(BASE_URL), {
    method: 'PUT',
  });
  const target = await res.json();
  const cdp = new CDPTarget(target.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.enablePage(width, height, mobile);
  return { cdp, targetId: target.id };
}

async function closeTab(targetId) {
  try {
    await fetch(`http://127.0.0.1:9222/json/close/${targetId}`);
  } catch (e) {}
}

async function main() {
  console.log('--- STARTING PHASE 15.6 UX BROWSER QA & EVIDENCE CAPTURE ---');

  let tab = await openFreshTab();
  try {
    // 0. Initial Clean Login as Owner
    await tab.cdp.evaluate(`localStorage.clear(); sessionStorage.clear(); window.location.reload();`);
    await tab.cdp.waitFor(`document.querySelector('#form-login') !== null`);
    await tab.cdp.evaluate(`
      document.querySelector('#input-login-email').value = 'owner@example.com';
      document.querySelector('#input-login-password').value = 'OwnerPass123!';
      document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);
    await tab.cdp.waitFor(`document.querySelector('#nav-overview') !== null`);
    await new Promise((r) => setTimeout(r, 1200));

    // 1. Team Members View (ux_01_team_members.png)
    console.log('Testing 1: Team Members overview...');
    await tab.cdp.evaluate(`document.querySelector('#nav-users').click();`);
    await tab.cdp.waitFor(`document.querySelector('#user-management-root') !== null && document.querySelector('#btn-invite-user') !== null`);
    await new Promise((r) => setTimeout(r, 1200));
    await tab.cdp.screenshot('ux_01_team_members.png');

    // 2. Guided 4-Step Invitation Wizard (ux_02_invite_wizard.png)
    console.log('Testing 2: Guided 4-step invitation wizard...');
    await tab.cdp.evaluate(`document.querySelector('#btn-invite-user').click();`);
    await tab.cdp.waitFor(`document.querySelector('#wizard-container') !== null`);
    await new Promise((r) => setTimeout(r, 400));
    // Fill Step 1
    await tab.cdp.evaluate(`
      document.querySelector('#wizard-name').value = 'Kavita Rao';
      document.querySelector('#wizard-email').value = 'kavita.rao@example.com';
      document.querySelector('#wizard-phone').value = '+91-9876543210';
      document.querySelector('#wizard-btn-next').click();
    `);
    await new Promise((r) => setTimeout(r, 400));
    // Step 2: Role selection (Property Manager)
    await tab.cdp.evaluate(`
      const pmRadio = document.querySelector('input[name="wizard-role"][value="property_manager"]');
      if (pmRadio) {
        pmRadio.checked = true;
        pmRadio.dispatchEvent(new Event('change', { bubbles: true }));
      }
      document.querySelector('#wizard-btn-next').click();
    `);
    await new Promise((r) => setTimeout(r, 400));
    // Step 3: Property selection
    await tab.cdp.evaluate(`
      const propRadios = document.querySelectorAll('input[name="wizard-property"]');
      if (propRadios.length > 1) propRadios[1].checked = true;
      document.querySelector('#wizard-btn-next').click();
    `);
    await new Promise((r) => setTimeout(r, 600));
    // Now on Step 4: Review
    await tab.cdp.screenshot('ux_02_invite_wizard.png');

    // 3. Invitation Link Generated Ready Modal (ux_03_invite_link_ready.png)
    console.log('Testing 3: Submitting invitation & generating single-use link...');
    await tab.cdp.evaluate(`document.querySelector('#wizard-btn-submit').click();`);
    await tab.cdp.waitFor(`document.querySelector('#invite-link-result') !== null`, 15000);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('ux_03_invite_link_ready.png');

    // Close the invite link modal
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 600));

    // 4. Team Member Profile Modal with Collapsible Advanced Access (ux_04_user_profile.png)
    console.log('Testing 4: Team Member Profile modal...');
    await tab.cdp.evaluate(`
      const profileBtn = document.querySelector('.btn-view-profile');
      if (profileBtn) profileBtn.click();
    `);
    await tab.cdp.waitFor(`document.querySelector('#user-profile-modal-root') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('ux_04_user_profile.png');

    // 5. Dedicated Edit Access Modal (ux_05_edit_access.png)
    console.log('Testing 5: Edit Access modal for role and property assignment...');
    await tab.cdp.evaluate(`
      const editAccessBtn = document.querySelector('#btn-modal-edit-access');
      if (editAccessBtn) editAccessBtn.click();
    `);
    await tab.cdp.waitFor(`document.querySelector('#form-edit-access') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('ux_05_edit_access.png');

    // Close modal
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 600));

    // 6. Roles & Access Card Overview (ux_06_roles_overview.png)
    console.log('Testing 6: Roles & Access card overview...');
    await tab.cdp.evaluate(`document.querySelector('#nav-roles').click();`);
    await tab.cdp.waitFor(`document.querySelector('#rbac-roles-table-panel') !== null`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('ux_06_roles_overview.png');

    // 7. Custom Role Creation Wizard with Pre-Configured Templates (ux_07_create_role_wizard.png)
    console.log('Testing 7: Custom role creation wizard with templates...');
    await tab.cdp.evaluate(`document.querySelector('#btn-create-custom-role').click();`);
    await tab.cdp.waitFor(`document.querySelector('#form-create-custom-role') !== null`);
    await tab.cdp.evaluate(`
      const nameInput = document.querySelector('#input-role-display-name');
      if (nameInput) nameInput.value = 'Finance & Accounts Specialist';
      const descInput = document.querySelector('#input-role-description');
      if (descInput) descInput.value = 'Manages rent invoicing, tenant payments, deposit releases, and financial reconciliations.';
      const finTemplate = document.querySelector('input[name="role_template"][value="finance_assistant"]');
      if (finTemplate) {
        finTemplate.checked = true;
        finTemplate.dispatchEvent(new Event('change', { bubbles: true }));
      }
    `);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('ux_07_create_role_wizard.png');

    // Close modal
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 600));

    // 8. Advanced Permissions 12-Category Progressive Disclosure (ux_08_advanced_permissions.png)
    console.log('Testing 8: Advanced Permissions 12 collapsible categories...');
    await tab.cdp.evaluate(`document.querySelector('#tab-rbac-matrix').click();`);
    await tab.cdp.waitFor(`document.querySelector('#rbac-categories-accordion') !== null`);
    await new Promise((r) => setTimeout(r, 800));
    // Select Property Manager role to show realistic permission checkboxes
    await tab.cdp.evaluate(`
      const sel = document.querySelector('#select-matrix-role');
      if (sel) {
        for (let i = 0; i < sel.options.length; i++) {
          if (sel.options[i].text.toLowerCase().includes('manager')) {
            sel.selectedIndex = i;
            sel.dispatchEvent(new Event('change', { bubbles: true }));
            break;
          }
        }
      }
    `);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('ux_08_advanced_permissions.png');

    // 9. Individual Access Overrides (3-State Controls) (ux_09_user_overrides.png)
    console.log('Testing 9: Individual Access Overrides modal with 3-state controls...');
    // Navigate back to Team Members, click profile of a user, then click Advanced Access Overrides
    await tab.cdp.evaluate(`document.querySelector('#nav-users').click();`);
    await tab.cdp.waitFor(`document.querySelector('#user-management-root') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.evaluate(`
      // Find a non-owner row or first profile button
      const rows = document.querySelectorAll('#user-management-content tbody tr');
      let targetBtn = null;
      for (const row of rows) {
        if (!row.textContent.includes('Superadmin') && !row.textContent.includes('Property Owner')) {
          targetBtn = row.querySelector('.btn-view-profile');
          if (targetBtn) break;
        }
      }
      if (!targetBtn) targetBtn = document.querySelector('.btn-view-profile');
      if (targetBtn) targetBtn.click();
    `);
    await tab.cdp.waitFor(`document.querySelector('#btn-modal-advanced-access') !== null`);
    await new Promise((r) => setTimeout(r, 400));
    await tab.cdp.evaluate(`document.querySelector('#btn-modal-advanced-access').click();`);
    await tab.cdp.waitFor(`document.querySelector('#user-access-modal-content') !== null`, 15000);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('ux_09_user_overrides.png');

    // Close modal
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 600));

    // 10. Property Manager Delegation Policy (ux_10_manager_delegation.png)
    console.log('Testing 10: Property Manager Delegation Policy tab...');
    await tab.cdp.evaluate(`document.querySelector('#nav-roles').click();`);
    await tab.cdp.waitFor(`document.querySelector('#tab-rbac-delegation') !== null`);
    await tab.cdp.evaluate(`document.querySelector('#tab-rbac-delegation').click();`);
    await tab.cdp.waitFor(`document.querySelector('#rbac-delegation-panel') !== null`);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('ux_10_manager_delegation.png');

    // 11. Access Activity Audit Logs (ux_11_access_activity.png)
    console.log('Testing 11: Access Activity audit logs tab...');
    await tab.cdp.evaluate(`document.querySelector('#tab-rbac-audit').click();`);
    await tab.cdp.waitFor(`document.querySelector('#rbac-audit-logs-panel') !== null`);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('ux_11_access_activity.png');

  } finally {
    await closeTab(tab.targetId);
  }

  // 12. Tenant Login Verification & Access Restriction (ux_12_tenant_restricted.png)
  console.log('Testing 12: Tenant Login & restricted access verification...');
  let tenantTab = await openFreshTab();
  try {
    await tenantTab.cdp.evaluate(`localStorage.clear(); sessionStorage.clear(); window.location.reload();`);
    await tenantTab.cdp.waitFor(`document.querySelector('#form-login') !== null`);
    await tenantTab.cdp.evaluate(`
      document.querySelector('#input-login-email').value = 'tenant1@example.com';
      document.querySelector('#input-login-password').value = 'TenantPass123!';
      document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);
    await tenantTab.cdp.waitFor(`document.querySelector('#tenant-overview-dashboard') !== null`);
    await new Promise((r) => setTimeout(r, 1000));

    // Attempt direct navigation to users management page via internal navigation event
    await tenantTab.cdp.evaluate(`
      window.dispatchEvent(new CustomEvent('rentmate:navigate', { detail: { view: 'users' } }));
    `);
    await tenantTab.cdp.waitFor(`document.querySelector('#users-access-restricted') !== null`, 10000);
    await new Promise((r) => setTimeout(r, 800));
    await tenantTab.cdp.screenshot('ux_12_tenant_restricted.png');

  } finally {
    await closeTab(tenantTab.targetId);
  }

  console.log('--- ALL 12 PHASE 15.6 UX WORKFLOW SCREENSHOTS CAPTURED SUCCESSFULLY! ---');
}

main().catch((err) => {
  console.error('Phase 15.6 screenshot capture error:', err);
  process.exit(1);
});
