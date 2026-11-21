/**
 * RentMate AI Rental Support Assistant UI Module.
 *
 * Provides:
 * 1. Conversational product guidance, navigation instructions, and workflow help.
 * 2. Role-aware troubleshooting grounded strictly in RentMate features and permissions.
 * 3. Step-by-step sequential workflow walkthroughs.
 * 4. Relevant and related feature cross-linking.
 * 5. Suggested one-click support prompts and non-administrative disclaimers.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';
import { AuthManager } from '../auth/auth.js';

export class AISupportUI {
  static chatHistory = [];
  static isLoading = false;

  static suggestedQuestions = [
    'How do I add a new property?',
    'How do I register a tenant?',
    'How do rent payments work?',
    'How do I manage roommates?',
    'How do I split shared expenses?',
    'What can the AI assistants help me with?',
  ];

  /**
   * Pure Helper: Validate user's submitted support question.
   */
  static validateQuestion(question) {
    if (!question || typeof question !== 'string') {
      return { valid: false, error: 'Question cannot be empty.' };
    }
    const trimmed = question.trim();
    if (trimmed.length < 3) {
      return { valid: false, error: 'Please enter a question with at least 3 characters.' };
    }
    if (trimmed.length > 1000) {
      return { valid: false, error: 'Question cannot exceed 1,000 characters.' };
    }
    return { valid: true, value: trimmed };
  }

  /**
   * Pure Helper: Format technical role string into human-friendly label.
   */
  static formatRoleLabel(role) {
    if (!role) return 'Standard User';
    const clean = String(role).toLowerCase().replace(/_/g, ' ');
    return clean.replace(/\b\w/g, c => c.toUpperCase());
  }

  /**
   * Pure Helper: Render ordered numbered steps card.
   */
  static renderStepsCard(steps) {
    if (!steps || !Array.isArray(steps) || !steps.length) return '';
    return `
      <div class="mt-3 p-4 bg-slate-50 rounded-xl border border-slate-200/80 text-xs">
        <p class="font-bold text-slate-800 uppercase tracking-wider mb-2.5 flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-brand-500"></span>
          <span>Suggested Action Steps</span>
        </p>
        <ol class="space-y-2 text-slate-700">
          ${steps.map((step, idx) => `
            <li class="flex items-start gap-2.5">
              <span class="w-5 h-5 rounded-full bg-brand-50 text-brand-700 font-bold flex items-center justify-center flex-shrink-0 text-[11px] border border-brand-200">
                ${idx + 1}
              </span>
              <span class="pt-0.5 leading-relaxed">${this.escapeHTML(step.replace(/^\d+\.\s*/, ''))}</span>
            </li>
          `).join('')}
        </ol>
      </div>
    `;
  }

  /**
   * Pure Helper: Render feature tags and badges.
   */
  static renderFeatureBadges(relevantFeature, relatedFeatures) {
    if (!relevantFeature && (!relatedFeatures || !relatedFeatures.length)) return '';
    return `
      <div class="mt-3 flex flex-wrap items-center gap-1.5 pt-2 border-t border-slate-100 text-[11px]">
        ${relevantFeature ? `
          <span class="px-2.5 py-1 rounded-lg bg-brand-50 text-brand-700 border border-brand-200 font-semibold flex items-center gap-1.5 shadow-xs">
            <span>📌</span>
            <span>${this.escapeHTML(relevantFeature)}</span>
          </span>
        ` : ''}
        ${Array.isArray(relatedFeatures) ? relatedFeatures.map(f => `
          <span class="px-2 py-0.5 rounded-lg bg-slate-100 text-slate-600 border border-slate-200 font-medium">
            ${this.escapeHTML(f)}
          </span>
        `).join('') : ''}
      </div>
    `;
  }

  /**
   * Pure Helper: Render single message bubble.
   */
  static renderMessageBubble(msg) {
    if (msg.role === 'user') {
      return `
        <div class="flex justify-end gap-3 animate-fade-in">
          <div class="max-w-2xl bg-brand-600 text-white p-4 rounded-2xl rounded-tr-sm shadow-sm text-sm leading-relaxed">
            <p class="font-medium">${this.escapeHTML(msg.content)}</p>
            <span class="block text-[10px] text-emerald-100 mt-1 text-right font-medium">${msg.timestamp || 'Just now'}</span>
          </div>
        </div>
      `;
    }

    // Assistant message bubble
    return `
      <div class="flex justify-start gap-3 animate-fade-in">
        <div class="w-8 h-8 rounded-xl bg-brand-50 text-brand-700 border border-brand-200 flex items-center justify-center font-extrabold text-xs flex-shrink-0 mt-1 shadow-xs">
          AI
        </div>
        <div class="max-w-3xl bg-white p-5 rounded-2xl rounded-tl-sm border border-slate-200/90 shadow-sm space-y-3 text-sm leading-relaxed text-slate-800">
          <div class="prose prose-slate text-slate-800 text-sm whitespace-pre-wrap">${this.escapeHTML(msg.content)}</div>

          ${msg.suggested_steps ? this.renderStepsCard(msg.suggested_steps) : ''}
          ${this.renderFeatureBadges(msg.relevant_feature, msg.related_features)}

          ${msg.limitations ? `
            <div class="p-3 bg-amber-50/80 border border-amber-200/80 rounded-xl text-xs text-amber-800 flex items-start gap-2">
              <span class="text-base">⚠️</span>
              <div>
                <span class="font-bold">Role Limitation Notice:</span>
                <span>${this.escapeHTML(msg.limitations)}</span>
              </div>
            </div>
          ` : ''}

          ${msg.clarification_needed ? `
            <div class="p-3 bg-brand-50/60 border border-brand-200/80 rounded-xl text-xs text-brand-900 flex items-start gap-2">
              <span class="text-base text-brand-600">❓</span>
              <div>
                <span class="font-bold">Clarification Needed:</span>
                <span>${this.escapeHTML(msg.clarification_needed)}</span>
              </div>
            </div>
          ` : ''}

          <div class="flex items-center justify-between pt-2 border-t border-slate-100 text-[11px] text-slate-400">
            <span class="font-medium flex items-center gap-1.5"><span class="w-1.5 h-1.5 rounded-full bg-brand-500"></span> RentMate Product Guide</span>
            <span>${msg.timestamp || 'Just now'}</span>
          </div>
        </div>
      </div>
    `;
  }

  /**
   * Pure Helper: Escape HTML strings for XSS security.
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
  static async renderDashboard(container) {
    const user = AuthManager.getUser();
    const roleLabel = this.formatRoleLabel(user?.role || 'tenant');

    container.innerHTML = `
      <div class="space-y-6 animate-fade-in max-w-5xl mx-auto">
        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200/80 pb-5">
          <div class="flex items-center gap-3.5">
            <span class="w-11 h-11 rounded-2xl bg-brand-50 text-brand-700 border border-brand-200/80 flex items-center justify-center shadow-xs">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18.364 5.636l-3.536 3.536m0 5.656l3.536 3.536M9.172 9.172L5.636 5.636m3.536 9.192l-3.536 3.536M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-5 0a4 4 0 11-8 0 4 4 0 018 0z"/>
              </svg>
            </span>
            <div>
              <div class="flex items-center gap-2.5">
                <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">AI Rental Support</h1>
                <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-brand-50 text-brand-700 border border-brand-200">Phase 12</span>
              </div>
              <p class="text-sm text-slate-500 font-normal">Intelligent in-app product guide, workflow instructions, and role-aware troubleshooting.</p>
            </div>
          </div>

          <!-- Role Badge & Clear Controls -->
          <div class="flex items-center gap-3 self-start md:self-auto">
            <span class="px-3 py-1.5 rounded-xl bg-white border border-slate-200 shadow-xs text-xs text-slate-700 flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-brand-500"></span>
              <span class="text-slate-400 font-medium">Role:</span>
              <span class="font-bold text-slate-900">${this.escapeHTML(roleLabel)}</span>
            </span>
            <button id="btn-clear-support-chat" class="btn-secondary !text-xs !py-1.5 !px-3 hover:!text-rose-600 hover:!border-rose-200" title="Clear conversation history">
              Clear Chat
            </button>
          </div>
        </div>

        <!-- Conversational Stream Area -->
        <div class="bg-white rounded-2xl border border-slate-200/90 flex flex-col h-[560px] shadow-sm overflow-hidden">
          <!-- Messages Scrollable Body -->
          <div id="chat-messages-container" class="flex-1 p-6 overflow-y-auto space-y-4 scroll-smooth">
            <!-- Rendered by updateChatStream() -->
          </div>

          <!-- Suggested Questions Bar -->
          <div class="p-3 bg-slate-50/80 border-t border-slate-200/80 flex items-center gap-2 overflow-x-auto text-xs no-scrollbar">
            <span class="text-slate-500 text-[11px] font-bold uppercase tracking-wider flex-shrink-0">Suggestions:</span>
            ${this.suggestedQuestions.map(q => `
              <button class="btn-suggested-question flex-shrink-0 px-3 py-1.5 rounded-full bg-white border border-slate-200 text-slate-700 hover:text-brand-700 hover:border-brand-300 hover:bg-brand-50/50 shadow-xs transition-all font-medium text-xs" data-question="${this.escapeHTML(q)}">
                ${this.escapeHTML(q)}
              </button>
            `).join('')}
          </div>

          <!-- User Input Box -->
          <div class="p-4 bg-white border-t border-slate-200/80">
            <form id="support-chat-form" class="flex items-center gap-3">
              <input
                id="input-support-question"
                type="text"
                autocomplete="off"
                placeholder="Ask how to add properties, record payments, manage roommates, split expenses, or troubleshoot..."
                class="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-all"
              />
              <button
                id="btn-submit-support-question"
                type="submit"
                class="px-5 py-3 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold transition-all shadow-sm flex items-center gap-2 flex-shrink-0 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span>Ask Support</span>
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
              </button>
            </form>
          </div>
        </div>

        <!-- Informational Notice -->
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80 text-[11px] text-slate-600 flex items-start gap-3">
          <span class="text-brand-600 font-bold mt-0.5">ℹ️</span>
          <div>
            <span class="font-bold text-slate-800">Support Assistant Notice:</span>
            <span>The AI Rental Support Assistant provides step-by-step product guidance and troubleshooting instructions grounded in RentMate platform capabilities. It operates in read-only mode and does not alter account, financial, or tenancy records on your behalf.</span>
          </div>
        </div>
      </div>
    `;

    // Wire Events
    this.wireEvents(container);

    // Initial render of chat stream
    this.updateChatStream();
  }

  /**
   * Wire DOM Event Listeners.
   */
  static wireEvents(container) {
    const form = container.querySelector('#support-chat-form');
    const input = container.querySelector('#input-support-question');
    const btnClear = container.querySelector('#btn-clear-support-chat');

    form?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const question = input.value;
      if (!question) return;
      await this.handleQuestionSubmit(question);
      input.value = '';
    });

    btnClear?.addEventListener('click', () => {
      this.chatHistory = [];
      this.updateChatStream();
      Toast.show('Support chat conversation cleared.', 'info');
    });

    container.querySelectorAll('.btn-suggested-question').forEach(btn => {
      btn.addEventListener('click', async (e) => {
        const q = e.currentTarget.dataset.question;
        if (q) {
          await this.handleQuestionSubmit(q);
        }
      });
    });
  }

  /**
   * Handle user submitting a question.
   */
  static async handleQuestionSubmit(rawQuestion) {
    const validation = this.validateQuestion(rawQuestion);
    if (!validation.valid) {
      Toast.show(validation.error, 'error');
      return;
    }
    const question = validation.value;

    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    // Append user message to stream
    this.chatHistory.push({
      role: 'user',
      content: question,
      timestamp: timeStr,
    });
    this.updateChatStream();

    // Set loading state
    this.isLoading = true;
    this.setControlsDisabled(true);

    try {
      const res = await APIClient.post('/ai/support/ask', { question });

      this.chatHistory.push({
        role: 'assistant',
        content: res.answer,
        relevant_feature: res.relevant_feature,
        suggested_steps: res.suggested_steps,
        related_features: res.related_features,
        clarification_needed: res.clarification_needed,
        limitations: res.limitations,
        user_role: res.user_role,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      });
    } catch (err) {
      const errorMsg = err.message || 'Unable to retrieve support guidance.';
      this.chatHistory.push({
        role: 'assistant',
        content: `⚠️ Error: ${errorMsg}\n\nPlease check that AI features are enabled and your network connection is active.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      });
      Toast.show(errorMsg, 'error');
    } finally {
      this.isLoading = false;
      this.setControlsDisabled(false);
      this.updateChatStream();
    }
  }

  /**
   * Update chat stream DOM.
   */
  static updateChatStream() {
    const container = document.querySelector('#chat-messages-container');
    if (!container) return;

    if (!this.chatHistory.length) {
      container.innerHTML = `
        <div class="h-full flex flex-col items-center justify-center text-center p-8 space-y-3 text-slate-500">
          <div class="w-12 h-12 rounded-2xl bg-brand-50 text-brand-700 border border-brand-200/80 flex items-center justify-center shadow-xs">
            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18.364 5.636l-3.536 3.536m0 5.656l3.536 3.536M9.172 9.172L5.636 5.636m3.536 9.192l-3.536 3.536M21 12a9 9 0 11-18 0 9 9 0 0118 0zm-5 0a4 4 0 11-8 0 4 4 0 018 0z"/></svg>
          </div>
          <p class="text-slate-800 font-bold text-sm">Welcome to RentMate AI Rental Support</p>
          <p class="text-xs max-w-md text-slate-500">Ask questions about how to use any platform module, manage properties and leases, record payments, split expenses, or troubleshoot common issues.</p>
        </div>
      `;
      return;
    }

    let html = this.chatHistory.map(msg => this.renderMessageBubble(msg)).join('');

    if (this.isLoading) {
      html += `
        <div class="flex justify-start gap-3 animate-fade-in">
          <div class="w-8 h-8 rounded-xl bg-brand-50 text-brand-700 border border-brand-200 flex items-center justify-center font-extrabold text-xs flex-shrink-0">
            AI
          </div>
          <div class="bg-white p-4 rounded-2xl rounded-tl-sm border border-slate-200 text-xs text-slate-600 flex items-center gap-3 shadow-xs">
            <svg class="animate-spin w-4 h-4 text-brand-600" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            <span>Retrieving RentMate product guidance...</span>
          </div>
        </div>
      `;
    }

    container.innerHTML = html;
    container.scrollTop = container.scrollHeight;
  }

  /**
   * Enable/disable input and submit controls during async request.
   */
  static setControlsDisabled(disabled) {
    const input = document.querySelector('#input-support-question');
    const btn = document.querySelector('#btn-submit-support-question');
    if (input) input.disabled = disabled;
    if (btn) btn.disabled = disabled;
  }
}

