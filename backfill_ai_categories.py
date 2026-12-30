#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Backfill AI categorization for all links in the database.

The daily update already categorizes whatever is outstanding. Use this for bulk
work, a dry run or a different model. The work itself is in link_categorizer.

Usage:
    # Dry run (show what would be done, no API calls)
    python3 backfill_ai_categories.py --dry-run

    # Process first 100 titles (test run)
    python3 backfill_ai_categories.py --limit 100

    # Process all uncategorized titles
    python3 backfill_ai_categories.py

    # Use Sonnet model instead of Haiku (higher quality, 3x cost)
    python3 backfill_ai_categories.py --model sonnet

Cost estimate:
    - Haiku (default): ~$1.50 for all 13,833 titles
    - Sonnet: ~$4.50 for all 13,833 titles
"""
import os
import sys
import argparse
from claude_categorizer import DEFAULT_MODEL
from link_categorizer import categorize_links, find_uncategorized


# Model configurations
MODELS = {
    'haiku': DEFAULT_MODEL,
    'sonnet': 'claude-sonnet-4-5-20250929'
}


def estimate_cost(num_titles, model='haiku'):
    """
    Estimate the cost of categorizing titles.

    Args:
        num_titles: Number of titles to categorize
        model: 'haiku' or 'sonnet'

    Returns:
        float: Estimated cost in USD
    """
    # Average tokens per title: ~9
    # System prompt: ~90 tokens
    # User prompt overhead: ~20 tokens per batch

    # For 100 titles:
    # Input: 90 + 20 + (100 * 9) = ~1,010 tokens
    # Output: ~1,000 tokens (10 tokens per categorization)

    avg_input_per_100 = 1010
    avg_output_per_100 = 1000

    batches = (num_titles + 99) // 100  # Round up

    total_input = batches * avg_input_per_100
    total_output = batches * avg_output_per_100

    # Pricing per million tokens
    if model == 'haiku':
        input_price = 1.00 / 1_000_000
        output_price = 5.00 / 1_000_000
    else:  # sonnet
        input_price = 3.00 / 1_000_000
        output_price = 15.00 / 1_000_000

    cost = (total_input * input_price) + (total_output * output_price)
    return cost


def backfill_categories(batch_size=100, limit=None, model='haiku',
                       dry_run=False, db_path='ridehome.db'):
    """
    Main backfill function.

    Args:
        batch_size: Number of titles to process per API call
        limit: Optional limit on total titles to process
        model: 'haiku' or 'sonnet'
        dry_run: If True, only show what would be done
        db_path: Path to database

    Returns:
        dict with statistics
    """
    # Check for API key
    if not dry_run and not os.environ.get('ANTHROPIC_API_KEY'):
        print("❌ Error: ANTHROPIC_API_KEY not set")
        print("   Set it in your .env file or environment")
        return None

    # Get uncategorized links
    print(f"📊 Finding uncategorized links...")
    links = find_uncategorized(db_path, limit)

    if not links:
        print("✓ All links are already categorized!")
        return {'total': 0, 'processed': 0, 'cost': 0.0}

    print(f"   Found {len(links):,} links to categorize")

    # Estimate cost
    model_name = MODELS[model]
    estimated_cost = estimate_cost(len(links), model)
    print(f"\n💰 Cost Estimate:")
    print(f"   Model: {model_name}")
    print(f"   Titles: {len(links):,}")
    print(f"   Batches: {(len(links) + batch_size - 1) // batch_size}")
    print(f"   Estimated cost: ${estimated_cost:.2f}")

    if dry_run:
        print(f"\n🔍 DRY RUN - No API calls will be made")
        print(f"\nFirst 5 titles to be categorized:")
        for i, (link_id, title) in enumerate(links[:5], 1):
            print(f"   {i}. {title[:70]}")
        return {'total': len(links), 'processed': 0, 'cost': 0.0}

    # Confirm with user
    response = input(f"\nProceed with categorization? (y/N): ")
    if response.lower() != 'y':
        print("❌ Cancelled")
        return None

    print(f"\n🚀 Starting categorization...")
    result = categorize_links(db_path, model=model_name, limit=limit, batch_size=batch_size)

    print(f"\n" + "=" * 60)
    print(f"Backfill Complete")
    print(f"=" * 60)
    print(f"Total processed: {result.categorized:,} links")
    print(f"Estimated cost: ${estimated_cost:.2f}")

    if result.leftovers:
        print(f"\n⚠️  Still uncategorized: {len(result.leftovers):,} links")
        if result.error:
            print(f"   Last error: {result.error}")
        print(f"   The next run will try them again")

    return {
        'total': len(links),
        'processed': result.categorized,
        'remaining': len(result.leftovers),
        'cost': estimated_cost
    }


def main():
    """CLI entry point"""
    parser = argparse.ArgumentParser(
        description='Backfill AI categorization for links',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument('--batch-size', type=int, default=100,
                       help='Number of titles per API call (default: 100)')
    parser.add_argument('--limit', type=int,
                       help='Limit total number of titles to process (for testing)')
    parser.add_argument('--model', choices=['haiku', 'sonnet'], default='haiku',
                       help='Claude model to use (default: haiku)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be done without making API calls')
    parser.add_argument('--db', default='ridehome.db',
                       help='Path to database file (default: ridehome.db)')

    args = parser.parse_args()

    print("=" * 60)
    print("Backfill AI Categorization")
    print("=" * 60)
    print()

    result = backfill_categories(
        batch_size=args.batch_size,
        limit=args.limit,
        model=args.model,
        dry_run=args.dry_run,
        db_path=args.db
    )

    if result is None:
        sys.exit(1)

    if result['processed'] > 0:
        print(f"\n✓ Successfully categorized {result['processed']:,} links")
        sys.exit(0)
    else:
        sys.exit(0)


if __name__ == '__main__':
    main()
