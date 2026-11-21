/**
 * Authentication Manager for RentMate UI.
 */

import { APIClient } from '../api/client.js';
import { Toast } from '../shared/toast.js';

export class AuthManager {
  static currentUser = null;

  /**
   * Extract all role identifier strings from any supported user role representation:
   * - user.roles: [{ id, name }, ...]
   * - user.roles: ['admin', ...]
   * - user.role: 'admin' or { name: 'admin' }
   */
  static getUserRoles(user = null) {
    const targetUser = user || this.currentUser;
    if (!targetUser || typeof targetUser !== 'object') return [];

    let rawRoles = [];
    if (Array.isArray(targetUser.roles)) {
      rawRoles = targetUser.roles;
    } else if (Array.isArray(targetUser.role)) {
      rawRoles = targetUser.role;
    } else if (targetUser.role) {
      rawRoles = [targetUser.role];
    } else if (targetUser.roles && typeof targetUser.roles === 'object') {
      rawRoles = [targetUser.roles];
    }

    return rawRoles
      .map(r => {
        if (!r) return null;
        if (typeof r === 'string') return r.toLowerCase().trim();
        if (typeof r === 'object') {
          return (r.name || r.role || r.value || r.id || '').toLowerCase().trim();
        }
        return String(r).toLowerCase().trim();
      })
      .filter(Boolean);
  }

  /**
   * Determine the highest-privilege or primary role for a user.
   */
  static getPrimaryRole(user = null) {
    const roles = this.getUserRoles(user);
    if (roles.includes('admin')) return 'admin';
    if (roles.includes('property_owner')) return 'property_owner';
    if (roles.includes('senior_property_manager')) return 'senior_property_manager';
    if (roles.includes('property_manager')) return 'property_manager';
    if (roles.includes('tenant')) return 'tenant';
    if (roles.includes('limited_tenant')) return 'limited_tenant';
    if (roles.includes('roommate')) return 'roommate';
    return roles[0] || 'user';
  }

  /**
   * Format a role identifier or user into a polished UI display string (e.g. 'Property Owner').
   */
  static formatRoleLabel(roleOrUser) {
    let roleStr = '';
    if (!roleOrUser) {
      roleStr = 'user';
    } else if (typeof roleOrUser === 'string') {
      roleStr = roleOrUser;
    } else if (typeof roleOrUser === 'object') {
      if (roleOrUser.display_name) return roleOrUser.display_name;
      roleStr = this.getPrimaryRole(roleOrUser);
    } else {
      roleStr = String(roleOrUser);
    }

    const cleaned = roleStr.toLowerCase().replace(/_/g, ' ').trim();
    switch (cleaned) {
      case 'admin':
        return 'Admin';
      case 'superadmin':
        return 'Platform Super Admin';
      case 'property owner':
        return 'Property Owner';
      case 'senior property manager':
        return 'Senior Property Manager';
      case 'property manager':
        return 'Property Manager';
      case 'tenant':
        return 'Tenant';
      case 'limited tenant':
        return 'Limited Tenant';
      case 'roommate':
        return 'Roommate';
      case 'user':
        return 'User';
      default:
        return cleaned
          .split(' ')
          .map(w => w.charAt(0).toUpperCase() + w.slice(1))
          .join(' ') || 'User';
    }
  }

  /**
   * Check whether user possesses a specific role (case-insensitive).
   */
  static hasRole(roleName, user = null) {
    const roles = this.getUserRoles(user);
    const target = (roleName || '').toLowerCase().replace(/_/g, ' ').trim();
    return roles.some(r => {
      const cleanR = r.replace(/_/g, ' ');
      return cleanR === target ||
        (target === 'owner' && cleanR === 'property owner') ||
        (target === 'property owner' && cleanR === 'owner') ||
        (target === 'manager' && cleanR === 'property manager') ||
        (target === 'property manager' && cleanR === 'manager');
    });
  }

  /**
   * Helper: Check if user has owner or platform admin privileges.
   */
  static isOwnerOrAdmin(user = null) {
    return this.hasRole('admin', user) || this.hasRole('property_owner', user);
  }

  /**
   * Helper: Check if user has administrative or management privileges.
   */
  static isOwnerOrManager(user = null) {
    const targetUser = user || this.currentUser;
    if (
      this.hasRole('admin', targetUser) ||
      this.hasRole('property_owner', targetUser) ||
      this.hasRole('senior_property_manager', targetUser) ||
      this.hasRole('property_manager', targetUser)
    ) {
      return true;
    }
    // Custom non-tenant management roles with staff permissions
    const perms = this.getEffectivePermissions(targetUser);
    return (
      perms.includes('properties.view') ||
      perms.includes('users.view') ||
      perms.includes('payments.create') ||
      perms.includes('rent_charges.create')
    );
  }

  /**
   * Helper: Check if user is a tenant (standard, limited, or roommate).
   */
  static isTenant(user = null) {
    return (
      this.hasRole('tenant', user) ||
      this.hasRole('limited_tenant', user) ||
      this.hasRole('roommate', user)
    );
  }

