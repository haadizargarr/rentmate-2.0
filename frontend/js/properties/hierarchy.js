/**
 * Property Hierarchy & Tree Controller for RentMate UI (Phase 15.5 Redesign).
 * Handles Buildings, Units, Rooms, and Beds CRUD & Tree View.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';
import { TenancyUI } from '../tenants/tenancy.js';

export class HierarchyUI {
  static unitsById = new Map();
  static roomsById = new Map();

  static async renderDetail(container, propertyId, onBack) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Header Nav -->
        <div class="flex items-center justify-between gap-4">
          <button id="btn-back-properties" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl border border-slate-200 shadow-sm transition-colors flex items-center gap-2">
            <svg class="w-4 h-4 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18"/></svg>
            <span>Back to Properties</span>
          </button>
          <div class="flex items-center gap-2" id="detail-actions-header"></div>
        </div>

        <!-- Property Overview Banner -->
        <div id="property-banner" class="bg-white p-6 sm:p-7 rounded-2xl border border-slate-200 shadow-card relative overflow-hidden">
          <div class="py-8 text-center text-slate-500">
            <svg class="animate-spin w-8 h-8 text-emerald-600 mx-auto mb-2" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            <p class="text-sm font-medium">Loading property structure...</p>
          </div>
        </div>

        <!-- Structure Tree Container -->
        <div id="hierarchy-tree-container" class="space-y-4"></div>
      </div>
    `;

    container.querySelector('#btn-back-properties').onclick = () => onBack();

    await this.loadPropertyDetail(container, propertyId, onBack);
  }

  static async loadPropertyDetail(container, propertyId, onBack) {
    const banner = container.querySelector('#property-banner');
    const actionsHeader = container.querySelector('#detail-actions-header');
    const treeContainer = container.querySelector('#hierarchy-tree-container');

    try {
      const [property, tree] = await Promise.all([
        APIClient.get(`/properties/${propertyId}`),
        APIClient.get(`/properties/${propertyId}/tree`),
      ]);

      const isArchived = property.status === 'ARCHIVED';

      // Render banner
      banner.innerHTML = `
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div class="flex items-center gap-2.5 mb-2">
              <span class="badge ${property.status === 'ACTIVE' ? 'badge-active' : 'badge-archived'}">${property.status}</span>
              <span class="text-xs font-semibold px-2.5 py-0.5 bg-slate-100 text-slate-700 rounded-full border border-slate-200">${property.property_type}</span>
              <span class="text-xs text-slate-500 font-medium">${property.currency} • ${property.rent_cycle}</span>
            </div>
            <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight mb-1">${property.name}</h1>
            <p class="text-xs text-slate-500 font-medium">${[property.address, property.city, property.state, property.country].filter(Boolean).join(', ') || 'No address specified'}</p>
          </div>

          <div class="flex items-center gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200 shadow-sm">
            <div class="px-3 text-center border-r border-slate-200">
              <div class="text-lg font-extrabold text-emerald-700">${tree.total_buildings ?? property.buildings_count ?? 0}</div>
              <div class="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Buildings</div>
            </div>
            <div class="px-3 text-center border-r border-slate-200">
              <div class="text-lg font-extrabold text-teal-700">${tree.total_units ?? property.units_count ?? 0}</div>
              <div class="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Units</div>
            </div>
            <div class="px-3 text-center border-r border-slate-200">
              <div class="text-lg font-extrabold text-sky-700">${tree.total_rooms ?? property.rooms_count ?? 0}</div>
              <div class="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Rooms</div>
            </div>
            <div class="px-3 text-center">
              <div class="text-lg font-extrabold text-slate-800">${tree.total_beds ?? property.beds_count ?? 0}</div>
              <div class="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Beds</div>
            </div>
          </div>
        </div>
      `;

      // Render header actions
      if (!isArchived) {
        actionsHeader.innerHTML = `
          <button id="btn-add-building" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl transition-colors flex items-center gap-1.5 border border-slate-200 shadow-sm">
            <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            <span>+ Building</span>
          </button>
          <button id="btn-add-unit" class="px-3.5 py-2 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold rounded-xl transition-colors flex items-center gap-1.5 border border-slate-200 shadow-sm">
            <svg class="w-4 h-4 text-teal-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            <span>+ Unit</span>
          </button>
          <button id="btn-add-room" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl transition-colors flex items-center gap-1.5 shadow-md shadow-emerald-700/20">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
            <span>+ Room</span>
          </button>
        `;

        actionsHeader.querySelector('#btn-add-building')?.addEventListener('click', () => {
          this.openAddBuildingModal(property.id, () => this.loadPropertyDetail(container, propertyId, onBack));
        });
        actionsHeader.querySelector('#btn-add-unit')?.addEventListener('click', () => {
          this.openAddUnitModal(property.id, null, () => this.loadPropertyDetail(container, propertyId, onBack));
        });
        actionsHeader.querySelector('#btn-add-room')?.addEventListener('click', () => {
          this.openAddRoomModal(property.id, null, null, () => this.loadPropertyDetail(container, propertyId, onBack));
        });
      }

      this.renderTreeContent(treeContainer, property, tree, isArchived, () => {
        this.loadPropertyDetail(container, propertyId, onBack);
      });

    } catch (err) {
      banner.innerHTML = `<div class="text-center text-rose-600 font-semibold text-sm py-4">Failed to load property: ${err.message}</div>`;
    }
  }

  static renderTreeContent(container, property, tree, isArchived, reloadTree) {
    this.unitsById = new Map();
    this.roomsById = new Map();

    const registerRoom = (r) => {
      if (r && r.id) this.roomsById.set(String(r.id), r);
    };
    const registerUnit = (u) => {
      if (u && u.id) {
        this.unitsById.set(String(u.id), u);
        if (u.rooms) u.rooms.forEach(registerRoom);
      }
    };

    if (tree.buildings) {
      tree.buildings.forEach(b => {
        if (b.units) b.units.forEach(registerUnit);
        if (b.rooms) b.rooms.forEach(registerRoom);
      });
    }
    if (tree.units) tree.units.forEach(registerUnit);
    if (tree.rooms) tree.rooms.forEach(registerRoom);

    const hasBuildings = tree.buildings && tree.buildings.length > 0;
    const hasUnits = tree.units && tree.units.length > 0;
    const hasRooms = tree.rooms && tree.rooms.length > 0;

    const totalUnits = tree.total_units ?? property.units_count ?? 0;
    const totalRooms = tree.total_rooms ?? property.rooms_count ?? 0;

    if (!hasBuildings && !hasUnits && !hasRooms) {
      container.innerHTML = `
        <div class="bg-white p-12 rounded-2xl text-center border border-slate-200 shadow-card">
          <div class="w-12 h-12 rounded-2xl bg-slate-100 flex items-center justify-center text-slate-400 mx-auto mb-3">
            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"/></svg>
          </div>
          <h3 class="text-base font-bold text-slate-800 mb-1">Property Hierarchy Empty</h3>
          <p class="text-xs text-slate-500 max-w-sm mx-auto mb-4">Add buildings, apartment units, or rooms to build the property structure.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="space-y-6">
        ${hasBuildings ? `
          <div class="space-y-4">
            <h2 class="text-xs font-bold text-slate-500 uppercase tracking-wider px-1">Buildings & Blocks (${tree.buildings.length})</h2>
            ${tree.buildings.map(b => this.renderBuildingNode(b, isArchived)).join('')}
          </div>` : ''}

        ${hasUnits ? `
          <div class="space-y-4">
            <h2 class="text-xs font-bold text-slate-500 uppercase tracking-wider px-1">Property Units (${tree.units.length} direct of ${totalUnits} total)</h2>
            ${tree.units.map(u => this.renderUnitNode(u, isArchived)).join('')}
          </div>` : ''}

        ${hasRooms ? `
          <div class="space-y-4">
            <h2 class="text-xs font-bold text-slate-500 uppercase tracking-wider px-1">Direct Property Rooms (${tree.rooms.length} direct of ${totalRooms} total)</h2>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              ${tree.rooms.map(r => this.renderRoomNode(r, isArchived)).join('')}
            </div>
          </div>` : ''}
      </div>
    `;

    // Attach tree item event handlers
    this.bindTreeEvents(container, property.id, isArchived, reloadTree);
  }

  static renderBuildingNode(bldg, isArchived) {
    const unitsCount = bldg.units ? bldg.units.length : 0;
    const roomsCount = bldg.rooms ? bldg.rooms.length : 0;

    return `
      <div id="building-node-${bldg.id}" class="bg-white p-5 rounded-2xl border border-slate-200 shadow-card space-y-4">
        <div class="flex items-center justify-between gap-4">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-800 font-bold text-sm">
              ${bldg.name.substring(0, 2).toUpperCase()}
            </div>
            <div>
              <div class="flex items-center gap-2">
                <h3 class="text-base font-bold text-slate-900">${bldg.name}</h3>
                <span class="text-[10px] text-slate-600 bg-slate-100 font-semibold px-2 py-0.5 rounded-full border border-slate-200">${unitsCount} Units • ${roomsCount} Rooms</span>
              </div>
              <p class="text-xs text-slate-500">${bldg.description || 'No building description'}</p>
            </div>
          </div>
          ${!isArchived ? `
            <div class="flex items-center gap-2">
              <button class="btn-add-unit-to-bldg px-2.5 py-1.5 hover:bg-slate-50 text-xs font-semibold text-slate-700 rounded-lg border border-slate-200 shadow-sm transition-colors" data-bldg-id="${bldg.id}" title="Add Unit">+ Unit</button>
              <button class="btn-add-room-to-bldg px-2.5 py-1.5 hover:bg-slate-50 text-xs font-semibold text-slate-700 rounded-lg border border-slate-200 shadow-sm transition-colors" data-bldg-id="${bldg.id}" title="Add Room">+ Room</button>
              <button class="btn-delete-bldg p-1.5 hover:bg-rose-50 text-rose-600 rounded-lg transition-colors" data-bldg-id="${bldg.id}" title="Delete Building">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
              </button>
            </div>
          ` : ''}
        </div>

        ${bldg.units && bldg.units.length > 0 ? `<div class="pl-4 border-l-2 border-slate-100 space-y-3">${bldg.units.map(u => this.renderUnitNode(u, isArchived)).join('')}</div>` : ''}
        ${bldg.rooms && bldg.rooms.length > 0 ? `<div class="pl-4 border-l-2 border-slate-100 grid grid-cols-1 md:grid-cols-2 gap-3">${bldg.rooms.map(r => this.renderRoomNode(r, isArchived)).join('')}</div>` : ''}
      </div>
    `;
  }

  static renderUnitNode(unit, isArchived) {
    const roomsCount = unit.rooms ? unit.rooms.length : 0;

    return `
      <div id="unit-node-${unit.id}" class="bg-slate-50/70 p-4 rounded-xl border border-slate-200 space-y-3">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-2 cursor-pointer group btn-unit-header" data-unit-id="${unit.id}" title="Click to edit unit details">
            <span class="text-xs font-bold px-2 py-0.5 bg-white text-slate-800 group-hover:bg-slate-100 rounded-md border border-slate-300 transition-colors flex items-center gap-1.5 shadow-sm">
              <span>Unit ${unit.number}</span>
              ${!isArchived ? `
                <svg class="w-3 h-3 text-slate-400 group-hover:text-emerald-700" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
              ` : ''}
            </span>
            <span class="text-xs text-slate-600 group-hover:text-slate-900 transition-colors font-medium">${unit.name || ''} ${unit.floor ? `(Floor ${unit.floor})` : ''}</span>
            <span class="text-[10px] text-slate-600 bg-white font-semibold px-2 py-0.5 rounded-full border border-slate-200">${roomsCount} ${roomsCount === 1 ? 'Room' : 'Rooms'}</span>
          </div>
          ${!isArchived ? `
            <div class="flex items-center gap-2">
              <button class="btn-edit-unit p-1.5 bg-white hover:bg-slate-100 text-slate-600 hover:text-emerald-700 rounded-lg transition-colors border border-slate-200 shadow-sm" data-unit-id="${unit.id}" title="Edit Unit">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
              </button>
              <button class="btn-add-room-to-unit text-xs text-emerald-700 hover:text-emerald-800 font-semibold px-2.5 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 transition-colors shadow-sm" data-unit-id="${unit.id}">+ Room</button>
              <button class="btn-delete-unit text-slate-400 hover:text-rose-600 transition-colors p-1" data-unit-id="${unit.id}" title="Delete Unit">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
              </button>
            </div>
          ` : ''}
        </div>

        ${unit.rooms && unit.rooms.length > 0 ? `<div class="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">${unit.rooms.map(r => this.renderRoomNode(r, isArchived)).join('')}</div>` : ''}
      </div>
    `;
  }

  static renderRoomNode(room, isArchived) {
    const badgeClass = room.status === 'AVAILABLE' ? 'badge-available' : room.status === 'MAINTENANCE' ? 'badge-maintenance' : 'badge-inactive';

    return `
      <div id="room-node-${room.id}" class="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-3">
        <div class="flex items-start justify-between gap-2">
          <div class="cursor-pointer group btn-room-header" data-room-id="${room.id}" title="Click to edit room details">
            <div class="flex items-center gap-2 mb-1">
              <span class="text-sm font-bold text-slate-900 group-hover:text-emerald-700 transition-colors flex items-center gap-1.5">
                <span>Room ${room.number}</span>
                ${room.name ? `<span class="text-xs font-normal text-slate-500">(${room.name})</span>` : ''}
                ${!isArchived ? `
                  <svg class="w-3 h-3 text-slate-400 group-hover:text-emerald-700 opacity-0 group-hover:opacity-100 transition-opacity" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
                ` : ''}
              </span>
              <span class="badge ${badgeClass}">${room.status}</span>
            </div>
            <div class="text-xs text-slate-500 font-medium">${room.room_type} • Cap: ${room.capacity} • Rent: ₹${room.monthly_rent}</div>
          </div>
          ${!isArchived ? `
            <div class="flex items-center gap-1.5">
              <button class="btn-edit-room p-1.5 text-slate-500 hover:text-emerald-700 hover:bg-slate-100 rounded-lg border border-slate-200 shadow-sm transition-colors" data-room-id="${room.id}" title="Edit Room">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"/></svg>
              </button>
              <button class="btn-add-bed-to-room text-xs font-semibold text-emerald-800 hover:text-emerald-900 bg-emerald-50 hover:bg-emerald-100 px-2.5 py-1 rounded-lg border border-emerald-200 transition-colors shadow-sm" data-room-id="${room.id}">+ Bed</button>
              <button class="btn-delete-room text-slate-400 hover:text-rose-600 transition-colors p-1" data-room-id="${room.id}" title="Delete Room">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
              </button>
            </div>
          ` : ''}
        </div>

        ${room.beds && room.beds.length > 0 ? `
          <div class="pt-2 border-t border-slate-100 flex flex-wrap gap-2">
            ${room.beds.map(b => `
              <div class="flex items-center gap-1.5 px-2.5 py-1 bg-slate-100 rounded-lg text-xs border border-slate-200 text-slate-700">
                <span class="font-bold text-slate-900">Bed ${b.number}</span>
                <span class="text-[10px] text-slate-500 font-medium">${b.bed_type ? `${b.bed_type} • ` : ''}${b.status}</span>
                ${!isArchived ? `
                  <button class="btn-delete-bed text-slate-400 hover:text-rose-600 ml-1 font-bold" data-bed-id="${b.id}" title="Delete Bed">&times;</button>
                ` : ''}
              </div>
            `).join('')}
          </div>
        ` : ''}
      </div>
    `;
  }

  static bindTreeEvents(container, propertyId, isArchived, reloadTree) {
    if (isArchived) return;

    // Building add unit/room/delete
    container.querySelectorAll('.btn-add-unit-to-bldg').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.openAddUnitModal(propertyId, btn.dataset.bldgId, reloadTree);
      };
    });
    container.querySelectorAll('.btn-add-room-to-bldg').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.openAddRoomModal(propertyId, btn.dataset.bldgId, null, reloadTree);
      };
    });
    container.querySelectorAll('.btn-delete-bldg').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.deleteBuilding(btn.dataset.bldgId, reloadTree);
      };
    });

    // Unit edit handlers (BUG-05, BUG-14, BUG-15)
    container.querySelectorAll('.btn-edit-unit, .btn-unit-header').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const unitId = btn.dataset.unitId;
        const unit = this.unitsById?.get(unitId);
        if (unit) {
          this.openEditUnitModal(unit, reloadTree);
        } else {
          APIClient.get(`/units/${unitId}`).then(u => this.openEditUnitModal(u, reloadTree));
        }
      };
    });

    // Unit add room/delete
    container.querySelectorAll('.btn-add-room-to-unit').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.openAddRoomModal(propertyId, null, btn.dataset.unitId, reloadTree);
      };
    });
    container.querySelectorAll('.btn-delete-unit').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.deleteUnit(btn.dataset.unitId, reloadTree);
      };
    });

    // Room edit handlers (BUG-04, BUG-06, BUG-16)
    container.querySelectorAll('.btn-edit-room, .btn-room-header').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const roomId = btn.dataset.roomId;
        const room = this.roomsById?.get(roomId);
        if (room) {
          this.openEditRoomModal(room, reloadTree);
        } else {
          APIClient.get(`/rooms/${roomId}`).then(r => this.openEditRoomModal(r, reloadTree));
        }
      };
    });

    // Room add bed/delete
    container.querySelectorAll('.btn-add-bed-to-room').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.openAddBedModal(btn.dataset.roomId, reloadTree);
      };
    });
    container.querySelectorAll('.btn-delete-room').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.deleteRoom(btn.dataset.roomId, reloadTree);
      };
    });

    // Bed delete
    container.querySelectorAll('.btn-delete-bed').forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        this.deleteBed(btn.dataset.bedId, reloadTree);
      };
    });
  }

  // Modals for Actions
  static openAddBuildingModal(propertyId, onSuccess) {
    Modal.open({
      title: 'Add Building / Block',
      content: `
        <form id="form-add-building" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Building Name *</label>
            <input type="text" name="name" required placeholder="e.g. Block A or Floor 1"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Description</label>
            <input type="text" name="description" placeholder="e.g. North Block Co-living"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
        </form>
      `,
      confirmText: 'Add Building',
      onConfirm: async () => {
        const form = document.querySelector('#form-add-building');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        await APIClient.post(`/properties/${propertyId}/buildings`, payload);
        Toast.success('Building added successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openAddUnitModal(propertyId, buildingId, onSuccess) {
    const path = buildingId ? `/buildings/${buildingId}/units` : `/properties/${propertyId}/units`;
    Modal.open({
      title: 'Add Unit / Apartment',
      content: `
        <form id="form-add-unit" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Unit Number *</label>
            <input type="text" name="number" required placeholder="e.g. 101 or A-102"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Unit Name</label>
              <input type="text" name="name" placeholder="e.g. Deluxe Flat"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Floor</label>
              <input type="text" name="floor" placeholder="e.g. 1, 2, or -1"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
          </div>
          <p class="text-[11px] text-slate-500">Floor supports positive numbers (1, 2), ground levels (0, G), and negative numbers for basements (-1 for B1, -2 for B2).</p>
        </form>
      `,
      confirmText: 'Add Unit',
      onConfirm: async () => {
        const form = document.querySelector('#form-add-unit');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        payload.number = (payload.number || '').trim();
        if (!payload.number) {
          Toast.error('Unit number cannot be empty.');
          throw new Error('Unit number required');
        }
        if (payload.name) payload.name = payload.name.trim();
        else payload.name = null;
        if (payload.floor) payload.floor = payload.floor.trim();
        else payload.floor = null;

        await APIClient.post(path, payload);
        Toast.success('Unit added successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openEditUnitModal(unit, onSuccess) {
    Modal.open({
      title: 'Edit Unit / Apartment',
      content: `
        <form id="form-edit-unit" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Unit Number *</label>
            <input type="text" name="number" required value="${unit.number || ''}" placeholder="e.g. 101 or A-102"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Unit Name</label>
              <input type="text" name="name" value="${unit.name || ''}" placeholder="e.g. Deluxe Flat"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Floor</label>
              <input type="text" name="floor" value="${unit.floor || ''}" placeholder="e.g. 1, 2, or -1"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
          </div>
          <p class="text-[11px] text-slate-500">Floor supports positive numbers (1, 2), ground levels (0, G), and negative numbers for basements (-1 for B1, -2 for B2).</p>
        </form>
      `,
      confirmText: 'Save Changes',
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-unit');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        payload.number = (payload.number || '').trim();
        if (!payload.number) {
          Toast.error('Unit number cannot be empty.');
          throw new Error('Unit number required');
        }
        if (payload.name) payload.name = payload.name.trim();
        else payload.name = null;
        if (payload.floor) payload.floor = payload.floor.trim();
        else payload.floor = null;

        await APIClient.patch(`/units/${unit.id}`, payload);
        Toast.success('Unit updated successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openAddRoomModal(propertyId, buildingId, unitId, onSuccess) {
    let path = `/properties/${propertyId}/rooms`;
    if (unitId) path = `/units/${unitId}/rooms`;
    else if (buildingId) path = `/buildings/${buildingId}/rooms`;

    Modal.open({
      title: 'Add Room',
      content: `
        <form id="form-add-room" class="space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Number *</label>
              <input type="text" name="number" required placeholder="e.g. 101 or R1"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Type</label>
              <select name="room_type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                <option value="SINGLE">Single</option>
                <option value="DOUBLE">Double</option>
                <option value="TRIPLE">Triple</option>
                <option value="QUAD">Quad</option>
                <option value="DORM">Dormitory</option>
                <option value="STUDIO">Studio</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Name / Label</label>
            <input type="text" name="name" placeholder="e.g. Master Bedroom"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Capacity</label>
              <input type="number" name="capacity" value="1" min="1" max="50" required
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Monthly Rent</label>
              <input type="number" name="monthly_rent" value="0" min="0" step="0.01"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Deposit</label>
              <input type="number" name="deposit_amount" value="0" min="0" step="0.01"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
          </div>
        </form>
      `,
      confirmText: 'Add Room',
      onConfirm: async () => {
        const form = document.querySelector('#form-add-room');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        payload.number = (payload.number || '').trim();
        if (!payload.number) {
          Toast.error('Room number cannot be empty.');
          throw new Error('Room number required');
        }
        if (payload.name) payload.name = payload.name.trim();
        else delete payload.name;
        payload.capacity = parseInt(payload.capacity, 10);
        payload.monthly_rent = parseFloat(payload.monthly_rent);
        payload.deposit_amount = parseFloat(payload.deposit_amount);
        await APIClient.post(path, payload);
        Toast.success('Room added successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openEditRoomModal(room, onSuccess) {
    const roomTypes = ['SINGLE', 'DOUBLE', 'TRIPLE', 'QUAD', 'DORM', 'STUDIO', 'OTHER'];
    const currentType = (room.room_type || 'OTHER').toUpperCase();

    Modal.open({
      title: 'Edit Room',
      content: `
        <form id="form-edit-room" class="space-y-4">
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Number *</label>
              <input type="text" name="number" required value="${room.number || ''}" placeholder="e.g. 101 or R1"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Type</label>
              <select name="room_type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                ${roomTypes.map(t => `<option value="${t}" ${t === currentType ? 'selected' : ''}>${t.charAt(0) + t.slice(1).toLowerCase()}</option>`).join('')}
              </select>
            </div>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Room Name / Label</label>
            <input type="text" name="name" value="${room.name || ''}" placeholder="e.g. Master Bedroom"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Capacity</label>
              <input type="number" name="capacity" value="${room.capacity || 1}" min="1" max="50" required
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Monthly Rent</label>
              <input type="number" name="monthly_rent" value="${room.monthly_rent || 0}" min="0" step="0.01"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Deposit</label>
              <input type="number" name="deposit_amount" value="${room.deposit_amount || 0}" min="0" step="0.01"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Status</label>
            <select name="status" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
              <option value="AVAILABLE" ${room.status === 'AVAILABLE' ? 'selected' : ''}>Available</option>
              <option value="MAINTENANCE" ${room.status === 'MAINTENANCE' ? 'selected' : ''}>Maintenance</option>
              <option value="INACTIVE" ${room.status === 'INACTIVE' ? 'selected' : ''}>Inactive</option>
            </select>
          </div>
        </form>
      `,
      confirmText: 'Save Changes',
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-room');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        payload.number = (payload.number || '').trim();
        if (!payload.number) {
          Toast.error('Room number cannot be empty.');
          throw new Error('Room number required');
        }
        if (payload.name) payload.name = payload.name.trim();
        else payload.name = null;
        payload.capacity = parseInt(payload.capacity, 10);
        payload.monthly_rent = parseFloat(payload.monthly_rent);
        payload.deposit_amount = parseFloat(payload.deposit_amount);

        await APIClient.patch(`/rooms/${room.id}`, payload);
        Toast.success('Room updated successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openAddBedModal(roomId, onSuccess) {
    Modal.open({
      title: 'Add Bed Space',
      content: `
        <form id="form-add-bed" class="space-y-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Bed Number / Code *</label>
            <input type="text" name="number" required placeholder="e.g. B1 or Bed A"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Bed Type</label>
              <select name="bed_type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                <option value="Single Bed">Single Bed</option>
                <option value="Double Bed">Double Bed</option>
                <option value="Bunk Bed (Upper)">Bunk Bed (Upper)</option>
                <option value="Bunk Bed (Lower)">Bunk Bed (Lower)</option>
                <option value="Queen Bed">Queen Bed</option>
                <option value="King Bed">King Bed</option>
                <option value="Other">Other</option>
              </select>
            </div>
            <div>
              <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Rent Amount</label>
              <input type="number" name="rent_amount" placeholder="Optional" min="0" step="0.01"
                class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm" />
            </div>
          </div>
        </form>
      `,
      confirmText: 'Add Bed',
      onConfirm: async () => {
        const form = document.querySelector('#form-add-bed');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        payload.number = (payload.number || '').trim();
        if (!payload.number) {
          Toast.error('Bed number cannot be empty.');
          throw new Error('Bed number required');
        }
        if (payload.rent_amount) payload.rent_amount = parseFloat(payload.rent_amount);
        else delete payload.rent_amount;

        await APIClient.post(`/rooms/${roomId}/beds`, payload);
        Toast.success('Bed added successfully!');
        if (onSuccess) onSuccess();
      },
    });
  }

  static deleteBuilding(bldgId, reload) {
    Modal.open({
      title: 'Delete Building',
      content: '<p class="text-sm text-slate-600">Are you sure you want to delete this building? Buildings with active rooms or units cannot be deleted.</p>',
      confirmText: 'Delete Building',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.delete(`/buildings/${bldgId}`);
        Toast.success('Building deleted.');
        reload();
      },
    });
  }

  static deleteUnit(unitId, reload) {
    Modal.open({
      title: 'Delete Unit',
      content: '<p class="text-sm text-slate-600">Are you sure you want to delete this unit? Units containing rooms cannot be deleted.</p>',
      confirmText: 'Delete Unit',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.delete(`/units/${unitId}`);
        Toast.success('Unit deleted.');
        reload();
      },
    });
  }

  static deleteRoom(roomId, reload) {
    Modal.open({
      title: 'Delete Room',
      content: '<p class="text-sm text-slate-600">Are you sure you want to delete this room? Rooms containing beds cannot be deleted.</p>',
      confirmText: 'Delete Room',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.delete(`/rooms/${roomId}`);
        Toast.success('Room deleted.');
        reload();
      },
    });
  }

  static deleteBed(bedId, reload) {
    Modal.open({
      title: 'Delete Bed',
      content: '<p class="text-sm text-slate-600">Are you sure you want to delete this bed space?</p>',
      confirmText: 'Delete Bed',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.delete(`/beds/${bedId}`);
        Toast.success('Bed deleted.');
        reload();
      },
    });
  }
}
