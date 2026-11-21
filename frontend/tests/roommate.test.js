/**
 * Frontend Unit Tests for RentMate AI Roommate Compatibility Assistant.
 * Run with Node.js built-in test runner: `node --test frontend/tests/roommate.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { RoommateUI } from '../js/roommates/roommate.js';

test('RoommateUI: validateBudget correctly parses and validates amounts', () => {
  // Valid budgets
  const res1 = RoommateUI.validateBudget('1200');
  assert.equal(res1.valid, true);
  assert.equal(res1.value, 1200);

  const resZero = RoommateUI.validateBudget(0);
  assert.equal(resZero.valid, true);
  assert.equal(resZero.value, 0);

  // Optional / empty values
  assert.equal(RoommateUI.validateBudget('').valid, true);
  assert.equal(RoommateUI.validateBudget('').value, null);
  assert.equal(RoommateUI.validateBudget(null).valid, true);
  assert.equal(RoommateUI.validateBudget(null).value, null);
  assert.equal(RoommateUI.validateBudget(undefined).valid, true);
  assert.equal(RoommateUI.validateBudget(undefined).value, null);

  // Negative budget rejection
  const resNeg = RoommateUI.validateBudget('-500');
  assert.equal(resNeg.valid, false);
  assert.ok(resNeg.error.includes('non-negative'));

  // Invalid non-number string
  const resInvalid = RoommateUI.validateBudget('abc');
  assert.equal(resInvalid.valid, false);
});

test('RoommateUI: formatScore formats alignment percentage and color categorization', () => {
  // High alignment (>= 75)
  const high = RoommateUI.formatScore(88);
  assert.equal(high.percentage, 88);
  assert.equal(high.label, 'Strong Habit Alignment');
  assert.ok(high.color.includes('emerald'));

  // Moderate alignment (50 - 74)
  const mid = RoommateUI.formatScore(65);
  assert.equal(mid.percentage, 65);
  assert.equal(mid.label, 'Moderate Alignment');
  assert.ok(mid.color.includes('amber'));

  // Low alignment (< 50)
  const low = RoommateUI.formatScore(40);
  assert.equal(low.percentage, 40);
  assert.equal(low.label, 'Contrasting Lifestyles');
  assert.ok(low.color.includes('rose'));

  // Null / missing score handled gracefully
  const missing = RoommateUI.formatScore(null);
  assert.equal(missing.percentage, null);
  assert.equal(missing.label, 'Illustrative Assessment');

  // Clamping within 0-100
  assert.equal(RoommateUI.formatScore(150).percentage, 100);
  assert.equal(RoommateUI.formatScore(-20).percentage, 0);
});

test('RoommateUI: renderComparisonResults generates accessible HTML with all sections', () => {
  const mockResult = {
    overall_summary: 'Alice and Bob show high overall compatibility.',
    compatible_preferences: ['Both early risers', 'Both non-smokers'],
    potential_conflicts: ['Quiet vs loud evening habits'],
    differences_to_discuss: ['Shared utilities division'],
    recommendations: ['Create cleaning schedule', 'Set quiet hours at 10pm'],
    compatibility_estimate: 82,
    disclaimer: 'This compatibility assessment is an illustrative AI estimate based solely on voluntarily provided preferences.',
  };

  const html = RoommateUI.renderComparisonResults(mockResult);

  // Check overview and score
  assert.ok(html.includes('Alice and Bob show high overall compatibility'));
  assert.ok(html.includes('82%'));
  assert.ok(html.includes('Strong Habit Alignment'));

  // Check 4 grid cards
  assert.ok(html.includes('Areas Where Preferences Align'));
  assert.ok(html.includes('Both early risers'));
  assert.ok(html.includes('Potential Lifestyle Conflicts'));
  assert.ok(html.includes('Quiet vs loud evening habits'));
  assert.ok(html.includes('Differences to Discuss Together'));
  assert.ok(html.includes('Shared utilities division'));
  assert.ok(html.includes('Practical Living Recommendations'));
  assert.ok(html.includes('Create cleaning schedule'));

  // Check disclaimer
  assert.ok(html.includes('Ethical & Non-Scientific Transparency Notice'));
  assert.ok(html.includes('illustrative AI estimate based solely on voluntarily provided preferences'));
});

test('RoommateUI: initial state and tab configuration', () => {
  assert.ok(['preferences', 'compatibility'].includes(RoommateUI.activeTab));
  assert.equal(RoommateUI.isComparing, false);
  assert.equal(RoommateUI.isSaving, false);
});

