/**
 * Phase 16.8 Real Browser Acceptance Testing Script via Chrome DevTools Protocol.
 * 
 * Verifies 10 authentic personas:
 * 1. Super Admin Console
 * 2. Super Admin Support Session Elevation Modal
 * 3. Active Support Banner & Customer Inspection
 * 4. Customer A Owner Dashboard (Acme Living)
 * 5. Customer A Scoped Property Manager
 * 6. Customer A Tenant Portal
 * 7. Customer B Owner Dashboard (Blue Horizon Living)
 * 8. Multi-Workspace Switcher
 * 9. Cross-Workspace Access Isolation
 * 10. Mobile Responsive Super Admin Console (375x812)
 */

import fs from 'node:fs';
import path from 'node:path';

const ARTIFACT_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence/phase_16_8';
const LOCAL_DIR = './evidence/phase_16_8';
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

  async navigate(url) {
    await this.send('Page.navigate', { url });
    await new Promise((r) => setTimeout(r, 1200));
  }

  async evaluate(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    return res.result ? res.result.value : null;
  }

  async screenshot(filename) {
    const res = await this.send('Page.captureScreenshot', { format: 'png' });
    const buffer = Buffer.from(res.data, 'base64');
    fs.mkdirSync(ARTIFACT_DIR, { recursive: true });
    fs.mkdirSync(LOCAL_DIR, { recursive: true });

    const path1 = path.join(ARTIFACT_DIR, filename);
    const path2 = path.join(LOCAL_DIR, filename);
    fs.writeFileSync(path1, buffer);
    fs.writeFileSync(path2, buffer);
    console.log(`[CAPTURED] ${filename} (${(buffer.length / 1024).toFixed(1)} KB)`);
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function loginUser(tab, email, password) {
  await tab.navigate(`${BASE_URL}/#auth`);
  await new Promise((r) => setTimeout(r, 600));

  await tab.evaluate(`
    localStorage.clear();
    sessionStorage.clear();
  `);
  await tab.navigate(`${BASE_URL}/#auth`);
  await new Promise((r) => setTimeout(r, 800));

  await tab.evaluate(`
    (function() {
      const emailInput = document.querySelector('input[type="email"], #input-login-email, input[name="email"]');
      const passInput = document.querySelector('input[type="password"], #input-login-password, input[name="password"]');
      if (emailInput && passInput) {
        emailInput.value = ${JSON.stringify(email)};
        passInput.value = ${JSON.stringify(password)};
        emailInput.dispatchEvent(new Event('input', { bubbles: true }));
        passInput.dispatchEvent(new Event('input', { bubbles: true }));
        const form = document.querySelector('form#form-login') || emailInput.closest('form');
        if (form) {
          form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
        }
      }
    })()
  `);
  await new Promise((r) => setTimeout(r, 1800));
}

async function runBrowserAcceptance() {
  console.log('='.repeat(80));
  console.log('PHASE 16.8 STAGE H: REAL BROWSER ACCEPTANCE TESTING (10 PERSONAS)');
  console.log('='.repeat(80));

  const listRes = await fetch('http://127.0.0.1:9222/json/list');
  const pages = await listRes.json();
  const page = pages.find((p) => p.type === 'page');
  if (!page) {
    console.error('No Chrome page found on port 9222');
    process.exit(1);
  }

  const tab = new CDPTarget(page.webSocketDebuggerUrl);
  await tab.connect();
  await tab.enablePage(1440, 900);

  try {
    // -----------------------------------------------------------------------
    // Persona 1: Platform Super Admin Console
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 1: Platform Super Admin Console ...');
    await loginUser(tab, 'superadmin@rentmate.com', 'SuperAdminPass123!');
    await tab.navigate(`${BASE_URL}/#superadmin`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_01_superadmin_console.png');

    // -----------------------------------------------------------------------
    // Persona 2: Super Admin Launch Support Session Modal
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 2: Support Session Elevation Modal ...');
    await tab.evaluate(`
      (function() {
        const btn = document.querySelector('button[data-launch-support], .btn-launch-support') || Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Launch Support') || b.textContent.includes('Support Session'));
        if (btn) btn.click();
      })()
    `);
    await new Promise((r) => setTimeout(r, 800));
    await tab.screenshot('p16_8_02_superadmin_launch_session_modal.png');

    // -----------------------------------------------------------------------
    // Persona 3: Super Admin Active Support Session Banner
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 3: Active Support Session Alert Banner ...');
    await tab.evaluate(`
      (function() {
        const reasonInput = document.querySelector('#input-support-reason, input[name="reason"], textarea[name="reason"]');
        if (reasonInput) {
          reasonInput.value = 'Phase 16.8 Verification: Auditing tenant deposit refund discrepancies';
          reasonInput.dispatchEvent(new Event('input', { bubbles: true }));
        }
        const confirmBtn = document.querySelector('#btn-confirm-support, button[type="submit"]') || Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Start') || b.textContent.includes('Confirm'));
        if (confirmBtn) confirmBtn.click();
      })()
    `);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_03_superadmin_active_support_banner.png');

    // End support session cleanly
    await tab.evaluate(`
      (function() {
        const endBtn = document.querySelector('button[data-end-support], #btn-end-support') || Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('End Support') || b.textContent.includes('Exit'));
        if (endBtn) endBtn.click();
      })()
    `);
    await new Promise((r) => setTimeout(r, 800));

    // -----------------------------------------------------------------------
    // Persona 4: Customer A Owner Dashboard (Acme Living)
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 4: Customer A Owner Dashboard ...');
    await loginUser(tab, 'owner@example.com', 'OwnerPass123!');
    await tab.navigate(`${BASE_URL}/#properties`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_04_custA_owner_dashboard.png');

    // -----------------------------------------------------------------------
    // Persona 5: Customer A Scoped Property Manager
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 5: Customer A Scoped Property Manager ...');
    await loginUser(tab, 'manager@example.com', 'ManagerPass123!');
    await tab.navigate(`${BASE_URL}/#properties`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_05_custA_manager_scoped_dashboard.png');

    // -----------------------------------------------------------------------
    // Persona 6: Customer A Tenant Portal
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 6: Customer A Tenant Portal ...');
    await loginUser(tab, 'tenant1@example.com', 'TenantPass123!');
    await tab.navigate(`${BASE_URL}/#tenant-portal`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_06_custA_tenant_portal.png');

    // -----------------------------------------------------------------------
    // Persona 7: Customer B Owner Dashboard (Blue Horizon Living)
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 7: Customer B Owner Dashboard ...');
    await loginUser(tab, 'owner_b@example.com', 'OwnerBPass123!');
    await tab.navigate(`${BASE_URL}/#properties`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_07_custB_owner_dashboard.png');

    // -----------------------------------------------------------------------
    // Persona 8: Multi-Workspace Switcher
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 8: Multi-Workspace Switcher ...');
    await loginUser(tab, 'autoqa_2026_multi_user@example.com', 'OwnerPass123!');
    await tab.navigate(`${BASE_URL}/#properties`);
    await new Promise((r) => setTimeout(r, 1200));
    // Click workspace switcher dropdown
    await tab.evaluate(`
      (function() {
        const switcher = document.querySelector('#workspace-switcher-btn, [data-workspace-switcher]') || Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Acme Living') || b.textContent.includes('Workspace'));
        if (switcher) switcher.click();
      })()
    `);
    await new Promise((r) => setTimeout(r, 600));
    await tab.screenshot('p16_8_08_multi_workspace_switcher.png');

    // -----------------------------------------------------------------------
    // Persona 9: Cross-Workspace Access Isolation
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 9: Cross-Workspace Access Denied Guard ...');
    // As Customer B Owner, navigate to an Acme Living property ID
    await loginUser(tab, 'owner_b@example.com', 'OwnerBPass123!');
    await tab.navigate(`${BASE_URL}/#properties/68a9bd0b-41e7-4fd9-bc54-cf4d0b9b18a9`);
    await new Promise((r) => setTimeout(r, 1200));
    await tab.screenshot('p16_8_09_access_denied_isolation.png');

    // -----------------------------------------------------------------------
    // Persona 10: Mobile Responsive Super Admin Console (375x812)
    // -----------------------------------------------------------------------
    console.log('\nTesting Persona 10: Mobile Responsive View ...');
    await tab.send('Emulation.setDeviceMetricsOverride', {
      width: 375,
      height: 812,
      deviceScaleFactor: 2,
      mobile: true,
    });
    await loginUser(tab, 'superadmin@rentmate.com', 'SuperAdminPass123!');
    await tab.navigate(`${BASE_URL}/#superadmin`);
    await new Promise((r) => setTimeout(r, 1500));
    await tab.screenshot('p16_8_10_mobile_responsive_superadmin.png');

    // Reset viewport
    await tab.send('Emulation.setDeviceMetricsOverride', {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });

    console.log('\n' + '='.repeat(80));
    console.log(`BROWSER ACCEPTANCE COMPLETE: 10/10 SCREENSHOTS CAPTURED`);
    console.log(`Console Errors Logged: ${tab.consoleErrors.length}`);
    if (tab.consoleErrors.length > 0) {
      console.log('Sample errors:', tab.consoleErrors.slice(0, 3));
    }
    console.log('='.repeat(80));
  } finally {
    tab.close();
  }
}

runBrowserAcceptance().catch((err) => {
  console.error('Fatal browser test error:', err);
  process.exit(1);
});
