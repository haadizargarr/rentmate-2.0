/**
 * RentMate Main Frontend Application Initializer.
 */

import { AuthManager } from './auth/auth.js';
import { DashboardUI } from './dashboard/dashboard.js';
import { Toast } from './shared/toast.js';

class App {
  static rootElement = null;
  static currentAuthMode = 'login'; // 'login' | 'register' | 'forgot_password' | 'reset_password'

  static async init() {
    this.rootElement = document.querySelector('#app');

    // Attach global listeners
    window.addEventListener('auth:unauthorized', () => {
      AuthManager.clearSession();
      Toast.error('Session expired. Please log in again.');
      this.renderAuthView('login');
    });

    window.addEventListener('auth:change', (e) => {
      if (e.detail && e.detail.authenticated) {
        try {
          DashboardUI.init(this.rootElement);
        } catch (err) {
          console.error('Failed to initialize dashboard on auth change:', err);
          Toast.error(`Dashboard failed to load: ${err.message}`);
        }
      } else {
        this.renderAuthView('login');
      }
    });

    window.addEventListener('hashchange', () => {
      if (!AuthManager.isAuthenticated()) {
        this.handleRoute();
      }
    });

    // Check existing session
    try {
      const user = await AuthManager.init();
      if (user) {
        try {
          DashboardUI.init(this.rootElement);
        } catch (dashErr) {
          console.error('Failed to initialize dashboard on existing session:', dashErr);
          Toast.error(`Dashboard failed to load: ${dashErr.message}`);
          AuthManager.clearSession();
          this.renderAuthView('login');
        }
      } else {
        if (!this.handleRoute()) {
          this.renderAuthView('login');
        }
      }
    } catch (err) {
      console.error('Failed to restore session:', err);
      AuthManager.clearSession();
      if (!this.handleRoute()) {
        this.renderAuthView('login');
      }
    }
  }

  static handleRoute() {
    const hash = window.location.hash || '';
    if (hash.startsWith('#reset-password')) {
      const queryIndex = hash.indexOf('?');
      const params = new URLSearchParams(queryIndex >= 0 ? hash.substring(queryIndex) : '');
      const token = params.get('token') || '';
      this.renderAuthView('reset_password', { token });
      return true;
    } else if (hash.startsWith('#accept-invite')) {
      const queryIndex = hash.indexOf('?');
      const params = new URLSearchParams(queryIndex >= 0 ? hash.substring(queryIndex) : '');
      const token = params.get('token') || '';
      this.renderAuthView('accept_invite', { token });
      return true;
    } else if (hash === '#forgot-password') {
      this.renderAuthView('forgot_password');
      return true;
    }
    return false;
  }

  static renderAuthView(mode = 'login', params = {}) {
    // Backwards compatibility for boolean isRegister argument
    if (typeof mode === 'boolean') {
      mode = mode ? 'register' : 'login';
    }
    this.currentAuthMode = mode;

    let formHtml = '';
    if (mode === 'register') {
      formHtml = this.renderRegisterForm();
    } else if (mode === 'forgot_password') {
      formHtml = this.renderForgotPasswordForm();
    } else if (mode === 'reset_password') {
      formHtml = this.renderResetPasswordForm(params.token || '');
    } else if (mode === 'accept_invite') {
      formHtml = this.renderAcceptInviteForm(params.token || '');
    } else {
      formHtml = this.renderLoginForm();
    }

    this.rootElement.innerHTML = `
      <div class="min-h-screen flex items-center justify-center p-4 sm:p-6 bg-slate-50 bg-[radial-gradient(ellipse_80%_60%_at_50%_-10%,rgba(16,185,129,0.08),rgba(255,255,255,0))]">
        <div class="w-full max-w-md space-y-6">
          <!-- Logo Header -->
          <div class="text-center space-y-2">
            <div class="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-gradient-to-br from-emerald-500 to-emerald-700 text-white shadow-lg shadow-emerald-600/20 mb-1">
              <svg class="w-7 h-7 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
            </div>
            <h1 class="text-2xl font-extrabold text-slate-900 tracking-tight">RentMate</h1>
            <p class="text-xs font-medium text-slate-500">Commercial Rental & Roommate Management</p>
          </div>

          <!-- Auth Card -->
          <div class="bg-white p-7 sm:p-8 rounded-2xl shadow-xl shadow-slate-900/5 border border-slate-200 animate-fade-in text-slate-900" id="auth-card-body">
            ${formHtml}
          </div>

          <div class="text-center">
            <p class="text-[11px] text-slate-400">Secure, encrypted property management system</p>
          </div>
        </div>
      </div>
    `;

    this.bindAuthEvents(params);
  }

