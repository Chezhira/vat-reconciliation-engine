from __future__ import annotations

from decimal import Decimal, InvalidOperation

import pandas as pd

from vat_reconciliation_engine.exceptions import exception_row


def find_data_quality_exceptions(data) -> list[dict]:
    rows: list[dict] = []

    missing_sales_refs = data.sales[data.sales["tax_invoice_ref"].isna()]
    for record in missing_sales_refs.to_dict("records"):
        rows.append(
            exception_row(
                "Missing tax invoice reference",
                "sales",
                record["invoice_id"],
                record["vat_amount"],
                "Sales VAT invoice has no tax invoice reference.",
            )
        )

    missing_supplier_vat = data.purchases[data.purchases["supplier_vat_number"].isna()]
    for record in missing_supplier_vat.to_dict("records"):
        rows.append(
            exception_row(
                "Missing supplier VAT number",
                "purchases",
                record["invoice_id"],
                record["vat_amount"],
                "Purchase VAT invoice has no supplier VAT number.",
            )
        )

    duplicate_sales = data.sales[data.sales.duplicated("invoice_id", keep=False)]
    for record in duplicate_sales.to_dict("records"):
        rows.append(
            exception_row(
                "Duplicate invoice number",
                "sales",
                record["invoice_id"],
                record["vat_amount"],
                "Sales invoice number appears more than once.",
            )
        )

    unclaimed_input = data.purchases[
        (data.purchases["vat_amount"] > 0)
        & (data.purchases["claimed_in_return"].astype(str).str.lower() != "true")
    ]
    for record in unclaimed_input.to_dict("records"):
        rows.append(
            exception_row(
                "Unclaimed input VAT",
                "purchases",
                record["invoice_id"],
                record["vat_amount"],
                "Recoverable VAT exists but is not claimed in the return sample.",
            )
        )

    return rows


def money(value) -> Decimal:
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid VAT amount") from exc
    if not result.is_finite() or result.adjusted() > 16 or result.as_tuple().exponent < -2:
        raise ValueError("Expected a finite VAT amount with at most two decimal places")
    return result


def return_amount(vat_return: pd.DataFrame, box_code: str) -> Decimal:
    codes = vat_return["box_code"].astype("string").str.strip().str.upper()
    matches = vat_return.loc[codes == box_code.strip().upper(), "amount"]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one VAT return row for {box_code}")
    return money(matches.iloc[0])
