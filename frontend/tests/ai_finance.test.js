/**
 * Frontend Unit Tests for RentMate AI Rental & Expense Assistant.
 * Run with Node.js built-in test runner: `node --test frontend/tests/ai_finance.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { AIFinanceUI } from '../js/finance/ai_finance.js';

test('AIFinanceUI: validateQuestion checks question length and whitespace', () => {
  // Empty / null / non-string
  assert.equal(AIFinanceUI.validateQuestion('').valid, false);
  assert.equal(AIFinanceUI.validateQuestion(null).valid, false);
  assert.equal(AIFinanceUI.validateQuestion(undefined).valid, false);
  assert.equal(AIFinanceUI.validateQuestion('   ').valid, false);

  // Too short (< 3 chars)
  const shortRes = AIFinanceUI.validateQuestion('hi');
  assert.equal(shortRes.valid, false);
  assert.ok(shortRes.error.includes('at least 3 characters'));

  // Too long (> 1000 chars)
  const longRes = AIFinanceUI.validateQuestion('A'.repeat(1001));
  assert.equal(longRes.valid, false);
  assert.ok(longRes.error.includes('1,000 characters'));

  // Valid questions
  const validRes = AIFinanceUI.validateQuestion('  What is my next rent payment?  ');
  assert.equal(validRes.valid, true);
  assert.equal(validRes.value, 'What is my next rent payment?');
});

test('AIFinanceUI: formatCurrency correctly formats numbers, strings, and zero/null values', () => {
  assert.equal(AIFinanceUI.formatCurrency(1250.5), '$1,250.50');
  assert.equal(AIFinanceUI.formatCurrency('3400.75'), '$3,400.75');
  assert.equal(AIFinanceUI.formatCurrency(0), '$0.00');
  assert.equal(AIFinanceUI.formatCurrency('0.00'), '$0.00');
  assert.equal(AIFinanceUI.formatCurrency(null), '$0.00');
  assert.equal(AIFinanceUI.formatCurrency(undefined), '$0.00');
  assert.equal(AIFinanceUI.formatCurrency('not-a-number'), '$0.00');
});

test('AIFinanceUI: formatBalanceStatus distinguishes positive, negative, and zero balances', () => {
  // Positive balance (Roommates owe user)
  const pos = AIFinanceUI.formatBalanceStatus(75.50);
  assert.equal(pos.type, 'positive');
  assert.equal(pos.label, 'Roommates owe you');
  assert.equal(pos.amountFormatted, '+$75.50');
  assert.ok(pos.textColor.includes('emerald'));

  // Negative balance (User owes roommates)
  const neg = AIFinanceUI.formatBalanceStatus(-120.00);
  assert.equal(neg.type, 'negative');
  assert.equal(neg.label, 'You owe roommates');
  assert.equal(neg.amountFormatted, '-$120.00');
  assert.ok(neg.textColor.includes('rose'));

  // Zero balance (Settled up)
  const zero = AIFinanceUI.formatBalanceStatus(0);
  assert.equal(zero.type, 'zero');
  assert.equal(zero.label, 'Settled up');
  assert.equal(zero.amountFormatted, '$0.00');
  assert.ok(zero.textColor.includes('slate'));

  // Near-zero floating point edge case
  const nearZero = AIFinanceUI.formatBalanceStatus(0.0001);
  assert.equal(nearZero.type, 'zero');
});

test('AIFinanceUI: renderFiguresCard generates accessible grid cards and overdue alerts', () => {
  const figuresWithOverdue = {
    total_rent_charged: '3600.00',
    total_rent_paid: '1700.00',
    total_rent_outstanding: '1900.00',
    total_rent_overdue: '1000.00',
    security_deposit_agreed: '1200.00',
    security_deposit_held: '1200.00',
    net_household_balance: '60.00',
  };

  const html = AIFinanceUI.renderFiguresCard(figuresWithOverdue);

  // Check section headers and values
  assert.ok(html.includes('Rent Outstanding'));
  assert.ok(html.includes('$1,900.00'));
  assert.ok(html.includes('Total Rent Paid'));
  assert.ok(html.includes('$1,700.00'));
  assert.ok(html.includes('Security Deposit'));
  assert.ok(html.includes('$1,200.00'));
  assert.ok(html.includes('Household Split Net'));
  assert.ok(html.includes('+$60.00'));
  assert.ok(html.includes('Roommates owe you'));

  // Check overdue badge
  assert.ok(html.includes('$1,000.00 Overdue'));

  // Empty / null figures returns empty string
  assert.equal(AIFinanceUI.renderFiguresCard(null), '');
});

test('AIFinanceUI: renderBreakdownCards generates category pills with amounts and counts', () => {
  const breakdowns = [
    { category: 'INTERNET', total_amount: '120.00', count: 1 },
    { category: 'GROCERIES', total_amount: '80.00', count: 2 },
  ];

  const html = AIFinanceUI.renderBreakdownCards(breakdowns);
  assert.ok(html.includes('Expense Breakdown by Category'));
  assert.ok(html.includes('INTERNET'));
  assert.ok(html.includes('$120.00'));
  assert.ok(html.includes('(1)'));
  assert.ok(html.includes('GROCERIES'));
  assert.ok(html.includes('$80.00'));
  assert.ok(html.includes('(2)'));

  // Empty breakdown list
  assert.equal(AIFinanceUI.renderBreakdownCards([]), '');
  assert.equal(AIFinanceUI.renderBreakdownCards(null), '');
});

test('AIFinanceUI: renderMessageBubble sanitizes XSS and renders figures, breakdowns and limitations', () => {
  // User message
  const userMsg = {
    role: 'user',
    content: '<script>alert("xss")</script>How much do I owe?',
    timestamp: '10:30 AM',
  };
  const userHtml = AIFinanceUI.renderMessageBubble(userMsg);
  assert.ok(!userHtml.includes('<script>'));
  assert.ok(userHtml.includes('&lt;script&gt;'));
  assert.ok(userHtml.includes('How much do I owe?'));
  assert.ok(userHtml.includes('10:30 AM'));

  // Assistant message with figures and limitations
  const asstMsg = {
    role: 'assistant',
    content: 'You have an outstanding balance of $500.00.',
    figures: {
      total_rent_outstanding: '500.00',
      total_rent_paid: '1500.00',
      total_rent_charged: '2000.00',
      total_rent_overdue: '0.00',
      security_deposit_held: '1000.00',
      security_deposit_agreed: '1000.00',
      net_household_balance: '-50.00',
    },
    limitations: 'Utilities history is only available for the current lease year.',
    timestamp: '10:31 AM',
  };
  const asstHtml = AIFinanceUI.renderMessageBubble(asstMsg);
  assert.ok(asstHtml.includes('You have an outstanding balance of $500.00.'));
  assert.ok(asstHtml.includes('$500.00'));
  assert.ok(asstHtml.includes('Record Scope Notice:'));
  assert.ok(asstHtml.includes('Utilities history is only available'));
  assert.ok(asstHtml.includes('Authoritative RentMate Records'));
});

test('AIFinanceUI: suggested questions list is populated with core rental finance prompts', () => {
  assert.ok(Array.isArray(AIFinanceUI.suggestedQuestions));
  assert.equal(AIFinanceUI.suggestedQuestions.length >= 5, true);
  assert.ok(AIFinanceUI.suggestedQuestions.includes('Summarise my rental payments.'));
  assert.ok(AIFinanceUI.suggestedQuestions.includes('What do I currently owe?'));
  assert.ok(AIFinanceUI.suggestedQuestions.includes('Explain my household expenses.'));
});

