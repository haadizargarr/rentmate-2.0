/**
 * RentMate AI Rental Listing Assistant UI Module (Phase 15.5 Redesign).
 * Bright, modern, commercial SaaS property copywriting interface.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';

export class AIListingUI {
  static activeMode = 'generate'; // 'generate' | 'improve'
  static propertiesList = [];
  static isGenerating = false;
  static currentOutput = null;

  /**
   * Pure Helper: Validate listing generation / improvement input.
   */
  static validateListingInput(data) {
    if (!data || typeof data !== 'object') {
      return { valid: false, error: 'Listing details are required.' };
    }
    if (data.monthly_rent !== undefined && data.monthly_rent !== null && data.monthly_rent !== '') {
      const rent = parseFloat(data.monthly_rent);
      if (isNaN(rent) || rent < 0) {
        return { valid: false, error: 'Monthly rent must be a non-negative number.' };
      }
    }
    if (data.bedrooms !== undefined && data.bedrooms !== null && data.bedrooms !== '') {
      const beds = parseInt(data.bedrooms, 10);
      if (isNaN(beds) || beds < 0) {
        return { valid: false, error: 'Bedrooms must be a non-negative integer.' };
      }
    }
    if (data.bathrooms !== undefined && data.bathrooms !== null && data.bathrooms !== '') {
      const baths = parseFloat(data.bathrooms);
      if (isNaN(baths) || baths < 0) {
        return { valid: false, error: 'Bathrooms must be a non-negative number.' };
      }
    }
    return { valid: true };
  }

  /**
   * Pure Helper: Format selling points into accessible badge tags.
   */
  static formatSellingPoints(points) {
    if (!points || !Array.isArray(points) || !points.length) return '';
    return `
      <div class="space-y-2 mt-4 pt-4 border-t border-slate-100">
        <p class="text-xs font-bold text-slate-500 uppercase tracking-wider">Key Selling Points</p>
        <div class="flex flex-wrap gap-2">
          ${points.map(p => `
            <span class="px-3 py-1.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold flex items-center gap-1.5 shadow-sm">
              <span class="text-emerald-600 font-bold">✓</span>
              <span>${this.escapeHTML(p)}</span>
            </span>
          `).join('')}
        </div>
      </div>
    `;
  }

  /**
   * Pure Helper: Render generated listing result card.
   */
  static renderResultCard(output) {
    if (!output) return '';
    return `
      <div class="bg-white p-6 sm:p-7 rounded-2xl border border-slate-200 space-y-6 shadow-card animate-fade-in text-slate-900">
        <!-- Title & Copy -->
        <div class="flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
          <div class="space-y-1">
            <span class="text-[10px] font-bold uppercase tracking-wider text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">Headline</span>
            <h2 id="output-title-text" class="text-lg font-bold text-slate-900 leading-snug mt-1">${this.escapeHTML(output.title)}</h2>
          </div>
          <button id="btn-copy-title" class="btn-copy p-2 text-slate-500 hover:text-slate-800 bg-slate-50 border border-slate-200 hover:bg-slate-100 rounded-xl transition-all shadow-sm" title="Copy title">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
          </button>
        </div>

        <!-- Summary -->
        ${output.summary ? `
          <div class="p-4 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-700">
            <span class="font-bold text-slate-500 uppercase tracking-wider text-[10px] block mb-1">Listing Teaser / Summary</span>
            <p class="leading-relaxed">${this.escapeHTML(output.summary)}</p>
          </div>
        ` : ''}

        <!-- Description & Copy -->
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Full Marketing Description</span>
            <button id="btn-copy-description" class="text-xs text-emerald-700 hover:text-emerald-800 font-semibold flex items-center gap-1.5 transition-colors">
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
              <span>Copy Description</span>
            </button>
          </div>
          <div class="p-4 bg-slate-50 rounded-xl border border-slate-200 text-xs sm:text-sm text-slate-800 leading-relaxed whitespace-pre-wrap font-sans">
            ${this.escapeHTML(output.description)}
          </div>
        </div>

        <!-- Selling Points -->
        ${this.formatSellingPoints(output.selling_points)}

        <!-- Title Variations -->
        ${output.variations && output.variations.length ? `
          <div class="mt-4 pt-4 border-t border-slate-100">
            <p class="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Alternative Headline Variations</p>
            <ul class="space-y-1.5 text-xs text-slate-700">
              ${output.variations.map(v => `
                <li class="flex items-start gap-2 bg-slate-50 p-2 rounded-lg border border-slate-100">
                  <span class="text-emerald-600 font-bold">•</span>
                  <span>${this.escapeHTML(v)}</span>
                </li>
              `).join('')}
            </ul>
          </div>
        ` : ''}
      </div>
    `;
  }

  /**
   * Pure Helper: XSS escape.
   */
  static escapeHTML(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  /**
   * Main Render Entrypoint.
   */
  static async renderDashboard(container, preselectedPropertyId = null) {
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in max-w-6xl mx-auto">
        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-5">
          <div class="flex items-center gap-3">
            <span class="p-2.5 rounded-2xl bg-emerald-50 text-emerald-700 border border-emerald-200 shadow-sm">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/>
              </svg>
            </span>
            <div>
              <div class="flex items-center gap-2">
                <h1 class="text-2xl font-bold text-slate-900 tracking-tight">AI Rental Listing Assistant</h1>
                <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-200">Copilot</span>
              </div>
              <p class="text-xs text-slate-500 mt-1">Generate high-converting property titles, marketing descriptions, summaries, and key selling points.</p>
            </div>
          </div>

          <!-- Mode Toggle -->
          <div class="flex items-center bg-white p-1 rounded-2xl border border-slate-200 shadow-sm self-start md:self-auto">
            <button id="btn-mode-generate" class="px-4 py-2 text-xs font-semibold rounded-xl transition-all ${this.activeMode === 'generate' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-700/20' : 'text-slate-600 hover:text-slate-900'}">
              Generate New Listing
            </button>
            <button id="btn-mode-improve" class="px-4 py-2 text-xs font-semibold rounded-xl transition-all ${this.activeMode === 'improve' ? 'bg-emerald-600 text-white shadow-md shadow-emerald-700/20' : 'text-slate-600 hover:text-slate-900'}">
              Improve Description
            </button>
          </div>
        </div>

        <!-- Main Workspace Two-Column Grid -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <!-- Left Column: Form Controls -->
          <div class="lg:col-span-6 space-y-6">
            <div class="bg-white p-6 rounded-2xl border border-slate-200 shadow-card space-y-5">
              <!-- Autofill from existing property selector -->
              <div>
                <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Autofill From Existing Property (Optional)
                </label>
                <select id="select-property-autofill" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                  <option value="">-- Choose property or enter details below --</option>
                </select>
              </div>

              <form id="form-listing-assistant" class="space-y-4">
                <!-- If improve mode: existing description field -->
                <div id="improve-description-field" class="${this.activeMode === 'improve' ? 'block' : 'hidden'} space-y-1.5">
                  <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider">
                    Existing Description *
                  </label>
                  <textarea
                    id="input-existing-description"
                    rows="4"
                    placeholder="Paste your current draft or property description here..."
                    class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm"
                  ></textarea>
                </div>

                <div class="grid grid-cols-2 gap-4">
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Property Type</label>
                    <select id="input-property-type" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                      <option value="Apartment">Apartment</option>
                      <option value="House">House</option>
                      <option value="Studio">Studio</option>
                      <option value="PG / Co-Living">PG / Co-Living</option>
                      <option value="Hostel">Hostel</option>
                      <option value="Shared House">Shared House</option>
                      <option value="Condo">Condo</option>
                    </select>
                  </div>
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Location / City</label>
                    <input type="text" id="input-location" placeholder="e.g. Downtown, Bandra West"
                      class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                  </div>
                </div>

                <div class="grid grid-cols-3 gap-3">
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Monthly Rent ($/₹)</label>
                    <input type="number" step="0.01" min="0" id="input-monthly-rent" placeholder="1800"
                      class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                  </div>
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Bedrooms</label>
                    <input type="number" min="0" id="input-bedrooms" placeholder="2"
                      class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                  </div>
                  <div>
                    <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Bathrooms</label>
                    <input type="number" step="0.5" min="0" id="input-bathrooms" placeholder="1.5"
                      class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                  </div>
                </div>

                <div>
                  <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Furnishing Status</label>
                  <select id="input-furnishing" class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 shadow-sm">
                    <option value="Furnished">Fully Furnished</option>
                    <option value="Semi-Furnished">Semi-Furnished</option>
                    <option value="Unfurnished">Unfurnished</option>
                  </select>
                </div>

                <div>
                  <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Amenities (comma-separated)
                  </label>
                  <input type="text" id="input-amenities" placeholder="e.g. In-unit Laundry, Balcony, Metro access, High-speed Wifi"
                    class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                </div>

                <div>
                  <label class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                    Additional Highlights / Notes
                  </label>
                  <input type="text" id="input-additional-details" placeholder="e.g. Quiet neighborhood, pet friendly, sunny southern exposure"
                    class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-800 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 shadow-sm" />
                </div>

                <div class="pt-2">
                  <button id="btn-submit-listing" type="submit"
                    class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
                    <span id="btn-submit-label">${this.activeMode === 'generate' ? 'Generate Listing with AI' : 'Improve Description with AI'}</span>
                  </button>
                </div>
              </form>
            </div>
          </div>

          <!-- Right Column: AI Generated Output Display -->
          <div class="lg:col-span-6">
            <div id="listing-output-container">
              ${this.currentOutput ? this.renderResultCard(this.currentOutput) : `
                <div class="bg-white p-12 rounded-2xl border border-slate-200 shadow-card text-center space-y-4">
                  <div class="w-14 h-14 rounded-2xl bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center justify-center mx-auto shadow-sm">
                    <svg class="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
                  </div>
                  <h3 class="text-base font-bold text-slate-800">No Listing Generated Yet</h3>
                  <p class="text-xs text-slate-500 max-w-sm mx-auto leading-relaxed">
                    Fill in your property specifications on the left or select an existing property to instantly craft professional, engaging rental listing copy.
                  </p>
                </div>
              `}
            </div>
          </div>
        </div>
      </div>
    `;

    // Wire Events
    this.wireEvents(container);

    // Load user properties for dropdown
    await this.loadProperties(container, preselectedPropertyId);
  }

  /**
   * Wire DOM Events.
   */
  static wireEvents(container) {
    const btnModeGen = container.querySelector('#btn-mode-generate');
    const btnModeImp = container.querySelector('#btn-mode-improve');
    const improveField = container.querySelector('#improve-description-field');
    const submitLabel = container.querySelector('#btn-submit-label');
    const form = container.querySelector('#form-listing-assistant');

    btnModeGen?.addEventListener('click', () => {
      this.activeMode = 'generate';
      btnModeGen.className = 'px-4 py-2 text-xs font-semibold rounded-xl transition-all bg-emerald-600 text-white shadow-md shadow-emerald-700/20';
      btnModeImp.className = 'px-4 py-2 text-xs font-semibold rounded-xl transition-all text-slate-600 hover:text-slate-900';
      improveField.classList.add('hidden');
      if (submitLabel) submitLabel.textContent = 'Generate Listing with AI';
    });

    btnModeImp?.addEventListener('click', () => {
      this.activeMode = 'improve';
      btnModeImp.className = 'px-4 py-2 text-xs font-semibold rounded-xl transition-all bg-emerald-600 text-white shadow-md shadow-emerald-700/20';
      btnModeGen.className = 'px-4 py-2 text-xs font-semibold rounded-xl transition-all text-slate-600 hover:text-slate-900';
      improveField.classList.remove('hidden');
      if (submitLabel) submitLabel.textContent = 'Improve Description with AI';
    });

    form?.addEventListener('submit', async (e) => {
      e.preventDefault();
      await this.handleSubmit(container);
    });
  }

  /**
   * Load properties list to autofill selector.
   */
  static async loadProperties(container, preselectedId = null) {
    const select = container.querySelector('#select-property-autofill');
    if (!select) return;

    try {
      const res = await APIClient.get('/properties', { limit: 100 });
      this.propertiesList = APIClient.extractItems(res);

      let html = '<option value="">-- Choose property or enter details below --</option>';
      this.propertiesList.forEach(p => {
        const selected = preselectedId && String(p.id) === String(preselectedId) ? 'selected' : '';
        html += `<option value="${p.id}" ${selected}>${this.escapeHTML(p.name)} (${p.property_type || 'Property'})</option>`;
      });
      select.innerHTML = html;

      // Handle autofill selection
      select.onchange = (e) => {
        const propId = e.target.value;
        const prop = this.propertiesList.find(p => String(p.id) === String(propId));
        if (prop) {
          const typeSelect = container.querySelector('#input-property-type');
          const locInput = container.querySelector('#input-location');
          const descInput = container.querySelector('#input-existing-description');

          if (typeSelect && prop.property_type) typeSelect.value = prop.property_type;
          if (locInput) locInput.value = [prop.city, prop.state].filter(Boolean).join(', ') || '';
          if (descInput && prop.description) descInput.value = prop.description;
        }
      };

      if (preselectedId) {
        select.dispatchEvent(new Event('change'));
      }
    } catch (err) {
      console.warn('Unable to load properties for listing selector', err);
    }
  }

  /**
   * Handle form submission for Generate or Improve.
   */
  static async handleSubmit(container) {
    const type = container.querySelector('#input-property-type')?.value || 'Apartment';
    const location = container.querySelector('#input-location')?.value || '';
    const rentVal = container.querySelector('#input-monthly-rent')?.value;
    const bedVal = container.querySelector('#input-bedrooms')?.value;
    const bathVal = container.querySelector('#input-bathrooms')?.value;
    const furnishing = container.querySelector('#input-furnishing')?.value || 'Furnished';
    const amenitiesRaw = container.querySelector('#input-amenities')?.value || '';
    const additionalDetails = container.querySelector('#input-additional-details')?.value || '';
    const existingDesc = container.querySelector('#input-existing-description')?.value || '';

    const amenities = amenitiesRaw ? amenitiesRaw.split(',').map(s => s.trim()).filter(Boolean) : [];

    const payload = {
      property_type: type,
      location: location || null,
      monthly_rent: rentVal ? parseFloat(rentVal) : null,
      bedrooms: bedVal ? parseInt(bedVal, 10) : null,
      bathrooms: bathVal ? parseFloat(bathVal) : null,
      furnishing_status: furnishing || null,
      amenities: amenities,
      additional_details: additionalDetails || null,
    };

    const validation = this.validateListingInput(payload);
    if (!validation.valid) {
      Toast.show(validation.error, 'error');
      return;
    }

    if (this.activeMode === 'improve' && (!existingDesc || !existingDesc.trim())) {
      Toast.show('Please provide the existing description to improve.', 'error');
      return;
    }

    const outputContainer = container.querySelector('#listing-output-container');
    const submitBtn = container.querySelector('#btn-submit-listing');
    if (submitBtn) submitBtn.disabled = true;

    if (outputContainer) {
      outputContainer.innerHTML = `
        <div class="bg-white p-12 rounded-2xl border border-slate-200 shadow-card text-center space-y-3">
          <svg class="animate-spin w-8 h-8 text-emerald-600 mx-auto" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
          <p class="text-sm font-semibold text-slate-800">${this.activeMode === 'generate' ? 'Generating compelling listing copy...' : 'Polishing and improving description...'}</p>
          <p class="text-xs text-slate-500">Crafting titles, summary, and selling points with AI.</p>
        </div>
      `;
    }

    try {
      let res;
      if (this.activeMode === 'generate') {
        res = await APIClient.post('/ai/listing/generate', payload);
      } else {
        const urlParams = new URLSearchParams({ description: existingDesc.trim() });
        res = await APIClient.post(`/ai/listing/improve?${urlParams.toString()}`, payload);
      }

      this.currentOutput = res;
      if (outputContainer) {
        outputContainer.innerHTML = this.renderResultCard(res);
        this.bindOutputActions(outputContainer, res);
      }
      Toast.show('Listing generated successfully!', 'success');
    } catch (err) {
      const errorMsg = err.message || 'AI listing generation failed.';
      if (outputContainer) {
        outputContainer.innerHTML = `
          <div class="bg-white p-6 rounded-2xl border border-rose-300 text-rose-700 text-xs space-y-2 shadow-card">
            <p class="font-bold text-sm text-rose-800">Listing Assistant Notice</p>
            <p>${this.escapeHTML(errorMsg)}</p>
            <p class="text-slate-500">Please verify AI features are enabled and your API credentials are configured.</p>
          </div>
        `;
      }
      Toast.show(errorMsg, 'error');
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  }

  /**
   * Bind Copy buttons on the generated result card.
   */
  static bindOutputActions(container, output) {
    const btnCopyTitle = container.querySelector('#btn-copy-title');
    const btnCopyDesc = container.querySelector('#btn-copy-description');

    btnCopyTitle?.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(output.title);
        Toast.show('Listing title copied to clipboard!', 'info');
      } catch {
        Toast.show('Failed to copy to clipboard.', 'error');
      }
    });

    btnCopyDesc?.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(output.description);
        Toast.show('Full description copied to clipboard!', 'info');
      } catch {
        Toast.show('Failed to copy to clipboard.', 'error');
      }
    });
  }
}