  /**
   * Return the user's effective permission code list.
   */
  static getEffectivePermissions(user = null) {
    const targetUser = user || this.currentUser;
    if (!targetUser || !Array.isArray(targetUser.effective_permissions)) return [];
    return targetUser.effective_permissions;
  }

  /**
   * Check whether the user currently holds a granular permission code.
   */
  static hasPermission(code, user = null) {
    const targetUser = user || this.currentUser;
    if (!targetUser) return false;
    if (this.hasRole('admin', targetUser)) return true;
    const perms = this.getEffectivePermissions(targetUser);
    if (perms.length > 0) {
      return perms.includes(code);
    }
    // Graceful fallback if an older user mock doesn't populate effective_permissions
    if (this.isOwnerOrAdmin(targetUser)) return true;
    return false;
  }

  /**
   * Refresh the authenticated user's dynamically resolved effective permissions from the backend.
   */
  static async refreshPermissions() {
    if (!localStorage.getItem('rentmate_token') || !this.currentUser) return [];
    try {
      const data = await APIClient.get('/rbac/me/permissions');
      if (data && Array.isArray(data.effective_permissions)) {
        this.currentUser.effective_permissions = data.effective_permissions;
        return data.effective_permissions;
      }
    } catch (err) {
      console.warn('Could not refresh dynamic permissions:', err);
    }
    return this.getEffectivePermissions();
  }

  /**
   * Normalize user object so role properties are safely accessible as both strings and lists.
   */
  static normalizeUser(user) {
    if (!user || typeof user !== 'object') return null;

    const normalized = { ...user };
    const roles = this.getUserRoles(normalized);
    const primaryRole = this.getPrimaryRole(normalized);
    const roleLabel = this.formatRoleLabel(primaryRole);

    normalized.primaryRole = primaryRole;
    normalized.role = primaryRole;
    normalized.roleLabel = roleLabel;
    normalized.rolesList = roles;

    return normalized;
  }

  static async initActiveWorkspace() {
    try {
      const activeWs = await APIClient.get('/workspaces/active');
      if (activeWs && activeWs.id) {
        this.setActiveWorkspace(activeWs);
      }
    } catch (e) {
      // Non-blocking workspace resolution
    }
  }

  static setActiveWorkspace(workspace) {
    if (typeof localStorage === 'undefined') return;
    if (workspace && workspace.id) {
      localStorage.setItem('rentmate_active_workspace_id', workspace.id);
      localStorage.setItem('rentmate_active_workspace_name', workspace.name || 'Workspace');
      localStorage.setItem('rentmate_active_workspace_role', workspace.role_name || '');
    } else {
      localStorage.removeItem('rentmate_active_workspace_id');
      localStorage.removeItem('rentmate_active_workspace_name');
      localStorage.removeItem('rentmate_active_workspace_role');
    }
  }

  static getActiveWorkspace() {
    if (typeof localStorage === 'undefined') return null;
    const id = localStorage.getItem('rentmate_active_workspace_id');
    const name = localStorage.getItem('rentmate_active_workspace_name');
    const role = localStorage.getItem('rentmate_active_workspace_role');
    return id ? { id, name, role_name: role } : null;
  }

  static async init() {
    const token = localStorage.getItem('rentmate_token');
    if (!token) return null;

    try {
      const rawUser = await APIClient.get('/auth/me');
      this.currentUser = this.normalizeUser(rawUser);
      await this.initActiveWorkspace();
      return this.currentUser;
    } catch (err) {
      this.clearSession();
      return null;
    }
  }

  static isAuthenticated() {
    return !!localStorage.getItem('rentmate_token') && !!this.currentUser;
  }

  static getUser() {
    return this.currentUser;
  }

  static async login(email, password) {
    try {
      const response = await APIClient.post('/auth/login', { email, password });
      localStorage.setItem('rentmate_token', response.access_token);
      this.currentUser = this.normalizeUser(response.user);
      await this.initActiveWorkspace();
      Toast.success(`Welcome back, ${this.currentUser?.full_name || 'User'}!`);
      window.dispatchEvent(new CustomEvent('auth:change', { detail: { authenticated: true, user: this.currentUser } }));
      return response;
    } catch (err) {
      Toast.error(err.message || 'Login failed. Please check your credentials.');
      throw err;
    }
  }

  static async register(email, password, fullName, phone, workspaceName) {
    try {
      const response = await APIClient.post('/auth/register', {
        email,
        password,
        full_name: fullName,
        phone: phone || null,
        workspace_name: workspaceName || null,
      });
      Toast.success('Registration successful! Please log in.');
      return response;
    } catch (err) {
      Toast.error(err.message || 'Registration failed.');
      throw err;
    }
  }

  static async logout() {
    try {
      await APIClient.post('/auth/logout');
    } catch (err) {
      // Ignore logout API failures
    } finally {
      this.clearSession();
      Toast.info('Logged out successfully.');
      window.dispatchEvent(new CustomEvent('auth:change', { detail: { authenticated: false, user: null } }));
    }
  }

