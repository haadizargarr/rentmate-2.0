/**
 * Frontend unit tests for User Management UI, Invitation helpers, and RBAC rendering.
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { AuthManager, isOwnerOrAdmin, validateInvitation, acceptInvitation } from '../js/auth/auth.js';
import { UserManagementUI } from '../js/users/user_management.js';

test('AuthManager exports invitation and owner/admin RBAC helpers', () => {
  assert.equal(typeof AuthManager.isOwnerOrAdmin, 'function');
  assert.equal(typeof AuthManager.validateInvitation, 'function');
  assert.equal(typeof AuthManager.acceptInvitation, 'function');
  assert.equal(typeof isOwnerOrAdmin, 'function');
  assert.equal(typeof validateInvitation, 'function');
  assert.equal(typeof acceptInvitation, 'function');

  assert.equal(isOwnerOrAdmin({ roles: [{ name: 'property_owner' }] }), true);
  assert.equal(isOwnerOrAdmin({ roles: [{ name: 'admin' }] }), true);
  assert.equal(isOwnerOrAdmin({ roles: [{ name: 'property_manager' }] }), false);
  assert.equal(isOwnerOrAdmin({ roles: [{ name: 'tenant' }] }), false);
});

test('UserManagementUI escapes XSS and renders role/status badges cleanly', () => {
  const escaped = UserManagementUI.escapeHtml('<script>alert("xss")</script>');
  assert.equal(escaped.includes('<script>'), false);

  const mgrBadge = UserManagementUI.renderRoleBadges([{ name: 'property_manager' }]);
  assert.ok(mgrBadge.includes('Property Manager'));

  const activeBadge = UserManagementUI.renderStatusBadge(true);
  assert.ok(activeBadge.includes('Active'));

  const inactiveBadge = UserManagementUI.renderStatusBadge(false);
  assert.ok(inactiveBadge.includes('Inactive'));
});

test('UserManagementUI restricts access for pure tenant users', async () => {
  AuthManager.currentUser = AuthManager.normalizeUser({
    id: 'tenant-1',
    email: 'tenant@example.com',
    full_name: 'Tenant User',
    roles: [{ name: 'tenant' }],
  });

  const container = { innerHTML: '', querySelector: () => null };
  await UserManagementUI.renderDashboard(container);

  assert.ok(container.innerHTML.includes('users-access-restricted'));
  assert.ok(container.innerHTML.includes('Access Restricted'));
  AuthManager.currentUser = null;
});

test('app.js login form has zero prefilled credentials and includes invitation acceptance flow', () => {
  const appSource = fs.readFileSync(new URL('../js/app.js', import.meta.url), 'utf8');
  assert.equal(appSource.includes('owner@example.com'), false, 'app.js must never contain owner email');
  assert.equal(appSource.includes('OwnerPass123!'), false, 'app.js must never contain owner password');
  assert.ok(appSource.includes('renderAcceptInviteForm'), 'app.js must include invitation acceptance form');
  assert.ok(appSource.includes('#accept-invite'), 'app.js must route #accept-invite');
});
