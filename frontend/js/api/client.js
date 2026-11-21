/**
 * Centralized Fetch API Wrapper for RentMate backend API.
 */

export class APIClient {
  static BASE_URL = '/api/v1';

  static getHeaders() {
    const headers = {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    const token = localStorage.getItem('rentmate_token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const activeWorkspaceId = typeof localStorage !== 'undefined' ? localStorage.getItem('rentmate_active_workspace_id') : null;
    if (activeWorkspaceId) {
      headers['X-Workspace-ID'] = activeWorkspaceId;
    }
    return headers;
  }

  static async request(path, options = {}) {
    const url = `${this.BASE_URL}${path}`;
    const headers = {
      ...this.getHeaders(),
      ...options.headers,
    };
    if (options.body instanceof FormData) {
      delete headers['Content-Type'];
    }

    const config = {
      ...options,
      headers,
    };

    try {
      const response = await fetch(url, config);

      if (response.status === 401) {
        // Do not treat authentication endpoint failures (login, register, forgot/reset password)
        // as session expirations. Emit auth:unauthorized only when a previously active session token fails.
        const isAuthEndpoint =
          path.startsWith('/auth/login') ||
          path.startsWith('/auth/register') ||
          path.startsWith('/auth/forgot-password') ||
          path.startsWith('/auth/reset-password') ||
          path.startsWith('/auth/invitations/');

        if (!isAuthEndpoint && localStorage.getItem('rentmate_token')) {
          window.dispatchEvent(new CustomEvent('auth:unauthorized'));
        }
      }

      const contentType = response.headers.get('content-type');
      let data = null;
      if (contentType && contentType.includes('application/json')) {
        data = await response.json();
      }

      if (!response.ok) {
        const errorMsg =
          (typeof data?.detail === 'string' && data.detail) ||
          data?.error?.message ||
          response.statusText ||
          'An unexpected error occurred';
        const error = new Error(errorMsg);
        error.status = response.status;
        error.code = data?.error?.code || 'UNKNOWN_ERROR';
        error.details = data?.error?.details || null;
        throw error;
      }

      // Automatically normalize list / envelope structures for consistent frontend consumption
      if (data && typeof data === 'object' && !Array.isArray(data)) {
        if (Array.isArray(data.data) && !data.items) {
          data.items = data.data;
        } else if (Array.isArray(data.items) && !data.data) {
          data.data = data.items;
        }

        if (data.meta && !data.pagination) {
          data.pagination = data.meta;
        } else if (!data.meta && (data.total !== undefined || data.pages !== undefined)) {
          data.meta = {
            page: data.page || 1,
            limit: data.limit || 25,
            total: data.total || 0,
            total_pages: data.pages || 0,
          };
          data.pagination = data.meta;
        }
      }

      return data;
    } catch (err) {
      if (!err.status) {
        // Network or fetch failure
        err.message = err.message || 'Unable to connect to the backend server.';
      }
      throw err;
    }
  }

  static get(path, queryParams = {}) {
    const urlParams = new URLSearchParams();
    Object.entries(queryParams).forEach(([key, val]) => {
      if (val !== null && val !== undefined && val !== '') {
        urlParams.append(key, val);
      }
    });
    const queryString = urlParams.toString();
    const fullPath = queryString ? `${path}?${queryString}` : path;
    return this.request(fullPath, { method: 'GET' });
  }

  static post(path, body = {}) {
    return this.request(path, {
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  static postFormData(path, formData) {
    return this.request(path, {
      method: 'POST',
      body: formData,
    });
  }

  static put(path, body = {}) {
    return this.request(path, {
      method: 'PUT',
      body: JSON.stringify(body),
    });
  }

  static patch(path, body = {}) {
    return this.request(path, {
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  }

  static delete(path) {
    return this.request(path, {
      method: 'DELETE',
    });
  }

  // Convenience methods for property operations
  static getProperties(params = {}) {
    return this.get('/properties', params);
  }

  static createProperty(body = {}) {
    return this.post('/properties', body);
  }

  static updateProperty(id, body = {}) {
    return this.patch(`/properties/${id}`, body);
  }

  static archiveProperty(id) {
    return this.post(`/properties/${id}/archive`);
  }

  /**
   * Safely extract an array of items from any backend response format
   * (array, { data: [...] }, { items: [...] }, or null/undefined).
   */
  static extractItems(res) {
    if (!res) return [];
    if (Array.isArray(res)) return res;
    if (Array.isArray(res.data)) return res.data;
    if (Array.isArray(res.items)) return res.items;
    return [];
  }
}

// Convenient alias for modules importing `client`
export const client = APIClient;