  static async forgotPassword(email) {
    try {
      const response = await APIClient.post('/auth/forgot-password', { email });
      Toast.info(response.message || 'If an account exists, reset instructions have been sent.');
      return response;
    } catch (err) {
      Toast.error(err.message || 'Failed to request password reset.');
      throw err;
    }
  }

  static async validateResetToken(token) {
    return APIClient.get('/auth/reset-password/validate', { token });
  }

  static async resetPassword(token, newPassword) {
    try {
      const response = await APIClient.post('/auth/reset-password', {
        token,
        new_password: newPassword,
      });
      this.clearSession();
      Toast.success(response.message || 'Password reset successfully. Please log in.');
      return response;
    } catch (err) {
      Toast.error(err.message || 'Password reset failed.');
      throw err;
    }
  }

  static async validateInvitation(token) {
    return APIClient.get('/auth/invitations/validate', { token });
  }

  static async acceptInvitation(token, password, fullName = null, phone = null) {
    try {
      const payload = { token, password };
      if (fullName && fullName.trim()) payload.full_name = fullName.trim();
      if (phone !== null && phone !== undefined) payload.phone = phone.trim() || null;

      const response = await APIClient.post('/auth/invitations/accept', payload);
      localStorage.setItem('rentmate_token', response.access_token);
      this.currentUser = this.normalizeUser(response.user);
      Toast.success(response.message || `Welcome to RentMate, ${this.currentUser?.full_name || 'User'}!`);
      window.dispatchEvent(new CustomEvent('auth:change', { detail: { authenticated: true, user: this.currentUser } }));
      return response;
    } catch (err) {
      Toast.error(err.message || 'Could not complete account setup.');
      throw err;
    }
  }

  static clearSession() {
    localStorage.removeItem('rentmate_token');
    localStorage.removeItem('rentmate_active_workspace_id');
    localStorage.removeItem('rentmate_active_workspace_name');
    localStorage.removeItem('rentmate_active_workspace_role');
    this.currentUser = null;
  }
}

// Attach helpers to prototype so they are accessible if referenced via instance
AuthManager.prototype.getUserRoles = AuthManager.getUserRoles;
AuthManager.prototype.getPrimaryRole = AuthManager.getPrimaryRole;
AuthManager.prototype.formatRoleLabel = AuthManager.formatRoleLabel;
AuthManager.prototype.hasRole = AuthManager.hasRole;
AuthManager.prototype.normalizeUser = AuthManager.normalizeUser;
AuthManager.prototype.forgotPassword = AuthManager.forgotPassword;
AuthManager.prototype.validateResetToken = AuthManager.validateResetToken;
AuthManager.prototype.resetPassword = AuthManager.resetPassword;
AuthManager.prototype.validateInvitation = AuthManager.validateInvitation;
AuthManager.prototype.acceptInvitation = AuthManager.acceptInvitation;
AuthManager.prototype.isOwnerOrAdmin = AuthManager.isOwnerOrAdmin;
AuthManager.prototype.isOwnerOrManager = AuthManager.isOwnerOrManager;
AuthManager.prototype.isTenant = AuthManager.isTenant;
AuthManager.prototype.getEffectivePermissions = AuthManager.getEffectivePermissions;
AuthManager.prototype.hasPermission = AuthManager.hasPermission;
AuthManager.prototype.refreshPermissions = AuthManager.refreshPermissions;

// Export standalone named functions for direct imports
export const getUserRoles = (u) => AuthManager.getUserRoles(u);
export const getPrimaryRole = (u) => AuthManager.getPrimaryRole(u);
export const formatRoleLabel = (r) => AuthManager.formatRoleLabel(r);
export const hasRole = (r, u) => AuthManager.hasRole(r, u);
export const isOwnerOrAdmin = (u) => AuthManager.isOwnerOrAdmin(u);
export const isOwnerOrManager = (u) => AuthManager.isOwnerOrManager(u);
export const isTenant = (u) => AuthManager.isTenant(u);
export const getEffectivePermissions = (u) => AuthManager.getEffectivePermissions(u);
export const hasPermission = (c, u) => AuthManager.hasPermission(c, u);
export const refreshPermissions = () => AuthManager.refreshPermissions();
export const normalizeUser = (u) => AuthManager.normalizeUser(u);
export const forgotPassword = (e) => AuthManager.forgotPassword(e);
export const validateResetToken = (t) => AuthManager.validateResetToken(t);
export const resetPassword = (t, p) => AuthManager.resetPassword(t, p);
export const validateInvitation = (t) => AuthManager.validateInvitation(t);
export const acceptInvitation = (t, p, n, ph) => AuthManager.acceptInvitation(t, p, n, ph);

// Also expose as global for maximum accessibility across browser contexts
if (typeof window !== 'undefined') {
  window.AuthManager = AuthManager;
}

export default AuthManager;
