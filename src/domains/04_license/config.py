"""Domain 04 names used by the current shared pipeline."""
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
DOMAIN = "04_license"
TABLES = ("business_licenses", "food_inspections")

def parquet_name(name):
    return f"04_{name}.parquet"
