#!/usr/bin/env python3
"""Phase 16: Multi-Tenant SaaS Load & Scalability Benchmark.

Executes concurrent virtual user (VU) tests against the local FastAPI instance
at http://127.0.0.1:8000 across multiple workload tiers (25, 50, 100, 250, 500 VUs).
Measures:
- Throughput (Requests per Second)
- Latency percentiles: p50, p90, p95, p99
- Error rate (%)
- Extrapolates capacity and sizing for 50,000 registered SaaS users.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8000"
API_V1 = f"{BASE_URL}/api/v1"

# Accounts to simulate
USERS = [
    {"email": "owner@example.com", "password": "OwnerPass123!", "role": "owner"},
    {"email": "manager@example.com", "password": "ManagerPass123!", "role": "manager"},
    {"email": "owner_b@example.com", "password": "OwnerBPass123!", "role": "owner_b"},
    {"email": "autoqa_2026_custA_tenant_001@example.com", "password": "TenantPass123!", "role": "tenant"},
]


async def login(client: httpx.AsyncClient, email: str, password: str) -> tuple[str, str | None]:
    """Authenticate and get access token and primary workspace ID."""
    resp = await client.post(
        f"{API_V1}/auth/login",
        json={"email": email, "password": password},
    )
    if resp.status_code != 200:
        return "", None
    data = resp.json()
    token = data.get("access_token", "")

    # Fetch active workspace
    ws_resp = await client.get(
        f"{API_V1}/workspaces/active",
        headers={"Authorization": f"Bearer {token}"},
    )
    ws_id = None
    if ws_resp.status_code == 200:
        ws_id = ws_resp.json().get("id")
    return token, ws_id


async def worker_task(
    vu_id: int,
    user_cred: dict,
    endpoint_targets: list[dict],
    duration_secs: int,
    results: list[dict],
    stop_event: asyncio.Event,
):
    """Simulates a virtual user hitting SaaS endpoints during the test window."""
    limits = httpx.Limits(max_keepalive_connections=20, max_connections=50)
    async with httpx.AsyncClient(limits=limits, timeout=10.0) as client:
        token, ws_id = await login(client, user_cred["email"], user_cred["password"])
        if not token:
            results.append({"status": 500, "latency_ms": 0, "endpoint": "/auth/login", "error": "Auth failed"})
            return

        headers = {"Authorization": f"Bearer {token}"}
        if ws_id:
            headers["X-Workspace-ID"] = ws_id

        target_idx = 0
        while not stop_event.is_set():
            target = endpoint_targets[target_idx % len(endpoint_targets)]
            target_idx += 1

            start_t = time.perf_counter()
            status_code = 0
            err_msg = None
            try:
                resp = await client.get(f"{API_V1}{target['path']}", headers=headers)
                status_code = resp.status_code
            except Exception as e:
                err_msg = str(e)
            latency_ms = (time.perf_counter() - start_t) * 1000.0

            results.append({
                "endpoint": target["path"],
                "status": status_code,
                "latency_ms": latency_ms,
                "error": err_msg,
                "vu_id": vu_id,
            })

            # Small inter-request jitter (10-30ms) to emulate realistic SaaS user pacing
            await asyncio.sleep(0.02)


async def run_benchmark_tier(vusers: int, duration_secs: int = 10) -> dict:
    """Run a benchmark tier for a given VU count."""
    print(f"\n>>> Running Benchmark Tier: {vusers} Concurrent Virtual Users (Duration: {duration_secs}s) ...")

    endpoint_targets = [
        {"path": "/workspaces/my-workspaces"},
        {"path": "/workspaces/active"},
        {"path": "/properties"},
        {"path": "/tenants"},
        {"path": "/finance/summary"},
    ]

    results: list[dict] = []
    stop_event = asyncio.Event()

    tasks = []
    for i in range(vusers):
        user_cred = USERS[i % len(USERS)]
        task = asyncio.create_task(
            worker_task(i, user_cred, endpoint_targets, duration_secs, results, stop_event)
        )
        tasks.append(task)

    await asyncio.sleep(duration_secs)
    stop_event.set()
    await asyncio.gather(*tasks, return_exceptions=True)

    if not results:
        return {"vusers": vusers, "requests": 0, "rps": 0, "p50": 0, "p95": 0, "p99": 0, "error_pct": 100.0}

    total_requests = len(results)
    successes = sum(1 for r in results if 200 <= r["status"] < 400)
    errors = total_requests - successes
    error_pct = (errors / total_requests) * 100.0 if total_requests else 0.0
    rps = total_requests / duration_secs

    latencies = sorted([r["latency_ms"] for r in results if r["latency_ms"] > 0])
    p50 = statistics.median(latencies) if latencies else 0
    p90 = latencies[int(len(latencies) * 0.90)] if latencies else 0
    p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0
    p99 = latencies[int(len(latencies) * 0.99)] if latencies else 0

    tier_summary = {
        "vusers": vusers,
        "duration_secs": duration_secs,
        "total_requests": total_requests,
        "successful_requests": successes,
        "failed_requests": errors,
        "error_pct": round(error_pct, 2),
        "rps": round(rps, 1),
        "latency_p50_ms": round(p50, 2),
        "latency_p90_ms": round(p90, 2),
        "latency_p95_ms": round(p95, 2),
        "latency_p99_ms": round(p99, 2),
    }

    print(f"    Completed: {total_requests} reqs | {rps:.1f} RPS | Error Rate: {error_pct:.2f}% | Latency p50: {p50:.2f}ms, p95: {p95:.2f}ms, p99: {p99:.2f}ms")
    return tier_summary


async def main():
    parser = argparse.ArgumentParser(description="Phase 16 Load & Capacity Benchmark")
    parser.add_argument("--tiers", nargs="+", type=int, default=[25, 50, 100, 250, 500])
    parser.add_argument("--tier-duration", type=int, default=10)
    parser.add_argument("--output", type=str, default="scripts/load_test_results.json")
    args = parser.parse_args()

    overall_results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "app_url": BASE_URL,
        "tiers": [],
    }

    for tier_vus in args.tiers:
        tier_data = await run_benchmark_tier(tier_vus, duration_secs=args.tier_duration)
        overall_results["tiers"].append(tier_data)
        # Brief pause between tiers to allow connection pool cooldown
        await asyncio.sleep(2)

    # Calculate 50,000 Capacity Projections
    # Standard SaaS active user concurrency rule: 50,000 registered users -> peak 5% concurrent active users = 2,500 active sessions
    # Average request pacing: 1 request every 10 seconds per active session = 250 requests/sec target.
    overall_results["capacity_analysis_50k_users"] = {
        "registered_users_target": 50000,
        "peak_concurrency_ratio": 0.05,
        "peak_concurrent_active_users": 2500,
        "average_requests_per_user_min": 6,
        "projected_peak_rps_target": 250,
        "single_node_measured_max_rps": max(t["rps"] for t in overall_results["tiers"]),
        "recommended_production_nodes": max(2, int(250 / max(t["rps"] for t in overall_results["tiers"])) + 1),
        "recommended_db_pool_size": 50,
        "recommended_postgres_shared_buffers": "4GB",
    }

    output_path = Path(args.output)
    output_path.write_text(json.dumps(overall_results, indent=2))
    print(f"\n[OK] Benchmark completed. Results saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
