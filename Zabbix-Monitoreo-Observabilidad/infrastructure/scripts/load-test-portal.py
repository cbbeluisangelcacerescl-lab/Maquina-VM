"""Prueba de carga liviana para validar el Portal Publico y la cache Redis BFF."""

from __future__ import annotations

import argparse
import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed


def hit_url(url: str) -> tuple[int, float]:
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - t0) * 1000.0
    except urllib.error.HTTPError as exc:
        return exc.code, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return 0, (time.perf_counter() - t0) * 1000.0


def main() -> int:
    parser = argparse.ArgumentParser(description="Prueba de carga Portal UNIFRANZ")
    parser.add_argument("--url", default="http://localhost:8088/api/v1/public/status")
    parser.add_argument("--requests", type=int, default=120)
    parser.add_argument("--concurrency", type=int, default=15)
    args = parser.parse_args()

    t_start = time.perf_counter()
    statuses: list[int] = []
    latencies: list[float] = []

    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(hit_url, args.url) for _ in range(args.requests)]
        for fut in as_completed(futures):
            code, ms = fut.result()
            statuses.append(code)
            latencies.append(ms)

    elapsed = time.perf_counter() - t_start
    ok_count = sum(1 for c in statuses if c == 200)
    rate_limited = sum(1 for c in statuses if c == 429)
    err_count = len(statuses) - ok_count - rate_limited
    latencies.sort()
    p50 = statistics.median(latencies)
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]

    print(f"URL: {args.url}")
    print(f"Total: {len(statuses)} reqs | Concurrencia: {args.concurrency} | Tiempo: {elapsed:.2f}s")
    print(f"Throughput: {len(statuses)/elapsed:.1f} req/s")
    print(f"200 OK: {ok_count} | 429 Rate-Limited: {rate_limited} | Errores: {err_count}")
    print(f"Latencia p50: {p50:.1f} ms | p95: {p95:.1f} ms")
    return 0 if err_count == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
