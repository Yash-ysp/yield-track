import argparse
from pathlib import Path
from scripts.extract import run_extract
from scripts.transform import run_transform
from scripts.load import run_load

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crop", required=True, help="e.g., CORN, WHEAT")
    ap.add_argument("--state", required=True, help="e.g., NC, AZ")
    ap.add_argument("--start-year", type=int, required=True)
    ap.add_argument("--end-year", type=int, required=True)
    args = ap.parse_args()

    print("🚀 Starting ETL process...")

    # 1) Extract
    run_extract(args.crop, args.state, args.start_year, args.end_year)
    print("✅ Extraction complete.")

    # 2) Transform
    run_transform(args.crop, args.state, args.start_year, args.end_year)
    print("✅ Transformation complete.")

    # 3) Load
    curated_files = sorted(Path("data/curated").glob(f"fact_yield_weather_{args.crop.upper()}_{args.state.upper()}_{args.start_year}_{args.end_year}.csv"))
    if not curated_files:
        raise SystemExit("❌ No curated CSV found. Did transform run?")
    run_load(str(curated_files[-1]))
    print("✅ Load complete.")

    print("🎉 ETL process finished successfully!")

if __name__ == "__main__":
    main()
