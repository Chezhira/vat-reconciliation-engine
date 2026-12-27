from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from vat_reconciliation_engine.exceptions import as_exception_frame, exception_row
from vat_reconciliation_engine.vat_rules import find_data_quality_exceptions, money, return_amount


@dataclass(frozen=True)
class ReconciliationSummary:
    calculated_output_vat: float
    return_output_vat: float
    output_vat_variance: float
    calculated_input_vat: float
    return_input_vat: float
    input_vat_variance: float
    gl_control_balance: float
    expected_gl_balance: float
    gl_control_variance: float


@dataclass(frozen=True)
class ReconciliationResult:
    summary: ReconciliationSummary
    return_reconciliation: list[dict]
    exceptions: pd.DataFrame


def build_reconciliation(data, config: dict) -> ReconciliationResult:
    mapping = config["return_box_mapping"]
    threshold = float(config["thresholds"]["material_variance"])

    if mapping["output_vat"].strip().upper() == mapping["input_vat"].strip().upper():
        raise ValueError("Output and input VAT require different boxes")
    output_vat = sum(map(money, data.sales["vat_amount"]))
    claimed = data.purchases["claimed_in_return"].astype(str).str.lower() == "true"
    input_vat = sum(map(money, data.purchases.loc[claimed, "vat_amount"]))
    return_output_vat = return_amount(data.vat_return, mapping["output_vat"])
    return_input_vat = return_amount(data.vat_return, mapping["input_vat"])

    gl_balance = sum(map(money, data.gl["credit"])) - sum(map(money, data.gl["debit"]))
    # Compare accruals only. Payments and refunds remain separate reconciling items.
    expected_gl_balance = output_vat - input_vat

    summary = ReconciliationSummary(
        calculated_output_vat=float(output_vat),
        return_output_vat=float(return_output_vat),
        output_vat_variance=float(output_vat - return_output_vat),
        calculated_input_vat=float(input_vat),
        return_input_vat=float(return_input_vat),
        input_vat_variance=float(input_vat - return_input_vat),
        gl_control_balance=float(gl_balance),
        expected_gl_balance=float(expected_gl_balance),
        gl_control_variance=float(gl_balance - expected_gl_balance),
    )

    return_reconciliation = [
        {
            "rule": "VAT return output mismatch",
            "source_amount": summary.calculated_output_vat,
            "return_amount": summary.return_output_vat,
            "variance": summary.output_vat_variance,
        },
        {
            "rule": "VAT return input mismatch",
            "source_amount": summary.calculated_input_vat,
            "return_amount": summary.return_input_vat,
            "variance": summary.input_vat_variance,
        },
        {
            "rule": "GL control account variance",
            "source_amount": summary.expected_gl_balance,
            "return_amount": summary.gl_control_balance,
            "variance": summary.gl_control_variance,
        },
    ]

    exception_rows = find_data_quality_exceptions(data)
    for item in return_reconciliation:
        if abs(float(item["variance"])) > threshold:
            exception_rows.append(
                exception_row(
                    item["rule"],
                    "reconciliation",
                    item["rule"],
                    item["variance"],
                    "Variance exceeds configured materiality threshold.",
                )
            )

    return ReconciliationResult(
        summary=summary,
        return_reconciliation=return_reconciliation,
        exceptions=as_exception_frame(exception_rows),
    )
