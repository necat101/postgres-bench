# PostgreSQL Benchmark Tool

A Python-based PostgreSQL benchmarking tool inspired by `pgbench` and [PostgresBench](https://postgresbench.clickhouse.com/), designed for testing PostgreSQL performance with TPC-B-like workloads.

## Overview

This tool benchmarks PostgreSQL instances by simulating concurrent transactional workloads similar to `pgbench`, measuring:
- **Transactions Per Second (TPS)**
- **Average, P50, P95, P99 Latency**
- **Connection handling under load**
- **Query performance and throughput**

Based on the methodology from [ClickHouse's PostgresBench](https://clickhouse.com/blog/postgresbench) which provides reproducible benchmarks for managed PostgreSQL services.

## Features

- ✅ **TPC-B-like workload** - Simulates real-world transactional patterns
- ✅ **Configurable concurrency** - Test with multiple clients and threads
- ✅ **Comprehensive metrics** - TPS, latency percentiles, success rates
- ✅ **JSON output** - Machine-readable results for automation
- ✅ **No external dependencies** - Pure Python with psycopg2
- ✅ **Reproducible** - Consistent, repeatable benchmark runs

## Installation

### Requirements
- Python 3.7+
- PostgreSQL 10+
- psycopg2-binary

```bash
# Install Python dependency
pip install psycopg2-binary

# Clone repository
git clone https://github.com/necat101/postgres-bench.git
cd postgres-bench
```

## Quick Start

### 1. Ensure PostgreSQL is Running
```bash
# Check if PostgreSQL is running
pg_isready -h localhost -p 5432

# Or using Docker
docker run -d \
  --name postgres-bench \
  -e POSTGRES_PASSWORD=postgres \
  -p 5432:5432 \
  postgres:15
```

### 2. Run Basic Benchmark
```bash
python3 postgres_bench.py
```

### 3. View Results
```
======================================================================
BENCHMARK RESULTS
======================================================================

Transactions:
  Total:       15,234
  Successful:  15,234
  Failed:      0

Performance:
  Duration:    60.12s
  TPS:         253.38

Latency (ms):
  Average:     39.45
  Min:         2.10
  Max:         245.67
  Std Dev:     18.23
  P50:         36.20
  P95:         72.50
  P99:         98.30
======================================================================
```

## Usage

### Basic Usage
```bash
# Default settings (10 clients, 60 seconds)
python3 postgres_bench.py

# Custom connection
python3 postgres_bench.py -H db.example.com -p 5432 -U myuser -d mydb

# High-concurrency test (similar to PostgresBench)
python3 postgres_bench.py -c 256 -j 16 -T 600 -s 6849

# Quick test
python3 postgres_bench.py -c 10 -T 30 -s 10
```

### Command-Line Options

**Connection:**
- `-H, --host` - PostgreSQL host (default: localhost)
- `-p, --port` - PostgreSQL port (default: 5432)
- `-U, --user` - PostgreSQL user (default: postgres)
- `-d, --database` - Database name (default: postgres)
- `-W, --password` - Password (or use PGPASSWORD env var)

**Benchmark:**
- `-c, --clients` - Number of concurrent clients (default: 10)
- `-j, --threads` - Number of worker threads (default: 2)
- `-T, --time` - Duration in seconds (default: 60)
- `-s, --scale` - Scale factor for dataset size (default: 10)

**Output:**
- `--json` - Output results as JSON
- `--no-setup` - Skip database initialization

### Examples

**Compare two PostgreSQL instances:**
```bash
# Test primary
python3 postgres_bench.py -H primary.db -c 50 -T 120 --json > primary.json

# Test replica
python3 postgres_bench.py -H replica.db -c 50 -T 120 --json > replica.json

# Compare results
python3 -c "import json; p=json.load(open('primary.json')); r=json.load(open('replica.json')); print(f\"Primary TPS: {p['results']['tps']}\nReplica TPS: {r['results']['tps']}\")"
```

**Test with different scale factors:**
```bash
# Small dataset (~1GB)
python3 postgres_bench.py -s 10 -T 60

# Medium dataset (~10GB)
python3 postgres_bench.py -s 100 -T 120

# Large dataset (~100GB)
python3 postgres_bench.py -s 1000 -T 300
```

## Understanding Results

### Key Metrics

**TPS (Transactions Per Second)**
- Higher is better
- Indicates overall throughput
- Affected by hardware, configuration, and workload

**Latency Percentiles**
- **P50 (Median)**: 50% of transactions complete faster than this
- **P95**: 95% of transactions complete faster than this
- **P99**: 99% of transactions complete faster than this
- Lower is better, indicates responsiveness

**What to Look For:**
- ✅ High TPS with low latency = Good performance
- ⚠️ High TPS with high P99 = Inconsistent performance (tail latency)
- ❌ Low TPS with high latency = Bottleneck or misconfiguration

### Interpreting Scale Factor

The scale factor determines dataset size:
- `scale * 100,000` accounts
- `scale * 10` tellers  
- `scale` branches

Approximate sizes:
- `scale = 1` → ~16 MB
- `scale = 10` → ~160 MB
- `scale = 100` → ~1.6 GB
- `scale = 1000` → ~16 GB
- `scale = 6849` → ~100 GB (PostgresBench small)
- `scale = 34247` → ~500 GB (PostgresBench large)

## Workload Details

### TPC-B-like Transaction

Each transaction performs:
1. **UPDATE** account balance
2. **SELECT** account balance
3. **UPDATE** teller balance
4. **UPDATE** branch balance
5. **INSERT** history record

This simulates real-world patterns like:
- Bank account transactions
- Order processing
- Inventory updates
- Payment processing

### Why This Workload?

From [PostgresBench methodology](https://clickhouse.com/blog/postgresbench):
> "We use the TPC-B-like workload it includes out of the box, which simulates short concurrent transactions with frequent writes and updates. It is a reasonable proxy for common transactional patterns: payments, order processing, inventory updates, and similar workloads that hit the database hard with small, frequent writes."

## Comparison with pgbench

| Feature | pgbench | postgres_bench.py |
|---------|---------|-------------------|
| Language | C | Python |
| Dependencies | PostgreSQL client libs | psycopg2 |
| Workload | TPC-B, custom scripts | TPC-B-like |
| Output | Text | Text + JSON |
| Extensibility | Limited | Easy (Python) |
| Installation | Part of PostgreSQL | pip install |

**When to use this tool:**
- ✅ Need JSON output for automation
- ✅ Want to extend with custom metrics
- ✅ Python environment, no pgbench available
- ✅ Need to integrate into Python test suites

**When to use pgbench:**
- ✅ Maximum performance (C implementation)
- ✅ Standard tool, widely recognized
- ✅ Advanced features (prepared statements, custom scripts)
- ✅ Already installed with PostgreSQL

## Performance Tips

### PostgreSQL Configuration
For best benchmark results, consider tuning:
```sql
-- Memory settings (adjust for your RAM)
shared_buffers = '25%'
effective_cache_size = '75%'
work_mem = '64MB'
maintenance_work_mem = '1GB'

-- Checkpoint settings
checkpoint_timeout = '15min'
max_wal_size = '4GB'

-- Connection settings
max_connections = 200
```

### System Tuning
```bash
# Increase file descriptor limits
ulimit -n 65536

# Tune kernel parameters (Linux)
sysctl -w net.core.somaxconn=65535
sysctl -w net.ipv4.tcp_max_syn_backlog=65535
```

### Benchmark Best Practices
1. **Warm up** the database first (run a short test)
2. **Isolate** the test environment (no other load)
3. **Run multiple times** and average results
4. **Test at different scales** to understand scaling behavior
5. **Monitor system metrics** (CPU, I/O, memory) during tests

## Troubleshooting

### Connection Refused
```
✗ Database connection failed: connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused
```
**Solution:** Ensure PostgreSQL is running and accepting connections
```bash
pg_isready -h localhost -p 5432
# or
sudo systemctl status postgresql
```

### Authentication Failed
```
✗ Database connection failed: password authentication failed
```
**Solution:** Check credentials or use environment variables
```bash
export PGPASSWORD="yourpassword"
python3 postgres_bench.py -U youruser
```

### Out of Memory
```
✗ Setup failed: out of memory
```
**Solution:** Reduce scale factor or increase PostgreSQL memory limits

## Contributing

Contributions welcome! Areas for improvement:
- [ ] Support for custom SQL workloads
- [ ] Connection pooling options
- [ ] More detailed metrics (per-query breakdown)
- [ ] Comparison mode (run against multiple databases)
- [ ] Grafana/Prometheus integration
- [ ] Support for other databases (MySQL, etc.)

## License

MIT License - see LICENSE file for details

## References

- [PostgresBench by ClickHouse](https://postgresbench.clickhouse.com/)
- [ClickHouse Blog: PostgresBench](https://clickhouse.com/blog/postgresbench)
- [PostgreSQL pgbench Documentation](https://www.postgresql.org/docs/current/pgbench.html)
- [TPC-B Benchmark Specification](http://www.tpc.org/tpcb/)

## Acknowledgments

Inspired by:
- PostgreSQL's `pgbench` utility
- ClickHouse's PostgresBench methodology
- HN discussion on reproducible database benchmarks

---

**Note:** This is an independent implementation inspired by PostgresBench methodology, not affiliated with ClickHouse or PostgreSQL Global Development Group.
