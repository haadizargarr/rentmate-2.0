/**
 * Frontend Unit Tests for RentMate AI Rental Support Assistant.
 * Run with Node.js built-in test runner: `node --test frontend/tests/ai_support.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { AISupportUI } from '../js/support/ai_support.js';

test('AISupportUI: validateQuestion checks length, emptiness, and whitespace', () => {
  // Empty, null, undefined
  assert.equal(AISupportUI.validateQuestion('').valid, false);
  assert.equal(AISupportUI.validateQuestion(null).valid, false);
  assert.equal(AISupportUI.validateQuestion(undefined).valid, false);
  assert.equal(AISupportUI.validateQuestion('   ').valid, false);

  // Too short (< 3 characters)
  const shortRes = AISupportUI.validateQuestion('hi');
  assert.equal(shortRes.valid, false);
  assert.ok(shortRes.error.includes('at least 3 characters'));

  // Too long (> 1000 characters)
  const longRes = AISupportUI.validateQuestion('A'.repeat(1001));
  assert.equal(longRes.valid, false);
  assert.ok(longRes.error.includes('1,000 characters'));

  // Valid question
  const validRes = AISupportUI.validateQuestion('  How do I split an expense?  ');
  assert.equal(validRes.valid, true);
  assert.equal(validRes.value, 'How do I split an expense?');
});

test('AISupportUI: formatRoleLabel converts technical identifiers to title-cased labels', () => {
  assert.equal(AISupportUI.formatRoleLabel('property_owner'), 'Property Owner');
  assert.equal(AISupportUI.formatRoleLabel('property_manager'), 'Property Manager');
  assert.equal(AISupportUI.formatRoleLabel('tenant'), 'Tenant');
  assert.equal(AISupportUI.formatRoleLabel('roommate'), 'Roommate');
  assert.equal(AISupportUI.formatRoleLabel('admin'), 'Admin');
  assert.equal(AISupportUI.formatRoleLabel(null), 'Standard User');
  assert.equal(AISupportUI.formatRoleLabel(undefined), 'Standard User');
});

test('AISupportUI: renderStepsCard generates accessible ordered steps', () => {
  const steps = [
    '1. Open Properties from the sidebar navigation.',
    'Click + Add Property at the top right.',
    '3. Enter building, units, and room details in the Hierarchy view.',
  ];

  const html = AISupportUI.renderStepsCard(steps);
  assert.ok(html.includes('Suggested Action Steps'));
  assert.ok(html.includes('Open Properties from the sidebar navigation.'));
  assert.ok(html.includes('Click + Add Property at the top right.'));
  assert.ok(html.includes('Enter building, units, and room details in the Hierarchy view.'));

  // Empty or invalid input
  assert.equal(AISupportUI.renderStepsCard([]), '');
  assert.equal(AISupportUI.renderStepsCard(null), '');
  assert.equal(AISupportUI.renderStepsCard(undefined), '');
});

test('AISupportUI: renderFeatureBadges displays primary and related feature tags', () => {
  const html = AISupportUI.renderFeatureBadges('Properties & Hierarchy', [
    'Tenants & Leases',
    'Analytics & Reports',
  ]);

  assert.ok(html.includes('Properties &amp; Hierarchy') || html.includes('Properties & Hierarchy'));
  assert.ok(html.includes('Tenants &amp; Leases') || html.includes('Tenants & Leases'));
  assert.ok(html.includes('Analytics &amp; Reports') || html.includes('Analytics & Reports'));

  // Empty badges
  assert.equal(AISupportUI.renderFeatureBadges(null, []), '');
  assert.equal(AISupportUI.renderFeatureBadges(null, null), '');
});

test('AISupportUI: renderMessageBubble sanitizes XSS and displays limitations and clarifications', () => {
  // User bubble
  const userMsg = {
    role: 'user',
    content: '<script>alert("xss")</script>How do I create a lease?',
    timestamp: '02:30 PM',
  };
  const userHtml = AISupportUI.renderMessageBubble(userMsg);
  assert.ok(!userHtml.includes('<script>'));
  assert.ok(userHtml.includes('&lt;script&gt;'));
  assert.ok(userHtml.includes('How do I create a lease?'));
  assert.ok(userHtml.includes('02:30 PM'));

  // Assistant bubble with steps, limitations, and clarification
  const asstMsg = {
    role: 'assistant',
    content: 'To create a lease, your account must be an Owner or Manager.',
    relevant_feature: 'Tenants & Leases',
    suggested_steps: [
      'Navigate to Tenants.',
      'Select a registered tenant and click Create Tenancy.',
    ],
    related_features: ['Properties & Hierarchy'],
    limitations: 'Tenants cannot create or issue tenancies.',
    clarification_needed: 'Are you trying to create a residential or commercial tenancy?',
    timestamp: '02:31 PM',
  };
  const asstHtml = AISupportUI.renderMessageBubble(asstMsg);
  assert.ok(asstHtml.includes('To create a lease, your account must be an Owner or Manager.'));
  assert.ok(asstHtml.includes('Tenants &amp; Leases') || asstHtml.includes('Tenants & Leases'));
  assert.ok(asstHtml.includes('Navigate to Tenants.'));
  assert.ok(asstHtml.includes('Role Limitation Notice:'));
  assert.ok(asstHtml.includes('Tenants cannot create or issue tenancies.'));
  assert.ok(asstHtml.includes('Clarification Needed:'));
  assert.ok(asstHtml.includes('residential or commercial tenancy'));
  assert.ok(asstHtml.includes('RentMate Product Guide'));
});

test('AISupportUI: suggestedQuestions provides core guidance prompts', () => {
  assert.ok(Array.isArray(AISupportUI.suggestedQuestions));
  assert.ok(AISupportUI.suggestedQuestions.length >= 5);
  assert.ok(AISupportUI.suggestedQuestions.includes('How do I add a new property?'));
  assert.ok(AISupportUI.suggestedQuestions.includes('How do I register a tenant?'));
  assert.ok(AISupportUI.suggestedQuestions.includes('How do rent payments work?'));
  assert.ok(AISupportUI.suggestedQuestions.includes('How do I split shared expenses?'));
});

