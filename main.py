from datetime import date
import argparse
from scripts.extract import run_extract
from scripts.transform import run_transform
from scripts.utils import get_env

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--crop", type=str, default="CORN")
    p.add_argument("--state", type=str, default=get_env("DEFAULT_REGION", "NC"))
    p.add_argument("--start-year", type=int, default=2019)
    p.add_argument("--end-year", type=int, default=2022)
    return p.parse_args()

if __name__ == "__main__":
    args = parse_args()
    # Step 2: extract raw CSVs
    run_extract(
        crop_name=args.crop,
        state_alpha=args.state,
        start_year=args.start_year,
        end_year=args.end_year,
    )
    # Step 3: transform → staged/curated CSVs
    run_transform(
        crop=args.crop,
        state=args.state,
        start_year=args.start_year,
        end_year=args.end_year,
    )
    print("ETL (extract + transform) completed ✅")
