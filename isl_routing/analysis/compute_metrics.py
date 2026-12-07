# Performance metrics for standalone and integrated ISL simulations.

from types import SimpleNamespace

import numpy as np

from analysis.burst_loss import burst_info


def compute_metrics(R, P):

    status = R.status

    onTime = status == 1

    reachedDst = (status == 1) | (status == 2)

    numPackets = R.numPackets

    M = SimpleNamespace()

    M.routeName = R.routeName
    M.genRate = R.genRate
    M.epsilon = R.epsilon

    M.generated = numPackets

    M.onTime = int(onTime.sum())

    M.lateAtDst = int((status == 2).sum())
    M.lateMid = int((status == 3).sum())
    M.overflow = int((status == 4).sum())
    M.ttlExpired = int((status == 5).sum())

    # Average Latency

    if reachedDst.any():

        M.avgLatency_ms = float(
            np.mean(
                R.endTime[reachedDst]
                - R.genTime[reachedDst]
            )
        ) * P.stepTime * 1e3

    else:

        M.avgLatency_ms = float('nan')

    # Packet Loss Rate

    numLost = int(numPackets - onTime.sum())

    M.lossRate = (
        float(numLost / numPackets)
        if numPackets
        else float('nan')
    )

    # Throughput

    M.throughput_Mbps = float(
        onTime.sum()
        * P.packetSize
        * 8
        / (P.simTime * P.stepTime)
        / 1e6
    )

    # On-time Delivery Rate

    M.onTimeRate = (
        float(onTime.sum() / numPackets)
        if numPackets
        else float('nan')
    )

    # Consecutive Packet Loss Length

    B = burst_info(R, P)

    M.maxConsecLoss = (
        int(B.runLen.max())
        if B.runLen.size
        else 0
    )

    # Burst Loss Metrics

    lens = B.table[:, 4]

    M.burstMinLen = B.minLen

    M.burstCount = int(len(lens))

    M.burstLossPackets = int(lens.sum())

    M.burstLossRate = (
        float(lens.sum() / numPackets)
        if numPackets
        else float('nan')
    )

    M.burstShareOfLoss = (
        float(lens.sum() / numLost)
        if numLost
        else 0.0
    )

    M.avgBurstLen = (
        float(lens.mean())
        if lens.size
        else 0.0
    )

    M.burstPerMin = float(
        len(lens)
        / (
            P.simTime
            * P.stepTime
            / 60
            * getattr(R, 'numFlows', 1)
        )
    )

    # Route Change Count

    D = R.decisionLog[
        R.decisionLog[:, 23] == 1, :
    ]

    paths = [None] * numPackets

    # A packet already at its destination has a zero-hop path.
    for packet_id in np.flatnonzero(
        reachedDst & (R.hops == 0)
    ):

        paths[packet_id] = ()

    # Handle empty routing decision records safely.
    if len(D):

        D = D[
            np.lexsort(
                (D[:, 2], D[:, 1])
            )
        ]

        pktIdx = D[:, 1].astype(int)

        satNode = (
            D[:, 3] * P.satsPerPlane
            + D[:, 4]
        ).astype(int)

        first = np.concatenate(
            [
                [0],
                np.flatnonzero(
                    np.diff(pktIdx)
                ) + 1
            ]
        )

        last = np.concatenate(
            [
                first[1:],
                [len(pktIdx)]
            ]
        )

        for f, l in zip(first, last):

            paths[pktIdx[f]] = tuple(
                satNode[f:l]
            )

    reachedIds = np.flatnonzero(reachedDst)

    numChanges = 0

    for j in range(1, len(reachedIds)):

        sameEp = (
            not hasattr(R, 'packetEpisode')
            or
            R.packetEpisode[reachedIds[j]]
            ==
            R.packetEpisode[reachedIds[j - 1]]
        )

        if (
            sameEp
            and
            paths[reachedIds[j]]
            !=
            paths[reachedIds[j - 1]]
        ):

            numChanges += 1

    M.routeChanges = numChanges

    # Average Hop Count

    M.avgHops = (
        float(np.mean(R.hops[reachedDst]))
        if reachedDst.any()
        else float('nan')
    )

    # Background Traffic Statistics

    M.bgGenerated = int(R.bg['generated'])

    M.bgDelivered = int(R.bg['delivered'])

    M.bgOverflow = int(R.bg['overflow'])

    M.bgTtlExpired = int(R.bg['ttlExpired'])

    M.bgSrcDrop = int(R.bg['srcDrop'])

    return M