  static renderLoginForm() {
    return `
      <form id="form-login" class="space-y-4" autocomplete="on">
        <div>
          <label for="input-login-email" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Email Address</label>
          <input type="email" id="input-login-email" name="email" required autocomplete="email" placeholder="you@example.com"
            class="w-full px-4 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <div>
          <div class="flex items-center justify-between mb-1.5">
            <label for="input-login-password" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider">Password</label>
            <button type="button" id="btn-forgot-password" class="text-xs text-emerald-600 hover:text-emerald-700 font-semibold focus:outline-none focus:underline transition-colors">
              Forgot password?
            </button>
          </div>
          <div class="relative">
            <input type="password" id="input-login-password" name="password" required autocomplete="current-password" placeholder="Enter your password"
              class="w-full pl-4 pr-11 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
            <button type="button" id="btn-toggle-login-password" aria-label="Show password"
              class="group absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 transition-colors">
            </button>
          </div>
        </div>

        <button type="submit" id="btn-submit-auth" class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2 mt-2">
          <span>Sign In to Workspace</span>
          <span id="auth-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
        </button>

        <div class="text-center pt-3 border-t border-slate-100 space-y-1.5">
          <p class="text-xs text-slate-600">
            Don't have an account?
            <button type="button" id="btn-toggle-auth" class="text-emerald-600 font-semibold hover:underline ml-1">Create Account</button>
          </p>
          <p class="text-xs text-slate-500">
            Invited by a property manager?
            <button type="button" id="btn-open-invite" class="text-emerald-700 font-semibold hover:underline ml-1">Accept Invitation</button>
          </p>
        </div>
      </form>
    `;
  }

  static renderRegisterForm() {
    return `
      <form id="form-register" class="space-y-3.5" autocomplete="on">
        <div>
          <label for="input-register-name" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Full Name</label>
          <input type="text" id="input-register-name" name="full_name" required autocomplete="name" placeholder="John Doe"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <div>
          <label for="input-register-email" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Email Address</label>
          <input type="email" id="input-register-email" name="email" required autocomplete="email" placeholder="john@example.com"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <div>
          <label for="input-register-password" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Password</label>
          <div class="relative">
            <input type="password" id="input-register-password" name="password" required autocomplete="new-password" placeholder="Minimum 8 characters (A-Z, a-z, 0-9)"
              class="w-full pl-3.5 pr-11 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
            <button type="button" id="btn-toggle-register-password" aria-label="Show password"
              class="group absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 transition-colors">
            </button>
          </div>
        </div>

        <div>
          <label for="input-register-phone" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Phone (Optional)</label>
          <input type="tel" id="input-register-phone" name="phone" autocomplete="tel" placeholder="+91-9876543210"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <div>
          <label for="input-register-workspace" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Organization / Portfolio Name (Optional)</label>
          <input type="text" id="input-register-workspace" name="workspace_name" autocomplete="organization" placeholder="e.g. Acme Properties"
            class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <button type="submit" id="btn-submit-auth" class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2 mt-2">
          <span>Create Account</span>
          <span id="auth-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
        </button>

        <div class="text-center pt-3 border-t border-slate-100">
          <p class="text-xs text-slate-600">
            Already have an account?
            <button type="button" id="btn-toggle-auth" class="text-emerald-600 font-semibold hover:underline ml-1">Sign In</button>
          </p>
        </div>
      </form>
    `;
  }

