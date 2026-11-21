/**
 * Frontend Unit Tests for RentMate Analytics Dashboard.
 * Run with Node.js built-in test runner: `node --test frontend/tests/analytics.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { AnalyticsUI } from '../js/analytics/analytics.js';

test('AnalyticsUI: formatCurrency formats INR and international currencies properly', () => {
  const inrResult = AnalyticsUI.formatCurrency('15000', 'INR');
  assert.ok(inrResult.includes('15,000') || inrResult.includes('15000'), 'Includes formatted value');

  const zeroResult = AnalyticsUI.formatCurrency(0, 'INR');
  assert.ok(zeroResult.includes('0'), 'Handles zero amount');

  const nullResult = AnalyticsUI.formatCurrency(null, 'INR');
  assert.ok(nullResult.includes('0'), 'Handles null amount gracefully');

  const usdResult = AnalyticsUI.formatCurrency('2500.50', 'USD');
  assert.ok(usdResult.includes('2,500.5') || usdResult.includes('2500.5'), 'Handles USD');
});

test('AnalyticsUI: formatNumber formats counts with locale separators', () => {
  assert.equal(AnalyticsUI.formatNumber(0), '0');
  assert.equal(AnalyticsUI.formatNumber(42), '42');
  assert.equal(AnalyticsUI.formatNumber('1250'), '1,250');
  assert.equal(AnalyticsUI.formatNumber(null), '0');
  assert.equal(AnalyticsUI.formatNumber(undefined), '0');
});

test('AnalyticsUI: formatDate and formatMonth parse ISO dates accurately', () => {
  assert.equal(AnalyticsUI.formatDate('2026-10-18'), 'Oct 18, 2026');
  assert.equal(AnalyticsUI.formatDate(''), '—');
  assert.equal(AnalyticsUI.formatDate(null), '—');

  assert.equal(AnalyticsUI.formatMonth('2026-10'), 'Oct 2026');
  assert.equal(AnalyticsUI.formatMonth('2026-01'), 'Jan 2026');
  assert.equal(AnalyticsUI.formatMonth(''), '—');
});

test('AnalyticsUI: getDateRangePreset calculates standard ranges', () => {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, '0');
  const day = String(today.getDate()).padStart(2, '0');
  const todayIso = `${year}-${month}-${day}`;

  const monthPreset = AnalyticsUI.getDateRangePreset('month');
  assert.equal(monthPreset.end_date, todayIso);
  assert.equal(monthPreset.start_date, `${year}-${month}-01`);

  const last30Preset = AnalyticsUI.getDateRangePreset('last30');
  assert.equal(last30Preset.end_date, todayIso);
  assert.ok(last30Preset.start_date < last30Preset.end_date);

  const ytdPreset = AnalyticsUI.getDateRangePreset('ytd');
  assert.equal(ytdPreset.end_date, todayIso);
  assert.equal(ytdPreset.start_date, `${year}-01-01`);
});

test('AnalyticsUI: validateDates enforces date boundary rules', () => {
  const dummyContainer = {
    querySelector: () => ({
      innerHTML: '',
      textContent: '',
      classList: { remove: () => {}, add: () => {} },
    }),
  };

  // Valid date range
  assert.equal(
    AnalyticsUI.validateDates('2026-01-01', '2026-06-01', dummyContainer),
    true,
    'Valid date range should pass'
  );

  // Inverted date range (start after end)
  assert.equal(
    AnalyticsUI.validateDates('2026-08-01', '2026-02-01', dummyContainer),
    false,
    'Start after end should be rejected'
  );

  // Date range exceeding 5 years
  assert.equal(
    AnalyticsUI.validateDates('2018-01-01', '2026-01-01', dummyContainer),
    false,
    'Range exceeding 5 years should be rejected'
  );
});

test('AnalyticsUI: generateTrendChartSvg produces responsive SVG with series bars', () => {
  const sampleMonths = [
    { month: '2026-08', rent_charged: '50000', rent_collected: '45000', outstanding: '5000' },
    { month: '2026-09', rent_charged: '52000', rent_collected: '50000', outstanding: '2000' },
    { month: '2026-10', rent_charged: '55000', rent_collected: '52000', outstanding: '3000' },
  ];

  const svg = AnalyticsUI.generateTrendChartSvg(sampleMonths);
  assert.ok(svg.includes('<svg'), 'Output should contain an <svg> element');
  assert.ok(svg.includes('viewBox='), 'SVG has viewBox');
  assert.ok(svg.includes('role="img"'), 'SVG has accessibility role');
  assert.ok(svg.includes('Aug 2026'), 'Includes label for Aug 2026');
  assert.ok(svg.includes('Sep 2026'), 'Includes label for Sep 2026');
  assert.ok(svg.includes('Oct 2026'), 'Includes label for Oct 2026');

  // Series colors
  assert.ok(svg.includes('#6366f1'), 'Indigo for rent charged');
  assert.ok(svg.includes('#10b981'), 'Emerald for rent collected');
  assert.ok(svg.includes('#f59e0b'), 'Amber for outstanding rent');

  // Empty data handles gracefully
  assert.equal(AnalyticsUI.generateTrendChartSvg([]), '');
});

test('AnalyticsUI: initial state and tabs configuration', () => {
  assert.equal(AnalyticsUI.activeTab, 'overview');
  assert.ok(Array.isArray(AnalyticsUI.propertiesList));
  assert.equal(typeof AnalyticsUI.renderDashboard, 'function');
  assert.equal(typeof AnalyticsUI.handleExportCSV, 'function');
});
