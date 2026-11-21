/**
 * Script to capture redesign screenshots of all major RentMate pages.
 */
import fs from 'node:fs';
import path from 'node:path';

const EVIDENCE_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence/redesign';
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
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (res.exceptionDetails) {
      throw new Error(`Eval error: ${JSON.stringify(res.exceptionDetails)}`);
    }
    return res.result ? res.result.value : null;
  }

  async waitFor(predicateExpr, timeoutMs = 12000, intervalMs = 200) {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const val = await this.evaluate(predicateExpr);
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
    console.log(`  [Redesign Captured] ${filename}`);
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
  console.log('--- CAPTURING REDESIGN SCREENSHOTS OF REDESIGNED RENTMATE UI ---');

  // 1. Login Page
  let tab = await openFreshTab();
  try {
    await tab.cdp.evaluate(`localStorage.clear(); sessionStorage.clear(); window.location.reload();`);
    await tab.cdp.waitFor(`document.querySelector('#form-login') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('redesign_01_login.png');

    // Perform Login as Owner
    await tab.cdp.evaluate(`
      document.querySelector('#input-login-email').value = 'owner@example.com';
      document.querySelector('#input-login-password').value = 'OwnerPass123!';
      document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);

    // Wait for Dashboard
    await tab.cdp.waitFor(`document.querySelector('#nav-overview') !== null`);
    await new Promise((r) => setTimeout(r, 1200));

    // 2. Owner Overview
    await tab.cdp.screenshot('redesign_02_owner_overview.png');

    // 3. Properties
    await tab.cdp.evaluate(`document.querySelector('#nav-properties').click();`);
    await tab.cdp.waitFor(`document.querySelector('#property-list-grid') !== null || document.querySelector('#btn-create-property') !== null`);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('redesign_03_properties.png');

    // 4. Property Hierarchy (click first property detail if available)
    await tab.cdp.waitFor(`document.querySelector('[id^="prop-card-"]') !== null || document.querySelector('#empty-create-btn') !== null`);
    const hasProps = await tab.cdp.evaluate(`document.querySelectorAll('[id^="prop-card-"]').length > 0`);
    if (hasProps) {
      await tab.cdp.evaluate(`
        const card = document.querySelector('[id^="prop-card-"]');
        if (card) card.click();
      `);
      await tab.cdp.waitFor(`document.querySelector('#hierarchy-tree') !== null || document.querySelector('#hierarchy-container') !== null || document.querySelector('#btn-back-properties') !== null`);
      await new Promise((r) => setTimeout(r, 1200));
      await tab.cdp.screenshot('redesign_04_property_hierarchy.png');
    }

    // 5. Tenants
    await tab.cdp.evaluate(`document.querySelector('#nav-tenants').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_05_tenants.png');

    // 6. Finance
    await tab.cdp.evaluate(`document.querySelector('#nav-finance').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_06_finance_billing.png');

    // 7. Shared Expenses
    await tab.cdp.evaluate(`document.querySelector('#nav-expenses').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_07_expenses.png');

    // 8. Maintenance
    await tab.cdp.evaluate(`document.querySelector('#nav-maintenance').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_08_maintenance.png');

    // 9. Documents
    await tab.cdp.evaluate(`document.querySelector('#nav-documents').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_09_documents.png');

    // 10. Households
    await tab.cdp.evaluate(`document.querySelector('#nav-households').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_10_households.png');

    // 11. Roommate Matcher
    await tab.cdp.evaluate(`document.querySelector('#nav-roommates').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_11_roommates.png');

    // 12. AI Listing
    await tab.cdp.evaluate(`document.querySelector('#nav-ai-listing').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_12_ai_listing.png');

    // 13. AI Finance
    await tab.cdp.evaluate(`document.querySelector('#nav-ai-finance').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_13_ai_finance.png');

    // 14. AI Support
    await tab.cdp.evaluate(`document.querySelector('#nav-ai-support').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_14_ai_support.png');

    // 15. Analytics
    await tab.cdp.evaluate(`document.querySelector('#nav-analytics').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_15_analytics.png');

    // 16. User Management
    await tab.cdp.evaluate(`document.querySelector('#nav-users').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_16_user_management.png');

    // 17. Role Management
    await tab.cdp.evaluate(`document.querySelector('#nav-roles').click();`);
    await new Promise((r) => setTimeout(r, 1200));
    await tab.cdp.screenshot('redesign_17_role_management.png');

    // 18. Notifications
    await tab.cdp.evaluate(`document.querySelector('#nav-notifications').click();`);
    await new Promise((r) => setTimeout(r, 1000));
    await tab.cdp.screenshot('redesign_18_notifications.png');

  } finally {
    await closeTab(tab.targetId);
  }

  // 19. Tenant Portal Overview (logged in as tenant1)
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
    await tenantTab.cdp.screenshot('redesign_19_tenant_portal.png');
  } finally {
    await closeTab(tenantTab.targetId);
  }

  // 20. Mobile View
  let mobileTab = await openFreshTab(375, 812, true);
  try {
    await mobileTab.cdp.waitFor(`document.querySelector('#workspace-content') !== null || document.querySelector('#form-login') !== null`);
    const isLogin = await mobileTab.cdp.evaluate(`document.querySelector('#form-login') !== null`);
    if (isLogin) {
      await mobileTab.cdp.evaluate(`
        document.querySelector('#input-login-email').value = 'owner@example.com';
        document.querySelector('#input-login-password').value = 'OwnerPass123!';
        document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
      `);
      await mobileTab.cdp.waitFor(`document.querySelector('#workspace-content') !== null`);
    }
    await new Promise((r) => setTimeout(r, 1000));
    await mobileTab.cdp.screenshot('redesign_20_mobile_view.png');
  } finally {
    await closeTab(mobileTab.targetId);
  }

  console.log('--- ALL REDESIGN SCREENSHOTS CAPTURED SUCCESSFULLY ---');
}

main().catch((err) => {
  console.error('Redesign capture error:', err);
  process.exit(1);
});
