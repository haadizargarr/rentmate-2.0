import test from 'node:test';
import assert from 'node:assert/strict';

import {
  AuthManager,
  hasPermission,
  getEffectivePermissions,
  isOwnerOrManager,
  isTenant,
  formatRoleLabel,
} from '../js/auth/auth.js';
import { RoleManagementUI } from '../js/roles/role_management.js';

test('AuthManager dynamic permission helpers resolve effective permissions accurately', () => {
  const superadmin = { roles: [{ name: 'admin' }], effective_permissions: [] };
  assert.equal(hasPermission('payments.create', superadmin), true);
  assert.equal(hasPermission('roles.delete', superadmin), true);
  assert.equal(formatRoleLabel(superadmin), 'Admin');
  assert.equal(formatRoleLabel({ name: 'admin', display_name: 'Superadmin' }), 'Superadmin');

  const financeStaff = {
    roles: [{ name: 'property_finance_manager' }],
    effective_permissions: ['rent_charges.view', 'payments.view', 'payments.create'],
  };
  assert.equal(hasPermission('payments.create', financeStaff), true);
  assert.equal(hasPermission('roles.manage', financeStaff), false);
  assert.equal(isOwnerOrManager(financeStaff), true);
  assert.deepEqual(getEffectivePermissions(financeStaff), [
    'rent_charges.view',
    'payments.view',
    'payments.create',
  ]);

  const limitedTenant = {
    roles: [{ name: 'limited_tenant' }],
    effective_permissions: ['dashboard.view', 'rent_charges.view'],
  };
  assert.equal(isTenant(limitedTenant), true);
  assert.equal(isOwnerOrManager(limitedTenant), false);
  assert.equal(hasPermission('documents.upload', limitedTenant), false);
  assert.equal(hasPermission('rent_charges.view', limitedTenant), true);
  assert.equal(formatRoleLabel('limited_tenant'), 'Limited Tenant');
  assert.equal(formatRoleLabel('senior_property_manager'), 'Senior Property Manager');
});

test('RoleManagementUI renders origin, category, and audit escalation badges cleanly', () => {
  assert.match(RoleManagementUI.renderSourceBadge('PROTECTED_SYSTEM'), /Protected System/);
  assert.match(RoleManagementUI.renderSourceBadge('ROLE:Property Finance Manager'), /Role: Property Finance Manager/);
  assert.match(RoleManagementUI.renderSourceBadge('OVERRIDE_ALLOW'), /Override: Allow/);
  assert.match(RoleManagementUI.renderSourceBadge('OVERRIDE_DENY'), /Override: Deny/);
  assert.match(RoleManagementUI.renderSourceBadge('NONE'), /Not Granted/);

  assert.match(RoleManagementUI.renderCategoryBadge('CUSTOM'), /CUSTOM/);
  assert.match(
    RoleManagementUI.renderAuditActionBadge('UNAUTHORIZED_ESCALATION_ATTEMPT'),
    /bg-rose-500\/20/
  );
  assert.equal(RoleManagementUI.escapeHtml('<script>alert(1)</script>'), '&lt;script&gt;alert(1)&lt;/script&gt;');
});

test('RoleManagementUI.renderAuditChangeDetails renders humanized change cards and collapsible raw payload', () => {
  // Test USER_OVERRIDE_SET
  const overrideLog = {
    action: 'USER_OVERRIDE_SET',
    actor_email: 'owner@example.com',
    target_type: 'USER',
    target_label: 'tenant@example.com',
    created_at: '2026-11-19T10:00:00Z',
    reason: 'Temporary maintenance approval grant',
    previous_value: { permission: 'maintenance.approve', effect: null },
    new_value: { permission: 'maintenance.approve', effect: 'ALLOW' },
  };
  const overrideHtml = RoleManagementUI.renderAuditChangeDetails(overrideLog);
  assert.match(overrideHtml, /Individual user override for/);
  assert.match(overrideHtml, /maintenance\.approve/);
  assert.match(overrideHtml, /Explicitly Allowed/);
  assert.match(overrideHtml, /Temporary maintenance approval grant/);
  assert.match(overrideHtml, /Technical Details \(Raw Payload\)/);

  // Test USER_ROLE_ASSIGNED
  const roleLog = {
    action: 'USER_ROLE_ASSIGNED',
    actor_email: 'admin@example.com',
    target_type: 'USER',
    target_label: 'manager@example.com',
    created_at: '2026-11-19T11:00:00Z',
    previous_value: { roles: ['Tenant'] },
    new_value: { roles: ['Tenant', 'Property Manager'] },
  };
  const roleHtml = RoleManagementUI.renderAuditChangeDetails(roleLog);
  assert.match(roleHtml, /User assigned roles were updated/);
  assert.match(roleHtml, /\+ Property Manager/);

  // Test UNAUTHORIZED_ESCALATION_ATTEMPT
  const breachLog = {
    action: 'UNAUTHORIZED_ESCALATION_ATTEMPT',
    actor_email: 'rogue@example.com',
    target_type: 'USER',
    target_label: 'target@example.com',
    created_at: '2026-11-19T12:00:00Z',
    reason: 'Non-superadmin attempted to assign Superadmin role',
    new_value: { attempted_role: 'Superadmin' },
  };
  const breachHtml = RoleManagementUI.renderAuditChangeDetails(breachLog);
  assert.match(breachHtml, /Security Violation Prevented/);
  assert.match(breachHtml, /Superadmin/);
  assert.match(breachHtml, /Non-superadmin attempted to assign Superadmin role/);
});
