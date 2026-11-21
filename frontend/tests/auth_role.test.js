/**
 * Frontend Unit Tests for AuthManager Role Normalization & Toast SVG validation.
 * Run with Node.js built-in test runner: `node --test frontend/tests/auth_role.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import defaultAuthManager, {
  AuthManager,
  formatRoleLabel,
  getUserRoles,
  getPrimaryRole,
  hasRole,
  normalizeUser,
} from '../js/auth/auth.js';
import { Toast } from '../js/shared/toast.js';

test('AuthManager export availability: default export and named exports match and provide all role methods', () => {
  assert.equal(defaultAuthManager, AuthManager, 'Default export must equal named AuthManager');
  assert.equal(typeof AuthManager.formatRoleLabel, 'function', 'AuthManager.formatRoleLabel must be a function');
  assert.equal(typeof AuthManager.getUserRoles, 'function', 'AuthManager.getUserRoles must be a function');
  assert.equal(typeof AuthManager.getPrimaryRole, 'function', 'AuthManager.getPrimaryRole must be a function');
  assert.equal(typeof AuthManager.hasRole, 'function', 'AuthManager.hasRole must be a function');
  assert.equal(typeof AuthManager.normalizeUser, 'function', 'AuthManager.normalizeUser must be a function');

  // Direct named function exports
  assert.equal(typeof formatRoleLabel, 'function', 'Standalone formatRoleLabel export must be a function');
  assert.equal(typeof getUserRoles, 'function', 'Standalone getUserRoles export must be a function');
  assert.equal(typeof getPrimaryRole, 'function', 'Standalone getPrimaryRole export must be a function');
  assert.equal(typeof hasRole, 'function', 'Standalone hasRole export must be a function');
  assert.equal(typeof normalizeUser, 'function', 'Standalone normalizeUser export must be a function');

  // Instance prototype availability
  assert.equal(typeof AuthManager.prototype.formatRoleLabel, 'function', 'formatRoleLabel must be on prototype');
  assert.equal(typeof AuthManager.prototype.getUserRoles, 'function', 'getUserRoles must be on prototype');
});

test('AuthManager.getUserRoles extracts roles from backend RoleOut array format [{ id, name }]', () => {
  const user = {
    id: '123',
    email: 'owner@example.com',
    roles: [
      { id: 'r1', name: 'admin', description: null },
      { id: 'r2', name: 'property_owner', description: null },
    ],
  };

  const roles = AuthManager.getUserRoles(user);
  assert.deepEqual(roles, ['admin', 'property_owner']);
  assert.equal(AuthManager.hasRole('admin', user), true);
  assert.equal(AuthManager.hasRole('property_owner', user), true);
  assert.equal(AuthManager.hasRole('tenant', user), false);
});

test('AuthManager.getUserRoles extracts roles from array of strings', () => {
  const user = {
    id: '456',
    email: 'tenant@example.com',
    roles: ['tenant'],
  };

  const roles = AuthManager.getUserRoles(user);
  assert.deepEqual(roles, ['tenant']);
  assert.equal(AuthManager.hasRole('tenant', user), true);
});

test('AuthManager.getUserRoles handles single role string or object on user.role', () => {
  assert.deepEqual(AuthManager.getUserRoles({ role: 'property_manager' }), ['property_manager']);
  assert.deepEqual(AuthManager.getUserRoles({ role: { name: 'admin' } }), ['admin']);
  assert.deepEqual(AuthManager.getUserRoles({ role: { role: 'tenant' } }), ['tenant']);
});

test('AuthManager.getUserRoles safely handles null, undefined, empty, and invalid user objects', () => {
  assert.deepEqual(AuthManager.getUserRoles(null), []);
  assert.deepEqual(AuthManager.getUserRoles(undefined), []);
  assert.deepEqual(AuthManager.getUserRoles({}), []);
  assert.deepEqual(AuthManager.getUserRoles({ roles: null }), []);
  assert.deepEqual(AuthManager.getUserRoles({ roles: [] }), []);
  assert.deepEqual(AuthManager.getUserRoles({ roles: [null, undefined, ''] }), []);
});

test('AuthManager.getPrimaryRole prioritizes admin > property_owner > property_manager > tenant', () => {
  assert.equal(
    AuthManager.getPrimaryRole({ roles: [{ name: 'property_owner' }, { name: 'admin' }] }),
    'admin'
  );
  assert.equal(
    AuthManager.getPrimaryRole({ roles: [{ name: 'property_owner' }, { name: 'tenant' }] }),
    'property_owner'
  );
  assert.equal(
    AuthManager.getPrimaryRole({ roles: [{ name: 'property_manager' }] }),
    'property_manager'
  );
  assert.equal(
    AuthManager.getPrimaryRole({ roles: ['tenant'] }),
    'tenant'
  );
  assert.equal(
    AuthManager.getPrimaryRole({}),
    'user'
  );
});

test('AuthManager.formatRoleLabel produces human-readable labels', () => {
  assert.equal(AuthManager.formatRoleLabel('admin'), 'Admin');
  assert.equal(AuthManager.formatRoleLabel('property_owner'), 'Property Owner');
  assert.equal(AuthManager.formatRoleLabel('property_manager'), 'Property Manager');
  assert.equal(AuthManager.formatRoleLabel('tenant'), 'Tenant');
  assert.equal(AuthManager.formatRoleLabel('user'), 'User');
  assert.equal(AuthManager.formatRoleLabel(null), 'User');

  // Passing user objects
  assert.equal(
    AuthManager.formatRoleLabel({ roles: [{ name: 'admin' }, { name: 'property_owner' }] }),
    'Admin'
  );
  assert.equal(
    AuthManager.formatRoleLabel({ roles: [{ name: 'property_owner' }] }),
    'Property Owner'
  );
});

test('AuthManager.normalizeUser attaches primaryRole, role, roleLabel without throwing', () => {
  const backendUser = {
    id: 'u1',
    full_name: 'Alice Owner',
    email: 'alice@example.com',
    roles: [{ id: 'r1', name: 'admin' }, { id: 'r2', name: 'property_owner' }],
  };

  const normalized = AuthManager.normalizeUser(backendUser);
  assert.equal(normalized.primaryRole, 'admin');
  assert.equal(normalized.role, 'admin');
  assert.equal(normalized.roleLabel, 'Admin');
  assert.deepEqual(normalized.rolesList, ['admin', 'property_owner']);
  // Safe to call .toUpperCase() on normalized.role if legacy code expects string
  assert.equal(normalized.role.toUpperCase(), 'ADMIN');
});

test('DashboardUI.renderShell handles missing formatRoleLabel gracefully without throwing', async () => {
  const { DashboardUI } = await import('../js/dashboard/dashboard.js');
  const mockContainer = { innerHTML: '' };

  const originalFormat = AuthManager.formatRoleLabel;
  try {
    AuthManager.currentUser = { id: 'u1', full_name: 'Test Owner', roles: ['property_owner'] };
    // Normal render
    assert.doesNotThrow(() => DashboardUI.renderShell(mockContainer));
    assert.ok(mockContainer.innerHTML.includes('RentMate'));

    // Simulated degradation where formatRoleLabel is missing on AuthManager
    delete AuthManager.formatRoleLabel;
    assert.doesNotThrow(() => DashboardUI.renderShell(mockContainer));
    assert.ok(mockContainer.innerHTML.includes('RentMate'));
  } finally {
    AuthManager.formatRoleLabel = originalFormat;
    AuthManager.currentUser = null;
  }
});

test('Toast SVG icons start with valid moveto "M" commands', () => {
  const types = ['success', 'error', 'warning', 'info'];
  for (const type of types) {
    const icon = Toast.getIcon(type);
    assert.ok(icon.includes('<svg'), `Type ${type} icon must be SVG`);
    // Match all d="..." attributes
    const dMatches = icon.match(/d="([^"]+)"/g) || [];
    assert.ok(dMatches.length > 0, `Type ${type} icon must have at least one d attribute`);
    for (const dAttr of dMatches) {
      const val = dAttr.replace(/^d="/, '').replace(/"$/, '').trim();
      assert.ok(
        val.startsWith('M') || val.startsWith('m'),
        `Path "${val}" in ${type} icon must start with M or m command`
      );
    }
  }
});

