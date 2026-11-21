/**
 * Frontend tests for Phase 2 QA hierarchy bug fixes:
 * BUG-04, BUG-05, BUG-06, BUG-07, BUG-08, BUG-09, BUG-10, BUG-14, BUG-15, BUG-16.
 */

import test from 'node:test';
import assert from 'node:assert/strict';
import { HierarchyUI } from '../js/properties/hierarchy.js';
import { DashboardUI } from '../js/dashboard/dashboard.js';

test('HierarchyUI: renderUnitNode includes Edit button, room count badge, and clickable header (BUG-05, BUG-06, BUG-14, BUG-15)', () => {
  const mockUnit = {
    id: 'unit-123',
    number: '101',
    name: 'Corner Suite',
    floor: '1',
    rooms: [
      { id: 'r1', number: '101A', status: 'AVAILABLE', room_type: 'SINGLE', capacity: 1, monthly_rent: 10000, beds: [] }
    ],
  };

  const html = HierarchyUI.renderUnitNode(mockUnit, false);

  // Edit button present
  assert.ok(html.includes('btn-edit-unit'), 'Unit node must render an edit button (.btn-edit-unit)');
  assert.ok(html.includes('data-unit-id="unit-123"'), 'Unit edit button must bind unit-id');

  // Clickable header present
  assert.ok(html.includes('btn-unit-header'), 'Unit node must render a clickable header (.btn-unit-header)');

  // Room count badge present
  assert.ok(html.includes('1 Room'), 'Unit node must display its room count badge');
});

test('HierarchyUI: renderRoomNode includes Edit button and clickable room header (BUG-04, BUG-06, BUG-16)', () => {
  const mockRoom = {
    id: 'room-456',
    number: 'R-202',
    name: 'Deluxe Room',
    room_type: 'DOUBLE',
    capacity: 2,
    monthly_rent: 18000,
    status: 'AVAILABLE',
    beds: [
      { id: 'b1', number: 'Bed 1', bed_type: 'Single Bed', status: 'AVAILABLE' }
    ],
  };

  const html = HierarchyUI.renderRoomNode(mockRoom, false);

  // Edit button present
  assert.ok(html.includes('btn-edit-room'), 'Room node must render an edit button (.btn-edit-room)');
  assert.ok(html.includes('data-room-id="room-456"'), 'Room edit button must bind room-id');

  // Clickable header present
  assert.ok(html.includes('btn-room-header'), 'Room node must render a clickable header (.btn-room-header)');

  // Shows bed type if configured
  assert.ok(html.includes('Single Bed'), 'Room bed list must show bed type');
});

test('HierarchyUI: renderBuildingNode displays unit and room summary badge (BUG-10)', () => {
  const mockBldg = {
    id: 'bldg-789',
    name: 'Block Alpha',
    description: 'Main Tower',
    units: [{ id: 'u1', number: '101', rooms: [] }],
    rooms: [{ id: 'r1', number: '201', beds: [] }],
  };

  const html = HierarchyUI.renderBuildingNode(mockBldg, false);
  assert.ok(html.includes('1 Units • 1 Rooms'), 'Building must summarize nested units and rooms');
});

test('DashboardUI: renderShell includes Overview nav item and clickable brand logo (BUG-08, BUG-09)', () => {
  const container = { innerHTML: '', querySelector: () => null };
  DashboardUI.renderShell(container);

  assert.ok(container.innerHTML.includes('id="nav-overview"'), 'Sidebar must include nav-overview item');
  assert.ok(container.innerHTML.includes('id="brand-home"'), 'Sidebar brand must have id brand-home');
  assert.ok(container.innerHTML.includes('id="mobile-brand-home"'), 'Mobile header brand must have id mobile-brand-home');
  assert.ok(container.innerHTML.includes('Dashboard Overview'), 'Sidebar must label Dashboard Overview');
});

test('DashboardUI: renderOverview includes interactive Occupancy KPI card shortcut (BUG-17)', async () => {
  const workspace = {
    innerHTML: '',
    querySelector: () => null,
  };
  await DashboardUI.renderOverview(workspace);

  assert.ok(workspace.innerHTML.includes('id="card-kpi-occupancy"'), 'Overview must render interactive Occupancy KPI card (#card-kpi-occupancy)');
  assert.ok(workspace.innerHTML.includes('id="card-kpi-properties"'), 'Overview must render Properties KPI card (#card-kpi-properties)');
  assert.ok(workspace.innerHTML.includes('id="card-kpi-units"'), 'Overview must render Units KPI card (#card-kpi-units)');
  assert.ok(workspace.innerHTML.includes('id="card-kpi-rooms"'), 'Overview must render Rooms KPI card (#card-kpi-rooms)');
  assert.ok(workspace.innerHTML.includes('View Occupancy &rarr;'), 'Occupancy KPI card must render explicit View Occupancy shortcut');
});
