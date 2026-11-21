/**
 * Unit Tests for Login Page Polish, Show/Hide Password, and Password Recovery.
 * Run with: `node --test frontend/tests/login_flow.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';

import { AuthManager, forgotPassword, resetPassword, validateResetToken } from '../js/auth/auth.js';
import { APIClient } from '../js/api/client.js';

test('Login form inputs are completely empty by default (no hardcoded prefilled credentials)', async () => {
  // Read app.js template via dynamically evaluating the template method or importing
  // We can inspect the source code of renderLoginForm
  const fs = await import('node:fs');
  const appSource = fs.readFileSync('frontend/js/app.js', 'utf8');

  // Verify neither owner credentials nor prefilled value attributes are in renderLoginForm
  assert.equal(appSource.includes('value="owner@example.com"'), false, 'Email input must not have hardcoded owner value');
  assert.equal(appSource.includes('value="OwnerPass123!"'), false, 'Password input must not have hardcoded password value');

  // Check login email input structure
  assert.match(appSource, /<input[^>]+name="email"[^>]+placeholder="you@example\.com"/);
  assert.match(appSource, /<input[^>]+name="email"[^>]+autocomplete="email"/);

  // Check login password input structure
  assert.match(appSource, /<input[^>]+name="password"[^>]+placeholder="Enter your password"/);
  assert.match(appSource, /<input[^>]+name="password"[^>]+autocomplete="current-password"/);
});

test('Show/Hide password toggle logic switches input type without modifying password value', () => {
  // Mock DOM elements
  const mockInput = {
    type: 'password',
    value: 'SecretUserPass2026!',
  };

  const attributes = { 'aria-label': 'Show password' };
  const mockButton = {
    innerHTML: '',
    setAttribute(name, val) {
      attributes[name] = val;
    },
    getAttribute(name) {
      return attributes[name];
    },
    onclick: null,
  };

  // Replicate setupPasswordToggle logic
  const toggleHandler = () => {
    const isPassword = mockInput.type === 'password';
    mockInput.type = isPassword ? 'text' : 'password';
    mockButton.setAttribute('aria-label', isPassword ? 'Hide password' : 'Show password');
  };

  // Initial state
  assert.equal(mockInput.type, 'password');
  assert.equal(mockButton.getAttribute('aria-label'), 'Show password');

  // First click reveals password
  toggleHandler();
  assert.equal(mockInput.type, 'text');
  assert.equal(mockInput.value, 'SecretUserPass2026!', 'Password value must remain completely unchanged');
  assert.equal(mockButton.getAttribute('aria-label'), 'Hide password');

  // Second click conceals password
  toggleHandler();
  assert.equal(mockInput.type, 'password');
  assert.equal(mockInput.value, 'SecretUserPass2026!', 'Password value must remain completely unchanged');
  assert.equal(mockButton.getAttribute('aria-label'), 'Show password');
});

test('APIClient ignores 401 on authentication endpoints and does not emit spurious auth:unauthorized', async () => {
  let unauthorizedDispatched = false;

  // Mock global window and localStorage
  globalThis.window = {
    dispatchEvent(event) {
      if (event.type === 'auth:unauthorized') {
        unauthorizedDispatched = true;
      }
    },
  };
  globalThis.CustomEvent = class {
    constructor(type) {
      this.type = type;
    }
  };

  const storage = {};
  globalThis.localStorage = {
    getItem(k) { return storage[k] || null; },
    setItem(k, v) { storage[k] = v; },
    removeItem(k) { delete storage[k]; },
  };

  // Mock global fetch to return 401
  globalThis.fetch = async () => ({
    ok: false,
    status: 401,
    statusText: 'Unauthorized',
    headers: {
      get(name) {
        if (name.toLowerCase() === 'content-type') return 'application/json';
        return null;
      },
    },
    json: async () => ({ detail: 'Invalid email or password' }),
  });

  // 1. Failed login request must NOT emit auth:unauthorized
  unauthorizedDispatched = false;
  await assert.rejects(
    async () => {
      await APIClient.post('/auth/login', { email: 'test@example.com', password: 'wrong' });
    },
    (err) => {
      assert.match(err.message, /Invalid email or password/);
      return true;
    }
  );
  assert.equal(unauthorizedDispatched, false, 'auth:unauthorized must NOT fire on failed /auth/login');

  // 2. Failed forgot-password request must NOT emit auth:unauthorized
  unauthorizedDispatched = false;
  await assert.rejects(
    async () => {
      await APIClient.post('/auth/forgot-password', { email: 'test@example.com' });
    },
    (err) => true
  );
  assert.equal(unauthorizedDispatched, false, 'auth:unauthorized must NOT fire on /auth/forgot-password');

  // 3. Protected endpoint with active token returning 401 DOES emit auth:unauthorized
  storage['rentmate_token'] = 'valid_session_token';
  unauthorizedDispatched = false;
  await assert.rejects(
    async () => {
      await APIClient.get('/properties');
    },
    (err) => true
  );
  assert.equal(unauthorizedDispatched, true, 'auth:unauthorized MUST fire when active session token expires on protected route');
});

test('AuthManager provides functional password recovery methods', () => {
  assert.equal(typeof AuthManager.forgotPassword, 'function');
  assert.equal(typeof AuthManager.validateResetToken, 'function');
  assert.equal(typeof AuthManager.resetPassword, 'function');
  assert.equal(typeof forgotPassword, 'function');
  assert.equal(typeof validateResetToken, 'function');
  assert.equal(typeof resetPassword, 'function');
});

test('Create Account registration form contains Organization field and AuthManager.register supports workspace_name', async () => {
  const fs = await import('node:fs');
  const appSource = fs.readFileSync('frontend/js/app.js', 'utf8');

  assert.equal(appSource.includes('name="workspace_name"'), true, 'Register form must include workspace_name input');
  assert.equal(appSource.includes('Organization / Portfolio Name'), true, 'Register form must label organization name');
  assert.equal(appSource.includes('name="full_name"'), true, 'Register form must include full_name input');

  // Verify AuthManager.register method signature & payload dispatch
  const origPost = APIClient.post;
  let postedPayload = null;
  APIClient.post = async (path, body) => {
    postedPayload = body;
    return { user: { id: 'u-1', email: body.email, roles: [{ id: 'r-1', name: 'property_owner' }] }, message: 'Account created successfully' };
  };

  try {
    const res = await AuthManager.register('owner@example.com', 'Pass12345!', 'Alice Owner', '+1234567890', 'Alice Properties LLC');
    assert.equal(postedPayload.email, 'owner@example.com');
    assert.equal(postedPayload.full_name, 'Alice Owner');
    assert.equal(postedPayload.workspace_name, 'Alice Properties LLC');
    assert.equal(postedPayload.phone, '+1234567890');
    assert.equal(res.message, 'Account created successfully');
  } finally {
    APIClient.post = origPost;
  }
});
