/**
 * Real Chrome Browser End-to-End Test for Login Polish & Password Recovery.
 * Controls Chrome via Chrome DevTools Protocol (CDP) WebSocket on port 9222.
 */

async function runTest() {
  console.log('--- STARTING REAL CHROME LOGIN POLISH & RECOVERY TEST ---');

  // 1. Create a new tab
  const createTabResp = await fetch('http://127.0.0.1:9222/json/new', { method: 'PUT' });
  const tab = await createTabResp.json();
  console.log('Opened new Chrome tab:', tab.id);

  const ws = new WebSocket(tab.webSocketDebuggerUrl);

  let idCounter = 1;
  const pendingRequests = new Map();
  const consoleErrors = [];
  const toastMessages = [];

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
      if (type === 'error') {
        console.log(`[BROWSER CONSOLE ERROR] ${text}`);
        consoleErrors.push(text);
      }
    }
  };

  // Enable CDP domains
  await send('Page.enable');
  await send('Runtime.enable');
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
    // Navigate to local application
    console.log('Navigating to http://127.0.0.1:8000...');
    await send('Page.navigate', { url: 'http://127.0.0.1:8000' });

    // Start with a clean slate
    await new Promise((r) => setTimeout(r, 1000));
    await evaluate('localStorage.clear()');
    await send('Page.reload');

    // Wait for login form
    await waitFor('!!document.querySelector("form#form-login")', 8000);

    // ==========================================
    // CHECKPOINT 1: Empty Login Fields on Fresh Load
    // ==========================================
    const emailVal = await evaluate('document.querySelector("#input-login-email").value');
    const passVal = await evaluate('document.querySelector("#input-login-password").value');
    console.log(`CHECKPOINT 1 - Fresh fields: email="${emailVal}", password="${passVal}"`);
    if (emailVal !== '' || passVal !== '') {
      throw new Error(`Login fields are NOT empty on fresh load: email="${emailVal}", password="${passVal}"`);
    }
    console.log('CHECKPOINT 1 PASSED: Email and password fields are completely empty on fresh load');

    // ==========================================
    // CHECKPOINT 2: Show/Hide Password Toggle
    // ==========================================
    // Type password
    await evaluate('document.querySelector("#input-login-password").value = "TestingPass123!"');
    const initialType = await evaluate('document.querySelector("#input-login-password").type');
    const initialAria = await evaluate('document.querySelector("#btn-toggle-login-password").getAttribute("aria-label")');
    console.log(`Initial password type: ${initialType}, aria-label: ${initialAria}`);
    if (initialType !== 'password' || initialAria !== 'Show password') {
      throw new Error('Password must be masked by default with aria-label "Show password"');
    }

    // Click toggle button to reveal
    await evaluate('document.querySelector("#btn-toggle-login-password").click()');
    const revealedType = await evaluate('document.querySelector("#input-login-password").type');
    const revealedVal = await evaluate('document.querySelector("#input-login-password").value');
    const revealedAria = await evaluate('document.querySelector("#btn-toggle-login-password").getAttribute("aria-label")');
    console.log(`Revealed type: ${revealedType}, value preserved: ${revealedVal === "TestingPass123!"}, aria-label: ${revealedAria}`);
    if (revealedType !== 'text' || revealedVal !== 'TestingPass123!' || revealedAria !== 'Hide password') {
      throw new Error('Show password toggle failed to reveal password or altered value');
    }

    // Click toggle button again to conceal
    await evaluate('document.querySelector("#btn-toggle-login-password").click()');
    const concealedType = await evaluate('document.querySelector("#input-login-password").type');
    const concealedVal = await evaluate('document.querySelector("#input-login-password").value');
    const concealedAria = await evaluate('document.querySelector("#btn-toggle-login-password").getAttribute("aria-label")');
    console.log(`Concealed type: ${concealedType}, value preserved: ${concealedVal === "TestingPass123!"}, aria-label: ${concealedAria}`);
    if (concealedType !== 'password' || concealedVal !== 'TestingPass123!' || concealedAria !== 'Show password') {
      throw new Error('Hide password toggle failed to conceal password or altered value');
    }
    console.log('CHECKPOINT 2 PASSED: Show/hide password toggles mask correctly, preserves input value, and updates aria-label');

    // ==========================================
    // CHECKPOINT 3: Failed Login - No Spurious Session Expired Message
    // ==========================================
    console.log('Testing incorrect password rejection...');
    await evaluate(`
      document.querySelector("#input-login-email").value = "owner@example.com";
      document.querySelector("#input-login-password").value = "WrongPassword999!";
      document.querySelector("form#form-login").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);

    // Wait for toast notification
    await waitFor('!!document.querySelector(".toast-message, #toast-container")', 6000);
    await new Promise((r) => setTimeout(r, 1000));

    const toastText = await evaluate('document.body.innerText');
    const hasInvalidCreds = toastText.includes('Invalid email or password');
    const hasSessionExpired = toastText.toLowerCase().includes('session expired');

    console.log(`Toast inspection: has "Invalid email or password"=${hasInvalidCreds}, has spurious "Session expired"=${hasSessionExpired}`);
    if (!hasInvalidCreds) {
      throw new Error('Expected "Invalid email or password" error toast on incorrect credentials');
    }
    if (hasSessionExpired) {
      throw new Error('SPURIOUS "Session expired" message detected on failed login!');
    }
    console.log('CHECKPOINT 3 PASSED: Failed login displays only the authentication error; no spurious session expired message');

    // ==========================================
    // CHECKPOINT 4: Successful Login & Dashboard Access
    // ==========================================
    console.log('Submitting valid credentials for owner@example.com...');
    await evaluate(`
      document.querySelector("#input-login-email").value = "owner@example.com";
      document.querySelector("#input-login-password").value = "OwnerPass123!";
      document.querySelector("form#form-login").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);

    await waitFor('!!document.querySelector("#workspace-content")', 8000);
    const dashboardText = await evaluate('document.body.innerText');
    if (!dashboardText.includes('Alice Owner')) {
      throw new Error('Dashboard shell did not render user profile');
    }
    console.log('CHECKPOINT 4 PASSED: Owner login succeeded and dashboard rendered');

    // ==========================================
    // CHECKPOINT 5: Clean Logout
    // ==========================================
    console.log('Testing logout...');
    await evaluate('document.querySelector("#btn-logout").click()');
    await waitFor('!!document.querySelector("form#form-login")', 8000);

    // Verify fields are empty after logout
    const logoutEmail = await evaluate('document.querySelector("#input-login-email").value');
    const logoutPass = await evaluate('document.querySelector("#input-login-password").value');
    if (logoutEmail !== '' || logoutPass !== '') {
      throw new Error(`Fields after logout are NOT empty: email="${logoutEmail}", pass="${logoutPass}"`);
    }
    console.log('CHECKPOINT 5 PASSED: Logout clean, returns to login page with empty fields');

    // ==========================================
    // CHECKPOINT 6: Forgot Password Flow & Dev Reset Link
    // ==========================================
    console.log('Clicking "Forgot password?" link...');
    await evaluate('document.querySelector("#btn-forgot-password").click()');
    await waitFor('!!document.querySelector("form#form-forgot-password")', 6000);
    console.log('Forgot password view rendered successfully');

    console.log('Submitting password reset request for owner@example.com...');
    await evaluate(`
      document.querySelector("#input-forgot-email").value = "owner@example.com";
      document.querySelector("form#form-forgot-password").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);

    await waitFor('!!document.querySelector("#link-dev-reset, #forgot-password-feedback:not(.hidden)")', 8000);
    const forgotFeedback = await evaluate('document.querySelector("#forgot-password-feedback").innerText');
    console.log(`Forgot password feedback: "${forgotFeedback.substring(0, 100)}..."`);
    if (!forgotFeedback.includes('If an account with that email exists')) {
      throw new Error('Expected generic success message for forgot password');
    }
    console.log('CHECKPOINT 6 PASSED: Forgot password request generated generic response and development reset link');

    // ==========================================
    // CHECKPOINT 7: Reset Password Page & Password Update
    // ==========================================
    console.log('Navigating to reset password page via dev reset link...');
    const devResetHref = await evaluate('document.querySelector("#link-dev-reset").getAttribute("href")');
    console.log(`Dev reset link href: ${devResetHref}`);

    // Click the reset link
    await evaluate('document.querySelector("#link-dev-reset").click()');
    await waitFor('!!document.querySelector("form#form-reset-password")', 8000);
    console.log('Reset password form rendered with token');

    const resetTokenVal = await evaluate('document.querySelector("#input-reset-token").value');
    if (!resetTokenVal) {
      throw new Error('Reset token missing from reset form');
    }

    const newTestPassword = 'OwnerNewPass2026!';
    console.log(`Entering new password: ${newTestPassword}...`);
    await evaluate(`
      document.querySelector("#input-new-password").value = "${newTestPassword}";
      document.querySelector("#input-confirm-password").value = "${newTestPassword}";
      document.querySelector("form#form-reset-password").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);

    // Should return to login form upon successful password reset
    await waitFor('!!document.querySelector("form#form-login")', 8000);
    console.log('CHECKPOINT 7 PASSED: Password reset succeeded and transitioned back to login view');

    // ==========================================
    // CHECKPOINT 8: Login with New Password & Rejection of Old Password
    // ==========================================
    console.log('Verifying old password is now rejected...');
    await evaluate(`
      document.querySelector("#input-login-email").value = "owner@example.com";
      document.querySelector("#input-login-password").value = "OwnerPass123!";
      document.querySelector("form#form-login").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);
    await waitFor('document.body.innerText.includes("Invalid email or password")', 6000);
    console.log('Old password successfully rejected!');

    console.log('Logging in with newly set password...');
    await evaluate(`
      document.querySelector("#input-login-email").value = "owner@example.com";
      document.querySelector("#input-login-password").value = "${newTestPassword}";
      document.querySelector("form#form-login").dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    `);
    await waitFor('!!document.querySelector("#workspace-content")', 8000);
    console.log('CHECKPOINT 8 PASSED: Successfully logged in with the new password!');

    // ==========================================
    // CLEANUP: Restore original password
    // ==========================================
    console.log('Restoring original owner password to preserve local development accounts...');
    // We can do this cleanly via another reset or directly in DB
    const restoreResetResp = await fetch('http://127.0.0.1:8000/api/v1/auth/forgot-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'owner@example.com' }),
    });
    const restoreData = await restoreResetResp.json();
    await fetch('http://127.0.0.1:8000/api/v1/auth/reset-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: restoreData.dev_reset_token, new_password: 'OwnerPass123!' }),
    });
    console.log('Restored original password (OwnerPass123!)');

    // ==========================================
    // CHECKPOINT 9: Verify Console Error Log
    // ==========================================
    const fatalErrors = consoleErrors.filter(
      (err) =>
        !err.includes('tailwindcss.com') && // Tailwind notice
        !err.includes('favicon.ico')
    );
    if (fatalErrors.length > 0) {
      throw new Error(`Fatal browser console errors: ${fatalErrors.join('; ')}`);
    }
    console.log('CHECKPOINT 9 PASSED: Zero fatal JavaScript runtime errors in console');

    console.log('--- ALL REAL CHROME LOGIN POLISH & RECOVERY TESTS PASSED (9/9) ---');
  } finally {
    ws.close();
    await fetch(`http://127.0.0.1:9222/json/close/${tab.id}`);
    console.log('Closed test tab');
  }
}

runTest()
  .then(() => process.exit(0))
  .catch((err) => {
    console.error('TEST SUITE FAILED:', err);
    process.exit(1);
  });
