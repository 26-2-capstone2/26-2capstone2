
"""
GSL-ISL End-to-End Result Integration

Merge existing GSL and ISL simulation results
without changing either simulation algorithm.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def require(condition, message):

    if not condition:
        raise ValueError(message)


def require_columns(df, columns, name):

    missing = [
        c for c in columns
        if c not in df.columns
    ]

    require(
        not missing,
        f"{name}: missing columns {missing}"
    )


def validate_ids(df, name):

    ids = pd.to_numeric(
        df["packet_id"],
        errors="raise"
    )

    values = ids.to_numpy(dtype=float)

    require(
        np.isfinite(values).all(),
        f"{name}: nonfinite packet ID"
    )

    require(
        (
            (values > 0)
            & (values == np.floor(values))
            & (values <= 2**53)
        ).all(),
        f"{name}: invalid packet ID"
    )

    df["packet_id"] = ids.astype(np.int64)

    require(
        df["packet_id"].is_unique,
        f"{name}: duplicate packet ID"
    )


def validate_binary(df, column, name):

    require(
        df[column].isin([0, 1]).all(),
        f"{name}: invalid {column}"
    )


def validate_close(a, b, name, atol=1e-6):

    require(
        np.allclose(
            np.asarray(a, dtype=float),
            np.asarray(b, dtype=float),
            rtol=0,
            atol=atol
        ),
        f"{name}: numeric mismatch"
    )


def percentage(numerator, denominator):

    if denominator == 0:
        return None

    return float(
        100.0 * numerator / denominator
    )


def safe_mean(values):

    values = np.asarray(
        values,
        dtype=float
    )

    if values.size == 0:
        return None

    require(
        np.isfinite(values).all(),
        "Invalid delay value"
    )

    return float(values.mean())


def calculate_loss_runs(overall):

    ids = overall["packet_id"].to_numpy()

    lost = overall[
        "overall_lost"
    ].to_numpy(dtype=bool)

    runs = []

    start = None

    for i in range(len(ids)):

        if lost[i]:

            if start is None:
                start = i

        elif start is not None:

            runs.append({
                "loss_run_id": len(runs) + 1,
                "first_packet_id": int(ids[start]),
                "last_packet_id": int(ids[i - 1]),
                "length_packets": int(i - start)
            })

            start = None

    if start is not None:

        runs.append({
            "loss_run_id": len(runs) + 1,
            "first_packet_id": int(ids[start]),
            "last_packet_id": int(ids[-1]),
            "length_packets": int(len(ids) - start)
        })

    return pd.DataFrame(
        runs,
        columns=[
            "loss_run_id",
            "first_packet_id",
            "last_packet_id",
            "length_packets"
        ]
    )


def merge_e2e_results(
    gsl_file,
    common_file,
    isl_file,
    output_dir
):

    gsl_file = Path(gsl_file)
    common_file = Path(common_file)
    isl_file = Path(isl_file)
    output_dir = Path(output_dir)

    print("=" * 60)
    print("GSL-ISL END-TO-END RESULT INTEGRATION")
    print("=" * 60)

    # -------------------------------------------------
    # 1. Load simulation results
    # -------------------------------------------------

    gsl = pd.read_csv(gsl_file)
    common = pd.read_csv(common_file)
    isl = pd.read_csv(isl_file)

    print("[1/8] CSV loading: PASS")

    print("  GSL packets:", len(gsl))
    print("  Common packets:", len(common))
    print("  ISL packets:", len(isl))

    # -------------------------------------------------
    # 2. Validate required columns
    # -------------------------------------------------

    gsl_columns = [
        "packet_id",
        "generated",
        "received",
        "lost",
        "generationTime_s",
        "arrivalTime_s",
        "latency_ms",
        "onTime",
        "destinationSatelliteID"
    ]

    common_columns = [
        "packet_id",
        "generation_time_s",
        "isl_entry_time_s",
        "source_sat_id",
        "p_zero_based",
        "s_zero_based",
        "packet_size_bytes",
        "gsl_on_time",
        "gsl_delay_ms"
    ]

    isl_columns = common_columns + [
        "isl_delivered",
        "isl_status",
        "isl_delay_ms",
        "isl_exit_time_s",
        "total_delay_ms",
        "isl_drop_reason",
        "isl_engine_delay_ms",
        "quantization_delay_ms",
        "isl_injection_time_s"
    ]

    require_columns(
        gsl, gsl_columns, "GSL"
    )

    require_columns(
        common, common_columns, "Common"
    )

    require_columns(
        isl, isl_columns, "ISL"
    )

    print("[2/8] Required columns: PASS")

    # -------------------------------------------------
    # 3. Validate packet IDs and GSL accounting
    # -------------------------------------------------

    validate_ids(gsl, "GSL")
    validate_ids(common, "Common")
    validate_ids(isl, "ISL")

    gsl = gsl.sort_values(
        "packet_id"
    ).reset_index(drop=True)

    common = common.sort_values(
        "packet_id"
    ).reset_index(drop=True)

    isl = isl.sort_values(
        "packet_id"
    ).reset_index(drop=True)

    expected_ids = np.arange(
        1,
        len(gsl) + 1,
        dtype=np.int64
    )

    require(
        np.array_equal(
            gsl["packet_id"].to_numpy(),
            expected_ids
        ),
        "GSL packet IDs are not consecutive"
    )

    for column in [
        "generated",
        "received",
        "lost",
        "onTime"
    ]:

        validate_binary(
            gsl, column, "GSL"
        )

    require(
        (gsl["generated"] == 1).all(),
        "Unexpected non-generated GSL record"
    )

    require(
        (
            gsl["received"] + gsl["lost"] == 1
        ).all(),
        "GSL packet accounting mismatch"
    )

    require(
        (
            gsl["onTime"] <= gsl["received"]
        ).all(),
        "Invalid GSL on-time status"
    )

    gsl_received = gsl.loc[
        gsl["received"] == 1
    ].reset_index(drop=True)

    require(
        np.array_equal(
            gsl_received["packet_id"],
            common["packet_id"]
        ),
        "GSL received IDs != Common IDs"
    )

    require(
        np.array_equal(
            common["packet_id"],
            isl["packet_id"]
        ),
        "Common IDs != ISL IDs"
    )

    print("[3/8] Packet ID and accounting: PASS")

    # -------------------------------------------------
    # 4. Validate GSL-to-ISL interface
    # -------------------------------------------------

    pd.testing.assert_frame_equal(
        common[common_columns],
        isl[common_columns],
        check_dtype=False,
        check_exact=False,
        rtol=0,
        atol=1e-8
    )

    validate_close(
        gsl_received["generationTime_s"],
        common["generation_time_s"],
        "GSL generation time"
    )

    validate_close(
        gsl_received["arrivalTime_s"],
        common["isl_entry_time_s"],
        "GSL arrival / ISL entry"
    )

    validate_close(
        gsl_received["latency_ms"],
        common["gsl_delay_ms"],
        "GSL latency"
    )

    validate_close(
        gsl_received["destinationSatelliteID"],
        common["source_sat_id"],
        "GSL destination / ISL source"
    )

    validate_close(
        gsl_received["onTime"],
        common["gsl_on_time"],
        "GSL on-time status"
    )

    validate_binary(
        common, "gsl_on_time", "Common"
    )

    validate_binary(
        isl, "isl_delivered", "ISL"
    )

    require(
        isl["isl_status"].isin(
            [1, 2, 3, 4, 5]
        ).all(),
        "Unknown ISL final status"
    )

    require(
        (
            isl["isl_delivered"].astype(bool)
            == (isl["isl_status"] == 1)
        ).all(),
        "ISL delivered/status mismatch"
    )

    print("[4/8] GSL-ISL interface: PASS")

    # -------------------------------------------------
    # 5. Validate physical arrival and delay
    # -------------------------------------------------

    arrived = isl["isl_status"].isin([1, 2])

    physical = isl.loc[arrived]

    delay_columns = [
        "gsl_delay_ms",
        "isl_delay_ms",
        "total_delay_ms",
        "isl_engine_delay_ms",
        "quantization_delay_ms"
    ]

    for column in delay_columns:

        values = physical[
            column
        ].to_numpy(dtype=float)

        require(
            np.isfinite(values).all()
            and (values >= 0).all(),
            f"Invalid physical delay: {column}"
        )

    validate_close(
        physical["isl_delay_ms"],
        physical["isl_engine_delay_ms"]
        + physical["quantization_delay_ms"],
        "ISL delay decomposition",
        atol=1e-5
    )

    validate_close(
        physical["total_delay_ms"],
        physical["gsl_delay_ms"]
        + physical["isl_delay_ms"],
        "E2E delay decomposition",
        atol=1e-5
    )

    validate_close(
        physical["total_delay_ms"],
        (
            physical["isl_exit_time_s"]
            - physical["generation_time_s"]
        ) * 1000.0,
        "E2E timestamp consistency",
        atol=1e-3
    )

    print("[5/8] Delay consistency: PASS")

    # -------------------------------------------------
    # 6. Build complete E2E packet table
    # -------------------------------------------------

    overall = pd.DataFrame({

        "packet_id":
            gsl["packet_id"],

        "generation_time_s":
            gsl["generationTime_s"],

        "gsl_received":
            gsl["received"].astype(int),

        "gsl_on_time":
            gsl["onTime"].astype(int),

        "gsl_delay_ms":
            gsl["latency_ms"].where(
                gsl["received"] == 1
            )
    })

    if "lossCause" in gsl.columns:

        overall["gsl_loss_cause"] = (
            gsl["lossCause"]
        )

    isl_result = isl[[
        "packet_id",
        "isl_delivered",
        "isl_status",
        "isl_delay_ms",
        "total_delay_ms",
        "isl_drop_reason"
    ]].copy()

    isl_result = isl_result.rename(
        columns={
            "isl_delay_ms":
                "isl_arrival_delay_ms",

            "total_delay_ms":
                "e2e_arrival_delay_ms"
        }
    )

    overall = overall.merge(
        isl_result,
        on="packet_id",
        how="left",
        validate="one_to_one"
    )

    overall["isl_injected"] = (
        overall["isl_status"].notna()
    ).astype(int)

    require(
        (
            overall["isl_injected"]
            == overall["gsl_received"]
        ).all(),
        "GSL received / ISL injected mismatch"
    )

    overall["isl_status"] = (
        overall["isl_status"].astype("Int64")
    )

    overall["isl_delivered"] = (
        overall["isl_delivered"]
        .fillna(0)
        .astype(int)
    )

    overall["isl_physical_arrival"] = (
        overall["isl_status"].isin([1, 2])
    ).astype(int)

    overall["overall_delivered"] = (
        (overall["gsl_received"] == 1)
        & (overall["isl_delivered"] == 1)
    ).astype(int)

    overall["overall_lost"] = (
        1 - overall["overall_delivered"]
    )

    success = (
        overall["overall_delivered"] == 1
    )

    physical_arrival = (
        overall["isl_physical_arrival"] == 1
    )

    overall["isl_arrival_delay_ms"] = (
        overall["isl_arrival_delay_ms"]
        .where(physical_arrival)
    )

    overall["e2e_arrival_delay_ms"] = (
        overall["e2e_arrival_delay_ms"]
        .where(physical_arrival)
    )

    overall["isl_delay_ms"] = (
        overall["isl_arrival_delay_ms"]
        .where(success)
    )

    overall["total_delay_ms"] = (
        overall["e2e_arrival_delay_ms"]
        .where(success)
    )

    overall["loss_stage"] = np.select(
        [
            overall["gsl_received"] == 0,
            overall["overall_lost"] == 1
        ],
        [
            "GSL",
            "ISL"
        ],
        default="NONE"
    )

    overall.loc[
        overall["isl_injected"] == 0,
        "isl_drop_reason"
    ] = "NOT_INJECTED"

    print("[6/8] Complete E2E packet merge: PASS")

    # -------------------------------------------------
    # 7. Calculate E2E metrics
    # -------------------------------------------------

    generated = int(len(overall))

    gsl_success = int(
        overall["gsl_received"].sum()
    )

    gsl_lost = generated - gsl_success

    isl_success = int(
        overall["isl_delivered"].sum()
    )

    isl_lost = gsl_success - isl_success

    e2e_success = int(
        overall["overall_delivered"].sum()
    )

    e2e_lost = int(
        overall["overall_lost"].sum()
    )

    physical_count = int(
        overall["isl_physical_arrival"].sum()
    )

    require(
        generated == e2e_success + e2e_lost,
        "E2E accounting mismatch"
    )

    require(
        e2e_lost == gsl_lost + isl_lost,
        "E2E loss decomposition mismatch"
    )

    require(
        e2e_success == isl_success,
        "E2E success mismatch"
    )

    runs = calculate_loss_runs(overall)

    lengths = runs["length_packets"]

    require(
        int(lengths.sum()) == e2e_lost,
        "E2E loss run accounting mismatch"
    )

    burst2 = lengths[lengths >= 2]
    burst3 = lengths[lengths >= 3]

    metrics = {

        "generated_packets":
            generated,

        "gsl_received_packets":
            gsl_success,

        "gsl_lost_packets":
            gsl_lost,

        "gsl_plr_pct":
            percentage(gsl_lost, generated),

        "gsl_on_time_packets":
            int(gsl["onTime"].sum()),

        "gsl_late_received_packets":
            int(
                gsl_success - gsl["onTime"].sum()
            ),

        "isl_input_packets":
            gsl_success,

        "isl_on_time_packets":
            isl_success,

        "isl_physical_arrivals":
            physical_count,

        "isl_lost_packets":
            isl_lost,

        "isl_plr_pct":
            percentage(isl_lost, gsl_success),

        "isl_late_arrivals":
            int((isl["isl_status"] == 2).sum()),

        "isl_intermediate_deadline_losses":
            int((isl["isl_status"] == 3).sum()),

        "isl_overflow_losses":
            int((isl["isl_status"] == 4).sum()),

        "isl_ttl_losses":
            int((isl["isl_status"] == 5).sum()),

        "e2e_delivered_packets":
            e2e_success,

        "e2e_lost_packets":
            e2e_lost,

        "e2e_delivery_rate_pct":
            percentage(e2e_success, generated),

        "e2e_plr_pct":
            percentage(e2e_lost, generated),

        "mean_gsl_received_delay_ms":
            safe_mean(
                gsl_received["latency_ms"]
            ),

        "mean_isl_physical_delay_ms":
            safe_mean(
                physical["isl_delay_ms"]
            ),

        "mean_gsl_success_delay_ms":
            safe_mean(
                overall.loc[
                    success, "gsl_delay_ms"
                ]
            ),

        "mean_isl_success_delay_ms":
            safe_mean(
                overall.loc[
                    success, "isl_delay_ms"
                ]
            ),

        "mean_e2e_success_delay_ms":
            safe_mean(
                overall.loc[
                    success, "total_delay_ms"
                ]
            ),

        "mean_e2e_physical_delay_ms":
            safe_mean(
                overall.loc[
                    physical_arrival,
                    "e2e_arrival_delay_ms"
                ]
            ),

        "e2e_loss_run_count":
            int(len(runs)),

        "e2e_max_consecutive_loss":
            int(lengths.max())
            if len(lengths) else 0,

        "e2e_burst_count_ge2":
            int(len(burst2)),

        "e2e_mean_burst_ge2":
            safe_mean(burst2),

        "e2e_burst_count_ge3":
            int(len(burst3)),

        "e2e_mean_burst_ge3":
            safe_mean(burst3)
    }

    print("[7/8] E2E metrics and loss runs: PASS")

    # -------------------------------------------------
    # 8. Save final results
    # -------------------------------------------------

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    overall.to_csv(
        output_dir / "overall_packets.csv",
        index=False
    )

    runs.to_csv(
        output_dir / "overall_loss_runs.csv",
        index=False
    )

    pd.DataFrame([metrics]).to_csv(
        output_dir / "overall_metrics.csv",
        index=False
    )

    summary = {

        "definition": {
            "success":
                "GSL received and ISL on-time delivery",

            "additional_e2e_deadline":
                False,

            "success_delay":
                "GSL delay + ISL delay",

            "physical_arrival_statuses":
                [1, 2],

            "loss_run_order":
                "Original generated packet ID"
        },

        "input_files": {
            "gsl": str(gsl_file.resolve()),
            "common": str(common_file.resolve()),
            "isl": str(isl_file.resolve())
        },

        "metrics": metrics,

        "validation": "PASS"
    }

    with open(
        output_dir / "overall_summary.json",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            summary,
            f,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        )

    print("[8/8] Result file export: PASS")

    print()
    print("=" * 60)
    print("FINAL E2E METRICS")
    print("=" * 60)

    for key, value in metrics.items():

        if isinstance(value, float):

            print(f"{key}: {value:.8f}")

        else:

            print(f"{key}: {value}")

    print()
    print("Output directory:", output_dir.resolve())
    print("FINAL E2E VERIFICATION: PASS")

    return overall, metrics, runs


def main():

    parser = argparse.ArgumentParser(
        description="Merge GSL and ISL results"
    )

    parser.add_argument(
        "--gsl",
        required=True
    )

    parser.add_argument(
        "--common",
        required=True
    )

    parser.add_argument(
        "--isl",
        required=True
    )

    parser.add_argument(
        "--output-dir",
        required=True
    )

    args = parser.parse_args()

    merge_e2e_results(
        gsl_file=args.gsl,
        common_file=args.common,
        isl_file=args.isl,
        output_dir=args.output_dir
    )


if __name__ == "__main__":

    main()