  static renderForgotPasswordForm() {
    return `
      <form id="form-forgot-password" class="space-y-4" autocomplete="on">
        <div>
          <h2 class="text-base font-bold text-slate-900 mb-1">Reset Password</h2>
          <p class="text-xs text-slate-500">Enter your email address and we will send you secure recovery instructions.</p>
        </div>

        <div>
          <label for="input-forgot-email" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Email Address</label>
          <input type="email" id="input-forgot-email" name="email" required autocomplete="email" placeholder="you@example.com"
            class="w-full px-4 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
        </div>

        <div id="forgot-password-feedback" class="hidden"></div>

        <button type="submit" id="btn-submit-forgot" class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2">
          <span>Send Reset Link</span>
          <span id="forgot-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
        </button>

        <div class="text-center pt-2">
          <button type="button" id="btn-back-to-login" class="text-xs text-emerald-600 font-semibold hover:underline">
            &larr; Back to Sign In
          </button>
        </div>
      </form>
    `;
  }

  static renderResetPasswordForm(token) {
    return `
      <form id="form-reset-password" class="space-y-4" autocomplete="off">
        <div>
          <h2 class="text-base font-bold text-slate-900 mb-1">Set New Password</h2>
          <p class="text-xs text-slate-500">Enter a secure new password for your RentMate account.</p>
        </div>

        <input type="hidden" name="token" id="input-reset-token" value="${token}" />

        <div id="reset-token-feedback" class="hidden"></div>

        <div>
          <label for="input-new-password" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">New Password</label>
          <div class="relative">
            <input type="password" id="input-new-password" name="new_password" required autocomplete="new-password" placeholder="Minimum 8 characters"
              class="w-full pl-4 pr-11 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
            <button type="button" id="btn-toggle-new-password" aria-label="Show password"
              class="group absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 transition-colors">
            </button>
          </div>
          <p class="text-[11px] text-slate-500 mt-1">Must include uppercase, lowercase, and a digit.</p>
        </div>

        <div>
          <label for="input-confirm-password" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Confirm New Password</label>
          <div class="relative">
            <input type="password" id="input-confirm-password" name="confirm_password" required autocomplete="new-password" placeholder="Re-enter your new password"
              class="w-full pl-4 pr-11 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 placeholder-slate-400 transition-all shadow-sm" />
            <button type="button" id="btn-toggle-confirm-password" aria-label="Show password"
              class="group absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 transition-colors">
            </button>
          </div>
        </div>

        <button type="submit" id="btn-submit-reset" class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2">
          <span>Update Password</span>
          <span id="reset-spinner" class="hidden"><svg class="animate-spin w-4 h-4 text-white" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path></svg></span>
        </button>

        <div class="text-center pt-2">
          <button type="button" id="btn-back-to-login" class="text-xs text-emerald-600 font-semibold hover:underline">
            &larr; Back to Sign In
          </button>
        </div>
      </form>
    `;
  }

