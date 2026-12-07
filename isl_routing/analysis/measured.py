# Extract the measured flow while preserving packet metadata.

import copy

import numpy as np


PACKET_FIELDS = (
    'genTime',
    'endTime',
    'hops',
    'status',
    'packetEpisode',
    'packetFlow',
    'flowSeq',
    'originalPacketId',
    'packetDeadline',
    'packetInitialTtl',
)


def measured_view(R, flow=0):

    pf = getattr(R, 'packetFlow', None)

    if pf is None or int(getattr(R, 'numFlows', 1)) <= 1:
        return R

    keep = np.asarray(pf) == flow

    newId = np.full(
        R.numPackets,
        -1,
        dtype=np.int64
    )

    newId[keep] = np.arange(int(keep.sum()))

    V = copy.copy(R)

    # Preserve packet-level arrays.
    for name in PACKET_FIELDS:

        arr = getattr(R, name, None)

        if arr is not None and len(arr) == R.numPackets:

            setattr(
                V,
                name,
                np.asarray(arr)[keep]
            )

    # Preserve external GSL metadata only for flow 0.
    if getattr(R, 'externalMode', False):

        if flow == 0:

            V.externalPackets = (
                R.externalPackets.copy()
            )

        else:

            V.externalMode = False
            V.externalPackets = None

    # Filter and remap routing decision records.
    D = getattr(R, 'decisionLog', None)

    if D is not None and len(D):

        ids = D[:, 1].astype(np.int64)

        ok = (
            (ids >= 0)
            & (ids < R.numPackets)
        )

        ok[ok] = keep[ids[ok]]

        D2 = D[ok].copy()

        D2[:, 1] = newId[ids[ok]]

        V.decisionLog = D2

    V.numPackets = int(keep.sum())
    V.numFlows = 1
    V.measuredOnly = True

    return V


def scope_text(P):

    if int(getattr(P, 'numFlows', 1)) <= 1:
        return ''

    s, d = P.srcSat, P.dstSat

    return (
        f'측정 흐름 '
        f'({int(s[0])},{int(s[1])})'
        f'→({int(d[0])},{int(d[1])}) 기준'
    )