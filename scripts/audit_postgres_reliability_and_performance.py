"""PostgreSQL Reliability and Query Performance Audit Script for Phase 16.8 (Stage E).

Collects:
1. Database, table, and index sizing.
2. Dead tuples & autovacuum status.
3. EXPLAIN (ANALYZE, BUFFERS) on 5 critical queries.
4. Foreign key index coverage analysis.
5. Connection pool sizing calculations.
"""

from __future__ import annotations

import json
from decimal import Decimal
from sqlalchemy import text
from app.core.database import SessionLocal


def audit_postgresql():
    db = SessionLocal()
    print("=" * 80)
    print("PHASE 16.8 STAGE E: POSTGRESQL RELIABILITY & QUERY PERFORMANCE AUDIT")
    print("=" * 80)

    # 1. Database Size
    db_size = db.execute(text("SELECT pg_size_pretty(pg_database_size('rentmate_dev'));")).scalar()
    print(f"\n1. Database Size ('rentmate_dev'): {db_size}")

    # 2. Table and Index Sizing
    tables_info = db.execute(text("""
        SELECT
            relname AS table_name,
            n_live_tup AS live_rows,
            n_dead_tup AS dead_rows,
            pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
            pg_size_pretty(pg_relation_size(relid)) AS table_size,
            pg_size_pretty(pg_indexes_size(relid)) AS index_size,
            last_autovacuum,
            last_autoanalyze
        FROM pg_stat_user_tables
        ORDER BY pg_total_relation_size(relid) DESC
        LIMIT 15;
    """)).fetchall()

    print("\n2. Top 15 Tables by Total Size:")
    print(f"  {'Table Name':<28} | {'Live':<6} | {'Dead':<6} | {'Total':<10} | {'Table':<10} | {'Index':<10}")
    print("  " + "-" * 78)
    for r in tables_info:
        print(f"  {r[0]:<28} | {r[1]:<6} | {r[2]:<6} | {r[3]:<10} | {r[4]:<10} | {r[5]:<10}")

    # 3. EXPLAIN (ANALYZE, BUFFERS) on Top 5 Queries
    print("\n3. EXPLAIN (ANALYZE, BUFFERS) ON TOP 5 CRITICAL QUERIES:")

    queries = {
        "Q1_Owner_Dashboard": """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT p.id, p.name, count(t.id) as tenancies_count, coalesce(sum(rc.amount), 0) as total_charged
            FROM properties p
            LEFT JOIN tenancies t ON t.property_id = p.id AND t.status = 'ACTIVE'
            LEFT JOIN rent_charges rc ON rc.property_id = p.id
            WHERE p.workspace_id = '273aca04-da12-4e48-8a34-a71acc473888'
            GROUP BY p.id, p.name;
        """,
        "Q2_Scoped_Manager_Properties": """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT p.id, p.name, p.status, count(u.id) as units_count
            FROM properties p
            JOIN property_managers pm ON pm.property_id = p.id
            LEFT JOIN units u ON u.property_id = p.id
            WHERE pm.user_id = '8c3ed986-2569-4283-9bb4-bda23bb9eaaf'
            GROUP BY p.id, p.name, p.status;
        """,
        "Q3_Tenant_Portal_Charges": """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT rc.id, rc.amount, rc.paid_amount, rc.status, rc.due_date, p.reference_number
            FROM rent_charges rc
            JOIN tenancies t ON rc.tenancy_id = t.id
            LEFT JOIN payments p ON p.rent_charge_id = rc.id
            WHERE t.tenant_id = (SELECT id FROM tenants WHERE email = 'tenant1@example.com' LIMIT 1)
            ORDER BY rc.due_date DESC;
        """,
        "Q4_Financial_Aggregation": """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT 
                coalesce(sum(p.amount), 0) as total_collected,
                count(p.id) as payment_count,
                coalesce(sum(rc.amount - rc.paid_amount), 0) as total_outstanding
            FROM rent_charges rc
            JOIN tenancies t ON rc.tenancy_id = t.id
            JOIN properties prop ON t.property_id = prop.id
            LEFT JOIN payments p ON p.rent_charge_id = rc.id
            WHERE prop.workspace_id = '273aca04-da12-4e48-8a34-a71acc473888';
        """,
        "Q5_Workspace_Resolution": """
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT wm.id, wm.workspace_id, wm.role_name, w.name, w.is_active
            FROM workspace_memberships wm
            JOIN workspaces w ON wm.workspace_id = w.id
            WHERE wm.user_id = 'c785cbfe-be3e-47ec-80ec-89da436af741'
              AND wm.workspace_id = '273aca04-da12-4e48-8a34-a71acc473888'
              AND wm.is_active = true;
        """,
    }

    query_metrics = {}
    for qname, qsql in queries.items():
        res = db.execute(text(qsql)).scalar()
        plan_json = res if isinstance(res, list) else json.loads(res)
        plan_data = plan_json[0]["Plan"]
        exec_time = plan_json[0]["Execution Time"]
        planning_time = plan_json[0]["Planning Time"]
        query_metrics[qname] = {
            "execution_time_ms": exec_time,
            "planning_time_ms": planning_time,
            "node_type": plan_data.get("Node Type"),
            "shared_hit_blocks": plan_data.get("Shared Hit Blocks", 0),
            "shared_read_blocks": plan_data.get("Shared Read Blocks", 0),
        }
        print(f"  {qname:<30}: Exec: {exec_time:.3f} ms | Plan: {planning_time:.3f} ms | Node: {plan_data.get('Node Type')}")

    # 4. Foreign Key Index Coverage Analysis
    print("\n4. FOREIGN KEY INDEX COVERAGE ANALYSIS:")
    unindexed_fks = db.execute(text("""
        SELECT
            c.conrelid::regclass AS table_name,
            c.conname AS foreign_key_name,
            pg_get_constraintdef(c.oid) AS constraint_definition
        FROM pg_constraint c
        WHERE c.contype = 'f'
          AND NOT EXISTS (
              SELECT 1
              FROM pg_index i
              WHERE i.indrelid = c.conrelid
                AND c.conkey = i.indkey[0:array_upper(c.conkey, 1)]
          )
        ORDER BY table_name;
    """)).fetchall()

    if unindexed_fks:
        print(f"  Found {len(unindexed_fks)} foreign keys without exact prefix index coverage:")
        for tbl, fk, defn in unindexed_fks[:10]:
            print(f"    {str(tbl):<25} | {fk:<35} | {defn}")
    else:
        print("  100% of foreign keys have supporting indexes!")

    # 5. Connection Pooling Demand Formula
    print("\n5. CONNECTION POOLING DEMAND ANALYSIS:")
    workers_dev = 1
    workers_prod = 4
    pool_size = 20
    max_overflow = 10
    bg_jobs = 5
    reserve = 10

    demand_dev = (workers_dev * pool_size) + (workers_dev * max_overflow) + bg_jobs + reserve
    demand_prod = (workers_prod * pool_size) + (workers_prod * max_overflow) + bg_jobs + reserve

    print(f"  Formula: max_connections >= (workers * pool_size) + (workers * max_overflow) + bg_jobs + reserve")
    print(f"  Development (1 worker, pool=20, overflow=10): {demand_dev} connections required")
    print(f"  Production  (4 workers, pool=20, overflow=10): {demand_prod} connections required")

    curr_max_conn = db.execute(text("SHOW max_connections;")).scalar()
    print(f"  Current PostgreSQL max_connections setting: {curr_max_conn}")

    db.close()
    return query_metrics


if __name__ == "__main__":
    audit_postgresql()
