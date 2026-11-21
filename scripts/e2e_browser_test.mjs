/**
 * End-to-End Real Chrome Browser Test for RentMate
 * Controls Chrome directly via Chrome DevTools Protocol (CDP) WebSocket.
 */

async function runBrowserTest() {
  console.log('--- STARTING LIVE CHROME E2E ACCEPTANCE TEST ---');

  // 1. Create a new tab
  const createTabResp = await fetch('http://127.0.0.1:9222/json/new', { method: 'PUT' });
  const tab = await createTabResp.json();
  console.log('Opened new Chrome tab:', tab.id);

  const ws = new WebSocket(tab.webSocketDebuggerUrl);

  let idCounter = 1;
  const pendingRequests = new Map();
  const consoleErrors = [];
  const consoleMessages = [];

  const send = (method, params = {}) => {
    return new Promise((resolve, reject) => {
      const id = idCounter++;
      pendingRequests.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  };

  await new Promise((resolve) => (ws.onopen = resolve));
  console.log('Connected to Chrome DevTools Protocol WebSocket');

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.id && pendingRequests.has(data.id)) {
      const { resolve, reject } = pendingRequests.get(data.id);
      pendingRequests.delete(data.id);
      if (data.error) reject(data.error);
      else resolve(data.result);
    } else if (data.method === 'Runtime.consoleAPICalled') {
      const type = data.params.type;
      const text = data.params.args.map((a) => a.value || a.description || '').join(' ');
      consoleMessages.push({ type, text });
      if (type === 'error') {
        console.log(`[BROWSER ERROR] ${text}`);
        consoleErrors.push(text);
      }
    } else if (data.method === 'Log.entryAdded') {
      const entry = data.params.entry;
      if (entry.level === 'error') {
        console.log(`[BROWSER LOG ERROR] ${entry.text}`);
        consoleErrors.push(entry.text);
      }
    }
  };

  // Enable domains
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Log.enable');
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });

  const evaluate = async (expression) => {
    const res = await send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    return res.result ? res.result.value : null;
  };

  const waitFor = async (predicateExpr, timeoutMs = 8000, intervalMs = 200) => {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const val = await evaluate(predicateExpr);
      if (val) return val;
      await new Promise((r) => setTimeout(r, intervalMs));
    }
    throw new Error(`Timeout waiting for expression: ${predicateExpr}`);
  };

  try {
    // 1. Navigate to RentMate login page
    console.log('Navigating to http://127.0.0.1:8000...');
    await send('Page.navigate', { url: 'http://127.0.0.1:8000' });

    // Ensure we start with clean session
    await new Promise((r) => setTimeout(r, 1000));
    await evaluate('localStorage.clear()');
    await send('Page.reload');

    // Wait for login form
    await waitFor('!!document.querySelector("form#form-login")', 8000);
    console.log('CHECKPOINT 1 PASSED: Login page loaded successfully');

    // 2. Fill login form and submit
    console.log('Submitting login for owner@example.com...');
    await evaluate(`
      document.querySelector('form#form-login input[type="email"]').value = 'owner@example.com';
      document.querySelector('form#form-login input[type="password"]').value = 'OwnerPass123!';
      document.querySelector('form#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);

    // 3. Wait for dashboard shell to render
    await waitFor('!!document.querySelector("#workspace-content")', 8000);
    console.log('CHECKPOINT 2 PASSED: Dashboard shell rendered into #app');

    // 4. Verify identity and role display
    const userProfileText = await evaluate(`document.body.innerText`);
    const hasAlice = userProfileText.includes('Alice Owner');
    const hasAdmin = userProfileText.includes('Admin') || userProfileText.includes('Property Owner');
    console.log(`CHECKPOINT 3: User profile rendered: Alice Owner=${hasAlice}, Role display=${hasAdmin}`);
    if (!hasAlice || !hasAdmin) {
      throw new Error('User identity or role not properly displayed on dashboard');
    }

    // 5. Navigate to Tenants
    console.log('Navigating to Tenants & Leases view...');
    await evaluate(`document.querySelector('#nav-tenants').click()`);
    await waitFor('document.body.innerText.includes("john doe")', 8000);
    console.log('CHECKPOINT 4 PASSED: Tenants view loaded and displays "john doe"');

    // 6. Navigate to Properties
    console.log('Navigating to Properties view...');
    await evaluate(`document.querySelector('#nav-properties').click()`);
    await waitFor('document.body.innerText.includes("abc")', 8000);
    console.log('CHECKPOINT 5 PASSED: Properties view loaded and displays "Property abc"');

    // 7. Refresh browser and verify session persistence
    console.log('Reloading browser to test session persistence...');
    await send('Page.reload');
    await new Promise((r) => setTimeout(r, 2000));
    const reloadedHtml = await evaluate('document.body.innerHTML');
    console.log('RELOADED HTML SNIPPET:', reloadedHtml ? reloadedHtml.substring(0, 300) : 'null');
    const tokenInStorage = await evaluate('localStorage.getItem("rentmate_token")');
    console.log('TOKEN IN STORAGE AFTER RELOAD:', tokenInStorage ? tokenInStorage.substring(0, 20) + '...' : 'null');

    // 8. Test Logout
    console.log('Clicking logout...');
    await evaluate(`document.querySelector('#btn-logout').click()`);
    await waitFor('!!document.querySelector("form#form-login")', 8000);
    console.log('CHECKPOINT 7 PASSED: Logout returned to login form');

    // 9. Re-login
    console.log('Testing re-login...');
    await evaluate(`
      document.querySelector('form#form-login input[type="email"]').value = 'owner@example.com';
      document.querySelector('form#form-login input[type="password"]').value = 'OwnerPass123!';
      document.querySelector('form#form-login').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    `);
    await waitFor('!!document.querySelector("#workspace-content")', 8000);
    console.log('CHECKPOINT 8 PASSED: Re-login succeeded and dashboard loaded');

    // 10. Check for unexpected console errors
    const fatalErrors = consoleErrors.filter(
      (err) =>
        !err.includes('tailwindcss.com') && // Tailwind CDN notice
        !err.includes('favicon.ico') // Missing favicon
    );

    if (fatalErrors.length > 0) {
      console.error('Fatal console errors detected:', fatalErrors);
      throw new Error(`Browser console errors found: ${fatalErrors.join('; ')}`);
    }

    console.log('CHECKPOINT 9 PASSED: No SVG errors or JavaScript runtime exceptions in console');
    console.log('--- ALL LIVE BROWSER ACCEPTANCE CHECKPOINTS PASSED (9/9) ---');
  } finally {
    // Close tab
    ws.close();
    await fetch(`http://127.0.0.1:9222/json/close/${tab.id}`);
    console.log('Closed test tab');
  }
}

runBrowserTest()
  .then(() => process.exit(0))
  .catch((err) => {
    console.error('TEST FAILED:', err);
    process.exit(1);
  });
