/**
 * Frontend Unit Tests for RentMate AI Rental Listing Assistant.
 * Run with Node.js built-in test runner: `node --test frontend/tests/ai_listing.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { AIListingUI } from '../js/properties/ai_listing.js';

test('AIListingUI: validateListingInput validates numeric constraints and object presence', () => {
  // Empty, null, non-object
  assert.equal(AIListingUI.validateListingInput(null).valid, false);
  assert.equal(AIListingUI.validateListingInput(undefined).valid, false);
  assert.equal(AIListingUI.validateListingInput('not-an-object').valid, false);

  // Negative rent
  const negRent = AIListingUI.validateListingInput({ monthly_rent: -50 });
  assert.equal(negRent.valid, false);
  assert.ok(negRent.error.includes('non-negative'));

  // Invalid rent string
  const invalidRent = AIListingUI.validateListingInput({ monthly_rent: 'abc' });
  assert.equal(invalidRent.valid, false);
  assert.ok(invalidRent.error.includes('non-negative'));

  // Negative bedrooms
  const negBeds = AIListingUI.validateListingInput({ bedrooms: -2 });
  assert.equal(negBeds.valid, false);
  assert.ok(negBeds.error.includes('non-negative integer'));

  // Negative bathrooms
  const negBaths = AIListingUI.validateListingInput({ bathrooms: -1 });
  assert.equal(negBaths.valid, false);
  assert.ok(negBaths.error.includes('non-negative number'));

  // Valid inputs
  const validEmpty = AIListingUI.validateListingInput({});
  assert.equal(validEmpty.valid, true);

  const validFull = AIListingUI.validateListingInput({
    property_type: 'Apartment',
    monthly_rent: 2400,
    bedrooms: 2,
    bathrooms: 2,
  });
  assert.equal(validFull.valid, true);
});

test('AIListingUI: formatSellingPoints renders badges with checkmarks and handles null/empty', () => {
  assert.equal(AIListingUI.formatSellingPoints(null), '');
  assert.equal(AIListingUI.formatSellingPoints([]), '');
  assert.equal(AIListingUI.formatSellingPoints(undefined), '');

  const points = ['Prime Location', 'Sun-drenched living area', 'Modern stainless appliances'];
  const html = AIListingUI.formatSellingPoints(points);
  assert.ok(html.includes('Key Selling Points'));
  assert.ok(html.includes('Prime Location'));
  assert.ok(html.includes('Sun-drenched living area'));
  assert.ok(html.includes('Modern stainless appliances'));
  assert.ok(html.includes('✓'));
});

test('AIListingUI: renderResultCard renders title, summary, description, and variations', () => {
  assert.equal(AIListingUI.renderResultCard(null), '');

  const output = {
    title: 'Stunning Modern 2BHK in Bandra West',
    summary: 'A sunlit sanctuary close to dining and transit.',
    description: 'Welcome to this exquisitely appointed 2-bedroom home featuring floor-to-ceiling windows and central AC.',
    selling_points: ['Modern kitchen', 'Reserved parking'],
    variations: [
      'Chic 2BHK Urban Haven in Bandra',
      'Spacious Sun-Drenched Apartment in Prime Location',
    ],
  };

  const html = AIListingUI.renderResultCard(output);
  assert.ok(html.includes('Stunning Modern 2BHK in Bandra West'));
  assert.ok(html.includes('A sunlit sanctuary close to dining and transit.'));
  assert.ok(html.includes('Welcome to this exquisitely appointed'));
  assert.ok(html.includes('Modern kitchen'));
  assert.ok(html.includes('Reserved parking'));
  assert.ok(html.includes('Chic 2BHK Urban Haven in Bandra'));
  assert.ok(html.includes('btn-copy-title'));
  assert.ok(html.includes('btn-copy-description'));
});

test('AIListingUI: escapeHTML and renderResultCard protect against XSS injection', () => {
  // Direct escapeHTML tests
  assert.equal(AIListingUI.escapeHTML(null), '');
  assert.equal(AIListingUI.escapeHTML(undefined), '');
  assert.equal(
    AIListingUI.escapeHTML('<script>alert("xss")</script>&"\''),
    '&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;&amp;&quot;&#039;'
  );

  // XSS injection in output card fields
  const maliciousOutput = {
    title: '<img src=x onerror=alert(1)>Luxury Penthouse',
    summary: '<script>stealCookie()</script>Safe teaser',
    description: '<svg onload=alert(2)>Spacious terrace',
    selling_points: ['<iframe src="evil.com"></iframe>Balcony'],
    variations: ['<b onmouseover=evil()>Headline</b>'],
  };

  const cardHtml = AIListingUI.renderResultCard(maliciousOutput);
  assert.ok(!cardHtml.includes('<script>stealCookie()</script>'));
  assert.ok(!cardHtml.includes('<img src=x onerror=alert(1)>'));
  assert.ok(!cardHtml.includes('<svg onload=alert(2)>'));
  assert.ok(!cardHtml.includes('<iframe src="evil.com">'));
  assert.ok(cardHtml.includes('&lt;script&gt;stealCookie()&lt;/script&gt;'));
  assert.ok(cardHtml.includes('&lt;img src=x onerror=alert(1)&gt;'));
});

