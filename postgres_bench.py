#!/usr/bin/env python3
"""
PostgreSQL Benchmark Tool
A Python-based PostgreSQL benchmarking tool inspired by pgbench and PostgresBench.

Tests PostgreSQL performance with configurable workloads, measuring:
- Transactions per second (TPS)
- Average latency
- P95/P99 latency percentiles
- Connection handling
- Query performance

Based on TPC-B-like workload pattern from pgbench.
"""

import psycopg2
import psycopg2.extras
import time
import threading
import statistics
import argparse
import sys
import math
import random
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
import json


@dataclass
class BenchmarkConfig:
    """Configuration for benchmark run"""
    host: str = "localhost"
    port: int = 5432
    database: str = "postgres"
    user: str = "postgres"
    password: Optional[str] = None
    
    # Workload configuration
    clients: int = 10
    threads: int = 2
    duration: int = 60  # seconds
    scale_factor: int = 10
    
    # Test types
    test_types: List[str] = field(default_factory=lambda: ["tpc-b"])
    
    # Connection settings
    connect_timeout: int = 10


@dataclass
class TransactionResult:
    """Result of a single transaction"""
    start_time: float
    end_time: float
    success: bool
    error: Optional[str] = None
    
    @property
    def latency(self) -> float:
        """Latency in milliseconds"""
        return (self.end_time - self.start_time) * 1000


@dataclass
class BenchmarkResults:
    """Aggregated benchmark results"""
    config: BenchmarkConfig
    start_time: float
    end_time: float
    transactions: List[TransactionResult] = field(default_factory=list)
    
    @property
    def duration(self) -> float:
        return self.end_time - self.start_time
    
    @property
    def total_transactions(self) -> int:
        return len(self.transactions)
    
    @property
    def successful_transactions(self) -> int:
        return sum(1 for t in self.transactions if t.success)
    
    @property
    def failed_transactions(self) -> int:
        return sum(1 for t in self.transactions if not t.success)
    
    @property
    def tps(self) -> float:
        """Transactions per second"""
        if self.duration == 0:
            return 0
        return self.successful_transactions / self.duration
    
    @property
    def latencies(self) -> List[float]:
        return [t.latency for t in self.transactions if t.success]
    
    def get_percentile(self, percentile: float) -> float:
        """Get latency percentile (0-100) using nearest-rank method"""
        lats = sorted(self.latencies)
        if not lats:
            return 0
        # Nearest-rank method: ceil(p/100 * n) - 1 (0-indexed)
        # This matches common statistical definitions
        idx = math.ceil(percentile / 100 * len(lats)) - 1
        idx = max(0, min(idx, len(lats) - 1))
        return lats[idx]
    
    def to_dict(self) -> Dict:
        """Convert results to dictionary"""
        lats = self.latencies
        return {
            "config": {
                "clients": self.config.clients,
                "threads": self.config.threads,
                "duration": self.config.duration,
                "scale_factor": self.config.scale_factor,
                "test_types": self.config.test_types,
            },
            "results": {
                "total_transactions": self.total_transactions,
                "successful_transactions": self.successful_transactions,
                "failed_transactions": self.failed_transactions,
                "duration_seconds": round(self.duration, 2),
                "tps": round(self.tps, 2),
                "avg_latency_ms": round(statistics.mean(lats), 2) if lats else 0,
                "min_latency_ms": round(min(lats), 2) if lats else 0,
                "max_latency_ms": round(max(lats), 2) if lats else 0,
                "p50_latency_ms": round(self.get_percentile(50), 2),
                "p95_latency_ms": round(self.get_percentile(95), 2),
                "p99_latency_ms": round(self.get_percentile(99), 2),
                "stddev_latency_ms": round(statistics.stdev(lats), 2) if len(lats) > 1 else 0,
            },
            "timestamp": datetime.now().isoformat(),
        }


