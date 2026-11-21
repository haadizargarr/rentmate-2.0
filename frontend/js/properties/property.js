/**
 * Property List & CRUD controller for RentMate UI (Phase 15.5 Redesign).
 * Commercial SaaS Property Management interface.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { Modal } from '../shared/modal.js';

export class PropertyManagerUI {
  static currentPage = 1;
  static currentFilters = { search: '', status: '', property_type: '' };

  static async renderList(container, onSelectProperty) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in">
        <!-- Top Toolbar -->
        <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
          <div>
            <h1 class="text-2xl font-bold text-slate-900 tracking-tight">Properties</h1>
            <p class="text-xs text-slate-500 mt-1">Manage apartment complexes, PG hostels, co-living units, and residential houses.</p>
          </div>
          <div class="flex items-center gap-3">
            <button id="btn-ai-listing" class="px-4 py-2 bg-white hover:bg-slate-50 text-emerald-800 border border-emerald-300 text-xs font-semibold rounded-xl shadow-sm transition-all flex items-center justify-center gap-2">
              <svg class="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
              <span>AI Listing Assistant</span>
            </button>
            <button id="btn-create-property" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
              <span>Add Property</span>
            </button>
          </div>
        </div>

        <!-- Filter Bar -->
        <div class="bg-white p-4 rounded-2xl flex flex-wrap items-center gap-3 border border-slate-200 shadow-card">
          <div class="flex-1 min-w-[240px]">
            <div class="relative">
              <input type="text" id="filter-search" placeholder="Search by property name or city..." value="${this.currentFilters.search}"
                class="w-full pl-9 pr-4 py-2 bg-white border border-slate-300 rounded-xl text-slate-800 text-xs focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-colors shadow-sm" />
              <svg class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
            </div>
          </div>
          <select id="filter-type" class="px-3 py-2 bg-white border border-slate-300 rounded-xl text-slate-700 text-xs focus:outline-none focus:border-emerald-500 shadow-sm">
            <option value="">All Property Types</option>
            <option value="APARTMENT" ${this.currentFilters.property_type === 'APARTMENT' ? 'selected' : ''}>Apartment</option>
            <option value="PG" ${this.currentFilters.property_type === 'PG' ? 'selected' : ''}>PG / Co-Living</option>
            <option value="HOSTEL" ${this.currentFilters.property_type === 'HOSTEL' ? 'selected' : ''}>Hostel</option>
            <option value="HOUSE" ${this.currentFilters.property_type === 'HOUSE' ? 'selected' : ''}>House</option>
            <option value="SHARED_HOUSE" ${this.currentFilters.property_type === 'SHARED_HOUSE' ? 'selected' : ''}>Shared House</option>
            <option value="OTHER" ${this.currentFilters.property_type === 'OTHER' ? 'selected' : ''}>Other</option>
          </select>
          <select id="filter-status" class="px-3 py-2 bg-white border border-slate-300 rounded-xl text-slate-700 text-xs focus:outline-none focus:border-emerald-500 shadow-sm">
            <option value="">All Statuses</option>
            <option value="ACTIVE" ${this.currentFilters.status === 'ACTIVE' ? 'selected' : ''}>Active</option>
            <option value="INACTIVE" ${this.currentFilters.status === 'INACTIVE' ? 'selected' : ''}>Inactive</option>
            <option value="ARCHIVED" ${this.currentFilters.status === 'ARCHIVED' ? 'selected' : ''}>Archived</option>
          </select>
        </div>

        <!-- Grid Container -->
        <div id="properties-grid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <div class="col-span-full py-16 text-center text-slate-500">
            <svg class="animate-spin w-8 h-8 text-emerald-600 mx-auto mb-3" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            <p class="text-sm font-medium">Loading properties...</p>
          </div>
        </div>

        <!-- Pagination Bar -->
        <div id="properties-pagination" class="flex items-center justify-between pt-4 border-t border-slate-200 text-xs text-slate-500 font-medium"></div>
      </div>
    `;

    // Bind event handlers
    const onSuccessReload = () => this.loadProperties(container, onSelectProperty);
    container.querySelector('#btn-create-property').onclick = () => this.openCreateModal(onSuccessReload);
    container.querySelector('#btn-ai-listing')?.addEventListener('click', () => {
      window.dispatchEvent(new CustomEvent('rentmate:navigate', { detail: { view: 'ai-listing' } }));
    });

    const searchInput = container.querySelector('#filter-search');
    const typeSelect = container.querySelector('#filter-type');
    const statusSelect = container.querySelector('#filter-status');

    let debounceTimer;
    searchInput.oninput = (e) => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        this.currentFilters.search = e.target.value;
        this.currentPage = 1;
        this.loadProperties(container, onSelectProperty);
      }, 300);
    };

    typeSelect.onchange = (e) => {
      this.currentFilters.property_type = e.target.value;
      this.currentPage = 1;
      this.loadProperties(container, onSelectProperty);
    };

    statusSelect.onchange = (e) => {
      this.currentFilters.status = e.target.value;
      this.currentPage = 1;
      this.loadProperties(container, onSelectProperty);
    };

    await this.loadProperties(container, onSelectProperty);
  }

  static async loadProperties(container, onSelectProperty) {
    const grid = container.querySelector('#properties-grid');
    const pagination = container.querySelector('#properties-pagination');
    if (!grid) return;

    try {
      const response = await APIClient.getProperties({
        page: this.currentPage,
        limit: 9,
        search: this.currentFilters.search,
        status: this.currentFilters.status,
        property_type: this.currentFilters.property_type,
      });

      const { data, meta } = response;

      if (!data || data.length === 0) {
        grid.innerHTML = `
          <div class="col-span-full py-16 text-center bg-white rounded-2xl border border-slate-200 shadow-card">
            <div class="w-14 h-14 rounded-2xl bg-slate-100 flex items-center justify-center text-slate-400 mx-auto mb-3">
              <svg class="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
            </div>
            <h3 class="text-base font-bold text-slate-800 mb-1">No Properties Found</h3>
            <p class="text-xs text-slate-500 max-w-sm mx-auto mb-5">There are no properties matching your current filter criteria.</p>
            <button id="empty-create-btn" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-md shadow-emerald-700/20 transition-colors">Create First Property</button>
          </div>
        `;
        grid.querySelector('#empty-create-btn')?.addEventListener('click', () => {
          this.openCreateModal(() => this.loadProperties(container, onSelectProperty));
        });
        if (pagination) pagination.innerHTML = '';
        return;
      }

      grid.innerHTML = data.map((prop) => this.renderPropertyCard(prop)).join('');

      // Bind card actions
      data.forEach((prop) => {
        const card = grid.querySelector(`#prop-card-${prop.id}`);
        if (card) {
          card.onclick = () => onSelectProperty(prop.id);
          card.querySelector(`.btn-ai-listing-${prop.id}`)?.addEventListener('click', (e) => {
            e.stopPropagation();
            window.dispatchEvent(new CustomEvent('rentmate:navigate', {
              detail: { view: 'ai-listing', params: { propertyId: prop.id } }
            }));
          });
          card.querySelector(`.btn-archive-${prop.id}`)?.addEventListener('click', (e) => {
            e.stopPropagation();
            this.openArchiveConfirm(prop, () => this.loadProperties(container, onSelectProperty));
          });
          card.querySelector(`.btn-edit-${prop.id}`)?.addEventListener('click', (e) => {
            e.stopPropagation();
            this.openEditModal(prop, () => this.loadProperties(container, onSelectProperty));
          });
        }
      });

      // Pagination render
      if (pagination) {
        pagination.innerHTML = `
          <div>Showing page <span class="font-bold text-slate-800">${meta.page}</span> of <span class="font-bold text-slate-800">${meta.total_pages || 1}</span> (${meta.total} properties)</div>
          <div class="flex items-center gap-2">
            <button id="btn-prev-page" ${meta.page <= 1 ? 'disabled' : ''} class="px-3 py-1.5 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed text-slate-700 border border-slate-200 text-xs font-semibold rounded-lg shadow-sm transition-colors">Previous</button>
            <button id="btn-next-page" ${meta.page >= meta.total_pages ? 'disabled' : ''} class="px-3 py-1.5 bg-white hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed text-slate-700 border border-slate-200 text-xs font-semibold rounded-lg shadow-sm transition-colors">Next</button>
          </div>
        `;

        pagination.querySelector('#btn-prev-page')?.addEventListener('click', () => {
          if (this.currentPage > 1) {
            this.currentPage--;
            this.loadProperties(container, onSelectProperty);
          }
        });

        pagination.querySelector('#btn-next-page')?.addEventListener('click', () => {
          if (this.currentPage < meta.total_pages) {
            this.currentPage++;
            this.loadProperties(container, onSelectProperty);
          }
        });
      }

    } catch (err) {
      grid.innerHTML = `
        <div class="col-span-full py-12 text-center text-rose-600 bg-white rounded-2xl border border-rose-200 shadow-card">
          <p class="font-semibold text-sm">Failed to load properties: ${err.message}</p>
        </div>
      `;
    }
  }

  static renderPropertyCard(prop) {
    const badgeClass = prop.status === 'ACTIVE' ? 'badge-active' : prop.status === 'ARCHIVED' ? 'badge-archived' : 'badge-inactive';
    const cityState = [prop.city, prop.state].filter(Boolean).join(', ') || 'Location not specified';

    return `
      <div id="prop-card-${prop.id}" class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card hover:border-slate-300 hover:shadow-card-hover transition-all cursor-pointer flex flex-col justify-between group">
        <div>
          <div class="flex items-start justify-between gap-2 mb-3">
            <span class="badge ${badgeClass}">${prop.status}</span>
            <span class="text-[11px] font-semibold px-2.5 py-0.5 bg-slate-100 text-slate-700 rounded-full border border-slate-200">${prop.property_type}</span>
          </div>

          <h3 class="text-base font-bold text-slate-900 group-hover:text-emerald-700 transition-colors line-clamp-1 mb-1">${prop.name}</h3>
          <p class="text-xs text-slate-500 flex items-center gap-1.5 mb-3 font-medium">
            <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
            <span>${cityState}</span>
          </p>

          <p class="text-xs text-slate-500 line-clamp-2 mb-5 leading-relaxed">${prop.description || 'No description provided.'}</p>
        </div>

        <div class="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <div class="flex items-center gap-3">
            <div><span class="font-bold text-slate-800">${prop.rooms_count}</span> rooms</div>
            <div><span class="font-bold text-slate-800">${prop.beds_count}</span> beds</div>
          </div>
          <div class="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <button class="btn-ai-listing-${prop.id} p-1.5 hover:bg-emerald-50 rounded-lg text-emerald-600 transition-colors" title="Generate AI Listing">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
            </button>
            <button class="btn-edit-${prop.id} p-1.5 hover:bg-slate-100 rounded-lg text-slate-600 transition-colors" title="Edit">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
            </button>
            ${
              prop.status !== 'ARCHIVED'
                ? `<button class="btn-archive-${prop.id} p-1.5 hover:bg-rose-50 rounded-lg text-rose-600 transition-colors" title="Archive">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 8h14M5 8a2 2 0 01-2-2V5a2 2 0 012-2h14a2 2 0 012 2v1a2 2 0 01-2 2M5 8v10a2 2 0 002 2h10a2 2 0 002-2V8m-9 4h4"/></svg>
                  </button>`
                : ''
            }
          </div>
        </div>
      </div>
    `;
  }

  static openCreateModal(onSuccess) {
    const formHtml = `
      <form id="form-create-property" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Property Name *</label>
          <input type="text" name="name" required placeholder="e.g. Sunrise Apartments"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Property Type</label>
            <select name="property_type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
              <option value="APARTMENT">Apartment</option>
              <option value="PG">PG / Co-Living</option>
              <option value="HOSTEL">Hostel</option>
              <option value="HOUSE">House</option>
              <option value="SHARED_HOUSE">Shared House</option>
              <option value="OTHER">Other</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Rent Cycle</label>
            <select name="rent_cycle" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
              <option value="MONTHLY">Monthly</option>
              <option value="QUARTERLY">Quarterly</option>
              <option value="YEARLY">Yearly</option>
            </select>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">City</label>
            <input type="text" name="city" placeholder="e.g. Mumbai"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">State</label>
            <input type="text" name="state" placeholder="e.g. Maharashtra"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Address Line</label>
          <input type="text" name="address_line1" placeholder="e.g. 123 Palm Grove Lane"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Description</label>
          <textarea name="description" rows="3" placeholder="Brief description of amenities, location advantages..."
            class="w-full px-3.5 py-2 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm"></textarea>
        </div>
      </form>
    `;

    Modal.open({
      title: 'Add New Property',
      content: formHtml,
      confirmText: 'Create Property',
      onConfirm: async () => {
        const form = document.querySelector('#form-create-property');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());

        await APIClient.createProperty(payload);
        Toast.success('Property created successfully.');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openEditModal(property, onSuccess) {
    const formHtml = `
      <form id="form-edit-property" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Property Name *</label>
          <input type="text" name="name" required value="${property.name}"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Property Type</label>
            <select name="property_type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
              <option value="APARTMENT" ${property.property_type === 'APARTMENT' ? 'selected' : ''}>Apartment</option>
              <option value="PG" ${property.property_type === 'PG' ? 'selected' : ''}>PG / Co-Living</option>
              <option value="HOSTEL" ${property.property_type === 'HOSTEL' ? 'selected' : ''}>Hostel</option>
              <option value="HOUSE" ${property.property_type === 'HOUSE' ? 'selected' : ''}>House</option>
              <option value="SHARED_HOUSE" ${property.property_type === 'SHARED_HOUSE' ? 'selected' : ''}>Shared House</option>
              <option value="OTHER" ${property.property_type === 'OTHER' ? 'selected' : ''}>Other</option>
            </select>
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Rent Cycle</label>
            <select name="rent_cycle" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
              <option value="MONTHLY" ${property.rent_cycle === 'MONTHLY' ? 'selected' : ''}>Monthly</option>
              <option value="QUARTERLY" ${property.rent_cycle === 'QUARTERLY' ? 'selected' : ''}>Quarterly</option>
              <option value="YEARLY" ${property.rent_cycle === 'YEARLY' ? 'selected' : ''}>Yearly</option>
            </select>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">City</label>
            <input type="text" name="city" value="${property.city || ''}"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
          <div>
            <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">State</label>
            <input type="text" name="state" value="${property.state || ''}"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Address Line</label>
          <input type="text" name="address_line1" value="${property.address_line1 || ''}"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Description</label>
          <textarea name="description" rows="3"
            class="w-full px-3.5 py-2 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm">${property.description || ''}</textarea>
        </div>
      </form>
    `;

    Modal.open({
      title: `Edit ${property.name}`,
      content: formHtml,
      confirmText: 'Save Changes',
      onConfirm: async () => {
        const form = document.querySelector('#form-edit-property');
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());

        await APIClient.updateProperty(property.id, payload);
        Toast.success('Property updated successfully.');
        if (onSuccess) onSuccess();
      },
    });
  }

  static openArchiveConfirm(property, onSuccess) {
    Modal.open({
      title: 'Archive Property',
      content: `<p class="text-sm text-slate-600">Are you sure you want to archive <strong>${property.name}</strong>? It will no longer accept new tenancies.</p>`,
      confirmText: 'Archive Property',
      isDestructive: true,
      onConfirm: async () => {
        await APIClient.archiveProperty(property.id);
        Toast.success('Property archived successfully.');
        if (onSuccess) onSuccess();
      },
    });
  }
}