  static renderAcceptInviteForm(token) {
    return `
      <form id="form-accept-invite" class="space-y-4" autocomplete="off">
        <div>
          <h2 class="text-base font-bold text-slate-900 mb-1">Complete Account Setup</h2>
          <p class="text-xs text-slate-500">Accept your RentMate invitation, review your profile details, and set a secure password.</p>
        </div>

        <div id="invite-token-entry" class="${token ? 'hidden' : ''} space-y-2">
          <label for="input-invite-token" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider">Invitation Code / Token</label>
          <div class="flex gap-2">
            <input type="text" id="input-invite-token" name="token" value="${token}" placeholder="Paste invitation token..."
              class="flex-1 px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-xs font-mono focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
            <button type="button" id="btn-verify-invite-token" class="px-3.5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-sm shadow-emerald-700/20">Verify</button>
          </div>
        </div>

        <div id="invite-status-banner" class="hidden"></div>

        <div id="invite-profile-fields" class="hidden space-y-3.5">
          <div class="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 text-xs">
            <div class="flex items-center justify-between">
              <span class="text-slate-500">Account Email</span>
              <span id="invite-display-email" class="font-semibold text-slate-900"></span>
            </div>
            <div class="flex items-center justify-between">
              <span class="text-slate-500">Assigned Role</span>
              <span id="invite-display-role" class="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold text-[11px]"></span>
            </div>
            <div id="invite-property-row" class="hidden flex items-center justify-between">
              <span class="text-slate-500">Property</span>
              <span id="invite-display-property" class="font-semibold text-emerald-700"></span>
            </div>
          </div>

          <div>
            <label for="input-invite-fullname" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Full Name</label>
            <input type="text" id="input-invite-fullname" name="full_name" required autocomplete="name"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>

          <div>
            <label for="input-invite-phone" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Phone (Optional)</label>
            <input type="tel" id="input-invite-phone" name="phone" autocomplete="tel" placeholder="+91-9876543210"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>

          <div>
            <label for="input-invite-password" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Create Password</label>
            <div class="relative">
              <input type="password" id="input-invite-password" name="password" required autocomplete="new-password" placeholder="Min 8 chars (A-Z, a-z, 0-9)"
                class="w-full pl-3.5 pr-11 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
              <button type="button" id="btn-toggle-invite-password" aria-label="Show password"
                class="group absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 focus:outline-none focus:ring-2 focus:ring-emerald-500/30">
              </button>
            </div>
          </div>

          <div>
            <label for="input-invite-confirm" class="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">Confirm Password</label>
            <input type="password" id="input-invite-confirm" name="confirm_password" required autocomplete="new-password" placeholder="Re-enter your password"
              class="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-slate-900 text-sm focus:outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20 shadow-sm" />
          </div>

          <button type="submit" id="btn-submit-accept-invite" class="w-full py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm rounded-xl shadow-md shadow-emerald-700/20 transition-all flex items-center justify-center gap-2">
            <span>Activate Account & Sign In</span>
          </button>
        </div>

        <div class="text-center pt-2">
          <button type="button" id="btn-back-to-login" class="text-xs text-emerald-600 font-semibold hover:underline">
            &larr; Back to Sign In
          </button>
        </div>
      </form>
    `;
  }

  static setupPasswordToggle(inputElement, toggleButton) {
    if (!inputElement || !toggleButton) return;

    const eyeOpenSvg = `
      <svg class="w-5 h-5 text-slate-400 group-hover:text-slate-200 transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
      </svg>
    `;

    const eyeSlashSvg = `
      <svg class="w-5 h-5 text-slate-400 group-hover:text-slate-200 transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l18 18" />
      </svg>
    `;

    toggleButton.innerHTML = eyeOpenSvg;

    toggleButton.onclick = (e) => {
      e.preventDefault();
      const isPassword = inputElement.type === 'password';
      inputElement.type = isPassword ? 'text' : 'password';
      toggleButton.setAttribute('aria-label', isPassword ? 'Hide password' : 'Show password');
      toggleButton.innerHTML = isPassword ? eyeSlashSvg : eyeOpenSvg;
    };
  }

  static bindAuthEvents(params = {}) {
    const loginForm = document.querySelector('#form-login');
    const registerForm = document.querySelector('#form-register');
    const forgotForm = document.querySelector('#form-forgot-password');
    const resetForm = document.querySelector('#form-reset-password');
    const acceptInviteForm = document.querySelector('#form-accept-invite');

    const toggleBtn = document.querySelector('#btn-toggle-auth');
    const forgotBtn = document.querySelector('#btn-forgot-password');
    const openInviteBtn = document.querySelector('#btn-open-invite');
    const backToLoginBtns = document.querySelectorAll('#btn-back-to-login');

    // Show/Hide password toggles
    this.setupPasswordToggle(
      document.querySelector('#input-login-password'),
      document.querySelector('#btn-toggle-login-password')
    );
    this.setupPasswordToggle(
      document.querySelector('#input-register-password'),
      document.querySelector('#btn-toggle-register-password')
    );
    this.setupPasswordToggle(
      document.querySelector('#input-new-password'),
      document.querySelector('#btn-toggle-new-password')
    );
    this.setupPasswordToggle(
      document.querySelector('#input-confirm-password'),
      document.querySelector('#btn-toggle-confirm-password')
    );
    this.setupPasswordToggle(
      document.querySelector('#input-invite-password'),
      document.querySelector('#btn-toggle-invite-password')
    );

    if (toggleBtn) {
      toggleBtn.onclick = () => {
        this.renderAuthView(loginForm ? 'register' : 'login');
      };
    }

    if (forgotBtn) {
      forgotBtn.onclick = () => {
        window.location.hash = '#forgot-password';
        this.renderAuthView('forgot_password');
      };
    }

    if (openInviteBtn) {
      openInviteBtn.onclick = () => {
        window.location.hash = '#accept-invite';
        this.renderAuthView('accept_invite', { token: '' });
      };
    }

    backToLoginBtns.forEach((btn) => {
      btn.onclick = () => {
        window.location.hash = '';
        this.renderAuthView('login');
      };
    });

    if (loginForm) {
      loginForm.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = loginForm.querySelector('#btn-submit-auth');
        const spinner = loginForm.querySelector('#auth-spinner');
        submitBtn.disabled = true;
        if (spinner) spinner.classList.remove('hidden');

        const formData = new FormData(loginForm);
        try {
          await AuthManager.login(formData.get('email'), formData.get('password'));
        } finally {
          submitBtn.disabled = false;
          if (spinner) spinner.classList.add('hidden');
        }
      };
    }

