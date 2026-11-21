/**
 * Frontend Unit Tests for RentMate NotificationUI module.
 * Run with Node.js built-in test runner: `node --test frontend/tests/notification.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { NotificationUI } from '../js/notifications/notification.js';
import { APIClient, client } from '../js/api/client.js';

test('NotificationUI module imports APIClient cleanly without SyntaxError', () => {
  assert.ok(NotificationUI, 'NotificationUI should be defined');
  assert.equal(typeof NotificationUI.init, 'function');
  assert.equal(typeof NotificationUI.destroy, 'function');
});

test('APIClient exports both named APIClient and alias client', () => {
  assert.ok(APIClient, 'APIClient class must be exported');
  assert.ok(client, 'client alias must be exported');
  assert.equal(client, APIClient, 'client alias must strictly equal APIClient');
});

test('NotificationUI: formatRelativeTime handles recent and past dates', () => {
  assert.equal(NotificationUI.formatRelativeTime(null), '');
  assert.equal(NotificationUI.formatRelativeTime(''), '');

  const now = new Date();
  const justNow = new Date(now.getTime() - 10000).toISOString();
  assert.equal(NotificationUI.formatRelativeTime(justNow), 'Just now');

  const fiveMinutesAgo = new Date(now.getTime() - 5 * 60 * 1000).toISOString();
  assert.equal(NotificationUI.formatRelativeTime(fiveMinutesAgo), '5m ago');

  const twoHoursAgo = new Date(now.getTime() - 2 * 3600 * 1000).toISOString();
  assert.equal(NotificationUI.formatRelativeTime(twoHoursAgo), '2h ago');
});

test('NotificationUI: formatTypeLabel formats notification categories', () => {
  assert.equal(NotificationUI.formatTypeLabel(null), 'Alert');
  assert.equal(NotificationUI.formatTypeLabel('MAINTENANCE_TICKET_CREATED'), 'Maintenance Ticket Created');
  assert.equal(NotificationUI.formatTypeLabel('RENT_DUE_REMINDER'), 'Rent Due Reminder');
  assert.equal(NotificationUI.formatTypeLabel('DOCUMENT_EXPIRED'), 'Document Expired');
});

test('NotificationUI: getTypeBadgeColor assigns consistent color themes', () => {
  assert.ok(NotificationUI.getTypeBadgeColor('MAINTENANCE_UPDATE').includes('amber'));
  assert.ok(NotificationUI.getTypeBadgeColor('RENT_OVERDUE').includes('emerald'));
  assert.ok(NotificationUI.getTypeBadgeColor('DOCUMENT_EXPIRING').includes('cyan'));
  assert.ok(NotificationUI.getTypeBadgeColor('EXPENSE_SPLIT_ADDED').includes('violet'));
});

test('NotificationUI: escapeHtml sanitizes malicious markup', () => {
  assert.equal(NotificationUI.escapeHtml('<script>alert("XSS")</script>'), '&lt;script&gt;alert(&quot;XSS&quot;)&lt;/script&gt;');
  assert.equal(NotificationUI.escapeHtml('Safe text'), 'Safe text');
  assert.equal(NotificationUI.escapeHtml(null), '');
});

