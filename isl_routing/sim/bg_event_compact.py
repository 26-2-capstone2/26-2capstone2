
"""
Memory-efficient event background traffic schedule.

Preserves:
- Original RandomState seed
- Original flow order
- Original Poisson sampling order
- Original active time intervals
- Original packet counts

Only the schedule storage representation is changed.
"""

import numpy as np


def compact_counts(values):
    """
    Select the smallest safe unsigned integer dtype.

    No clipping or overflow is permitted.
    """

    if values.size == 0:
        return values.astype(np.uint8)

    maximum = int(values.max())
    minimum = int(values.min())

    if minimum < 0:
        raise ValueError(
            "Negative background packet count"
        )

    for dtype in (
        np.uint8,
        np.uint16,
        np.uint32,
        np.uint64,
    ):
        if maximum <= np.iinfo(dtype).max:
            return values.astype(dtype)

    raise OverflowError(
        "Background packet count exceeds uint64"
    )


class CompactEventSchedule:
    """
    Compact event schedule with sequential step access.

    Full-duration flows are stored in dense compact arrays.
    Short-duration flows store only their active intervals.
    """

    def __init__(self, P):

        self.sim_time = int(P.simTime)
        self.num_flows = len(P.bgFlows)

        if len(P.bgEvents) != self.num_flows:
            raise ValueError(
                "Background event count mismatch"
            )

        if len(P.bgOnRate) != self.num_flows:
            raise ValueError(
                "Background rate count mismatch"
            )

        rng = np.random.RandomState(P.bgSeed)

        self.base_ids = []
        self.base_values = []

        self.event_values = {}
        self.start_events = {}
        self.end_events = {}

        self.active_events = {}

        self.last_step = 0
        self.stored_bytes = 0
        self.total_generated = 0

        for f, (a, b) in enumerate(P.bgEvents):

            a = max(int(a), 1)
            b = int(b)

            if b > self.sim_time:
                raise ValueError(
                    "Event exceeds simulation duration"
                )

            length = b - a + 1

            if length < 0:
                raise ValueError(
                    "Invalid event interval"
                )

            # Exactly the same RNG call and order
            # as the original make_event_schedule.

            values = rng.poisson(
                P.bgOnRate[f],
                size=length
            )

            self.total_generated += int(
                values.sum(dtype=np.int64)
            )

            values = compact_counts(values)

            self.stored_bytes += values.nbytes

            if length == 0:
                continue

            if a == 1 and b == self.sim_time:

                self.base_ids.append(f)
                self.base_values.append(values)

            else:

                self.event_values[f] = (a, values)

                self.start_events.setdefault(
                    a, []
                ).append(f)

                self.end_events.setdefault(
                    b + 1, []
                ).append(f)

        self.base_ids = np.asarray(
            self.base_ids,
            dtype=np.int64
        )

        if self.base_values:

            dtype = np.result_type(
                *[
                    values.dtype
                    for values in self.base_values
                ]
            )

            self.base_matrix = np.stack(
                self.base_values,
                axis=1
            ).astype(dtype, copy=False)

        else:

            self.base_matrix = np.empty(
                (self.sim_time, 0),
                dtype=np.uint8
            )

        self.base_values.clear()

        self.stored_bytes = (
            self.base_matrix.nbytes
            + self.base_ids.nbytes
            + sum(
                values.nbytes
                for _, values
                in self.event_values.values()
            )
        )

    def packets_at(self, t):
        """
        Return active flow IDs and packet counts at step t.

        Steps must be requested sequentially from 1.

        Returned flow IDs are sorted in ascending order,
        matching np.flatnonzero in the original engine.
        """

        t = int(t)

        if t != self.last_step + 1:
            raise ValueError(
                "Schedule requires sequential step access"
            )

        if not 1 <= t <= self.sim_time:
            raise IndexError(
                "Step outside simulation duration"
            )

        self.last_step = t

        # Remove events whose inclusive interval ended.

        for f in self.end_events.get(t, ()):

            self.active_events.pop(f, None)

        # Activate events starting at this step.

        for f in self.start_events.get(t, ()):

            self.active_events[f] = (
                self.event_values[f]
            )

        # Full-duration background flows.

        base_counts = self.base_matrix[t - 1]

        nonzero = np.flatnonzero(base_counts)

        base_flows = self.base_ids[nonzero]

        base_counts = base_counts[
            nonzero
        ].astype(np.int64)

        # Short-duration background flows.

        event_flows = []
        event_counts = []

        for f, (start, values) in (
            self.active_events.items()
        ):

            count = int(values[t - start])

            if count > 0:

                event_flows.append(f)
                event_counts.append(count)

        if not event_flows:

            return base_flows, base_counts

        flows = np.concatenate([
            base_flows,
            np.asarray(
                event_flows,
                dtype=np.int64
            )
        ])

        counts = np.concatenate([
            base_counts,
            np.asarray(
                event_counts,
                dtype=np.int64
            )
        ])

        # Preserve original ascending flow order.

        order = np.argsort(
            flows,
            kind="stable"
        )

        return flows[order], counts[order]

    def memory_report(self):

        dense_bytes = (
            self.num_flows
            * (self.sim_time + 1)
            * np.dtype(np.int64).itemsize
        )

        ratio = (
            self.stored_bytes / dense_bytes
            if dense_bytes else 0.0
        )

        return {
            "num_flows": self.num_flows,
            "sim_steps": self.sim_time,
            "base_flows": len(self.base_ids),
            "event_flows": len(self.event_values),
            "dense_bytes": dense_bytes,
            "compact_bytes": self.stored_bytes,
            "reduction_pct": 100.0 * (1.0 - ratio),
            "total_generated": self.total_generated,
        }


def make_compact_event_schedule(P):

    return CompactEventSchedule(P)
