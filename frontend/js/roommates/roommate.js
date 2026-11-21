/**
 * RentMate AI Roommate Compatibility Assistant UI Module.
 *
 * Implements:
 * 1. Living preferences management across living habits, accommodation, and finances.
 * 2. Explicit consent granting and withdrawal controls.
 * 3. Privacy-preserving roommate candidate selection.
 * 4. Real-time AI compatibility assessment with alignment, conflicts, discussion topics,
 *    and actionable recommendations.
 * 5. Transparent non-scientific disclosure and privacy guardrails.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';

export class RoommateUI {
  static activeTab = 'preferences'; // 'preferences' | 'compatibility'
  static userPreferences = null;
  static candidates = [];
  static comparisonResult = null;
  static isComparing = false;
  static isSaving = false;
  static selectedCandidateId = '';

  /**
   * Helper: Validate budget value.
   */
  static validateBudget(val) {
    if (val === '' || val === null || val === undefined) return { valid: true, value: null };
    const num = parseFloat(val);
    if (isNaN(num) || num < 0) {
      return { valid: false, error: 'Budget must be a non-negative number.' };
    }
    return { valid: true, value: num };
  }

  /**
   * Helper: Format score indicator with descriptive context.
   */
  static formatScore(score) {
    if (score === null || score === undefined || isNaN(score)) {
      return { label: 'Illustrative Assessment', percentage: null, color: 'text-brand-700' };
    }
    const cleanScore = Math.max(0, Math.min(100, Math.round(score)));
    let color = 'text-emerald-700';
    let label = 'Strong Habit Alignment';
    if (cleanScore < 50) {
      color = 'text-rose-700';
      label = 'Contrasting Lifestyles';
    } else if (cleanScore < 75) {
      color = 'text-amber-700';
      label = 'Moderate Alignment';
    }
    return { label, percentage: cleanScore, color };
  }

  /**
   * Main Render Entrypoint.
   */
  static async renderDashboard(container) {
    container.innerHTML = `
      <div class="space-y-8 animate-fade-in">
        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-3">
              <span class="w-11 h-11 rounded-2xl bg-brand-50 text-brand-700 border border-brand-200 flex items-center justify-center shadow-xs">
                <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/>
                </svg>
              </span>
              <div>
                <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">AI Roommate Compatibility</h1>
                <p class="text-xs text-slate-500 mt-0.5">Discover compatible living habits through voluntary, privacy-first AI analysis.</p>
              </div>
            </div>
          </div>

          <!-- Tab Switcher -->
          <div class="flex items-center bg-slate-100 p-1.5 rounded-2xl border border-slate-200 self-start md:self-auto">
            <button id="tab-btn-preferences" class="px-4 py-2 text-xs font-semibold rounded-xl transition-all ${this.activeTab === 'preferences' ? 'bg-brand-600 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'}">
              My Preferences & Consent
            </button>
            <button id="tab-btn-compatibility" class="px-4 py-2 text-xs font-semibold rounded-xl transition-all ${this.activeTab === 'compatibility' ? 'bg-brand-600 text-white shadow-xs' : 'text-slate-600 hover:text-slate-900'}">
              Compatibility Matcher
            </button>
          </div>
        </div>

        <!-- Tab Content -->
        <div id="roommate-tab-content">
          <div class="p-12 text-center text-slate-400">
            <svg class="animate-spin w-6 h-6 mx-auto mb-2 text-brand-600" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            Loading preferences...
          </div>
        </div>
      </div>
    `;

    // Wire Tab Buttons
    container.querySelector('#tab-btn-preferences').onclick = () => {
      this.activeTab = 'preferences';
      this.renderDashboard(container);
    };
    container.querySelector('#tab-btn-compatibility').onclick = () => {
      this.activeTab = 'compatibility';
      this.renderDashboard(container);
    };

    // Load initial data
    try {
      this.userPreferences = await APIClient.get('/ai/roommates/preferences/me');
      if (this.activeTab === 'compatibility') {
        this.candidates = await APIClient.get('/ai/roommates/candidates');
      }
    } catch (err) {
      Toast.error(err.message || 'Failed to load roommate preferences.');
    }

    const tabContainer = container.querySelector('#roommate-tab-content');
    if (this.activeTab === 'preferences') {
      this.renderPreferencesTab(tabContainer);
    } else {
      this.renderCompatibilityTab(tabContainer);
    }
  }

  /**
   * Render Preferences & Consent Tab.
   */
  static renderPreferencesTab(container) {
    const p = this.userPreferences || {};
    const consentGiven = Boolean(p.consent_given);

    container.innerHTML = `
      <div class="space-y-6">
        <!-- Consent Status Banner -->
        <div class="bg-white p-6 rounded-3xl border ${consentGiven ? 'border-emerald-300 bg-emerald-50/50' : 'border-amber-300 bg-amber-50/50'} shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div class="space-y-1.5">
            <div class="flex items-center gap-2">
              <span class="inline-flex w-2.5 h-2.5 rounded-full ${consentGiven ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}"></span>
              <h3 class="text-base font-bold text-slate-900">
                ${consentGiven ? 'Compatibility Sharing Active' : 'Consent Required for Comparisons'}
              </h3>
            </div>
            <p class="text-xs text-slate-600 max-w-2xl leading-relaxed">
              ${consentGiven
                ? 'You have explicitly consented to participate in roommate compatibility comparisons. Potential roommates can see that you are open to matching, and you can compare living habits.'
                : 'Your preferences are private. To compare compatibility with potential roommates or allow consenting roommates to match with you, please grant explicit consent.'}
            </p>
          </div>

          <div class="flex items-center gap-3">
            <button id="btn-toggle-consent" class="px-5 py-2.5 rounded-xl font-semibold text-xs transition-all shadow-xs flex items-center gap-2 ${
              consentGiven
                ? 'bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100'
                : 'bg-emerald-600 hover:bg-emerald-700 text-white'
            }">
              <span>${consentGiven ? 'Withdraw Consent' : 'Grant Explicit Consent'}</span>
            </button>
          </div>
        </div>

        <!-- Voluntary Disclosure Notice -->
        <div class="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 text-xs text-slate-600 flex items-start gap-3">
          <svg class="w-5 h-5 text-brand-600 flex-shrink-0 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
          <div class="space-y-1">
            <p class="font-bold text-slate-800">Voluntary & Privacy-First Information</p>
            <p>All preference fields are optional. Leave unanswered any questions you do not wish to share. We strictly never collect or consider race, religion, health status, sexuality, or political beliefs.</p>
          </div>
        </div>

        <!-- Preferences Form -->
        <form id="preferences-form" class="space-y-8">
          <!-- Section 1: Living Habits -->
          <div class="bg-white p-6 md:p-8 rounded-3xl border border-slate-200/90 shadow-xs space-y-6">
            <div class="border-b border-slate-200 pb-3">
              <h2 class="text-lg font-bold text-slate-900">1. Living Habits & Daily Rhythm</h2>
              <p class="text-xs text-slate-500">Sleep schedules, cleanliness expectations, and visitor comfort levels.</p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Cleanliness Expectations</label>
                <input type="text" name="cleanliness" value="${p.cleanliness || ''}" placeholder="e.g., Very tidy, clean dishes immediately, weekly chores"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Sleep & Waking Schedule</label>
                <input type="text" name="sleep_schedule" value="${p.sleep_schedule || ''}" placeholder="e.g., Early riser (6 AM), Night owl (past 1 AM), Standard 9-5"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Noise Tolerance</label>
                <input type="text" name="noise_tolerance" value="${p.noise_tolerance || ''}" placeholder="e.g., Quiet after 10 PM, Headphones preferred, Relaxed"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Social Activity in Home</label>
                <input type="text" name="social_activity" value="${p.social_activity || ''}" placeholder="e.g., Introverted and quiet home, Occasional dinners, Social hub"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div class="md:col-span-2">
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Guests & Overnight Visitors</label>
                <input type="text" name="guests_expectation" value="${p.guests_expectation || ''}" placeholder="e.g., Advance notice requested, Weekends only, Partners welcome"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>
            </div>
          </div>

          <!-- Section 2: Accommodation Preferences -->
          <div class="bg-white p-6 md:p-8 rounded-3xl border border-slate-200/90 shadow-xs space-y-6">
            <div class="border-b border-slate-200 pb-3">
              <h2 class="text-lg font-bold text-slate-900">2. Space & Accommodation</h2>
              <p class="text-xs text-slate-500">Smoking, pets, common spaces, and furnishings.</p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Smoking Preferences</label>
                <input type="text" name="smoking_preference" value="${p.smoking_preference || ''}" placeholder="e.g., Strictly non-smoking, Outdoor balcony only"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Pet Preferences</label>
                <input type="text" name="pet_preference" value="${p.pet_preference || ''}" placeholder="e.g., No pets, Pet friendly, Have 1 cat, Dog lover"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Shared vs. Private Spaces</label>
                <input type="text" name="shared_space" value="${p.shared_space || ''}" placeholder="e.g., Shared kitchen and living room, Separate private storage"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Furnishing Preferences</label>
                <input type="text" name="furnishing_expectation" value="${p.furnishing_expectation || ''}" placeholder="e.g., Fully furnished preferred, Bringing own bed and desk"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div class="md:col-span-2">
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Preferred Living Arrangements</label>
                <input type="text" name="living_arrangements" value="${p.living_arrangements || ''}" placeholder="e.g., Private bedroom with attached bath, 2-bedroom shared flat"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>
            </div>
          </div>

          <!-- Section 3: Financial Expectations -->
          <div class="bg-white p-6 md:p-8 rounded-3xl border border-slate-200/90 shadow-xs space-y-6">
            <div class="border-b border-slate-200 pb-3">
              <h2 class="text-lg font-bold text-slate-900">3. Budget & Financial Alignments</h2>
              <p class="text-xs text-slate-500">Monthly accommodation target, utility division, and payment timelines.</p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Monthly Budget ($)</label>
                <input type="number" step="0.01" min="0" name="budget" value="${p.budget !== null && p.budget !== undefined ? p.budget : ''}" placeholder="e.g., 1200"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Shared Expenses Expectation</label>
                <input type="text" name="expense_expectations" value="${p.expense_expectations || ''}" placeholder="e.g., Split utilities 50/50, Buy own groceries"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>

              <div>
                <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Rent Payment Timing</label>
                <input type="text" name="rent_payment_expectations" value="${p.rent_payment_expectations || ''}" placeholder="e.g., Always on 1st, Direct bank transfer"
                  class="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-colors" />
              </div>
            </div>
          </div>

          <!-- Save Actions -->
          <div class="flex items-center justify-end gap-4 pt-4">
            <button type="submit" id="btn-save-preferences" class="px-8 py-3 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm rounded-xl shadow-sm transition-all flex items-center gap-2">
              <span>Save Preferences</span>
              <span id="save-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
            </button>
          </div>
        </form>
      </div>
    `;

    // Event: Toggle Consent
    container.querySelector('#btn-toggle-consent').onclick = async () => {
      try {
        const newConsent = !consentGiven;
        const res = await APIClient.post('/ai/roommates/compatibility/consent', { consent: newConsent });
        this.userPreferences.consent_given = res.consent_given;
        Toast.success(res.message);
        this.renderPreferencesTab(container);
      } catch (err) {
        Toast.error(err.message || 'Failed to update consent.');
      }
    };

    // Event: Submit Preferences Form
    const form = container.querySelector('#preferences-form');
    form.onsubmit = async (e) => {
      e.preventDefault();
      const formData = new FormData(form);
      const rawBudget = formData.get('budget');
      const budgetCheck = this.validateBudget(rawBudget);

      if (!budgetCheck.valid) {
        Toast.error(budgetCheck.error);
        return;
      }

      const payload = {
        cleanliness: formData.get('cleanliness') || null,
        sleep_schedule: formData.get('sleep_schedule') || null,
        noise_tolerance: formData.get('noise_tolerance') || null,
        social_activity: formData.get('social_activity') || null,
        guests_expectation: formData.get('guests_expectation') || null,
        smoking_preference: formData.get('smoking_preference') || null,
        pet_preference: formData.get('pet_preference') || null,
        shared_space: formData.get('shared_space') || null,
        furnishing_expectation: formData.get('furnishing_expectation') || null,
        living_arrangements: formData.get('living_arrangements') || null,
        budget: budgetCheck.value,
        expense_expectations: formData.get('expense_expectations') || null,
        rent_payment_expectations: formData.get('rent_payment_expectations') || null,
      };

      const btn = container.querySelector('#btn-save-preferences');
      const spinner = container.querySelector('#save-spinner');
      btn.disabled = true;
      spinner.classList.remove('hidden');

      try {
        const updated = await APIClient.put('/ai/roommates/preferences/me', payload);
        this.userPreferences = updated;
        Toast.success('Living preferences saved successfully!');
        this.renderPreferencesTab(container);
      } catch (err) {
        Toast.error(err.message || 'Failed to save preferences.');
      } finally {
        btn.disabled = false;
        spinner.classList.add('hidden');
      }
    };
  }

  /**
   * Render Compatibility Matcher Tab.
   */
  static renderCompatibilityTab(container) {
    const consentGiven = Boolean(this.userPreferences?.consent_given);

    container.innerHTML = `
      <div class="space-y-8">
        <!-- Consent Guard Warning if not consented -->
        ${!consentGiven ? `
          <div class="bg-white p-8 rounded-3xl border border-amber-300 bg-amber-50/50 shadow-xs text-center space-y-4">
            <div class="w-12 h-12 rounded-2xl bg-amber-100 text-amber-700 mx-auto flex items-center justify-center">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
            </div>
            <h2 class="text-lg font-bold text-slate-900">Consent Required Before Comparison</h2>
            <p class="text-sm text-slate-600 max-w-lg mx-auto">
              Under RentMate privacy policies, both you and your prospective roommate must provide explicit consent before preferences can be compared.
            </p>
            <button id="btn-quick-grant-consent" class="px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs rounded-xl shadow-xs transition-all">
              Grant Consent Now
            </button>
          </div>
        ` : `
          <!-- Candidate Selection Panel -->
          <div class="bg-white p-6 md:p-8 rounded-3xl border border-slate-200/90 shadow-xs space-y-6">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-4">
              <div>
                <h2 class="text-lg font-bold text-slate-900">Select Roommate to Compare</h2>
                <p class="text-xs text-slate-500">Choose from consenting platform users or household members.</p>
              </div>
              <div class="text-xs text-slate-600 font-semibold bg-slate-100 px-3 py-1.5 rounded-xl border border-slate-200">
                ${this.candidates.length} Candidate(s) Available
              </div>
            </div>

            <!-- Candidate Picker Grid -->
            ${this.candidates.length === 0 ? `
              <div class="p-8 text-center text-slate-500 bg-slate-50 rounded-2xl border border-dashed border-slate-200 space-y-3">
                <p class="text-sm font-medium text-slate-700">No consenting roommate candidates found in your network currently.</p>
                <p class="text-xs text-slate-400">You can also compare by entering a specific tenant user ID below.</p>
              </div>
            ` : `
              <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4" id="candidate-selector-grid">
                ${this.candidates.map(c => `
                  <div data-id="${c.user_id}" class="candidate-card p-4 rounded-2xl border transition-all cursor-pointer ${
                    this.selectedCandidateId === c.user_id
                      ? 'border-brand-500 bg-brand-50/50 ring-2 ring-brand-500/30'
                      : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/60 shadow-xs'
                  }">
                    <div class="flex items-start justify-between gap-2 mb-2">
                      <div class="font-bold text-sm text-slate-900 truncate">${c.full_name}</div>
                      <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        c.consent_given ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-500 border border-slate-200'
                      }">
                        ${c.consent_given ? 'Consented' : 'Awaiting Consent'}
                      </span>
                    </div>
                    <div class="text-xs text-slate-500 truncate mb-3">${c.email}</div>
                    <div class="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                      <span>${c.household_name ? `Household: ${c.household_name}` : 'Tenant Profile'}</span>
                      <span class="${c.has_preferences ? 'text-brand-700 font-semibold' : 'text-slate-400'}">
                        ${c.has_preferences ? '✓ Has Habits Set' : 'Empty Habits'}
                      </span>
                    </div>
                  </div>
                `).join('')}
              </div>
            `}

            <!-- Custom User ID Input Option -->
            <div class="pt-4 border-t border-slate-200">
              <label class="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Or Enter Potential Roommate User ID Directly</label>
              <div class="flex flex-col sm:flex-row gap-3">
                <input type="text" id="input-custom-user-id" placeholder="e.g. 5ca41815-ac13-4a52-8a2a-e184c514d770"
                  value="${this.selectedCandidateId}"
                  class="flex-1 px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-slate-900 text-sm focus:bg-white focus:outline-none focus:border-brand-500 transition-colors" />
                <button type="button" id="btn-run-comparison" class="px-8 py-3 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm rounded-xl shadow-sm transition-all flex items-center justify-center gap-2 flex-shrink-0">
                  <span>Analyze Compatibility</span>
                  <span id="compare-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
                </button>
              </div>
            </div>
          </div>

          <!-- Comparison Result Display Slot -->
          <div id="comparison-results-slot">
            ${this.comparisonResult ? this.renderComparisonResults(this.comparisonResult) : `
              <div class="p-12 text-center text-slate-400 bg-white rounded-3xl border border-dashed border-slate-200 shadow-xs">
                <svg class="w-10 h-10 mx-auto mb-3 text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
                <p class="text-sm font-semibold text-slate-700">Select a consenting prospective roommate above and click Analyze.</p>
                <p class="text-xs text-slate-400 mt-1">The AI will evaluate habit alignment, friction points, and cohabitation recommendations.</p>
              </div>
            `}
          </div>
        `}
      </div>
    `;

    // Wire Quick Grant Consent Button if present
    const grantBtn = container.querySelector('#btn-quick-grant-consent');
    if (grantBtn) {
      grantBtn.onclick = async () => {
        try {
          const res = await APIClient.post('/ai/roommates/compatibility/consent', { consent: true });
          this.userPreferences.consent_given = res.consent_given;
          this.candidates = await APIClient.get('/ai/roommates/candidates');
          Toast.success(res.message);
          this.renderCompatibilityTab(container);
        } catch (err) {
          Toast.error(err.message || 'Failed to grant consent.');
        }
      };
      return;
    }

    // Wire Candidate Selection Cards
    container.querySelectorAll('.candidate-card').forEach(card => {
      card.onclick = () => {
        this.selectedCandidateId = card.getAttribute('data-id');
        const input = container.querySelector('#input-custom-user-id');
        if (input) input.value = this.selectedCandidateId;

        container.querySelectorAll('.candidate-card').forEach(c => {
          c.className = 'candidate-card p-4 rounded-2xl border transition-all cursor-pointer border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900';
        });
        card.className = 'candidate-card p-4 rounded-2xl border transition-all cursor-pointer border-indigo-500 bg-indigo-950/30 ring-2 ring-indigo-500/30';
      };
    });

    // Wire Run Comparison Button
    const runBtn = container.querySelector('#btn-run-comparison');
    const inputField = container.querySelector('#input-custom-user-id');
    const spinner = container.querySelector('#compare-spinner');
    const resultSlot = container.querySelector('#comparison-results-slot');

    if (runBtn) {
      runBtn.onclick = async () => {
        const targetUserId = inputField?.value?.trim() || this.selectedCandidateId;
        if (!targetUserId) {
          Toast.error('Please select a prospective roommate or enter their User ID.');
          return;
        }

        runBtn.disabled = true;
        spinner.classList.remove('hidden');

        resultSlot.innerHTML = `
          <div class="glass-panel p-12 text-center rounded-3xl border border-indigo-500/30 bg-indigo-950/20 space-y-4 animate-pulse">
            <div class="w-12 h-12 rounded-2xl bg-indigo-600/30 text-indigo-400 mx-auto flex items-center justify-center">
              <svg class="animate-spin w-6 h-6 text-indigo-400" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            </div>
            <h3 class="text-base font-bold text-slate-100">Analyzing Roommate Habit Compatibility...</h3>
            <p class="text-xs text-slate-400 max-w-md mx-auto">Evaluating sleep schedules, cleanliness standards, guest policies, noise tolerances, and budget alignment with RentMate AI.</p>
          </div>
        `;

        try {
          const res = await APIClient.post('/ai/roommates/compatibility/compare', {
            other_user_id: targetUserId,
          });
          this.comparisonResult = res;
          resultSlot.innerHTML = this.renderComparisonResults(res);
          Toast.success('Compatibility analysis completed!');
        } catch (err) {
          resultSlot.innerHTML = `
            <div class="glass-panel p-8 rounded-3xl border border-rose-500/40 bg-rose-950/20 text-center space-y-3">
              <div class="w-10 h-10 rounded-xl bg-rose-500/20 text-rose-400 mx-auto flex items-center justify-center">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
              </div>
              <h3 class="text-base font-bold text-slate-100">Comparison Failed</h3>
              <p class="text-xs text-rose-300 max-w-lg mx-auto">${err.message || 'Unable to complete compatibility assessment.'}</p>
            </div>
          `;
          Toast.error(err.message || 'Failed to analyze roommate compatibility.');
        } finally {
          runBtn.disabled = false;
          spinner.classList.add('hidden');
        }
      };
    }
  }

  /**
   * Render structured results cards.
   */
  static renderComparisonResults(res) {
    const scoreData = this.formatScore(res.compatibility_estimate);

    return `
      <div class="space-y-6 animate-fade-in">
        <!-- Overview Header Banner -->
        <div class="bg-white p-6 md:p-8 rounded-3xl border border-slate-200/90 shadow-sm space-y-4">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <span class="text-[11px] font-bold text-brand-700 uppercase tracking-widest">AI Assessment Overview</span>
              <h3 class="text-xl font-extrabold text-slate-900 tracking-tight mt-0.5">Living Compatibility Summary</h3>
            </div>
            ${scoreData.percentage !== null ? `
              <div class="px-4 py-2.5 rounded-2xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                <div class="text-2xl font-black ${scoreData.color}">${scoreData.percentage}%</div>
                <div class="text-left">
                  <div class="text-xs font-bold text-slate-800">${scoreData.label}</div>
                  <div class="text-[10px] text-slate-400 font-medium">Illustrative Estimate*</div>
                </div>
              </div>
            ` : ''}
          </div>
          <p class="text-sm text-slate-700 leading-relaxed font-normal">${res.overall_summary}</p>
        </div>

        <!-- 4 Grid Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
          <!-- Card 1: Compatible Preferences -->
          <div class="bg-white p-6 rounded-3xl border border-emerald-200 bg-emerald-50/20 shadow-xs space-y-4">
            <div class="flex items-center gap-2.5">
              <span class="p-2 rounded-xl bg-emerald-100 text-emerald-700">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>
              </span>
              <h4 class="font-bold text-base text-slate-900">Areas Where Preferences Align</h4>
            </div>
            ${res.compatible_preferences?.length ? `
              <ul class="space-y-2.5 text-xs text-slate-700">
                ${res.compatible_preferences.map(item => `
                  <li class="flex items-start gap-2">
                    <span class="text-emerald-600 font-bold mt-0.5">•</span>
                    <span>${item}</span>
                  </li>
                `).join('')}
              </ul>
            ` : `
              <p class="text-xs text-slate-400 italic">No specific preference alignments were noted.</p>
            `}
          </div>

          <!-- Card 2: Potential Conflicts -->
          <div class="bg-white p-6 rounded-3xl border border-amber-200 bg-amber-50/20 shadow-xs space-y-4">
            <div class="flex items-center gap-2.5">
              <span class="p-2 rounded-xl bg-amber-100 text-amber-700">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>
              </span>
              <h4 class="font-bold text-base text-slate-900">Potential Lifestyle Conflicts</h4>
            </div>
            ${res.potential_conflicts?.length ? `
              <ul class="space-y-2.5 text-xs text-slate-700">
                ${res.potential_conflicts.map(item => `
                  <li class="flex items-start gap-2">
                    <span class="text-amber-600 font-bold mt-0.5">•</span>
                    <span>${item}</span>
                  </li>
                `).join('')}
              </ul>
            ` : `
              <p class="text-xs text-emerald-600 italic font-medium">No major lifestyle conflicts detected.</p>
            `}
          </div>

          <!-- Card 3: Differences to Discuss -->
          <div class="bg-white p-6 rounded-3xl border border-sky-200 bg-sky-50/20 shadow-xs space-y-4">
            <div class="flex items-center gap-2.5">
              <span class="p-2 rounded-xl bg-sky-100 text-sky-700">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"/></svg>
              </span>
              <h4 class="font-bold text-base text-slate-900">Differences to Discuss Together</h4>
            </div>
            ${res.differences_to_discuss?.length ? `
              <ul class="space-y-2.5 text-xs text-slate-700">
                ${res.differences_to_discuss.map(item => `
                  <li class="flex items-start gap-2">
                    <span class="text-sky-600 font-bold mt-0.5">•</span>
                    <span>${item}</span>
                  </li>
                `).join('')}
              </ul>
            ` : `
              <p class="text-xs text-slate-400 italic">No significant discussion topics identified.</p>
            `}
          </div>

          <!-- Card 4: Practical Recommendations -->
          <div class="bg-white p-6 rounded-3xl border border-brand-200 bg-brand-50/20 shadow-xs space-y-4">
            <div class="flex items-center gap-2.5">
              <span class="p-2 rounded-xl bg-brand-100 text-brand-700">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"/></svg>
              </span>
              <h4 class="font-bold text-base text-slate-900">Practical Living Recommendations</h4>
            </div>
            ${res.recommendations?.length ? `
              <ul class="space-y-2.5 text-xs text-slate-700">
                ${res.recommendations.map(item => `
                  <li class="flex items-start gap-2">
                    <span class="text-brand-700 font-bold mt-0.5">•</span>
                    <span>${item}</span>
                  </li>
                `).join('')}
              </ul>
            ` : `
              <p class="text-xs text-slate-400 italic">No specific recommendations provided.</p>
            `}
          </div>
        </div>

        <!-- Ethical & Scientific Disclaimer -->
        <div class="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-[11px] text-slate-500 space-y-1">
          <p class="font-bold text-slate-800">Ethical & Non-Scientific Transparency Notice</p>
          <p>${res.disclaimer || 'This compatibility assessment is an illustrative AI estimate based solely on voluntarily provided preferences. It is not a scientific or psychological measurement.'}</p>
        </div>
      </div>
    `;
  }
}

