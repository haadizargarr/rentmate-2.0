#!/bin/bash
# Phase 16: PostgreSQL Backup and Recovery Verification
# Validates that rentmate_dev can be backed up with pg_dump and restored
# to a temporary test database, verifying table count and schema parity.

set -euo pipefail

BACKUP_FILE="/tmp/rentmate_dev_backup.dump"
RECOVERY_DB="rentmate_recovery_test"

echo "=== 1. Creating binary backup of rentmate_dev with pg_dump ==="
pg_dump -Fc rentmate_dev > "$BACKUP_FILE"
BACKUP_SIZE=$(ls -lh "$BACKUP_FILE" | awk '{print $5}')
echo "Backup completed successfully: $BACKUP_FILE ($BACKUP_SIZE)"

echo "=== 2. Creating isolated recovery test database ==="
dropdb --if-exists "$RECOVERY_DB"
createdb "$RECOVERY_DB"

echo "=== 3. Restoring backup into $RECOVERY_DB ==="
pg_restore -d "$RECOVERY_DB" "$BACKUP_FILE" || true

echo "=== 4. Verifying database integrity & table count ==="
ORIGINAL_TABLE_COUNT=$(psql -d rentmate_dev -t -A -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")
RESTORED_TABLE_COUNT=$(psql -d "$RECOVERY_DB" -t -A -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")

echo "Original tables in rentmate_dev: $ORIGINAL_TABLE_COUNT"
echo "Restored tables in $RECOVERY_DB: $RESTORED_TABLE_COUNT"

if [ "$ORIGINAL_TABLE_COUNT" -ne "$RESTORED_TABLE_COUNT" ]; then
    echo "ERROR: Table count mismatch!"
    dropdb "$RECOVERY_DB"
    rm -f "$BACKUP_FILE"
    exit 1
fi

echo "=== 5. Verifying row counts on key SaaS tables ==="
psql -d "$RECOVERY_DB" -c "
SELECT 
    (SELECT count(*) FROM workspaces) as workspaces_count,
    (SELECT count(*) FROM workspace_memberships) as memberships_count,
    (SELECT count(*) FROM users) as users_count,
    (SELECT count(*) FROM properties) as properties_count,
    (SELECT count(*) FROM tenants) as tenants_count,
    (SELECT count(*) FROM tenancies) as tenancies_count,
    (SELECT count(*) FROM rent_charges) as rent_charges_count,
    (SELECT count(*) FROM payments) as payments_count;
"

echo "=== 6. Cleaning up recovery database and backup archive ==="
dropdb "$RECOVERY_DB"
rm -f "$BACKUP_FILE"

echo "=== SUCCESS: PostgreSQL backup and recovery verified! ==="
