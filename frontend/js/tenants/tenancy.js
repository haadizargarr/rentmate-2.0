/**
 * Tenancy & Occupancy Management UI module for RentMate.
 * Handles Tenancy creation, hierarchy selection, tenancy end, and tenancy transfer.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class TenancyUI {
  static async openAssignModal(tenantId = null, presetLocation = null, onSuccess = null) {
    try {
      // Fetch active tenants and properties
      const [tenantsRes, propertiesRes] = await Promise.all([
        APIClient.get('/tenants', { limit: 100, status: 'ACTIVE' }),
        APIClient.get('/properties', { limit: 100, status: 'ACTIVE' }),
      ]);

      const tenants = APIClient.extractItems(tenantsRes);
      const properties = APIClient.extractItems(propertiesRes);

      if (properties.length === 0) {
        Toast.error('No active properties available. Please create a property first.');
        return;
      }

      const today = new Date().toISOString().split('T')[0];

      Modal.open({
        title: 'Assign Tenant / Create Tenancy',
        content: `
          <form id="form-assign-tenancy" class="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
            <!-- Tenant Selection (if not pre-selected) -->
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Select Tenant *</label>
              <select name="tenant_id" required ${tenantId ? 'disabled' : ''}
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">
                <option value="">-- Choose Tenant --</option>
                ${tenants.map(t => `
                  <option value="${t.id}" ${t.id === tenantId ? 'selected' : ''}>
                    ${t.full_name} (${t.email}) ${t.current_tenancy ? '[Occupied]' : ''}
                  </option>
                `).join('')}
              </select>
            </div>

            <!-- Property Hierarchy Pickers -->
            <div class="space-y-3 pt-2 border-t border-slate-200">
              <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider">Property & Location Assignment</h4>
              
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Property *</label>
                <select id="select-property-id" name="property_id" required
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">
                  <option value="">-- Select Property --</option>
                  ${properties.map(p => `
                    <option value="${p.id}" ${presetLocation?.property_id === p.id ? 'selected' : ''}>
                      ${p.name} (${p.property_type})
                    </option>
                  `).join('')}
                </select>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Building (Optional)</label>
                  <select id="select-building-id" name="building_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Any / Direct --</option>
                  </select>
                </div>
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Unit (Optional)</label>
                  <select id="select-unit-id" name="unit_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Any / Direct --</option>
                  </select>
                </div>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Room (Optional)</label>
                  <select id="select-room-id" name="room_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Select Room --</option>
                  </select>
                </div>
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Bed (Optional)</label>
                  <select id="select-bed-id" name="bed_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Select Bed --</option>
                  </select>
                </div>
              </div>
            </div>

            <!-- Lease Dates -->
            <div class="pt-2 border-t border-slate-200 grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Start Date *</label>
                <input type="date" name="start_date" required value="${today}"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">End Date (Optional)</label>
                <input type="date" name="end_date" placeholder="Ongoing if empty"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
            </div>

            <!-- Financials -->
            <div class="pt-2 border-t border-slate-200 grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Monthly Rent *</label>
                <input type="number" id="input-monthly-rent" name="monthly_rent" required value="0" min="0" step="0.01"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Security Deposit *</label>
                <input type="number" id="input-security-deposit" name="security_deposit" required value="0" min="0" step="0.01"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Notes</label>
              <textarea name="notes" rows="2" placeholder="Lease terms or comments..."
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"></textarea>
            </div>
          </form>
        `,
        confirmText: 'Create Lease',
        onConfirm: async () => {
          const form = document.querySelector('#form-assign-tenancy');
          const formData = new FormData(form);
          const payload = Object.fromEntries(formData.entries());

          if (tenantId) payload.tenant_id = tenantId;

          // Convert numeric values
          payload.monthly_rent = parseFloat(payload.monthly_rent || '0');
          payload.security_deposit = parseFloat(payload.security_deposit || '0');

          // Clean empty string IDs
          ['building_id', 'unit_id', 'room_id', 'bed_id', 'end_date', 'notes'].forEach(key => {
            if (payload[key] === '') payload[key] = null;
          });

          await APIClient.post('/tenancies', payload);
          Toast.success('Tenancy created and bed/room updated!');
          if (onSuccess) onSuccess();
        },
      });

      // Bind hierarchy cascading dropdowns
      this.bindHierarchyCascade(presetLocation);

    } catch (err) {
      Toast.error(`Failed to load assignment form: ${err.message}`);
    }
  }

  static bindHierarchyCascade(preset = null) {
    const propSelect = document.querySelector('#select-property-id');
    const bldgSelect = document.querySelector('#select-building-id');
    const unitSelect = document.querySelector('#select-unit-id');
    const roomSelect = document.querySelector('#select-room-id');
    const bedSelect = document.querySelector('#select-bed-id');

    const rentInput = document.querySelector('#input-monthly-rent');
    const depositInput = document.querySelector('#input-security-deposit');

    let currentTree = null;

    propSelect.onchange = async () => {
      const propId = propSelect.value;
      bldgSelect.innerHTML = '<option value="">-- Any / Direct --</option>';
      unitSelect.innerHTML = '<option value="">-- Any / Direct --</option>';
      roomSelect.innerHTML = '<option value="">-- Select Room --</option>';
      bedSelect.innerHTML = '<option value="">-- Select Bed --</option>';

      if (!propId) return;

      try {
        currentTree = await APIClient.get(`/properties/${propId}/tree`);
        
        // Populate buildings
        if (currentTree.buildings && currentTree.buildings.length > 0) {
          currentTree.buildings.forEach(b => {
            bldgSelect.innerHTML += `<option value="${b.id}">${b.name}</option>`;
          });
        }

        // Populate direct units
        if (currentTree.units && currentTree.units.length > 0) {
          currentTree.units.forEach(u => {
            unitSelect.innerHTML += `<option value="${u.id}">Unit ${u.number} (${u.name || 'Flat'})</option>`;
          });
        }

        // Populate direct rooms
        if (currentTree.rooms && currentTree.rooms.length > 0) {
          currentTree.rooms.forEach(r => {
            roomSelect.innerHTML += `<option value="${r.id}" data-rent="${r.monthly_rent}" data-deposit="${r.deposit_amount}">Room ${r.number} (${r.status})</option>`;
          });
        }
      } catch (err) {
        Toast.error(`Failed to load property structure: ${err.message}`);
      }
    };

    bldgSelect.onchange = () => {
      const bldgId = bldgSelect.value;
      unitSelect.innerHTML = '<option value="">-- Any / Direct --</option>';
      roomSelect.innerHTML = '<option value="">-- Select Room --</option>';
      bedSelect.innerHTML = '<option value="">-- Select Bed --</option>';

      if (!currentTree) return;

      if (bldgId) {
        const bldg = currentTree.buildings?.find(b => b.id === bldgId);
        if (bldg) {
          if (bldg.units) {
            bldg.units.forEach(u => {
              unitSelect.innerHTML += `<option value="${u.id}">Unit ${u.number} (${u.name || 'Flat'})</option>`;
            });
          }
          if (bldg.rooms) {
            bldg.rooms.forEach(r => {
              roomSelect.innerHTML += `<option value="${r.id}" data-rent="${r.monthly_rent}" data-deposit="${r.deposit_amount}">Room ${r.number} (${r.status})</option>`;
            });
          }
        }
      }
    };

    unitSelect.onchange = () => {
      const unitId = unitSelect.value;
      roomSelect.innerHTML = '<option value="">-- Select Room --</option>';
      bedSelect.innerHTML = '<option value="">-- Select Bed --</option>';

      if (!currentTree) return;

      if (unitId) {
        let foundUnit = currentTree.units?.find(u => u.id === unitId);
        if (!foundUnit && currentTree.buildings) {
          for (const b of currentTree.buildings) {
            foundUnit = b.units?.find(u => u.id === unitId);
            if (foundUnit) break;
          }
        }

        if (foundUnit && foundUnit.rooms) {
          foundUnit.rooms.forEach(r => {
            roomSelect.innerHTML += `<option value="${r.id}" data-rent="${r.monthly_rent}" data-deposit="${r.deposit_amount}">Room ${r.number} (${r.status})</option>`;
          });
        }
      }
    };

    roomSelect.onchange = () => {
      const roomId = roomSelect.value;
      bedSelect.innerHTML = '<option value="">-- Select Bed --</option>';

      if (!roomId || !currentTree) return;

      // Find room in tree
      const selectedOption = roomSelect.options[roomSelect.selectedIndex];
      if (selectedOption && selectedOption.dataset.rent) {
        rentInput.value = selectedOption.dataset.rent;
        depositInput.value = selectedOption.dataset.deposit || '0';
      }

      let foundRoom = null;
      const searchRooms = (roomList) => roomList?.find(r => r.id === roomId);

      foundRoom = searchRooms(currentTree.rooms);
      if (!foundRoom && currentTree.buildings) {
        for (const b of currentTree.buildings) {
          foundRoom = searchRooms(b.rooms);
          if (foundRoom) break;
          if (b.units) {
            for (const u of b.units) {
              foundRoom = searchRooms(u.rooms);
              if (foundRoom) break;
            }
          }
          if (foundRoom) break;
        }
      }
      if (!foundRoom && currentTree.units) {
        for (const u of currentTree.units) {
          foundRoom = searchRooms(u.rooms);
          if (foundRoom) break;
        }
      }

      if (foundRoom && foundRoom.beds) {
        foundRoom.beds.forEach(b => {
          bedSelect.innerHTML += `<option value="${b.id}">Bed ${b.number} (${b.status})</option>`;
        });
      }
    };

    // If preset location provided, trigger initial change
    if (propSelect.value) {
      propSelect.dispatchEvent(new Event('change'));
    }
  }

  static openEndModal(tenancyId, onSuccess) {
    const today = new Date().toISOString().split('T')[0];

    Modal.open({
      title: 'End Tenancy',
      content: `
        <form id="form-end-tenancy" class="space-y-4">
          <p class="text-xs text-slate-500">Specifying the end date will mark the tenancy as ENDED and release the associated bed/room space.</p>
          <div>
            <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Tenancy End Date *</label>
            <input type="date" name="end_date" required value="${today}"
              class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
          </div>
        </form>
      `,
      confirmText: 'Confirm End Tenancy',
      isDestructive: true,
      onConfirm: async () => {
        const form = document.querySelector('#form-end-tenancy');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());

        await APIClient.post(`/tenancies/${tenancyId}/end`, payload);
        Toast.success('Tenancy ended.');
        if (onSuccess) onSuccess();
      },
    });
  }

  static async openTransferModal(currentTenancy, onSuccess) {
    try {
      const propertiesRes = await APIClient.get('/properties', { limit: 100, status: 'ACTIVE' });
      const properties = APIClient.extractItems(propertiesRes);
      const today = new Date().toISOString().split('T')[0];

      Modal.open({
        title: 'Transfer Tenant to New Location',
        content: `
          <form id="form-transfer-tenancy" class="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
            <div class="p-3.5 bg-brand-50 rounded-xl border border-brand-200 text-xs text-brand-800 leading-relaxed">
              Transferring from: <strong>${currentTenancy.location_summary || currentTenancy.property_name}</strong>.
              This will automatically end the current lease and start a new tenancy cleanly.
            </div>

            <!-- New Property & Location Pickers -->
            <div class="space-y-3 pt-2 border-t border-slate-200">
              <h4 class="text-xs font-bold text-slate-600 uppercase tracking-wider">New Location Assignment</h4>
              
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">New Property *</label>
                <select id="select-property-id" name="new_property_id" required
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20">
                  <option value="">-- Select New Property --</option>
                  ${properties.map(p => `<option value="${p.id}">${p.name} (${p.property_type})</option>`).join('')}
                </select>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Building</label>
                  <select id="select-building-id" name="new_building_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Any / Direct --</option>
                  </select>
                </div>
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Unit</label>
                  <select id="select-unit-id" name="new_unit_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Any / Direct --</option>
                  </select>
                </div>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Room</label>
                  <select id="select-room-id" name="new_room_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Select Room --</option>
                  </select>
                </div>
                <div>
                  <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Bed</label>
                  <select id="select-bed-id" name="new_bed_id"
                    class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-700 text-xs focus:bg-white focus:outline-none focus:border-brand-500">
                    <option value="">-- Select Bed --</option>
                  </select>
                </div>
              </div>
            </div>

            <!-- Transfer Date -->
            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Transfer Date *</label>
              <input type="date" name="transfer_date" required value="${today}"
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
            </div>

            <!-- New Financials -->
            <div class="pt-2 border-t border-slate-200 grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">New Monthly Rent</label>
                <input type="number" id="input-monthly-rent" name="new_monthly_rent" value="${currentTenancy.monthly_rent}" min="0" step="0.01"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">New Deposit</label>
                <input type="number" id="input-security-deposit" name="new_security_deposit" value="${currentTenancy.security_deposit}" min="0" step="0.01"
                  class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20" />
              </div>
            </div>

            <div>
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">Transfer Notes</label>
              <textarea name="notes" rows="2" placeholder="Reason for transfer..."
                class="w-full px-3.5 py-2 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"></textarea>
            </div>
          </form>
        `,
        confirmText: 'Execute Transfer',
        onConfirm: async () => {
          const form = document.querySelector('#form-transfer-tenancy');
          const formData = new FormData(form);
          const payload = Object.fromEntries(formData.entries());

          if (payload.new_monthly_rent) payload.new_monthly_rent = parseFloat(payload.new_monthly_rent);
          else delete payload.new_monthly_rent;

          if (payload.new_security_deposit) payload.new_security_deposit = parseFloat(payload.new_security_deposit);
          else delete payload.new_security_deposit;

          ['new_building_id', 'new_unit_id', 'new_room_id', 'new_bed_id', 'notes'].forEach(key => {
            if (payload[key] === '') payload[key] = null;
          });

          await APIClient.post(`/tenancies/${currentTenancy.id}/transfer`, payload);
          Toast.success('Tenant transferred successfully!');
          if (onSuccess) onSuccess();
        },
      });

      this.bindHierarchyCascade();

    } catch (err) {
      Toast.error(`Failed to open transfer form: ${err.message}`);
    }
  }
}
