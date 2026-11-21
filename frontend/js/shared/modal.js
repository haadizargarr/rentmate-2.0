/**
 * Reusable Modal & Dialog Component for RentMate UI (Phase 15.5 Redesign).
 * Modern, accessible, bright commercial modal dialogs.
 */

import { Toast } from './toast.js';

export class Modal {
  static container = null;

  static init() {
    if (!this.container) {
      this.container = document.createElement('div');
      this.container.id = 'modal-container';
      this.container.className = 'fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm hidden';
      document.body.appendChild(this.container);

      // Close modal on Esc key
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') this.close();
      });
    }
  }

  static show(options) {
    return this.open({
      ...options,
      content: options.content || options.body || '',
    });
  }

  static open({ title, content, onConfirm = null, confirmText = 'Save', cancelText = 'Cancel', isDestructive = false, maxWidth = 'max-w-lg' }) {
    this.init();

    this.container.innerHTML = `
      <div class="bg-white w-full ${maxWidth} rounded-2xl shadow-2xl border border-slate-200 overflow-hidden animate-fade-in text-slate-900" onclick="event.stopPropagation()">
        <!-- Header -->
        <div class="flex items-center justify-between px-6 py-4 border-b border-slate-200 bg-slate-50/70">
          <h3 class="text-base font-bold text-slate-900">${title}</h3>
          <button id="modal-close-btn" class="text-slate-400 hover:text-slate-700 transition-colors p-1.5 rounded-lg hover:bg-slate-100" title="Close">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>

        <!-- Body -->
        <div class="p-6 text-slate-700 max-h-[76vh] overflow-y-auto" id="modal-body-content">
          ${typeof content === 'string' ? content : ''}
        </div>

        <!-- Footer -->
        <div class="flex items-center justify-end gap-3 px-6 py-3.5 border-t border-slate-200 bg-slate-50/60">
          <button id="modal-cancel-btn" class="px-4 py-2 text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 rounded-xl border border-slate-300 shadow-sm transition-colors">
            ${cancelText}
          </button>
          ${
            onConfirm
              ? `<button id="modal-confirm-btn" class="px-4 py-2 text-xs font-semibold text-white ${
                  isDestructive
                    ? 'bg-rose-600 hover:bg-rose-700 shadow-sm shadow-rose-600/30'
                    : 'bg-emerald-600 hover:bg-emerald-700 shadow-sm shadow-emerald-600/30'
                } rounded-xl transition-all flex items-center gap-2">
                  <span>${confirmText}</span>
                  <span id="modal-spinner" class="hidden"><svg class="animate-spin w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
                </button>`
              : ''
          }
        </div>
      </div>
    `;

    if (typeof content !== 'string') {
      const bodyNode = this.container.querySelector('#modal-body-content');
      bodyNode.appendChild(content);
    }

    this.container.classList.remove('hidden');

    // Focus first input if available
    const firstInput = this.container.querySelector('input, select, textarea');
    if (firstInput) {
      setTimeout(() => firstInput.focus(), 50);
    }

    // Event listeners
    this.container.querySelector('#modal-close-btn').onclick = () => this.close();
    this.container.querySelector('#modal-cancel-btn').onclick = () => this.close();
    this.container.onclick = (e) => {
      if (e.target === this.container) this.close();
    };

    if (onConfirm) {
      const confirmBtn = this.container.querySelector('#modal-confirm-btn');
      const spinner = this.container.querySelector('#modal-spinner');

      confirmBtn.onclick = async () => {
        // Validate form inside modal if present
        const form = this.container.querySelector('form');
        if (form && !form.checkValidity()) {
          form.reportValidity();
          return;
        }

        confirmBtn.disabled = true;
        if (spinner) spinner.classList.remove('hidden');
        try {
          await onConfirm();
          this.close();
        } catch (err) {
          console.error('Modal action failed:', err);
          Toast.error(err.message || 'Operation failed.');
        } finally {
          confirmBtn.disabled = false;
          if (spinner) spinner.classList.add('hidden');
        }
      };
    }
  }

  static close() {
    if (this.container) {
      this.container.classList.add('hidden');
      this.container.innerHTML = '';
    }
  }

  static confirm({
    title = 'Confirm Action',
    message = 'Are you sure you want to proceed?',
    content = null,
    onConfirm = null,
    confirmText = 'Confirm',
    cancelText = 'Cancel',
    isDestructive = false,
    maxWidth = 'max-w-md',
  }) {
    const dialogContent = content || `
      <div class="flex items-start gap-4">
        <div class="w-10 h-10 rounded-full ${
          isDestructive ? 'bg-rose-100 text-rose-600' : 'bg-amber-100 text-amber-600'
        } flex items-center justify-center shrink-0">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/>
          </svg>
        </div>
        <div class="space-y-1">
          <p class="text-sm text-slate-600 leading-relaxed">${typeof message === 'string' ? message : ''}</p>
        </div>
      </div>
    `;

    return this.open({
      title,
      content: dialogContent,
      onConfirm,
      confirmText,
      cancelText,
      isDestructive,
      maxWidth,
    });
  }
}
