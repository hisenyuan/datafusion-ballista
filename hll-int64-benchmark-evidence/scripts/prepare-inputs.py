import hashlib
import sys
from pathlib import Path

import duckdb


output_dir = Path(sys.argv[1])
output_dir.mkdir(parents=True, exist_ok=True)

row_count = 1_000_000
connection = duckdb.connect()
connection.execute("SET threads = 1")

for name, distinct_count in (("unique", row_count), ("repeated", 80_000)):
    output = output_dir / f"{name}.parquet"
    query = f"""
        SELECT ((i % {distinct_count} * 104729 + 17041) % 2147483647)::BIGINT AS user_id,
               i::BIGINT AS payload
        FROM range({row_count}) AS rows(i)
        ORDER BY i
    """
    if not output.exists():
        connection.sql(query).write_parquet(str(output), compression="snappy")

    relation = connection.read_parquet(str(output))
    counts = relation.aggregate("count(*), count(user_id), count(distinct user_id)")
    assert relation.types == [duckdb.sqltypes.BIGINT, duckdb.sqltypes.BIGINT]
    assert counts.fetchone() == (row_count, row_count, distinct_count)
    with output.open("rb") as parquet:
        digest = hashlib.file_digest(parquet, "sha256").hexdigest()
    print(f"{name}: {row_count} rows, {distinct_count} distinct, SHA-256 {digest}")
