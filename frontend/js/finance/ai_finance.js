/**
 * RentMate AI Rental & Expense Assistant UI Module.
 *
 * Provides:
 * 1. Conversational natural-language Q&A interface for rental finances.
 * 2. Real-time authoritative financial figures snapshot (rent, overdue, deposits, splits).
 * 3. Spending category breakdown visualizations.
 * 4. Suggested one-click financial questions.
 * 5. Strict transparency and non-adviser disclaimers.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';

export class AIFinanceUI {
  static chatHistory = [];
  static quickFigures = null;
  static isLoading = false;
  static isFetchingSummary = false;

  static suggestedQuestions = [
    'Summarise my rental payments.',
    'What do I currently owe?',
    'Explain my household expenses.',
    'Show my outstanding settlements.',
    'Analyse my spending this month.',
  ];

  /**
   * Pure Helper: Format currency amount safely.
   */
  static formatCurrency(val) {
    if (val === null || val === undefined || val === '') return '$0.00';
    const num = typeof val === 'number' ? val : parseFloat(val);
    if (isNaN(num)) return '$0.00';
    return `$${num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  /**
   * Pure Helper: Format net household balance status with labels and colors.
   */
  static formatBalanceStatus(balance) {
    const num = typeof balance === 'number' ? balance : parseFloat(balance || 0);
    if (isNaN(num) || Math.abs(num) < 0.005) {
      return {
        label: 'Settled up',
        amountFormatted: '$0.00',
        badgeColor: 'bg-slate-100 text-slate-700 border-slate-200',
        textColor: 'text-slate-700',
        type: 'zero',
      };
    }
    if (num > 0) {
      return {
        label: 'Roommates owe you',
        amountFormatted: `+${this.formatCurrency(num)}`,
        badgeColor: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        textColor: 'text-emerald-700',
        type: 'positive',
      };
    }
    return {
      label: 'You owe roommates',
      amountFormatted: `-${this.formatCurrency(Math.abs(num))}`,
      badgeColor: 'bg-rose-50 text-rose-700 border-rose-200',
      textColor: 'text-rose-700',
      type: 'negative',
    };
  }

  /**
   * Pure Helper: Validate user's submitted question.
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
   * Pure Helper: Render figures summary cards HTML.
   */
  static renderFiguresCard(figures) {
    if (!figures) return '';
    const balanceInfo = this.formatBalanceStatus(figures.net_household_balance);
    const overdue = parseFloat(figures.total_rent_overdue || 0);

    return `
      <div class="grid grid-cols-2 md:grid-cols-4 gap-3 p-4 bg-slate-50/80 rounded-2xl border border-slate-200/80 text-xs shadow-xs">
        <div class="p-3.5 bg-white rounded-xl border border-slate-200/90 shadow-xs">
          <p class="text-slate-500 text-[10px] uppercase font-bold tracking-wider mb-1">Rent Outstanding</p>
          <p class="text-base font-extrabold text-slate-900">${this.formatCurrency(figures.total_rent_outstanding)}</p>
          ${overdue > 0 ? `<p class="text-[11px] text-rose-600 font-semibold mt-0.5 flex items-center gap-1"><span>⚠️</span> ${this.formatCurrency(overdue)} Overdue</p>` : '<p class="text-[11px] text-emerald-600 font-medium mt-0.5">No overdue balance</p>'}
        </div>

        <div class="p-3.5 bg-white rounded-xl border border-slate-200/90 shadow-xs">
          <p class="text-slate-500 text-[10px] uppercase font-bold tracking-wider mb-1">Total Rent Paid</p>
          <p class="text-base font-extrabold text-brand-700">${this.formatCurrency(figures.total_rent_paid)}</p>
          <p class="text-[11px] text-slate-500 mt-0.5">Billed: ${this.formatCurrency(figures.total_rent_charged)}</p>
        </div>

        <div class="p-3.5 bg-white rounded-xl border border-slate-200/90 shadow-xs">
          <p class="text-slate-500 text-[10px] uppercase font-bold tracking-wider mb-1">Security Deposit</p>
          <p class="text-base font-extrabold text-amber-700">${this.formatCurrency(figures.security_deposit_held)}</p>
          <p class="text-[11px] text-slate-500 mt-0.5">Agreed: ${this.formatCurrency(figures.security_deposit_agreed)}</p>
        </div>

        <div class="p-3.5 bg-white rounded-xl border border-slate-200/90 shadow-xs">
          <p class="text-slate-500 text-[10px] uppercase font-bold tracking-wider mb-1">Household Split Net</p>
          <p class="text-base font-extrabold ${balanceInfo.textColor}">${balanceInfo.amountFormatted}</p>
          <span class="inline-block mt-1 px-2.5 py-0.5 text-[10px] font-semibold rounded-full border ${balanceInfo.badgeColor}">${balanceInfo.label}</span>
        </div>
      </div>
    `;
  }

  /**
   * Pure Helper: Render category breakdown badges/chips.
   */
  static renderBreakdownCards(breakdowns) {
    if (!breakdowns || !breakdowns.length) return '';
    return `
      <div class="mt-3 pt-3 border-t border-slate-200/80">
        <p class="text-[11px] font-bold text-slate-500 mb-2 uppercase tracking-wider">Expense Breakdown by Category</p>
        <div class="flex flex-wrap gap-2">
          ${breakdowns.map(b => `
            <div class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 flex items-center gap-2 text-xs shadow-xs">
              <span class="w-2 h-2 rounded-full bg-brand-500"></span>
              <span class="text-slate-700 font-semibold">${b.category}</span>
              <span class="text-slate-900 font-bold">${this.formatCurrency(b.total_amount)}</span>
              <span class="text-[10px] text-slate-400 font-medium">(${b.count})</span>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  /**
   * Pure Helper: Render a single message bubble.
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

    // Assistant response
    return `
      <div class="flex justify-start gap-3 animate-fade-in">
        <div class="w-8 h-8 rounded-xl bg-brand-50 text-brand-700 border border-brand-200/80 flex items-center justify-center font-extrabold text-xs flex-shrink-0 mt-1 shadow-xs">
          AI
        </div>
        <div class="max-w-3xl bg-white p-5 rounded-2xl rounded-tl-sm border border-slate-200/90 shadow-sm space-y-3 text-sm leading-relaxed text-slate-800">
          <div class="prose prose-slate text-slate-800 text-sm whitespace-pre-wrap">${this.escapeHTML(msg.content)}</div>

          ${msg.figures ? this.renderFiguresCard(msg.figures) : ''}
          ${msg.breakdowns ? this.renderBreakdownCards(msg.breakdowns) : ''}

          ${msg.limitations ? `
            <div class="p-3 bg-amber-50/80 border border-amber-200/80 rounded-xl text-xs text-amber-800 flex items-start gap-2">
              <span class="text-amber-600">ℹ️</span>
              <div>
                <span class="font-bold">Record Scope Notice:</span>
                <span>${this.escapeHTML(msg.limitations)}</span>
              </div>
            </div>
          ` : ''}

          <div class="flex items-center justify-between pt-2.5 border-t border-slate-100 text-[11px] text-slate-400">
            <span class="font-medium flex items-center gap-1.5"><span class="w-1.5 h-1.5 rounded-full bg-brand-500"></span> Authoritative RentMate Records</span>
            <span>${msg.timestamp || 'Just now'}</span>
          </div>
        </div>
      </div>
    `;
  }

  /**
   * Pure Helper: Escape HTML strings for XSS safety.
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
    container.innerHTML = `
      <div class="space-y-6 animate-fade-in max-w-5xl mx-auto">
        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200/80 pb-5">
          <div class="flex items-center gap-3.5">
            <span class="w-11 h-11 rounded-2xl bg-brand-50 text-brand-700 border border-brand-200/80 flex items-center justify-center shadow-xs">
              <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
              </svg>
            </span>
            <div>
              <div class="flex items-center gap-2.5">
                <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight font-display">AI Rental & Expense Assistant</h1>
                <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-brand-50 text-brand-700 border border-brand-200">Phase 12</span>
              </div>
              <p class="text-sm text-slate-500 font-normal">Authoritative financial Q&A grounded in your active RentMate lease, rent, and split records.</p>
            </div>
          </div>

          <div class="flex items-center gap-2 self-start md:self-auto">
            <button id="btn-refresh-finance" class="btn-secondary !text-xs !py-2 !px-3" title="Refresh authoritative figures">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
              <span>Refresh Records</span>
            </button>
            <button id="btn-clear-chat" class="btn-secondary !text-xs !py-2 !px-3 hover:!text-rose-600 hover:!border-rose-200" title="Clear conversation history">
              Clear Chat
            </button>
          </div>
        </div>

        <!-- Quick Summary Snapshot -->
        <div id="finance-snapshot-container">
          <div class="p-6 text-center text-xs text-slate-400 bg-white rounded-2xl border border-slate-200/80 shadow-xs">
            <svg class="animate-spin w-5 h-5 mx-auto mb-2 text-brand-600" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg>
            Loading financial summary...
          </div>
        </div>

        <!-- Conversational Stream Area -->
        <div class="bg-white rounded-2xl border border-slate-200/90 flex flex-col h-[520px] shadow-sm overflow-hidden">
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
            <form id="finance-chat-form" class="flex items-center gap-3">
              <input
                id="input-finance-question"
                type="text"
                autocomplete="off"
                placeholder="Ask about rent payments, overdue charges, security deposits, or shared splits..."
                class="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 transition-all"
              />
              <button
                id="btn-submit-finance-question"
                type="submit"
                class="px-5 py-3 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold transition-all shadow-sm flex items-center gap-2 flex-shrink-0 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span>Ask AI</span>
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
              </button>
            </form>
          </div>
        </div>

        <!-- Regulatory & Transparency Disclaimer -->
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80 text-[11px] text-slate-600 flex items-start gap-3">
          <span class="text-brand-600 font-bold mt-0.5">ℹ️</span>
          <div>
            <span class="font-bold text-slate-800">Platform Transparency Notice:</span>
            <span>The AI Rental & Expense Assistant provides conversational explanations derived strictly from existing RentMate platform records. Calculations use decimal-precise arithmetic. This service does not provide certified financial, legal, tax, or investment advice.</span>
          </div>
        </div>
      </div>
    `;

    // Wire Event Listeners
    this.wireEvents(container);

    // Initial Load of authoritative summary and stream
    await this.loadQuickSummary();
    this.updateChatStream();
  }

  /**
   * Wire DOM event handlers.
   */
  static wireEvents(container) {
    const form = container.querySelector('#finance-chat-form');
    const input = container.querySelector('#input-finance-question');
    const btnRefresh = container.querySelector('#btn-refresh-finance');
    const btnClear = container.querySelector('#btn-clear-chat');

    form?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const question = input.value;
      if (!question) return;
      await this.handleQuestionSubmit(question);
      input.value = '';
    });

    btnRefresh?.addEventListener('click', async () => {
      await this.loadQuickSummary(true);
      Toast.show('Authoritative financial records refreshed.', 'success');
    });

    btnClear?.addEventListener('click', () => {
      this.chatHistory = [];
      this.updateChatStream();
      Toast.show('Chat conversation cleared.', 'info');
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
   * Load authoritative summary from backend.
   */
  static async loadQuickSummary(force = false) {
    if (this.quickFigures && !force) {
      this.renderSnapshot();
      return;
    }
    const container = document.querySelector('#finance-snapshot-container');
    try {
      this.isFetchingSummary = true;
      const figures = await APIClient.get('/ai/finance/summary');
      this.quickFigures = figures;
      this.renderSnapshot();
    } catch (err) {
      if (container) {
        container.innerHTML = `
          <div class="p-4 bg-rose-500/10 border border-rose-500/20 rounded-2xl text-xs text-rose-400">
            Failed to load financial records: ${this.escapeHTML(err.message)}
          </div>
        `;
      }
    } finally {
      this.isFetchingSummary = false;
    }
  }

  /**
   * Render the snapshot figures into the DOM container.
   */
  static renderSnapshot() {
    const container = document.querySelector('#finance-snapshot-container');
    if (!container || !this.quickFigures) return;
    container.innerHTML = this.renderFiguresCard(this.quickFigures);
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
      const res = await APIClient.post('/ai/finance/ask', { question });

      this.chatHistory.push({
        role: 'assistant',
        content: res.explanation,
        figures: res.financial_figures,
        breakdowns: res.category_breakdowns,
        limitations: res.limitations_or_missing_info,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      });

      // Update cached figures with latest figures returned from answer
      if (res.financial_figures) {
        this.quickFigures = res.financial_figures;
        this.renderSnapshot();
      }
    } catch (err) {
      const errorMsg = err.message || 'Unable to analyze financial question.';
      this.chatHistory.push({
        role: 'assistant',
        content: `⚠️ Error: ${errorMsg}\n\nPlease verify that AI features are enabled and your rental account is in good standing.`,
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
            <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
          </div>
          <p class="text-slate-800 font-bold text-sm">Welcome to your AI Rental & Expense Assistant</p>
          <p class="text-xs max-w-md text-slate-500">Ask questions about your rental balances, upcoming due dates, security deposits, or shared roommate split balances.</p>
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
            <span>Analyzing authorized financial records with AI...</span>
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
    const input = document.querySelector('#input-finance-question');
    const btn = document.querySelector('#btn-submit-finance-question');
    if (input) input.disabled = disabled;
    if (btn) btn.disabled = disabled;
  }
}

