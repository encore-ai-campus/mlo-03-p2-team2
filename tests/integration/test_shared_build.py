from datetime import date
from importlib import import_module

import pyarrow as pa
import pyarrow.parquet as pq


def test_calendar_conversion_accepts_multiple_parquet_row_groups():
    normalization=import_module('src.domains.04_license.normalization')
    result=normalization.transform(pa.chunked_array([['01/01/2024'],['01/01/9999']]),'calendar_date')
    assert result.to_pylist()==[date(2024,1,1),date(9999,1,1)]
