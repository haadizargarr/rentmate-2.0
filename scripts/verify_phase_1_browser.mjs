import fs from 'node:fs';
import path from 'node:path';

const BASE_URL = 'http://127.0.0.1:8000';
const EVIDENCE_DIR = '/Users/haadiahmadzargar/.gemini/antigravity/brain/a990ff09-0a60-4c26-b541-7452a229cb45/evidence/phase_1';
const LOCAL_DIR = './evidence/phase_1';

function getSuperAdminPassword() {
  if (process.env.SUPERADMIN_DEFAULT_PASSWORD) {
    return process.env.SUPERADMIN_DEFAULT_PASSWORD;
  }
  if (fs.existsSync('local_credentials.env')) {
    const lines = fs.readFileSync('local_credentials.env', 'utf-8').split('\n');
    for (const line of lines) {
      if (line.startsWith('SUPERADMIN_DEFAULT_PASSWORD=')) {
        return line.split('=', 2)[1].trim();
      }
    }
  }
  throw new Error('Super Admin password not found in environment or local_credentials.env');
}

class CDPTarget {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.idCounter = 1;
    this.pending = new Map();
    this.consoleErrors = [];
    this.failedRequests = [];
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
        this.consoleErrors.push({ source: 'console.error', text });
      } else if (data.method === 'Log.entryAdded' && data.params.entry.level === 'error') {
        this.consoleErrors.push({ source: 'Log.error', text: data.params.entry.text });
      } else if (data.method === 'Network.responseReceived') {
        const resp = data.params.response;
        if (resp.status >= 400) {
          this.failedRequests.push({
            url: resp.url,
            status: resp.status,
            statusText: resp.statusText,
          });
        }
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

  async enable(width = 1440, height = 900) {
    await this.send('Page.enable');
    await this.send('Runtime.enable');
    await this.send('Log.enable');
    await this.send('Network.enable');
    await this.send('Network.setCacheDisabled', { cacheDisabled: true });
    await this.send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor: 1,
      mobile: false,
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
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    fs.mkdirSync(LOCAL_DIR, { recursive: true });

    const p1 = path.join(EVIDENCE_DIR, filename);
    const p2 = path.join(LOCAL_DIR, filename);
    fs.writeFileSync(p1, buffer);
    fs.writeFileSync(p2, buffer);
    console.log(`[SCREENSHOT] Saved ${filename} (${(buffer.length / 1024).toFixed(1)} KB)`);
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function runAudit() {
  console.log('='.repeat(80));
  console.log('PHASE 1: BROWSER AUTOMATION & SUPER ADMIN WORKFLOW VERIFICATION');
  console.log('='.repeat(80));

  const listRes = await fetch('http://127.0.0.1:9222/json/list');
  const pages = await listRes.json();
  const page = pages.find((p) => p.type === 'page');
  if (!page) {
    throw new Error('No Chrome target page found');
  }

  const tab = new CDPTarget(page.webSocketDebuggerUrl);
  await tab.connect();
  await tab.enable(1440, 900);

  const report = {
    loginPage: null,
    loginAction: null,
    dashboardVerification: null,
    navigationSections: [],
    logoutVerification: null,
    consoleErrors: [],
    failedRequests: [],
  };

  try {
    // 1. Open login page
    console.log('\n[1/6] Navigating to http://127.0.0.1:8000 ...');
    await tab.navigate(`${BASE_URL}/#auth`);
    await new Promise((r) => setTimeout(r, 800));

    // Clear any leftover storage
    await tab.evaluate(`
      localStorage.clear();
      sessionStorage.clear();
    `);
    await tab.navigate(`${BASE_URL}/#auth`);
    await new Promise((r) => setTimeout(r, 1000));

    // Inspect login form fields
    const loginFormState = await tab.evaluate(`
      (function() {
        const emailInput = document.querySelector('input[type="email"], #input-login-email, input[name="email"]');
        const passInput = document.querySelector('input[type="password"], #input-login-password, input[name="password"]');
        const submitBtn = document.querySelector('button[type="submit"]');
        return {
          emailPresent: !!emailInput,
          emailValue: emailInput ? emailInput.value : null,
          passwordPresent: !!passInput,
          passwordValue: passInput ? passInput.value : null,
          submitBtnPresent: !!submitBtn,
          title: document.title,
          bodySnippet: document.body.innerText.slice(0, 150)
        };
      })()
    `);
    console.log('Login form inspection:', loginFormState);
    report.loginPage = loginFormState;
    await tab.screenshot('01_login_page_clean.png');

    // 2. Perform Login with Super Admin credentials
    console.log('\n[2/6] Submitting Super Admin credentials ...');
    const saPassword = getSuperAdminPassword();
    const loginResult = await tab.evaluate(`
      (function() {
        const emailInput = document.querySelector('input[type="email"], #input-login-email, input[name="email"]');
        const passInput = document.querySelector('input[type="password"], #input-login-password, input[name="password"]');
        if (!emailInput || !passInput) return { success: false, error: 'Inputs not found' };
        
        emailInput.value = 'superadmin@rentmate.com';
        passInput.value = ${JSON.stringify(saPassword)};
        emailInput.dispatchEvent(new Event('input', { bubbles: true }));
        passInput.dispatchEvent(new Event('input', { bubbles: true }));

        const form = document.querySelector('form#form-login') || emailInput.closest('form');
        if (form) {
          form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
          return { success: true };
        }
        return { success: false, error: 'Form not found' };
      })()
    `);
    console.log('Form submission result:', loginResult);
    report.loginAction = loginResult;

    // Wait for auth & dashboard render
    await new Promise((r) => setTimeout(r, 2000));

    // 3. Verify Dashboard
    console.log('\n[3/6] Verifying Super Admin Dashboard elements ...');
    const dashboardState = await tab.evaluate(`
      (function() {
        const token = localStorage.getItem('access_token') || sessionStorage.getItem('access_token');
        const userJson = localStorage.getItem('user') || sessionStorage.getItem('user');
        const user = userJson ? JSON.parse(userJson) : null;
        const brand = document.querySelector('.brand-title, .logo, h1, [data-brand]')?.innerText;
        const userBadge = document.querySelector('#current-user-name, [data-user-name], .user-profile-name')?.innerText;
        const roleBadge = document.querySelector('#current-user-role, [data-user-role], .user-role-badge')?.innerText;
        const workspaceIndicator = document.querySelector('#current-workspace-name, [data-workspace-name], #workspace-switcher-btn')?.innerText;
        
        // Find navigation links
        const navLinks = Array.from(document.querySelectorAll('nav a, nav button, [data-nav-item], aside a, aside button')).map(el => ({
          text: el.innerText.trim().split('\\n')[0],
          href: el.getAttribute('href') || el.getAttribute('data-view') || ''
        })).filter(n => n.text.length > 0);

        return {
          hasToken: !!token,
          userEmail: user ? user.email : null,
          userFullName: user ? user.full_name : null,
          domUserName: userBadge,
          domUserRole: roleBadge,
          domWorkspace: workspaceIndicator,
          navCount: navLinks.length,
          navLinks: navLinks
        };
      })()
    `);
    console.log('Dashboard state:', dashboardState);
    report.dashboardVerification = dashboardState;
    await tab.screenshot('02_superadmin_dashboard_overview.png');

    // 4. Inspect Available Super Admin Sections
    console.log('\n[4/6] Navigating through Super Admin sections ...');
    const sectionsToTest = [
      { name: 'Super Admin Console', hash: '#superadmin' },
      { name: 'Overview', hash: '#overview' },
      { name: 'Properties', hash: '#properties' },
      { name: 'Users', hash: '#users' },
      { name: 'Roles & Permissions', hash: '#roles' },
      { name: 'Audit Logs', hash: '#audit-logs' },
      { name: 'Settings', hash: '#settings' },
    ];

    for (const sec of sectionsToTest) {
      console.log(`  -> Visiting ${sec.name} (${sec.hash}) ...`);
      await tab.navigate(`${BASE_URL}/${sec.hash}`);
      await new Promise((r) => setTimeout(r, 1200));

      const secInfo = await tab.evaluate(`
        (function() {
          const mainHeading = document.querySelector('main h1, main h2, #view-container h1, #view-container h2, h1')?.innerText || '';
          const container = document.querySelector('#view-container, main, #main-content');
          const hasContent = container ? container.children.length > 0 : false;
          const bodyText = (container ? container.innerText : document.body.innerText).slice(0, 200).replace(/\\s+/g, ' ');
          return {
            heading: mainHeading.trim(),
            hasContent,
            snippet: bodyText
          };
        })()
      `);
      console.log(`     Heading: "${secInfo.heading}" | Content present: ${secInfo.hasContent}`);
      report.navigationSections.push({
        name: sec.name,
        hash: sec.hash,
        ...secInfo,
      });
      await tab.screenshot(`03_section_${sec.name.toLowerCase().replace(/[^a-z0-9]/g, '_')}.png`);
    }

    // 5. Test Logout Flow
    console.log('\n[5/6] Testing Logout Flow ...');
    const logoutResult = await tab.evaluate(`
      (function() {
        const logoutBtn = document.querySelector('#btn-logout, [data-logout], button[data-action=\"logout\"]') ||
          Array.from(document.querySelectorAll('button, a')).find(el => el.textContent.trim().toLowerCase() === 'sign out' || el.textContent.trim().toLowerCase() === 'logout');
        if (logoutBtn) {
          logoutBtn.click();
          return { clicked: true, text: logoutBtn.textContent.trim() };
        }
        return { clicked: false, error: 'Logout button not found' };
      })()
    `);
    console.log('Logout button click:', logoutResult);

    await new Promise((r) => setTimeout(r, 1500));

    const postLogoutState = await tab.evaluate(`
      (function() {
        const token = localStorage.getItem('access_token') || sessionStorage.getItem('access_token');
        const emailInput = document.querySelector('input[type=\"email\"], #input-login-email');
        return {
          tokenCleared: !token,
          onLoginPage: !!emailInput,
          currentHash: window.location.hash
        };
      })()
    `);
    console.log('Post-logout state:', postLogoutState);
    report.logoutVerification = postLogoutState;
    await tab.screenshot('04_post_logout_login_screen.png');

    // 6. Report Console Errors & Failed Requests
    report.consoleErrors = tab.consoleErrors;
    report.failedRequests = tab.failedRequests;

    console.log('\n' + '='.repeat(80));
    console.log('BROWSER AUDIT SUMMARY:');
    console.log(`  Console Errors: ${tab.consoleErrors.length}`);
    if (tab.consoleErrors.length > 0) {
      tab.consoleErrors.forEach((e, idx) => console.log(`    [${idx+1}] ${e.source}: ${e.text}`));
    }
    console.log(`  Failed Network Requests (>=400): ${tab.failedRequests.length}`);
    if (tab.failedRequests.length > 0) {
      tab.failedRequests.forEach((r, idx) => console.log(`    [${idx+1}] ${r.status} ${r.statusText}: ${r.url}`));
    }
    console.log('='.repeat(80));

    fs.writeFileSync(
      path.join(EVIDENCE_DIR, 'phase_1_browser_verification.json'),
      JSON.stringify(report, null, 2)
    );
    console.log('\nVerification JSON report saved.');
  } finally {
    tab.close();
  }
}

runAudit().catch((err) => {
  console.error('Fatal audit error:', err);
  process.exit(1);
});