class PostgresBenchmark:
    """PostgreSQL benchmark runner"""
    
    def __init__(self, config: BenchmarkConfig, quiet: bool = False):
        self.config = config
        self.results = BenchmarkResults(
            config=config,
            start_time=0,
            end_time=0
        )
        self._stop_event = threading.Event()
        self.quiet = quiet
    
    def _log(self, message: str):
        """Log message unless in quiet mode"""
        if not self.quiet:
            print(message)
    
    def get_connection(self):
        """Create database connection"""
        return psycopg2.connect(
            host=self.config.host,
            port=self.config.port,
            database=self.config.database,
            user=self.config.user,
            password=self.config.password,
            connect_timeout=self.config.connect_timeout
        )
    
    def setup_database(self):
        """Initialize benchmark tables (TPC-B like schema)"""
        self._log("Setting up benchmark database...")
        conn = self.get_connection()
        conn.autocommit = True
        cur = conn.cursor()
        
        try:
            # Drop existing tables
            cur.execute("DROP TABLE IF EXISTS pgbench_accounts CASCADE")
            cur.execute("DROP TABLE IF EXISTS pgbench_branches CASCADE")
            cur.execute("DROP TABLE IF EXISTS pgbench_tellers CASCADE")
            cur.execute("DROP TABLE IF EXISTS pgbench_history CASCADE")
            
            # Create tables (simplified TPC-B schema)
            cur.execute("""
                CREATE TABLE pgbench_branches (
                    bid SERIAL PRIMARY KEY,
                    bbalance INTEGER NOT NULL,
                    filler CHAR(88)
                )
            """)
            
            cur.execute("""
                CREATE TABLE pgbench_tellers (
                    tid SERIAL PRIMARY KEY,
                    bid INTEGER NOT NULL,
                    tbalance INTEGER NOT NULL,
                    filler CHAR(84)
                )
            """)
            
            cur.execute("""
                CREATE TABLE pgbench_accounts (
                    aid SERIAL PRIMARY KEY,
                    bid INTEGER NOT NULL,
                    abalance INTEGER NOT NULL,
                    filler CHAR(84)
                )
            """)
            
            cur.execute("""
                CREATE TABLE pgbench_history (
                    tid INTEGER,
                    bid INTEGER,
                    aid INTEGER,
                    delta INTEGER,
                    mtime TIMESTAMP,
                    filler CHAR(22)
                )
            """)
            
            # Populate with test data
            scale = self.config.scale_factor
            self._log(f"  Populating tables with scale factor {scale}...")
            
            # Branches: scale factor
            cur.execute(
                "INSERT INTO pgbench_branches (bbalance) SELECT 0 FROM generate_series(1, %s)",
                (scale,)
            )
            
            # Tellers: scale * 10
            cur.execute("""
                INSERT INTO pgbench_tellers (bid, tbalance) 
                SELECT floor(random() * %s)::int + 1, 0 
                FROM generate_series(1, %s * 10)
            """, (scale, scale))
            
            # Accounts: scale * 100000
            accounts = scale * 100000
            self._log(f"  Creating {accounts:,} accounts...")
            cur.execute("""
                INSERT INTO pgbench_accounts (bid, abalance)
                SELECT floor(random() * %s)::int + 1, 0
                FROM generate_series(1, %s)
            """, (scale, accounts))
            
            # Create indexes
            cur.execute("CREATE INDEX idx_accounts_bid ON pgbench_accounts(bid)")
            
            conn.commit()
            self._log("✓ Database setup complete")
            
        except Exception as e:
            print(f"✗ Setup failed: {e}")
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()
    
    def run_tpc_b_transaction(self, conn, rng: random.Random) -> TransactionResult:
        """Run a single TPC-B-like transaction"""
        start = time.perf_counter()
        cur = conn.cursor()
        
        try:
            # TPC-B transaction with proper random IDs (not time-based)
            # Use per-worker RNG to avoid contention and hot spots
            max_accounts = self.config.scale_factor * 100000
            max_tellers = self.config.scale_factor * 10
            max_branches = self.config.scale_factor
            
            aid = rng.randint(1, max_accounts)
            tid = rng.randint(1, max_tellers)
            bid = rng.randint(1, max_branches)
            delta = rng.randint(-5000, 5000)
            
            # Use parameterized queries for safe value binding
            cur.execute(
                "UPDATE pgbench_accounts SET abalance = abalance + %s WHERE aid = %s",
                (delta, aid)
            )
            cur.execute(
                "SELECT abalance FROM pgbench_accounts WHERE aid = %s",
                (aid,)
            )
            
            cur.execute(
                "UPDATE pgbench_tellers SET tbalance = tbalance + %s WHERE tid = %s",
                (delta, tid)
            )
            
            cur.execute(
                "UPDATE pgbench_branches SET bbalance = bbalance + %s WHERE bid = %s",
                (delta, bid)
            )
            
            cur.execute(
                """INSERT INTO pgbench_history (tid, bid, aid, delta, mtime) 
                   VALUES (%s, %s, %s, %s, NOW())""",
                (tid, bid, aid, delta)
            )
            
            conn.commit()
            end = time.perf_counter()
            
            return TransactionResult(start, end, True)
            
        except Exception as e:
            conn.rollback()
            end = time.perf_counter()
            return TransactionResult(start, end, False, str(e))
        finally:
            cur.close()
    
    def worker_thread(self, worker_id: int, results: List[TransactionResult]):
        """Worker thread that runs transactions"""
        # Create per-worker RNG with unique seed to avoid correlation
        rng = random.Random(worker_id + int(time.time() * 1000000) % 1000000)
        
        try:
            conn = self.get_connection()
            
            while not self._stop_event.is_set():
                result = self.run_tpc_b_transaction(conn, rng)
                results.append(result)
                
        except Exception as e:
            print(f"Worker {worker_id} error: {e}", file=sys.stderr)
        finally:
            try:
                conn.close()
            except:
                pass
    
    def run_benchmark(self, setup: bool = True) -> BenchmarkResults:
        """Run the benchmark"""
        if not setup:
            print("Skipping database setup (--no-setup)...")
        else:
            # Setup database
            try:
                self.setup_database()
            except Exception as e:
                print(f"Failed to setup database: {e}", file=sys.stderr)
                return self.results
        
        # Run benchmark
        print("Running benchmark...")
        self.results.start_time = time.perf_counter()
        self._stop_event.clear()
        
        # Start worker threads
        threads = []
        thread_results = [[] for _ in range(self.config.threads)]
        
        for i in range(self.config.threads):
            # Distribute clients across threads
            thread = threading.Thread(
                target=self._run_thread_clients,
                args=(i, thread_results[i])
            )
            thread.start()
            threads.append(thread)
        
        # Run for specified duration
        time.sleep(self.config.duration)
        self._stop_event.set()
        
        # Wait for threads to finish
        for thread in threads:
            thread.join()
        
        self.results.end_time = time.perf_counter()
        
        # Collect all results
        for tr in thread_results:
            self.results.transactions.extend(tr)
        
        return self.results
    
    def _run_thread_clients(self, thread_id: int, results: List[TransactionResult]):
        """Run multiple clients in a thread"""
        clients_per_thread = self.config.clients // self.config.threads
        if thread_id < self.config.clients % self.config.threads:
            clients_per_thread += 1
        
        client_threads = []
        for i in range(clients_per_thread):
            t = threading.Thread(
                target=self.worker_thread,
                args=(thread_id * 100 + i, results)
            )
            t.start()
            client_threads.append(t)
        
        for t in client_threads:
            t.join()
    
    def print_results(self, results: BenchmarkResults):
        """Print formatted results"""
        print("\n" + "=" * 70)
        print("BENCHMARK RESULTS")
        print("=" * 70)
        
        r = results.to_dict()["results"]
        
        print(f"\nTransactions:")
        print(f"  Total:       {r['total_transactions']:,}")
        print(f"  Successful:  {r['successful_transactions']:,}")
        print(f"  Failed:      {r['failed_transactions']:,}")
        
        print(f"\nPerformance:")
        print(f"  Duration:    {r['duration_seconds']}s")
        print(f"  TPS:         {r['tps']:,.2f}")
        
        print(f"\nLatency (ms):")
        print(f"  Average:     {r['avg_latency_ms']}")
        print(f"  Min:         {r['min_latency_ms']}")
        print(f"  Max:         {r['max_latency_ms']}")
        print(f"  Std Dev:     {r['stddev_latency_ms']}")
        print(f"  P50:         {r['p50_latency_ms']}")
        print(f"  P95:         {r['p95_latency_ms']}")
        print(f"  P99:         {r['p99_latency_ms']}")
        
        print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="PostgreSQL Benchmark Tool - Test PostgreSQL performance with TPC-B-like workload",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic benchmark with defaults
  python3 postgres_bench.py
  
  # Custom PostgreSQL connection
  python3 postgres_bench.py -H localhost -p 5432 -U postgres -d mydb
  
  # High-concurrency test
  python3 postgres_bench.py -c 100 -j 10 -T 300
  
  # Large scale factor
  python3 postgres_bench.py -s 100
  
  # Output results as JSON
  python3 postgres_bench.py --json > results.json
        """
    )
    
    # Connection options
    parser.add_argument("-H", "--host", default="localhost",
                       help="PostgreSQL host (default: localhost)")
    parser.add_argument("-p", "--port", type=int, default=5432,
                       help="PostgreSQL port (default: 5432)")
    parser.add_argument("-U", "--user", default="postgres",
                       help="PostgreSQL user (default: postgres)")
    parser.add_argument("-d", "--database", default="postgres",
                       help="PostgreSQL database (default: postgres)")
    parser.add_argument("-W", "--password", 
                       help="PostgreSQL password")
    
    # Benchmark options
    parser.add_argument("-c", "--clients", type=int, default=10,
                       help="Number of clients (default: 10)")
    parser.add_argument("-j", "--threads", type=int, default=2,
                       help="Number of threads (default: 2)")
    parser.add_argument("-T", "--time", type=int, default=60, dest="duration",
                       help="Duration in seconds (default: 60)")
    parser.add_argument("-s", "--scale", type=int, default=10, dest="scale_factor",
                       help="Scale factor (default: 10)")
    
    # Output options
    parser.add_argument("--json", action="store_true",
                       help="Output results as JSON")
    parser.add_argument("--no-setup", action="store_true",
                       help="Skip database setup (use existing tables)")
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.clients < 1:
        parser.error("--clients must be at least 1")
    if args.threads < 1:
        parser.error("--threads must be at least 1")
    if args.duration < 1:
        parser.error("--time must be at least 1 second")
    if args.scale_factor < 1:
        parser.error("--scale must be at least 1")
    if args.port < 1 or args.port > 65535:
        parser.error("--port must be between 1 and 65535")
    
    # Create config
    config = BenchmarkConfig(
        host=args.host,
        port=args.port,
        database=args.database,
        user=args.user,
        password=args.password,
        clients=args.clients,
        threads=args.threads,
        duration=args.duration,
        scale_factor=args.scale_factor,
    )
    
    # Run benchmark
    try:
        benchmark = PostgresBenchmark(config, quiet=args.json)
        
        # Print header unless JSON output
        if not args.json:
            print("\n" + "=" * 70)
            print("PostgreSQL Benchmark")
            print("=" * 70)
            print(f"Host: {config.host}:{config.port}")
            print(f"Database: {config.database}")
            print(f"Clients: {config.clients}, Threads: {config.threads}")
            print(f"Duration: {config.duration}s, Scale: {config.scale_factor}")
            print("=" * 70 + "\n")
        
        results = benchmark.run_benchmark(setup=not args.no_setup)
        
        if args.json:
            # Pure JSON output for scripting
            print(json.dumps(results.to_dict(), indent=2))
        else:
            benchmark.print_results(results)
        
        return 0
        
    except psycopg2.OperationalError as e:
        print(f"\n✗ Database connection failed: {e}", file=sys.stderr)
        print("\nMake sure PostgreSQL is running and accessible.", file=sys.stderr)
        print("Example: pg_isready -h localhost -p 5432", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n\nBenchmark interrupted by user", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"\n✗ Benchmark failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
