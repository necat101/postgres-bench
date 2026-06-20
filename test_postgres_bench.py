#!/usr/bin/env python3
"""
Test script for postgres_bench.py - validates functionality without PostgreSQL
"""

import sys
import os

# Add the script to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from postgres_bench import (
    BenchmarkConfig, 
    TransactionResult, 
    BenchmarkResults,
    PostgresBenchmark
)
import time


def test_data_structures():
    """Test data structure functionality"""
    print("Testing data structures...")
    
    # Test TransactionResult
    start = time.time()
    time.sleep(0.001)
    end = time.time()
    
    result = TransactionResult(start, end, True)
    assert result.latency > 0
    assert result.success == True
    print("✓ TransactionResult works")
    
    # Test BenchmarkConfig
    config = BenchmarkConfig(
        host="test",
        clients=10,
        duration=60
    )
    assert config.host == "test"
    assert config.clients == 10
    print("✓ BenchmarkConfig works")
    
    # Test BenchmarkResults
    results = BenchmarkResults(
        config=config,
        start_time=start,
        end_time=end
    )
    results.transactions.append(result)
    assert results.total_transactions == 1
    assert results.successful_transactions == 1
    assert results.tps > 0
    print("✓ BenchmarkResults works")
    
    # Test percentile calculation
    for i in range(100):
        results.transactions.append(
            TransactionResult(start, start + (i/1000), True)
        )
    
    p50 = results.get_percentile(50)
    p95 = results.get_percentile(95)
    p99 = results.get_percentile(99)
    
    assert p50 > 0
    assert p95 >= p50
    assert p99 >= p95
    print(f"✓ Percentiles work: p50={p50:.2f}ms, p95={p95:.2f}ms, p99={p99:.2f}ms")
    
    # Test to_dict
    data = results.to_dict()
    assert "config" in data
    assert "results" in data
    assert "timestamp" in data
    print("✓ Serialization works")
    
    return True


def test_benchmark_initialization():
    """Test benchmark initialization"""
    print("\nTesting benchmark initialization...")
    
    config = BenchmarkConfig()
    bench = PostgresBenchmark(config)
    
    assert bench.config == config
    assert bench.results is not None
    print("✓ PostgresBenchmark initializes correctly")
    
    return True


def main():
    print("=" * 70)
    print("PostgreSQL Benchmark - Self Test")
    print("=" * 70)
    print()
    
    try:
        test_data_structures()
        test_benchmark_initialization()
        
        print()
        print("=" * 70)
        print("✓ All self-tests PASSED!")
        print("=" * 70)
        print()
        print("The benchmark tool is ready to use.")
        print("To run against a real PostgreSQL instance:")
        print("  python3 postgres_bench.py -H localhost -U postgres -d testdb")
        print()
        return 0
        
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
