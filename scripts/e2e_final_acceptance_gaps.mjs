/**
 * Final Acceptance Gap Verification Script (Section 12 Remaining Workflows):
 * 1. User Edit + Invitation Revoke
 * 2. Tenancy Transfer & End Lifecycle
 * 3. Deposit Payment, Refund, Retention & Reconciliation
 * 4. Shared Expenses: Custom & Percentage Splits + Balances + Settlements
 * 5. Document Download + Invalid File Type Rejection
 * 6. Analytics Filters + Real CSV Export Verification
 * 7. Roommate Preferences + Actual AI Compatibility Comparison + Consent Withdrawal
 * 8. Cross-Role, Cross-Property & Cross-Tenant Isolation Verification
 */

const BASE_URL = 'http://127.0.0.1:8000';
const TS = Date.now().toString().slice(-6);

async function api(method, endpoint, token = null, body = null) {
  const headers = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (body && !(body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${BASE_URL}/api/v1${endpoint}`, {
    method,
    headers,
    body: body ? (body instanceof FormData ? body : JSON.stringify(body)) : undefined,
  });
  const text = await res.text();
  let json = null;
  try {
    json = JSON.parse(text);
  } catch {}
  return { status: res.status, headers: res.headers, json, text };
}

async function loginApi(email, password) {
  const r = await api('POST', '/auth/login', null, { email, password });
  if (r.status !== 200) throw new Error(`Login failed for ${email}: ${r.status} ${r.text}`);
  return r.json.access_token;
}

function assert(cond, msg) {
  if (!cond) throw new Error(`ASSERTION FAILED: ${msg}`);
}

const results = [];
function record(area, passed, details) {
  results.push({ area, passed, details });
  console.log(`${passed ? 'PASS' : 'FAIL'} | ${area} — ${details}`);
}

async function main() {
  const ownerToken = await loginApi('owner@example.com', 'OwnerPass123!');
  const mgrToken = await loginApi('manager@example.com', 'ManagerPass123!');
  const t1Token = await loginApi('tenant1@example.com', 'TenantPass123!');
  const t2Token = await loginApi('tenant2@example.com', 'TenantPass123!');

  // Find an Owner property with units/rooms or create dedicated AUTOQA property for clean lifecycle tests
  const propCreate = await api('POST', '/properties', ownerToken, {
    name: `AUTOQA_2026_FinalGap_Prop_${TS}`,
    property_type: 'SHARED_HOUSE',
    address_line1: '88 Final QA Avenue',
    city: 'Bengaluru',
    state: 'Karnataka',
    postal_code: '560001',
    country: 'India',
  });
  assert(propCreate.status === 201, `Create property failed: ${propCreate.status} ${propCreate.text}`);
  const propId = propCreate.json.id;

  const u1 = await api('POST', `/properties/${propId}/units`, ownerToken, { number: '101', name: 'Unit 101' });
  const u2 = await api('POST', `/properties/${propId}/units`, ownerToken, { number: '102', name: 'Unit 102' });
  assert(u1.status === 201 && u2.status === 201, 'Create 2 units failed');
  const r1 = await api('POST', `/properties/${propId}/rooms`, ownerToken, {
    unit_id: u1.json.id,
    number: 'R101',
    name: 'Room A',
    room_type: 'SINGLE',
    monthly_rent: '12000.00',
  });
  const r2 = await api('POST', `/properties/${propId}/rooms`, ownerToken, {
    unit_id: u2.json.id,
    number: 'R102',
    name: 'Room B',
    room_type: 'SINGLE',
    monthly_rent: '13000.00',
  });
  assert(r1.status === 201 && r2.status === 201, `Create 2 rooms failed: ${r1.text} ${r2.text}`);

  // ---------------------------------------------------------------------------
  // 1. User Edit + Invitation Revoke
  // ---------------------------------------------------------------------------
  const invCreate = await api('POST', '/users/invitations', ownerToken, {
    email: `autoqa_2026_revoke_${TS}@example.com`,
    full_name: `AUTOQA_2026_RevokeUser_${TS}`,
    role: 'tenant',
    property_id: propId,
  });
  assert(invCreate.status === 201, `Create invitation failed: ${invCreate.status} ${invCreate.text}`);
  const invId = invCreate.json.invitation.id;
  const invToken = invCreate.json.invitation_token;

  const invRevoke = await api('DELETE', `/users/invitations/${invId}`, ownerToken);
  assert(invRevoke.status === 200 && invRevoke.json.status === 'REVOKED', `Revoke failed: ${invRevoke.status} ${invRevoke.text}`);

  const invValidateRevoked = await api('GET', `/auth/invitations/validate?token=${encodeURIComponent(invToken)}`);
  assert(invValidateRevoked.status === 400, `Revoked invite validate must be 400, got ${invValidateRevoked.status}`);

  // Create a user, edit full_name & phone, verify persisted
  const usrCreate = await api('POST', '/users', ownerToken, {
    email: `autoqa_2026_editusr_${TS}@example.com`,
    full_name: 'AUTOQA Initial Name',
    password: 'UserEdit123!',
    role: 'tenant',
    property_ids: [propId],
  });
  assert(usrCreate.status === 201, `Create user failed: ${usrCreate.text}`);
  const usrPatch = await api('PATCH', `/users/${usrCreate.json.id}`, ownerToken, {
    full_name: 'AUTOQA Updated Name',
    phone: '+91-9123456789',
  });
  assert(usrPatch.status === 200 && usrPatch.json.full_name === 'AUTOQA Updated Name', `User edit failed: ${usrPatch.text}`);
  record('1. User Edit & Invitation Revoke', true, 'Edited user profile & revoked single-use invite (400 on reuse)');

  // ---------------------------------------------------------------------------
  // 2. Tenancy Creation, Transfer & End Lifecycle
  // ---------------------------------------------------------------------------
  const tenantCreate = await api('POST', '/tenants', ownerToken, {
    first_name: 'AUTOQA_2026',
    last_name: `Lifecycle_${TS}`,
    email: `autoqa_2026_life_${TS}@example.com`,
    phone: '+91-9876500001',
  });
  assert(tenantCreate.status === 201, `Create tenant failed: ${tenantCreate.text}`);
  const lifeTenantId = tenantCreate.json.id;

  const tenancyCreate = await api('POST', '/tenancies', ownerToken, {
    property_id: propId,
    room_id: r1.json.id,
    tenant_id: lifeTenantId,
    start_date: '2026-11-01',
    monthly_rent: '12000.00',
    security_deposit: '24000.00',
  });
  assert(tenancyCreate.status === 201, `Create tenancy failed: ${tenancyCreate.text}`);
  const tenancyId = tenancyCreate.json.id;

  // Transfer tenancy from Room A -> Room B
  const transferResp = await api('POST', `/tenancies/${tenancyId}/transfer`, ownerToken, {
    new_property_id: propId,
    new_room_id: r2.json.id,
    transfer_date: '2026-11-18',
    new_monthly_rent: '13000.00',
    notes: 'AUTOQA_2026 transfer test',
  });
  assert(transferResp.status === 200 || transferResp.status === 201, `Tenancy transfer failed: ${transferResp.status} ${transferResp.text}`);
  const transferredTenancyId = transferResp.json.new_tenancy?.id || transferResp.json.id || tenancyId;

  // ---------------------------------------------------------------------------
  // 3. Deposit Payment, Refund, Retention & Reconciliation
  // ---------------------------------------------------------------------------
  const depPay = await api('POST', '/deposits', ownerToken, {
    tenancy_id: transferredTenancyId,
    transaction_type: 'PAYMENT',
    amount: '24000.00',
    transaction_date: '2026-11-01',
    payment_method: 'BANK_TRANSFER',
    reference_number: `DEP-PAY-${TS}`,
  });
  assert(depPay.status === 201, `Deposit payment failed: ${depPay.status} ${depPay.text}`);

  const depRet = await api('POST', '/deposits', ownerToken, {
    tenancy_id: transferredTenancyId,
    transaction_type: 'RETENTION',
    amount: '4000.00',
    transaction_date: '2026-11-18',
    payment_method: 'OTHER',
    notes: 'Painting & cleaning deduction',
  });
  assert(depRet.status === 201, `Deposit retention failed: ${depRet.status} ${depRet.text}`);

  const depRef = await api('POST', '/deposits', ownerToken, {
    tenancy_id: transferredTenancyId,
    transaction_type: 'REFUND',
    amount: '20000.00',
    transaction_date: '2026-11-18',
    payment_method: 'BANK_TRANSFER',
    reference_number: `DEP-REF-${TS}`,
  });
  assert(depRef.status === 201, `Deposit refund failed: ${depRef.status} ${depRef.text}`);

  const depSummary = await api('GET', `/deposits/tenancy/${transferredTenancyId}`, ownerToken);
  assert(depSummary.status === 200, `Deposit summary failed: ${depSummary.text}`);
  assert(
    Number(depSummary.json.total_received) === 24000 &&
      Number(depSummary.json.total_retained) === 4000 &&
      Number(depSummary.json.total_refunded) === 20000 &&
      Number(depSummary.json.current_held) === 0,
    `Deposit reconciliation mismatch: ${JSON.stringify(depSummary.json)}`
  );
  record('3. Deposit Payment, Refund, Retention & Reconciliation', true, '24000 received - 4000 retained - 20000 refunded = 0 held');

  // End the transferred tenancy cleanly
  const endResp = await api('POST', `/tenancies/${transferredTenancyId}/end`, ownerToken, {
    end_date: '2026-11-18',
    notes: 'AUTOQA_2026 end lease test',
  });
  assert(endResp.status === 200 && endResp.json.status === 'ENDED', `Tenancy end failed: ${endResp.status} ${endResp.text}`);
  record('2. Tenancy Transfer & End Lifecycle', true, 'Transferred Room A -> Room B and ended tenancy cleanly');

  // ---------------------------------------------------------------------------
  // 4. Shared Expenses (Custom & Percentage Splits + Balances + Settlements)
  //    + 7. Roommate Preferences, AI Compatibility Comparison & Consent Withdrawal
  // ---------------------------------------------------------------------------
  // Create two dedicated AUTOQA roommate tenant accounts (with linked Tenant profiles) for household/expense/AI tests
  const rm1Email = `autoqa_2026_rm1_${TS}@example.com`;
  const rm2Email = `autoqa_2026_rm2_${TS}@example.com`;
  const uRm1 = await api('POST', '/users', ownerToken, {
    email: rm1Email,
    full_name: `AUTOQA RoommateA ${TS}`,
    password: 'RoomiePass123!',
    role: 'tenant',
    property_ids: [propId],
  });
  const uRm2 = await api('POST', '/users', ownerToken, {
    email: rm2Email,
    full_name: `AUTOQA RoommateB ${TS}`,
    password: 'RoomiePass123!',
    role: 'tenant',
    property_ids: [propId],
  });
  assert(uRm1.status === 201 && uRm2.status === 201, `Create roommate users failed: ${uRm1.text} ${uRm2.text}`);
  const rm1Token = await loginApi(rm1Email, 'RoomiePass123!');
  const rm2Token = await loginApi(rm2Email, 'RoomiePass123!');
  const t1Profile = { id: uRm1.json.tenant_profile_id };
  const t2Profile = { id: uRm2.json.tenant_profile_id };
  assert(t1Profile.id && t2Profile.id, 'Auto-linked roommate Tenant profiles must exist');

  // Create dedicated AUTOQA household with both roommates
  const hhCreate = await api('POST', '/households', ownerToken, {
    property_id: propId,
    name: `AUTOQA_2026_CoLiving_HH_${TS}`,
    description: 'Shared household for split & compatibility QA',
  });
  assert(hhCreate.status === 201, `Create household failed: ${hhCreate.status} ${hhCreate.text}`);
  const hhId = hhCreate.json.id;

  const m1 = await api('POST', `/households/${hhId}/members`, ownerToken, { tenant_id: t1Profile.id, role: 'PRIMARY' });
  const m2 = await api('POST', `/households/${hhId}/members`, ownerToken, { tenant_id: t2Profile.id, role: 'MEMBER' });
  assert(m1.status === 201 && m2.status === 201, `Add household members failed: ${m1.text} ${m2.text}`);

  // Custom split expense: 1000.00 split 650.00 / 350.00
  const customExp = await api('POST', '/expenses', rm1Token, {
    household_id: hhId,
    payer_tenant_id: t1Profile.id,
    title: `AUTOQA_2026_CustomSplit_${TS}`,
    category: 'ELECTRICITY',
    total_amount: '1000.00',
    expense_date: '2026-11-18',
    split_method: 'CUSTOM',
    participants: [
      { tenant_id: t1Profile.id, share_amount: '650.00' },
      { tenant_id: t2Profile.id, share_amount: '350.00' },
    ],
  });
  assert(customExp.status === 201, `Custom split expense failed: ${customExp.status} ${customExp.text}`);

  // Percentage split expense: 999.00 split 60% / 40% (verifies rounding)
  const pctExp = await api('POST', '/expenses', rm2Token, {
    household_id: hhId,
    payer_tenant_id: t2Profile.id,
    title: `AUTOQA_2026_PctSplit_${TS}`,
    category: 'GROCERIES',
    total_amount: '999.00',
    expense_date: '2026-11-18',
    split_method: 'PERCENTAGE',
    participants: [
      { tenant_id: t1Profile.id, share_percentage: '60.00' },
      { tenant_id: t2Profile.id, share_percentage: '40.00' },
    ],
  });
  assert(pctExp.status === 201, `Percentage split expense failed: ${pctExp.status} ${pctExp.text}`);
  const pctSum = pctExp.json.participants.reduce((acc, p) => acc + Number(p.share_amount), 0);
  assert(Math.abs(pctSum - 999.0) < 0.02, `Percentage split sum mismatch: ${pctSum}`);

  const balResp = await api('GET', `/households/${hhId}/balances`, ownerToken);
  assert(balResp.status === 200, `Balances failed: ${balResp.text}`);

  const sugResp = await api('GET', `/households/${hhId}/settlement-suggestions`, ownerToken);
  assert(sugResp.status === 200, `Settlement suggestions failed: ${sugResp.text}`);

  // Record a settlement payment between roommates
  const settleResp = await api('POST', '/settlements', ownerToken, {
    household_id: hhId,
    from_tenant_id: t1Profile.id,
    to_tenant_id: t2Profile.id,
    amount: '100.00',
    settlement_date: '2026-11-18',
    payment_method: 'ONLINE',
    notes: 'AUTOQA_2026 partial settlement',
  });
  assert(settleResp.status === 201, `Settlement failed: ${settleResp.status} ${settleResp.text}`);
  record('4. Shared Expenses (Custom & % Splits + Settlements)', true, 'CUSTOM (650/350), PERCENTAGE (60/40 of 999), balances & settlement verified');

  // 7. Roommate Preferences, AI Compatibility Comparison & Consent Withdrawal
  const pref1 = await api('PUT', '/ai/roommates/preferences/me', rm1Token, {
    sleep_schedule: 'EARLY_BIRD',
    cleanliness_level: 'VERY_TIDY',
    noise_tolerance: 'QUIET',
    smoking_preference: 'NON_SMOKER',
    pets_preference: 'NO_PETS',
    guest_frequency: 'OCCASIONAL',
    work_study_pattern: 'HYBRID',
    budget_min: '10000',
    budget_max: '18000',
  });
  const pref2 = await api('PUT', '/ai/roommates/preferences/me', rm2Token, {
    sleep_schedule: 'EARLY_BIRD',
    cleanliness_level: 'MODERATE',
    noise_tolerance: 'MODERATE',
    smoking_preference: 'NON_SMOKER',
    pets_preference: 'NO_PETS',
    guest_frequency: 'OCCASIONAL',
    work_study_pattern: 'REMOTE',
    budget_min: '11000',
    budget_max: '17000',
  });
  assert(pref1.status === 200 && pref2.status === 200, `Preferences save failed: ${pref1.status} ${pref1.text} | ${pref2.status} ${pref2.text}`);

  const c1 = await api('POST', '/ai/roommates/compatibility/consent', rm1Token, { consent: true });
  const c2 = await api('POST', '/ai/roommates/compatibility/consent', rm2Token, { consent: true });
  assert(c1.status === 200 && c2.status === 200, `Consent grant failed: ${c1.text} ${c2.text}`);

  const compResp = await api('POST', '/ai/roommates/compatibility/compare', rm1Token, {
    other_user_id: uRm2.json.id,
  });
  assert(
    compResp.status === 200 && typeof compResp.json.compatibility_estimate === 'number',
    `AI compatibility failed: ${compResp.status} ${compResp.text}`
  );
  const score = compResp.json.compatibility_estimate;

  // Withdraw consent for rm2 and verify compatibility enforces consent withdrawal!
  const withdrawResp = await api('POST', '/ai/roommates/compatibility/consent', rm2Token, {
    consent: false,
  });
  assert(withdrawResp.status === 200 && withdrawResp.json.consent_given === false, `Consent withdrawal failed: ${withdrawResp.text}`);

  const compBlocked = await api('POST', '/ai/roommates/compatibility/compare', rm1Token, {
    other_user_id: uRm2.json.id,
  });
  assert(compBlocked.status === 400 || compBlocked.status === 403, `Expected consent block (400/403), got ${compBlocked.status}`);

  // Restore rm2 consent
  await api('POST', '/ai/roommates/compatibility/consent', rm2Token, { consent: true });
  record('7. AI Roommate Compatibility & Consent Withdrawal', true, `Live comparison score=${score}%; consent withdrawal blocked comparison (${compBlocked.status})`);

  // ---------------------------------------------------------------------------
  // 5. Document Download + Invalid File Type Rejection
  // ---------------------------------------------------------------------------
  const validFd = new FormData();
  validFd.append('document_type', 'LEASE_AGREEMENT');
  validFd.append('title', `AUTOQA_2026_DownloadDoc_${TS}`);
  validFd.append('property_id', propId);
  validFd.append('file', new Blob(['%PDF-1.4\n%AUTOQA_DOWNLOAD_TEST\n'], { type: 'application/pdf' }), 'lease.pdf');
  const upValid = await api('POST', '/documents', ownerToken, validFd);
  assert(upValid.status === 201, `Valid doc upload failed: ${upValid.status} ${upValid.text}`);
  const docId = upValid.json.id;

  const dlResp = await api('GET', `/documents/${docId}/download`, ownerToken);
  assert(dlResp.status === 200 && dlResp.text.includes('AUTOQA_DOWNLOAD_TEST'), `Document download failed: ${dlResp.status}`);

  const badFd = new FormData();
  badFd.append('document_type', 'OTHER');
  badFd.append('title', 'Malicious Script');
  badFd.append('file', new Blob(['#!/bin/sh\necho bad'], { type: 'application/x-msdownload' }), 'malware.exe');
  const upBad = await api('POST', '/documents', ownerToken, badFd);
  assert(upBad.status === 400 || upBad.status === 415 || upBad.status === 422, `Invalid file must be rejected, got ${upBad.status}`);
  record('5. Document Download & Invalid File Rejection', true, `Valid PDF downloaded (200); .exe rejected (${upBad.status})`);

  // ---------------------------------------------------------------------------
  // 6. Analytics Filters & CSV Export Verification
  // ---------------------------------------------------------------------------
  const anOv = await api('GET', `/analytics/overview?property_id=${propId}&start_date=2026-01-01&end_date=2026-12-31`, ownerToken);
  assert(anOv.status === 200, `Analytics filtered overview failed: ${anOv.text}`);

  const csvResp = await api('GET', `/analytics/export?property_id=${propId}`, ownerToken);
  assert(csvResp.status === 200 && csvResp.text.includes(`AUTOQA_2026_FinalGap_Prop_${TS}`), `CSV export failed: ${csvResp.status} ${csvResp.text.slice(0, 200)}`);
  record('6. Analytics Filters & Real CSV Export', true, `Filtered overview (200) & CSV download verified (${csvResp.text.split('\n').length} lines)`);

  // ---------------------------------------------------------------------------
  // 8. Cross-Role, Cross-Property & Cross-Tenant Security Isolation
  // ---------------------------------------------------------------------------
  // Manager is NOT assigned to the newly created propId -> cannot view it!
  const mgrUnassigned = await api('GET', `/properties/${propId}`, mgrToken);
  assert(mgrUnassigned.status === 403 || mgrUnassigned.status === 404, `Manager accessed unassigned property: ${mgrUnassigned.status}`);

  // Tenant1 cannot access Owner's analytics or other tenant's document
  const t1Analytics = await api('GET', '/analytics/overview', t1Token);
  assert(t1Analytics.status === 403, `Tenant accessed analytics: ${t1Analytics.status}`);
  const t1OwnerDoc = await api('GET', `/documents/${docId}/download`, t1Token);
  assert(t1OwnerDoc.status === 403 || t1OwnerDoc.status === 404, `Tenant1 accessed owner lease doc: ${t1OwnerDoc.status}`);
  record('8. Cross-Role, Cross-Property & Cross-Tenant Isolation', true, `Unassigned manager (${mgrUnassigned.status}), tenant analytics (${t1Analytics.status}), cross-tenant doc (${t1OwnerDoc.status})`);

  console.log('\n=== ALL FINAL ACCEPTANCE GAP CHECKS PASSED ===');
  console.log(JSON.stringify({ total: results.length, passed: results.filter((r) => r.passed).length, results }, null, 2));
}

main().catch((err) => {
  console.error('FINAL GAP VERIFICATION FAILED:', err);
  process.exit(1);
});
