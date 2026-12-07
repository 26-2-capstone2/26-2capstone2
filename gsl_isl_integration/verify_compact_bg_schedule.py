
"""
Verify exact equivalence between original dense
and compact background event schedules.
"""

import sys

from pathlib import Path
from types import SimpleNamespace

import numpy as np


ROOT = Path(__file__).resolve().parent.parent

ISL_ROOT = ROOT / "isl_routing"

sys.path.insert(0, str(ISL_ROOT))


from sim.bg_event import make_event_schedule

from sim.bg_event_compact import (
    make_compact_event_schedule,
    compact_counts,
)

from config_isl import (
    config_isl,
    apply_bg_level,
)

from sim.build_grid import build_grid

from sim.bg_traffic import sample_hotspots


def verify_dtype():

    cases = [
        (0, np.uint8),
        (255, np.uint8),
        (256, np.uint16),
        (65535, np.uint16),
        (65536, np.uint32),
        (4294967296, np.uint64),
    ]

    for maximum, expected_dtype in cases:

        values = np.array(
            [0, maximum],
            dtype=np.int64
        )

        result = compact_counts(values)

        assert result.dtype == expected_dtype

        assert np.array_equal(
            values, result
        )

    print("Safe dtype conversion: PASS")


def verify_schedule(P, name):

    print()
    print("=" * 55)
    print(name)
    print("=" * 55)

    original = make_event_schedule(P)

    compact = make_compact_event_schedule(P)

    original_total = int(
        original.sum(dtype=np.int64)
    )

    restored_total = 0

    for t in range(1, P.simTime + 1):

        expected_flows = np.flatnonzero(
            original[:, t]
        )

        expected_counts = original[
            expected_flows, t
        ]

        flows, counts = compact.packets_at(t)

        assert np.array_equal(
            flows, expected_flows
        ), f"Flow order mismatch at step {t}"

        assert np.array_equal(
            counts, expected_counts
        ), f"Packet count mismatch at step {t}"

        assert np.array_equal(
            np.repeat(flows, counts),
            np.repeat(
                expected_flows,
                expected_counts
            )
        ), f"Packet sequence mismatch at step {t}"

        restored_total += int(counts.sum())

    assert restored_total == original_total

    assert compact.total_generated == original_total

    report = compact.memory_report()

    print("Flows:", report["num_flows"])
    print("Steps:", report["sim_steps"])
    print("Base flows:", report["base_flows"])
    print("Event flows:", report["event_flows"])

    print("Original packets:", original_total)
    print("Compact packets:", restored_total)

    print(
        "Original array MiB:",
        round(
            report["dense_bytes"] / 1024**2,
            3
        )
    )

    print(
        "Compact array MiB:",
        round(
            report["compact_bytes"] / 1024**2,
            3
        )
    )

    print(
        "Array memory reduction (%):",
        round(report["reduction_pct"], 3)
    )

    print("Flow order: PASS")
    print("Packet counts: PASS")
    print("Packet generation sequence: PASS")
    print("Total generated packets: PASS")

    print(name + ": PASS")


def verify_synthetic():

    P = SimpleNamespace()

    P.simTime = 1000

    P.bgSeed = 100001

    P.bgFlows = [
        ((0, 0), (0, 1))
        for _ in range(7)
    ]

    P.bgOnRate = [
        1.0,
        0.3,
        5.0,
        2.0,
        3.0,
        0.0,
        1.5,
    ]

    P.bgEvents = [
        (1, 1000),
        (1, 1000),
        (10, 100),
        (50, 300),
        (300, 1000),
        (1, 1000),
        (1000, 1000),
    ]

    verify_schedule(
        P,
        "Synthetic overlapping events"
    )


def verify_real(level, seed):

    P = config_isl()

    P.simTime = 10000

    P.bgMode = "event"

    P.bgEnable = True

    apply_bg_level(P, level)

    G = build_grid(P)

    sample_hotspots(P, G, seed)

    verify_schedule(
        P,
        f"Real event schedule: {level}, seed={seed}"
    )


def main():

    verify_dtype()

    verify_synthetic()

    for level in (
        "base",
        "high",
        "severe",
    ):

        verify_real(level, seed=1)

    print()
    print("=" * 55)

    print(
        "ALL COMPACT BACKGROUND "
        "SCHEDULE TESTS: PASS"
    )

    print("=" * 55)


if __name__ == "__main__":

    main()