    if (registerForm) {
      registerForm.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = registerForm.querySelector('#btn-submit-auth');
        const spinner = registerForm.querySelector('#auth-spinner');
        submitBtn.disabled = true;
        if (spinner) spinner.classList.remove('hidden');

        const formData = new FormData(registerForm);
        try {
          await AuthManager.register(
            formData.get('email'),
            formData.get('password'),
            formData.get('full_name'),
            formData.get('phone'),
            formData.get('workspace_name')
          );
          this.renderAuthView('login');
        } finally {
          submitBtn.disabled = false;
          if (spinner) spinner.classList.add('hidden');
        }
      };
    }

    if (forgotForm) {
      forgotForm.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = forgotForm.querySelector('#btn-submit-forgot');
        const spinner = forgotForm.querySelector('#forgot-spinner');
        const feedback = forgotForm.querySelector('#forgot-password-feedback');
        submitBtn.disabled = true;
        if (spinner) spinner.classList.remove('hidden');
        if (feedback) feedback.classList.add('hidden');

        const formData = new FormData(forgotForm);
        const email = formData.get('email');

        try {
          const resp = await AuthManager.forgotPassword(email);

          if (feedback) {
            let devBannerHtml = '';
            if (resp.dev_reset_url) {
              devBannerHtml = `
                <div class="mt-3 p-3 bg-indigo-950/70 border border-indigo-700/60 rounded-xl text-xs text-indigo-200 space-y-1.5">
                  <div class="flex items-center gap-1.5 font-semibold text-indigo-100">
                    <span>Development Delivery Mode</span>
                  </div>
                  <p class="text-[11px] text-slate-300 leading-relaxed">
                    In local development without external SMTP, click below to proceed with password reset:
                  </p>
                  <a href="${resp.dev_reset_url}" id="link-dev-reset" class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg text-xs transition-colors">
                    <span>Open Reset Password Page &rarr;</span>
                  </a>
                </div>
              `;
            }

            feedback.innerHTML = `
              <div class="p-3.5 bg-emerald-950/60 border border-emerald-700/60 rounded-xl text-xs text-emerald-200">
                <p class="font-medium">${resp.message || 'If an account with that email exists, reset instructions have been sent.'}</p>
                ${devBannerHtml}
              </div>
            `;
            feedback.classList.remove('hidden');
          }
        } finally {
          submitBtn.disabled = false;
          if (spinner) spinner.classList.add('hidden');
        }
      };
    }

    if (resetForm) {
      const token = params.token || '';
      const feedback = resetForm.querySelector('#reset-token-feedback');

      if (!token) {
        if (feedback) {
          feedback.innerHTML = `
            <div class="p-3 bg-rose-950/60 border border-rose-700/60 rounded-xl text-xs text-rose-200">
              <p class="font-medium">Missing password reset token. Please request a new reset link.</p>
            </div>
          `;
          feedback.classList.remove('hidden');
        }
        const submitBtn = resetForm.querySelector('#btn-submit-reset');
        if (submitBtn) submitBtn.disabled = true;
      }

      resetForm.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = resetForm.querySelector('#btn-submit-reset');
        const spinner = resetForm.querySelector('#reset-spinner');
        const formData = new FormData(resetForm);

        const currentToken = formData.get('token');
        const newPassword = formData.get('new_password');
        const confirmPassword = formData.get('confirm_password');

        if (!currentToken) {
          Toast.error('Reset token is missing. Please request a new link.');
          return;
        }

        if (newPassword !== confirmPassword) {
          Toast.error('Passwords do not match. Please re-enter.');
          return;
        }

        submitBtn.disabled = true;
        if (spinner) spinner.classList.remove('hidden');

        try {
          await AuthManager.resetPassword(currentToken, newPassword);
          window.location.hash = '';
          this.renderAuthView('login');
        } catch (err) {
          // Toast displayed by AuthManager.resetPassword
        } finally {
          submitBtn.disabled = false;
          if (spinner) spinner.classList.add('hidden');
        }
      };
    }

    if (acceptInviteForm) {
      const tokenInput = acceptInviteForm.querySelector('#input-invite-token');
      const verifyBtn = acceptInviteForm.querySelector('#btn-verify-invite-token');
      const statusBanner = acceptInviteForm.querySelector('#invite-status-banner');
      const profileFields = acceptInviteForm.querySelector('#invite-profile-fields');
      const emailDisplay = acceptInviteForm.querySelector('#invite-display-email');
      const roleDisplay = acceptInviteForm.querySelector('#invite-display-role');
      const propRow = acceptInviteForm.querySelector('#invite-property-row');
      const propDisplay = acceptInviteForm.querySelector('#invite-display-property');
      const fullNameInput = acceptInviteForm.querySelector('#input-invite-fullname');
      const phoneInput = acceptInviteForm.querySelector('#input-invite-phone');

      const loadInvite = async (rawToken) => {
        const clean = (rawToken || '').trim();
        if (!clean) return;
        try {
          const info = await AuthManager.validateInvitation(clean);
          if (statusBanner) statusBanner.classList.add('hidden');
          if (emailDisplay) emailDisplay.textContent = info.email || '';
          if (roleDisplay) roleDisplay.textContent = AuthManager.formatRoleLabel(info.role_name || '');
          if (info.property_name && propRow && propDisplay) {
            propDisplay.textContent = info.property_name;
            propRow.classList.remove('hidden');
          }
          if (fullNameInput) fullNameInput.value = info.full_name || '';
          if (phoneInput) phoneInput.value = info.phone || '';
          if (profileFields) profileFields.classList.remove('hidden');
        } catch (err) {
          if (profileFields) profileFields.classList.add('hidden');
          if (statusBanner) {
            statusBanner.innerHTML = `
              <div class="p-3 rounded-xl bg-rose-950/60 border border-rose-700/60 text-xs text-rose-200">
                ${err.message || 'Invalid or expired invitation token.'}
              </div>
            `;
            statusBanner.classList.remove('hidden');
          }
        }
      };

      if (params.token) {
        loadInvite(params.token);
      }

      if (verifyBtn) {
        verifyBtn.onclick = () => loadInvite(tokenInput?.value || '');
      }

      acceptInviteForm.onsubmit = async (e) => {
        e.preventDefault();
        const formData = new FormData(acceptInviteForm);
        const token = (formData.get('token') || params.token || '').trim();
        const password = formData.get('password');
        const confirm = formData.get('confirm_password');
        const fullName = formData.get('full_name');
        const phone = formData.get('phone');

        if (password !== confirm) {
          Toast.error('Passwords do not match.');
          return;
        }

        const submitBtn = acceptInviteForm.querySelector('#btn-submit-accept-invite');
        if (submitBtn) submitBtn.disabled = true;
        try {
          await AuthManager.acceptInvitation(token, password, fullName, phone);
          window.location.hash = '';
        } catch (err) {
          // Toast already shown by AuthManager.acceptInvitation
        } finally {
          if (submitBtn) submitBtn.disabled = false;
        }
      };
    }
  }
}

document.addEventListener('DOMContentLoaded', () => {
  App.init().catch((err) => {
    console.error('Fatal application initialization error:', err);
    try {
      App.rootElement = document.querySelector('#app');
      App.renderAuthView('login');
    } catch (fallbackErr) {
      console.error('Fatal fallback error:', fallbackErr);
    }
  });
});
