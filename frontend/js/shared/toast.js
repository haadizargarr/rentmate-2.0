/**
 * Toast Notification System for RentMate UI (Phase 15.5 Redesign).
 * Crisp, clean, accessible SaaS feedback toasts.
 */

export class Toast {
  static container = null;

  static init() {
    if (typeof document === 'undefined') return;
    if (!this.container) {
      this.container = document.createElement('div');
      this.container.id = 'toast-container';
      this.container.className = 'fixed top-4 right-4 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none';
      document.body.appendChild(this.container);
    }
  }

  static show(message, type = 'info', duration = 4000) {
    if (typeof document === 'undefined') return;
    this.init();

    const toast = document.createElement('div');
    toast.className = `toast-slide-in pointer-events-auto flex items-start gap-3 p-4 rounded-xl shadow-lg bg-white border border-slate-200 text-sm font-medium ${this.getTypeStyles(type)}`;

    const icon = this.getIcon(type);
    toast.innerHTML = `
      <div class="flex-shrink-0 mt-0.5">${icon}</div>
      <div class="flex-1 text-slate-800 leading-snug">${message}</div>
      <button class="flex-shrink-0 text-slate-400 hover:text-slate-600 p-0.5 rounded transition-colors" onclick="this.parentElement.remove()" title="Dismiss">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
      </button>
    `;

    this.container.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(100%)';
      toast.style.transition = 'all 0.25s ease-out';
      setTimeout(() => toast.remove(), 260);
    }, duration);
  }

  static success(message) {
    this.show(message, 'success');
  }

  static error(message) {
    this.show(message, 'error', 5000);
  }

  static info(message) {
    this.show(message, 'info');
  }

  static warning(message) {
    this.show(message, 'warning');
  }

  static getTypeStyles(type) {
    switch (type) {
      case 'success':
        return 'border-l-4 border-l-emerald-600 bg-emerald-50/40 text-emerald-950 shadow-emerald-900/5';
      case 'error':
        return 'border-l-4 border-l-rose-600 bg-rose-50/40 text-rose-950 shadow-rose-900/5';
      case 'warning':
        return 'border-l-4 border-l-amber-500 bg-amber-50/40 text-amber-950 shadow-amber-900/5';
      default:
        return 'border-l-4 border-l-sky-600 bg-sky-50/40 text-sky-950 shadow-sky-900/5';
    }
  }

  static getIcon(type) {
    switch (type) {
      case 'success':
        return '<svg class="w-5 h-5 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>';
      case 'error':
        return '<svg class="w-5 h-5 text-rose-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>';
      case 'warning':
        return '<svg class="w-5 h-5 text-amber-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>';
      default:
        return '<svg class="w-5 h-5 text-sky-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>';
    }
  }
}
