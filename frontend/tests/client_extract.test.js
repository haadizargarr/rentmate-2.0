/**
 * Frontend Unit Tests for RentMate APIClient extractItems and response normalization.
 * Run with Node.js built-in test runner: `node --test frontend/tests/client_extract.test.js`
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { APIClient } from '../js/api/client.js';

test('APIClient.extractItems extracts array from { data: [...] } Page envelope', () => {
  const pageResponse = {
    data: [
      { id: '1', name: 'Property A' },
      { id: '2', name: 'Property B' },
    ],
    meta: {
      page: 1,
      limit: 20,
      total_items: 2,
      total_pages: 1,
    },
  };

  const extracted = APIClient.extractItems(pageResponse);
  assert.equal(Array.isArray(extracted), true);
  assert.equal(extracted.length, 2);
  assert.equal(extracted[0].name, 'Property A');
});

test('APIClient.extractItems extracts array from { items: [...] } envelope', () => {
  const itemsResponse = {
    items: [
      { id: 't1', first_name: 'John' },
      { id: 't2', first_name: 'Jane' },
    ],
    total: 2,
  };

  const extracted = APIClient.extractItems(itemsResponse);
  assert.equal(Array.isArray(extracted), true);
  assert.equal(extracted.length, 2);
  assert.equal(extracted[0].first_name, 'John');
});

test('APIClient.extractItems handles raw array input directly', () => {
  const rawList = [{ id: 'x' }, { id: 'y' }, { id: 'z' }];
  const extracted = APIClient.extractItems(rawList);
  assert.equal(Array.isArray(extracted), true);
  assert.equal(extracted.length, 3);
  assert.equal(extracted[2].id, 'z');
});

test('APIClient.extractItems safely handles null, undefined, and non-array objects', () => {
  assert.deepEqual(APIClient.extractItems(null), []);
  assert.deepEqual(APIClient.extractItems(undefined), []);
  assert.deepEqual(APIClient.extractItems({}), []);
  assert.deepEqual(APIClient.extractItems('unexpected string'), []);
  assert.deepEqual(APIClient.extractItems(123), []);
});
