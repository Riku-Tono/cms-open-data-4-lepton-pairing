"""Numerical replay of Stage C from run_stage_c_comparison.py in v3.0_5r."""

import math
import statistics


EVENTS = (
    "1:120:35708", "1:122:36379", "1:120:35957", "1:120:35803",
    "1:119:35470", "1:120:35808", "1:119:35590", "1:120:35878",
    "1:120:35766", "1:122:36334", "1:121:36153", "1:120:35872",
    "1:122:36357", "1:121:36234", "1:121:36059", "1:120:35793",
)
CHANNELS = {event: ("4e" if index < 8 else "4mu") for index, event in enumerate(EVENTS)}


class JobWideStop(RuntimeError):
    pass


def validate_payloads(prediction_payload: dict, target_payload: dict) -> tuple[list, list]:
    if (
        prediction_payload.get("status") != "PASS"
        or prediction_payload.get("fixed_events") != list(EVENTS)
        or target_payload.get("status") != "PASS"
        or target_payload.get("fixed_events") != list(EVENTS)
    ):
        raise JobWideStop("Stage P/T top-level status or fixed-event order mismatch")
    predictions = prediction_payload.get("predictions")
    targets = target_payload.get("targets")
    if not isinstance(predictions, list) or not isinstance(targets, list):
        raise JobWideStop("Stage P/T comparison arrays are absent")
    if len(predictions) != len(EVENTS) or len(targets) != len(EVENTS):
        raise JobWideStop("Stage P/T comparison arrays are not fixed-16")
    for order, (event, prediction, target) in enumerate(
        zip(EVENTS, predictions, targets), 1
    ):
        expected_channel = CHANNELS[event]
        if (
            prediction.get("event_id") != event
            or target.get("event_id") != event
            or prediction.get("channel") != expected_channel
            or target.get("channel") != expected_channel
            or prediction.get("pass") != "fixed_run_1"
            or target.get("pass") != "fixed_run_1"
            or prediction.get("status") not in {"PREDICTED", "NA"}
            or target.get("status") not in {"TARGETED", "NA"}
        ):
            raise JobWideStop(f"Stage P/T identity/channel/status mismatch at row {order}")
        d_lin = prediction.get("d_lin_sigma")
        if not isinstance(d_lin, (int, float)) or not math.isfinite(d_lin) or d_lin <= 0:
            raise JobWideStop(f"invalid Stage P d_lin at row {order}")
        target_d_lin = target.get("d_lin_sigma")
        if target_d_lin is not None and target_d_lin != d_lin:
            raise JobWideStop(f"Stage P/T d_lin mismatch at row {order}")
    return predictions, targets


def comparison_pass(predictions: list, targets: list) -> dict:
    rows = []
    delta_values = []
    counts = {"IMPROVED": 0, "TIED": 0, "WORSE": 0}
    na_reasons = []
    for order, (event, prediction, target) in enumerate(
        zip(EVENTS, predictions, targets), 1
    ):
        p_status = prediction["status"]
        t_status = target["status"]
        paired = p_status == "PREDICTED" and t_status == "TARGETED"
        row = {
            "selection_order": order,
            "event_id": event,
            "channel": CHANNELS[event],
            "stage_p_status": p_status,
            "stage_p_na_reason": prediction.get("reason"),
            "stage_t_status": t_status,
            "stage_t_na_reason": target.get("reason"),
            "primary_paired": paired,
            "comparison_status": "PAIRED" if paired else "NA",
            "d_lin_sigma": prediction["d_lin_sigma"],
            "d_quad_sigma": None,
            "d_ray_sigma": None,
            "E_lin": None,
            "E_quad": None,
            "DeltaE": None,
            "signed_quadratic_residual": None,
            "improvement": None,
        }
        if paired:
            d_lin = float(prediction["d_lin_sigma"])
            d_quad = prediction.get("d_ray_quadratic_sigma")
            d_ray = target.get("d_ray_sigma")
            if not all(
                isinstance(value, (int, float))
                and math.isfinite(value)
                and value > 0.0
                for value in (d_lin, d_quad, d_ray)
            ):
                raise JobWideStop(f"invalid paired distance for {event}")
            e_lin = abs(d_lin - d_ray) / d_ray
            e_quad = abs(d_quad - d_ray) / d_ray
            delta_e = e_lin - e_quad
            residual = (d_quad - d_ray) / d_ray
            if e_quad < e_lin:
                improvement = "IMPROVED"
            elif e_quad == e_lin:
                improvement = "TIED"
            else:
                improvement = "WORSE"
            counts[improvement] += 1
            delta_values.append(delta_e)
            row.update(
                {
                    "d_quad_sigma": d_quad,
                    "d_ray_sigma": d_ray,
                    "E_lin": e_lin,
                    "E_quad": e_quad,
                    "DeltaE": delta_e,
                    "signed_quadratic_residual": residual,
                    "improvement": improvement,
                }
            )
        else:
            na_reasons.append(
                {
                    "selection_order": order,
                    "event_id": event,
                    "stage_p_status": p_status,
                    "stage_p_na_reason": prediction.get("reason"),
                    "stage_t_status": t_status,
                    "stage_t_na_reason": target.get("reason"),
                }
            )
        rows.append(row)
    paired_count = len(delta_values)
    return {
        "rows": rows,
        "summary": {
            "fixed_event_count": len(EVENTS),
            "primary_paired_event_count": paired_count,
            "na_event_count": len(EVENTS) - paired_count,
            "improvement_counts": counts,
            "median_DeltaE": statistics.median(delta_values) if delta_values else None,
            "na_reasons": na_reasons,
            "descriptive_d_lin_E_quad": [
                {
                    "selection_order": row["selection_order"],
                    "event_id": row["event_id"],
                    "channel": row["channel"],
                    "d_lin_sigma": row["d_lin_sigma"],
                    "E_quad": row["E_quad"],
                }
                for row in rows
            ],
        },
    }
