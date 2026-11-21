/**
 * Settlement UI Module wrapper.
 */

import { ExpenseManagerUI } from '../expenses/expense.js';

export class SettlementUI {
  static renderModal(container, suggestion = null) {
    return ExpenseManagerUI.showRecordSettlementModal(container, suggestion);
  }
}
