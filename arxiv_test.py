#!/usr/bin/env python3
"""
Fetch filtered arXiv publications from hep-th, with defaults.

If --start or --end are omitted, defaults are:
    start: 30 days ago
    end: today

Examples:
    python fetch_arxiv.py --keywords "string theory,AdS/CFT" --pdf
    python fetch_arxiv.py --start 2025-01-01 --end 2025-01-31 --keywords "integrability"
"""

import arxiv
import os
import datetime
import argparse
import pandas as pd

def parse_args():
    parser = argparse.ArgumentParser(description="Download arXiv hep-th papers with filtering")
    parser.add_argument("--start", required=False, help="Start date (YYYY-MM-DD). Default = 30 days ago")
    parser.add_argument("--end", required=False, help="End date (YYYY-MM-DD). Default = today")
    parser.add_argument("--keywords", default="", help="Comma-separated keywords (in title or abstract)")
    parser.add_argument("--out", default="hep-th_papers", help="Output folder")
    parser.add_argument("--max", type=int, default=200, help="Max results to fetch from arXiv")
    parser.add_argument("--pdf", action="store_true", help="Download PDFs as well")
    return parser.parse_args()

def default_dates():
    """Return default (start, end) date strings: end = today, start = end - 30 days."""
    today = datetime.datetime.utcnow().date()
    start = today - datetime.timedelta(days=30)
    return start.isoformat(), today.isoformat()

def main():
    args = parse_args()

    # Determine start/end dates, with defaults
    if args.start:
        start_str = args.start
    else:
        default_start, _ = default_dates()
        start_str = default_start

    if args.end:
        end_str = args.end
    else:
        _, default_end = default_dates()
        end_str = default_end

    # Parse to datetime
    try:
        start_dt = datetime.datetime.fromisoformat(start_str)
    except ValueError:
        raise ValueError(f"Invalid --start date format: {start_str}. Use YYYY-MM-DD")

    try:
        end_dt = datetime.datetime.fromisoformat(end_str)
    except ValueError:
        raise ValueError(f"Invalid --end date format: {end_str}. Use YYYY-MM-DD")

    if start_dt > end_dt:
        raise ValueError(f"Start date {start_dt} is after end date {end_dt}")

    keywords = [k.strip().lower() for k in args.keywords.split(",") if k.strip()]

    os.makedirs(args.out, exist_ok=True)

    # Build search query
    search = arxiv.Search(
        query="cat:hep-th",
        max_results=args.max,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    client = arxiv.Client()

    records = []
    any_fetched = False

    for result in client.results(search):
        any_fetched = True
        # published is an aware datetime; convert to naive for comparison, or compare with tz
        pub_dt = result.published
        # If it's timezone-aware, convert to UTC or strip tzinfo depending on needs
        # For simplicity:
        pub_dt_naive = pub_dt.replace(tzinfo=None)

        # Date filter
        if not (start_dt <= pub_dt_naive <= end_dt):
            continue

        # Keyword filter
        if keywords:
            text = (result.title + " " + result.summary).lower()
            if not any(kw in text for kw in keywords):
                continue

        # If matches
        paper_id = result.entry_id.split("/")[-1]
        safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in result.title)[:80]

        # Save metadata
        meta_file = os.path.join(args.out, f"{paper_id}_{safe_title}.txt")
        with open(meta_file, "w", encoding="utf-8") as f:
            f.write(f"Title: {result.title}\n")
            f.write(f"Authors: {', '.join(a.name for a in result.authors)}\n")
            f.write(f"Published: {result.published}\n")
            f.write(f"Updated: {result.updated}\n")
            f.write(f"Summary: {result.summary}\n")
            f.write(f"URL: {result.entry_id}\n")

        print(f"[✓] {paper_id}: {result.title}")

        # PDF if requested
        if args.pdf:
            pdf_path = os.path.join(args.out, f"{paper_id}.pdf")
            result.download_pdf(filename=pdf_path)
            print(f"[↓] Downloaded PDF: {pdf_path}")

        records.append({
            "id": paper_id,
            "title": result.title,
            "authors": ", ".join(a.name for a in result.authors),
            "published": result.published.isoformat(),
            "updated": result.updated.isoformat(),
            "summary": result.summary,
            "url": result.entry_id
        })

    if not any_fetched:
        print("Warning: No papers fetched from arXiv — check your query specification.")

    if records:
        df = pd.DataFrame(records)
        csv_path = os.path.join(args.out, "summary.csv")
        df.to_csv(csv_path, index=False)
        print(f"[✓] Saved summary.csv with {len(records)} records.")
    else:
        print("No matching papers found for the given filters.")

if __name__ == "__main__":
    main()

