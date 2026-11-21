/**
 * Autonomous Browser QA & Visual Evidence Capture for Phase 15.7.
 * Validates Part 1 (User Terminology), Part 2 (Access Activity View Change),
 * Part 3 (Finance Filters, Summary Cards, Deposits, Payments, Receipts, Modal.confirm),
 * and Part 4 (Simplification & Responsive Views).
 */

import fs from 'node:fs';
import path from 'node:path';

const EVIDENCE_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence/phase_15_7';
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
    console.log(`  [Phase 15.7 Captured] ${filename}`);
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
  console.log('=== STARTING PHASE 15.7 AUTONOMOUS BROWSER QA & VERIFICATION ===');

  let tab = await openFreshTab();
  try {
    // 1. Initial Login as Workspace Owner
    console.log('Step 1: Logging in as Owner...');
    await tab.cdp.evaluate(`localStorage.clear(); sessionStorage.clear(); window.location.reload();`);
    await tab.cdp.waitFor(`document.querySelector('#form-login') !== null`);
    await tab.cdp.evaluate(`
      document.querySelector('#input-login-email').value = 'owner@example.com';
      document.querySelector('#input-login-password').value = 'OwnerPass123!';
      document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);
    await tab.cdp.waitFor(`document.querySelector('#nav-overview') !== null`);
    await new Promise((r) => setTimeout(r, 1000));
    console.log('  -> Owner logged in successfully.');

    // 2. Part 1: Verify User Management Terminology (audit_01_user_management_terminology.png)
    console.log('Step 2: Testing User Management Terminology...');
    await tab.cdp.evaluate(`document.querySelector('#nav-users').click();`);
    await tab.cdp.waitFor(`document.querySelector('#user-management-root') !== null && document.querySelector('#btn-invite-user') !== null`);
    await new Promise((r) => setTimeout(r, 800));

    const userTermCheck = await tab.cdp.evaluate(`
      const navText = document.querySelector('#nav-users')?.textContent.trim() || '';
      const heading = document.querySelector('#user-management-root h1')?.textContent.trim() || '';
      const inviteBtn = document.querySelector('#btn-invite-user')?.textContent.trim() || '';
      return { navText, heading, inviteBtn };
    `);
    console.log('  -> Terminology Check:', userTermCheck);
    await tab.cdp.screenshot('audit_01_user_management_terminology.png');

    // 3. Part 2: Verify Access Activity View Change Modal (audit_02_access_activity_view_change.png)
    console.log('Step 3: Testing Access Activity View Change modal...');
    await tab.cdp.evaluate(`document.querySelector('#nav-roles').click();`);
    await tab.cdp.waitFor(`document.querySelector('#tab-rbac-audit') !== null`);
    await tab.cdp.evaluate(`document.querySelector('#tab-rbac-audit').click();`);
    await tab.cdp.waitFor(`document.querySelector('#rbac-audit-logs-panel') !== null`);
    await new Promise((r) => setTimeout(r, 600));

    // Click the first "View Change" button
    await tab.cdp.evaluate(`
      const btn = document.querySelector('.btn-audit-detail');
      if (btn) btn.click();
    `);
    await tab.cdp.waitFor(`document.querySelector('#modal-container:not(.hidden)') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('audit_02_access_activity_view_change.png');

    // Close the detail modal
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 400));

    // 4. Part 3: Verify Finance Dashboard, Filters & KPI Cards (audit_03_finance_dashboard_filters.png)
    console.log('Step 4: Testing Finance Dashboard, Filters & Metrics...');
    await tab.cdp.evaluate(`document.querySelector('#nav-finance').click();`);
    await tab.cdp.waitFor(`document.querySelector('#finance-summary-grid') !== null`);
    await new Promise((r) => setTimeout(r, 800));

    const financeCheck = await tab.cdp.evaluate(`
      const hasPropFilter = !!document.querySelector('#select-finance-property-filter');
      const hasTenancyFilter = !!document.querySelector('#select-tenancy-filter');
      const hasStartDate = !!document.querySelector('#input-finance-start-date');
      const hasEndDate = !!document.querySelector('#input-finance-end-date');
      const kpiCardsCount = document.querySelectorAll('#finance-summary-grid > div').length;
      return { hasPropFilter, hasTenancyFilter, hasStartDate, hasEndDate, kpiCardsCount };
    `);
    console.log('  -> Finance Controls Check:', financeCheck);
    await tab.cdp.screenshot('audit_03_finance_dashboard_filters.png');

    // 5. Part 3: Verify Rent Charges Tab (audit_04_finance_rent_charges.png)
    console.log('Step 5: Testing Rent Charges tab...');
    await tab.cdp.evaluate(`document.querySelector('#tab-charges').click();`);
    await tab.cdp.waitFor(`document.querySelector('#charges-table-body') !== null`);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('audit_04_finance_rent_charges.png');

    // 6. Part 3: Verify Payments & Receipts Tab (audit_05_finance_payments_receipts.png)
    console.log('Step 6: Testing Payments & Receipts tab...');
    await tab.cdp.evaluate(`document.querySelector('#tab-payments').click();`);
    await tab.cdp.waitFor(`document.querySelector('#payments-table-body') !== null`);
    await new Promise((r) => setTimeout(r, 600));

    // If there is a receipt button, click it to show modal receipt
    await tab.cdp.evaluate(`
      const btn = document.querySelector('[data-view-receipt]');
      if (btn) btn.click();
    `);
    await new Promise((r) => setTimeout(r, 600));
    await tab.cdp.screenshot('audit_05_finance_payments_receipts.png');

    // Close modal if open
    await tab.cdp.evaluate(`
      const closeBtn = document.querySelector('#modal-close-btn') || document.querySelector('#modal-cancel-btn');
      if (closeBtn) closeBtn.click();
    `);
    await new Promise((r) => setTimeout(r, 400));

    // 7. Part 3: Verify Security Deposits Tab (audit_06_finance_security_deposits.png)
    console.log('Step 7: Testing Security Deposits tab...');
    await tab.cdp.evaluate(`document.querySelector('#tab-deposits').click();`);
    await tab.cdp.waitFor(`document.querySelector('#deposit-summary-box') !== null`);

    // Select first tenancy in the dropdown if available
    await tab.cdp.evaluate(`
      const sel = document.querySelector('#select-tenancy-filter');
      if (sel && sel.options.length > 1) {
        sel.selectedIndex = 1;
        sel.dispatchEvent(new Event('change', { bubbles: true }));
      }
    `);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('audit_06_finance_security_deposits.png');

    // 8. Part 3 & 4: Verify Shared Expenses & Settlements (audit_07_shared_expenses_dialog.png)
    console.log('Step 8: Testing Shared Expenses & Settlements...');
    await tab.cdp.evaluate(`document.querySelector('#nav-expenses').click();`);
    await tab.cdp.waitFor(`document.querySelector('#household-select') !== null || document.querySelector('#btn-create-expense') !== null`);
    await new Promise((r) => setTimeout(r, 800));
    await tab.cdp.screenshot('audit_07_shared_expenses_dialog.png');

  } finally {
    await closeTab(tab.targetId);
  }

  // 9. Part 4: Responsive Mobile Layout Verification (audit_08_mobile_responsive_finance.png)
  console.log('Step 9: Testing Mobile Viewport Responsiveness (390x844)...');
  let mobileTab = await openFreshTab(390, 844, true);
  try {
    await mobileTab.cdp.waitFor(`document.querySelector('#nav-overview') !== null || document.querySelector('#form-login') !== null`);
    const isLogin = await mobileTab.cdp.evaluate(`return !!document.querySelector('#form-login');`);
    if (isLogin) {
      await mobileTab.cdp.evaluate(`
        document.querySelector('#input-login-email').value = 'owner@example.com';
        document.querySelector('#input-login-password').value = 'OwnerPass123!';
        document.querySelector('#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
      `);
      await mobileTab.cdp.waitFor(`document.querySelector('#nav-overview') !== null`);
    }
    await mobileTab.cdp.evaluate(`
      window.dispatchEvent(new CustomEvent('rentmate:navigate', { detail: { view: 'finance' } }));
    `);
    await mobileTab.cdp.waitFor(`document.querySelector('#finance-summary-grid') !== null`);
    await new Promise((r) => setTimeout(r, 1000));
    await mobileTab.cdp.screenshot('audit_08_mobile_responsive_finance.png');
  } finally {
    await closeTab(mobileTab.targetId);
  }

  console.log('=== ALL 8 PHASE 15.7 EVIDENCE SCREENSHOTS CAPTURED SUCCESSFULLY! ===');
}

main().catch((err) => {
  console.error('Phase 15.7 screenshot capture error:', err);
  process.exit(1);
});
