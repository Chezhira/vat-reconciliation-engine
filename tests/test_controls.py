from dataclasses import replace

import pandas as pd
import pytest

from vat_reconciliation_engine.config_loader import load_config
from vat_reconciliation_engine.ingestion import load_sample_data
from vat_reconciliation_engine.reconciliation import build_reconciliation


def test_return_completeness():
    config = load_config("config/vat_generic.yml")
    data = load_sample_data("data/sample", config)
    original = data.vat_return
    extra = original.iloc[[0]].assign(amount=9999)
    for table in (pd.concat([original, extra]), pd.concat([extra, original]), original.iloc[1:]):
        with pytest.raises(ValueError, match="exactly one"):
            build_reconciliation(replace(data, vat_return=table), config)
    for value in (None, float("inf"), 0):
        table = original.copy()
        table.loc[0, "amount"] = value
        changed = replace(data, vat_return=table)
        if value == 0:
            assert build_reconciliation(changed, config).summary.return_output_vat == 0
        else:
            with pytest.raises(ValueError, match="amount"):
                build_reconciliation(changed, config)
