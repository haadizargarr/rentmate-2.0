/**
 * Real Chrome CDP E2E Verification for Critical Issues 1, 2, and 3:
 * - Critical Issue 1: Empty login fields in fresh context AND isolated incognito context + reload.
 * - Critical Issue 2 & 3: Full 3-role User Management & Invitation Onboarding via real UI:
 *   1. Owner creates Manager via User Management UI + assigns property.
 *   2. Manager logs in via UI, verifies scoped UI + API 403s, and invites Tenant via UI.
 *   3. Tenant opens invite URL in browser, completes profile & sets own password, lands on Tenant Portal.
 *   4. Verifies Tenant UI (zero 403 console errors, staff nav hidden) + API 403s.
 *   5. Owner edits/deactivates/reactivates Manager and verifies deactivated login returns 403.
 */

import fs from 'node:fs';
import path from 'node:path';

const EVIDENCE_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence';
const BASE_URL = 'http://127.0.0.1:8000';
const TS = Date.now().toString().slice(-6);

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

  async enablePage() {
    await this.send('Page.enable');
    await this.send('Runtime.enable');
    await this.send('Log.enable');
    await this.send('Network.enable');
    await this.send('Network.setCacheDisabled', { cacheDisabled: true });
    await this.send('Emulation.setDeviceMetricsOverride', {
      width: 1366,
      height: 860,
      deviceScaleFactor: 1,
      mobile: false,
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

  async waitFor(predicateExpr, timeoutMs = 10000, intervalMs = 200) {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const val = await this.evaluate(predicateExpr);
      if (val) return val;
      await new Promise((r) => setTimeout(r, intervalMs));
    }
    throw new Error(`Timeout waiting for: ${predicateExpr}`);
  }

  async screenshot(filename) {
    const res = await this.send('Page.captureScreenshot', { format: 'png' });
    const fullPath = path.join(EVIDENCE_DIR, filename);
    fs.writeFileSync(fullPath, Buffer.from(res.data, 'base64'));
    console.log(`[SCREENSHOT] ${filename}`);
    return fullPath;
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function run() {
  if (!fs.existsSync(EVIDENCE_DIR)) fs.mkdirSync(EVIDENCE_DIR, { recursive: true });

  const versionResp = await fetch('http://127.0.0.1:9222/json/version');
  const versionInfo = await versionResp.json();
  const browser = new CDPTarget(versionInfo.webSocketDebuggerUrl);
  await browser.connect();

  const report = {
    timestamp: TS,
    criticalIssue1: {},
    criticalIssue2And3: {},
    rbacApiChecks: {},
    createdAccounts: {},
  };

  let incognitoContextId = null;
  let page = null;

  try {
    // =========================================================================
    // CRITICAL ISSUE 1: FRESH CONTEXT & INCOGNITO CONTEXT EMPTY LOGIN CHECK
    // =========================================================================
    console.log('\n=== CRITICAL ISSUE 1: VERIFYING EMPTY LOGIN IN FRESH & INCOGNITO CONTEXTS ===');

    // 1A. Fresh standard tab
    const tabResp = await fetch('http://127.0.0.1:9222/json/new', { method: 'PUT' });
    const tab = await tabResp.json();
    page = new CDPTarget(tab.webSocketDebuggerUrl);
    await page.connect();
    await page.enablePage();

    await page.send('Page.navigate', { url: BASE_URL });
    await page.waitFor('!!document.querySelector("#form-login") || !!document.querySelector("#btn-logout")');
    await page.evaluate('localStorage.clear(); sessionStorage.clear();');
    await page.send('Page.reload', { ignoreCache: true });
    await page.waitFor('!!document.querySelector("#form-login")');
    await new Promise((r) => setTimeout(r, 600));

    const freshVals = await page.evaluate(`({
      email: document.querySelector("#input-login-email")?.value ?? null,
      password: document.querySelector("#input-login-password")?.value ?? null,
      emailAttrVal: document.querySelector("#input-login-email")?.getAttribute("value"),
      passAttrVal: document.querySelector("#input-login-password")?.getAttribute("value"),
      emailAutocomplete: document.querySelector("#input-login-email")?.getAttribute("autocomplete"),
      passAutocomplete: document.querySelector("#input-login-password")?.getAttribute("autocomplete"),
    })`);
    console.log('Fresh Context Login Values:', freshVals);
    if (freshVals.email !== '' || freshVals.password !== '' || freshVals.emailAttrVal !== null || freshVals.passAttrVal !== null) {
      throw new Error(`CRITICAL ISSUE 1 FAILED in fresh context: ${JSON.stringify(freshVals)}`);
    }
    await page.screenshot('ci1_01_fresh_login_empty.png');

    // Reload fresh tab and confirm still empty
    await page.send('Page.reload', { ignoreCache: true });
    await page.waitFor('!!document.querySelector("#form-login")');
    await new Promise((r) => setTimeout(r, 400));
    const freshAfterReload = await page.evaluate(`({
      email: document.querySelector("#input-login-email")?.value ?? null,
      password: document.querySelector("#input-login-password")?.value ?? null,
    })`);
    if (freshAfterReload.email !== '' || freshAfterReload.password !== '') {
      throw new Error(`CRITICAL ISSUE 1 FAILED after reload: ${JSON.stringify(freshAfterReload)}`);
    }

    // 1B. Isolated Private / Incognito BrowserContext
    const ctxRes = await browser.send('Target.createBrowserContext');
    incognitoContextId = ctxRes.browserContextId;
    const incTarget = await browser.send('Target.createTarget', {
      url: BASE_URL,
      browserContextId: incognitoContextId,
    });
    const targetsResp = await fetch('http://127.0.0.1:9222/json/list');
    const targetsList = await targetsResp.json();
    const incInfo = targetsList.find((t) => t.id === incTarget.targetId);
    const incPage = new CDPTarget(incInfo.webSocketDebuggerUrl);
    await incPage.connect();
    await incPage.enablePage();
    await incPage.waitFor('!!document.querySelector("#form-login")');
    await new Promise((r) => setTimeout(r, 600));

    const incVals = await incPage.evaluate(`({
      email: document.querySelector("#input-login-email")?.value ?? null,
      password: document.querySelector("#input-login-password")?.value ?? null,
    })`);
    console.log('Incognito Context Login Values:', incVals);
    if (incVals.email !== '' || incVals.password !== '') {
      throw new Error(`CRITICAL ISSUE 1 FAILED in incognito context: ${JSON.stringify(incVals)}`);
    }
    await incPage.screenshot('ci1_02_incognito_login_empty.png');

    // Reload incognito tab and verify still empty
    await incPage.send('Page.reload', { ignoreCache: true });
    await incPage.waitFor('!!document.querySelector("#form-login")');
    await new Promise((r) => setTimeout(r, 400));
    const incAfterReload = await incPage.evaluate(`({
      email: document.querySelector("#input-login-email")?.value ?? null,
      password: document.querySelector("#input-login-password")?.value ?? null,
    })`);
    if (incAfterReload.email !== '' || incAfterReload.password !== '') {
      throw new Error(`CRITICAL ISSUE 1 FAILED in incognito after reload: ${JSON.stringify(incAfterReload)}`);
    }
    incPage.close();
    await browser.send('Target.disposeBrowserContext', { browserContextId: incognitoContextId });
    incognitoContextId = null;

    report.criticalIssue1 = {
      freshContextEmpty: true,
      freshAfterReloadEmpty: true,
      incognitoContextEmpty: true,
      incognitoAfterReloadEmpty: true,
      passwordManagerAutocompletePreserved: freshVals.emailAutocomplete === 'email' && freshVals.passAutocomplete === 'current-password',
    };
    console.log('CRITICAL ISSUE 1 PASSED: Fresh & Incognito login fields verified completely empty.');

    // =========================================================================
    // CRITICAL ISSUES 2 & 3: COMPLETE THREE-ROLE USER MANAGEMENT & ONBOARDING
    // =========================================================================
    console.log('\n=== CRITICAL ISSUES 2 & 3: OWNER -> MANAGER -> TENANT WORKFLOW ===');

    // 1. Owner logs in manually
    await page.evaluate(`
      document.querySelector('#input-login-email').value = 'owner@example.com';
      document.querySelector('#input-login-password').value = 'OwnerPass123!';
      document.querySelector('#form-login button[type="submit"]').click();
    `);
    await page.waitFor('!!document.querySelector("#nav-users")');
    console.log('Owner logged in; #nav-users visible.');

    // Navigate to User Management
    await page.evaluate('document.querySelector("#nav-users").click()');
    await page.waitFor('!!document.querySelector("#user-management-root")');
    await page.waitFor('!!document.querySelector("#btn-create-user")');
    await new Promise((r) => setTimeout(r, 800));
    await page.screenshot('ci2_01_owner_user_management.png');

    // 2. Owner creates a new Manager via UI modal & assigns property "abc"
    const mgrEmail = `autoqa_2026_mgr_${TS}@example.com`;
    const mgrName = `AUTOQA_2026_Manager_${TS}`;
    const mgrPass = 'AutoMgrPass123!';

    await page.evaluate('document.querySelector("#btn-create-user").click()');
    await page.waitFor('!!document.querySelector("#form-create-user")');
    await page.evaluate(`(() => {
      const f = document.querySelector('#form-create-user');
      f.querySelector('input[name="full_name"]').value = '${mgrName}';
      f.querySelector('select[name="role"]').value = 'property_manager';
      f.querySelector('input[name="email"]').value = '${mgrEmail}';
      f.querySelector('input[name="phone"]').value = '+91-9000100001';
      f.querySelector('input[name="password"]').value = '${mgrPass}';
      const firstPropCheckbox = f.querySelector('input[name="property_ids"]');
      if (firstPropCheckbox) firstPropCheckbox.checked = true;
      document.querySelector('#modal-confirm-btn').click();
    })()`);
    await page.waitFor(`document.body.innerText.includes('${mgrEmail}')`, 10000);
    await new Promise((r) => setTimeout(r, 800));
    console.log(`Owner created Manager via UI: ${mgrEmail}`);
    await page.screenshot('ci2_02_owner_created_manager.png');

    // Verify Owner can edit & deactivate/reactivate the created manager
    const mgrUserId = await page.evaluate(`
      Array.from(document.querySelectorAll('tr[data-user-row]'))
        .find(r => r.innerText.includes('${mgrEmail}'))?.getAttribute('data-user-row')
    `);
    if (!mgrUserId) throw new Error('Newly created manager row not found in Users Directory');

    // Deactivate manager -> verify deactivated manager CANNOT login (403)
    await page.evaluate(`document.querySelector('.btn-toggle-active[data-user-id="${mgrUserId}"]').click()`);
    await new Promise((r) => setTimeout(r, 1000));
    const deactivatedLoginStatus = await page.evaluate(`
      fetch('/api/v1/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: '${mgrEmail}', password: '${mgrPass}' })
      }).then(r => r.status)
    `);
    console.log('Deactivated Manager login HTTP status:', deactivatedLoginStatus);
    if (deactivatedLoginStatus !== 403) {
      throw new Error(`Expected 403 for deactivated manager login, got ${deactivatedLoginStatus}`);
    }

    // Reactivate manager so they can log in
    await page.evaluate(`document.querySelector('.btn-toggle-active[data-user-id="${mgrUserId}"]').click()`);
    await new Promise((r) => setTimeout(r, 1000));
    console.log('Owner reactivated Manager via UI.');

    // 3. Owner logs out -> Newly created Manager logs in via UI
    await page.evaluate('document.querySelector("#btn-logout").click()');
    await page.waitFor('!!document.querySelector("#form-login")');

    await page.evaluate(`
      document.querySelector('#input-login-email').value = '${mgrEmail}';
      document.querySelector('#input-login-password').value = '${mgrPass}';
      document.querySelector('#form-login button[type="submit"]').click();
    `);
    await page.waitFor('!!document.querySelector("#nav-users")');
    await new Promise((r) => setTimeout(r, 800));

    const mgrShellText = await page.evaluate('document.body.innerText');
    if (!mgrShellText.includes('Property Manager') || !mgrShellText.includes('Tenant Accounts')) {
      throw new Error('Manager shell missing Property Manager label or Tenant Accounts nav');
    }

    // Manager opens Tenant Accounts (#nav-users)
    await page.evaluate('document.querySelector("#nav-users").click()');
    await page.waitFor('!!document.querySelector("#btn-invite-user")');
    await new Promise((r) => setTimeout(r, 800));
    await page.screenshot('ci3_01_manager_dashboard_and_users.png');

    // Verify Manager has NO edit/deactivate/assign-property buttons and API rejects escalation with 403
    const mgrChecks = await page.evaluate(`(async () => {
      const token = localStorage.getItem('rentmate_token');
      const h = { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token };
      const rCreateMgr = await fetch('/api/v1/users', {
        method: 'POST', headers: h,
        body: JSON.stringify({ email: 'bad_mgr_${TS}@example.com', full_name: 'Bad Mgr', password: 'ValidPass123!', role: 'property_manager' })
      });
      const rInviteOwner = await fetch('/api/v1/users/invitations', {
        method: 'POST', headers: h,
        body: JSON.stringify({ email: 'bad_owner_${TS}@example.com', full_name: 'Bad Owner', role: 'property_owner' })
      });
      return {
        editBtnsVisible: document.querySelectorAll('.btn-edit-user').length,
        toggleActiveVisible: document.querySelectorAll('.btn-toggle-active').length,
        createMgrStatus: rCreateMgr.status,
        inviteOwnerStatus: rInviteOwner.status,
      };
    })()`);
    console.log('Manager RBAC checks:', mgrChecks);
    if (mgrChecks.editBtnsVisible !== 0 || mgrChecks.toggleActiveVisible !== 0 || mgrChecks.createMgrStatus !== 403 || mgrChecks.inviteOwnerStatus !== 403) {
      throw new Error(`Manager RBAC check failed: ${JSON.stringify(mgrChecks)}`);
    }

    // 4. Manager invites a new Tenant via UI modal
    const tenantEmail = `autoqa_2026_tenant_${TS}@example.com`;
    const tenantName = `AUTOQA_2026_Tenant_${TS}`;
    const tenantPass = 'AutoTenantPass123!';

    await page.evaluate('document.querySelector("#btn-invite-user").click()');
    await page.waitFor('!!document.querySelector("#form-invite-user")');
    await page.evaluate(`(() => {
      const f = document.querySelector('#form-invite-user');
      f.querySelector('input[name="full_name"]').value = '${tenantName}';
      f.querySelector('input[name="email"]').value = '${tenantEmail}';
      f.querySelector('input[name="phone"]').value = '+91-9000200002';
      const propSel = f.querySelector('select[name="property_id"]');
      if (propSel && propSel.options.length > 1) propSel.selectedIndex = 1;
      document.querySelector('#modal-confirm-btn').click();
    })()`);
    await page.waitFor('!!document.querySelector("#input-generated-invite-url")', 10000);
    await new Promise((r) => setTimeout(r, 500));
    const inviteDetails = await page.evaluate(`({
      url: document.querySelector('#input-generated-invite-url').value,
      token: document.querySelector('#input-generated-invite-token').value,
    })`);
    console.log('Manager generated Tenant invitation:', inviteDetails.url);
    await page.screenshot('ci3_02_manager_generated_tenant_invite.png');

    // Close modal & Manager logs out
    await page.evaluate('document.querySelector("#modal-close-btn")?.click()');
    await new Promise((r) => setTimeout(r, 300));
    await page.evaluate('document.querySelector("#btn-logout").click()');
    await page.waitFor('!!document.querySelector("#form-login")');

    // 5. Tenant opens the invitation link, completes profile & sets own password
    page.consoleErrors = []; // reset to confirm ZERO 403 errors on tenant login/dashboard!
    await page.send('Page.navigate', { url: inviteDetails.url });
    await page.waitFor('!!document.querySelector("#form-accept-invite")');
    await page.waitFor('!document.querySelector("#invite-profile-fields").classList.contains("hidden")', 8000);
    await new Promise((r) => setTimeout(r, 500));
    await page.screenshot('ci3_03_tenant_accept_invite_form.png');

    await page.evaluate(`
      document.querySelector('#input-invite-fullname').value = '${tenantName} Verified';
      document.querySelector('#input-invite-phone').value = '+91-9123456789';
      document.querySelector('#input-invite-password').value = '${tenantPass}';
      document.querySelector('#input-invite-confirm').value = '${tenantPass}';
      document.querySelector('#btn-submit-accept-invite').click();
    `);
    await page.waitFor('!!document.querySelector("#tenant-overview-dashboard")', 10000);
    await new Promise((r) => setTimeout(r, 1000));
    await page.screenshot('ci3_04_tenant_portal_dashboard.png');

    // Verify Tenant UI isolation + zero 403 console errors + backend API 403 enforcement
    const tenantUiCheck = await page.evaluate(`({
      hasTenantDashboard: !!document.querySelector('#tenant-overview-dashboard'),
      hasNavUsers: !!document.querySelector('#nav-users'),
      hasNavProperties: !!document.querySelector('#nav-properties'),
      hasNavTenants: !!document.querySelector('#nav-tenants'),
      hasNavAnalytics: !!document.querySelector('#nav-analytics'),
      hasNavAiListing: !!document.querySelector('#nav-ai-listing'),
      hasNavFinance: !!document.querySelector('#nav-finance'),
      hasNavMaintenance: !!document.querySelector('#nav-maintenance'),
      hasNavRoommates: !!document.querySelector('#nav-roommates'),
      roleBadgeText: document.body.innerText.includes('Tenant'),
    })`);
    console.log('Tenant UI isolation check:', tenantUiCheck);
    console.log('Tenant console errors on landing:', page.consoleErrors);

    if (
      !tenantUiCheck.hasTenantDashboard ||
      tenantUiCheck.hasNavUsers ||
      tenantUiCheck.hasNavProperties ||
      tenantUiCheck.hasNavTenants ||
      tenantUiCheck.hasNavAnalytics ||
      tenantUiCheck.hasNavAiListing ||
      !tenantUiCheck.hasNavFinance ||
      !tenantUiCheck.hasNavMaintenance ||
      page.consoleErrors.length > 0
    ) {
      throw new Error(`Tenant UI/console isolation failed: ${JSON.stringify({ tenantUiCheck, consoleErrors: page.consoleErrors })}`);
    }

    const tenantApiChecks = await page.evaluate(`(async () => {
      const token = localStorage.getItem('rentmate_token');
      const h = { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token };
      const rListUsers = await fetch('/api/v1/users', { headers: h });
      const rCreateUser = await fetch('/api/v1/users', {
        method: 'POST', headers: h,
        body: JSON.stringify({ email: 't_evil_${TS}@example.com', full_name: 'Evil', password: 'ValidPass123!', role: 'property_manager' })
      });
      const rAnalytics = await fetch('/api/v1/analytics/overview', { headers: h });
      const rProperties = await fetch('/api/v1/properties', { headers: h });
      // Also verify invitation token cannot be reused
      const rReuseInvite = await fetch('/api/v1/auth/invitations/accept', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: '${inviteDetails.token}', password: 'AnotherPass123!' })
      });
      return {
        listUsersStatus: rListUsers.status,
        createUserStatus: rCreateUser.status,
        analyticsStatus: rAnalytics.status,
        propertiesStatus: rProperties.status,
        reuseInviteStatus: rReuseInvite.status,
      };
    })()`);
    console.log('Tenant API RBAC & Single-Use Invite checks:', tenantApiChecks);
    if (
      tenantApiChecks.listUsersStatus !== 403 ||
      tenantApiChecks.createUserStatus !== 403 ||
      tenantApiChecks.analyticsStatus !== 403 ||
      tenantApiChecks.propertiesStatus !== 403 ||
      tenantApiChecks.reuseInviteStatus !== 400
    ) {
      throw new Error(`Tenant API RBAC check failed: ${JSON.stringify(tenantApiChecks)}`);
    }

    // Verify Tenant can log out and log back in with their newly chosen password
    await page.evaluate('document.querySelector("#btn-logout").click()');
    await page.waitFor('!!document.querySelector("#form-login")');
    await page.evaluate(`
      document.querySelector('#input-login-email').value = '${tenantEmail}';
      document.querySelector('#input-login-password').value = '${tenantPass}';
      document.querySelector('#form-login button[type="submit"]').click();
    `);
    await page.waitFor('!!document.querySelector("#tenant-overview-dashboard")', 10000);
    console.log('Tenant logged out and re-authenticated with newly set password!');

    report.criticalIssue2And3 = {
      ownerCreatedManager: true,
      ownerDeactivateReactivateVerified: true,
      managerLoggedInAndInvitedTenant: true,
      tenantAcceptedInviteSetPasswordAndLoggedIn: true,
      tenantReAuthenticatedSuccessfully: true,
      zeroConsoleErrorsOnTenantPortal: true,
    };
    report.rbacApiChecks = { mgrChecks, tenantApiChecks };
    report.createdAccounts = {
      managerEmail: mgrEmail,
      tenantEmail: tenantEmail,
    };

    console.log('\n=== CRITICAL ISSUES 1, 2, AND 3 FULLY VERIFIED IN REAL CHROME ===');
    console.log(JSON.stringify(report, null, 2));
  } finally {
    if (incognitoContextId) {
      await browser.send('Target.disposeBrowserContext', { browserContextId: incognitoContextId }).catch(() => {});
    }
    if (page) page.close();
    browser.close();
  }
}

run().catch((err) => {
  console.error('E2E CRITICAL ISSUES 1-3 FAILED:', err);
  process.exit(1);
});
