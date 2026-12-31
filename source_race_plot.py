#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Source race: the homepage section comparing the top news sources month by month.

Writes a plain HTML table of links per month. docs/assets/js/source-race.js reads
that table and draws the interactive chart; without JavaScript the table remains.

Usage:
    uv run source_race_plot.py           # Generate (rebuild_all.py does this too)
    uv run source_race_plot.py --top 15  # Sources that ever reached the top 15
"""
import argparse
import os
import sqlite3
import sys
from datetime import datetime, date
from html import escape

DEFAULT_DB = 'ridehome.db'
DEFAULT_OUTPUT = 'docs/_includes/source-race.html'
DEFAULT_TOP_N = 5
DEFAULT_LOOKBACK = 24
MIN_MONTH_TOTAL = 50  # exclude first month if too few links (likely a partial month)


def get_top_sources(db_path, n=DEFAULT_TOP_N, lookback_months=DEFAULT_LOOKBACK):
    """Return list of (source, total_count) for the top N sources in the lookback window."""
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            """
            SELECT source, COUNT(*) AS total
            FROM links
            WHERE source IS NOT NULL
              AND date >= date('now', ?)
            GROUP BY source
            ORDER BY total DESC
            LIMIT ?
            """,
            (f'-{lookback_months} months', n)
        ).fetchall()
    finally:
        conn.close()


def get_ever_top_n_sources(db_path, n=DEFAULT_TOP_N, lookback_months=DEFAULT_LOOKBACK):
    """Return sources that ranked in the top N for at least one month.

    Produces a richer horse-race set than a static top-N by total: sources
    that dominated in specific months appear even if they averaged lower.
    Results are sorted by total links descending for consistent color assignment.
    """
    pool_rows = get_top_sources(db_path, n=50, lookback_months=lookback_months)
    if not pool_rows:
        return []
    pool = [s for s, _ in pool_rows]
    pool_totals = dict(pool_rows)

    monthly = get_monthly_counts(db_path, pool, lookback_months)
    all_months = _all_months_in_range(lookback_months)

    ever_top = set()
    for month in all_months:
        ranked = sorted(pool, key=lambda s: monthly[s].get(month, 0), reverse=True)
        for src in ranked[:n]:
            if monthly[src].get(month, 0) > 0:
                ever_top.add(src)

    return sorted(ever_top, key=lambda s: pool_totals.get(s, 0), reverse=True)


def _all_months_in_range(lookback_months):
    """Return sorted list of 'YYYY-MM' strings for the last N months, oldest first."""
    today = date.today()
    months = []
    year, month = today.year, today.month
    for _ in range(lookback_months):
        months.append(f'{year:04d}-{month:02d}')
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()
    return months


def get_monthly_counts(db_path, sources, lookback_months=DEFAULT_LOOKBACK):
    """
    Return dict {source: {month: count}} for every month in the lookback window.
    Months with no links for a source are zero-filled.
    """
    if not sources:
        return {}

    placeholders = ','.join('?' * len(sources))
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            f"""
            SELECT strftime('%Y-%m', date) AS month, source, COUNT(*) AS cnt
            FROM links
            WHERE source IS NOT NULL
              AND date >= date('now', ?)
              AND source IN ({placeholders})
            GROUP BY month, source
            ORDER BY month
            """,
            [f'-{lookback_months} months'] + list(sources)
        ).fetchall()
    finally:
        conn.close()

    all_months = _all_months_in_range(lookback_months)
    result = {src: {m: 0 for m in all_months} for src in sources}
    for month, source, count in rows:
        if month in result.get(source, {}):
            result[source][month] = count
    return result


def render_race_plot(
    db_path=DEFAULT_DB,
    top_n=DEFAULT_TOP_N,
    lookback_months=DEFAULT_LOOKBACK,
):
    """Return the section's HTML, or None if there is too little data. The same data gives the same text."""
    source_names = get_ever_top_n_sources(db_path, top_n, lookback_months)
    if not source_names:
        print('No source data found.')
        return None

    monthly = get_monthly_counts(db_path, source_names, lookback_months)
    all_months = _all_months_in_range(lookback_months)

    # Drop the first month if it looks like a partial boundary month
    if sum(monthly[src][all_months[0]] for src in source_names) < MIN_MONTH_TOTAL:
        all_months = all_months[1:]
    if not all_months:
        print('Not enough monthly data to plot.')
        return None

    # No blank lines: this is included in a Markdown page
    lines = [
        '<section class="source-race-section" id="source-race" aria-labelledby="race-heading">',
        '  <h2 id="race-heading">Source Trends</h2>',
        f'  <p class="status-updated">Links per month for sources that reached the top {top_n} '
        f'in any of the last {lookback_months} months.</p>',
        '  <details class="race-data" open>',
        '    <summary>Data table</summary>',
        '    <div class="race-table-scroll">',
        '      <table>',
        '        <thead>',
        '          <tr><th scope="col">Month</th>'
        + ''.join(f'<th scope="col">{escape(src)}</th>' for src in source_names) + '</tr>',
        '        </thead>',
        '        <tbody>',
    ]
    for month in all_months:
        label = datetime.strptime(month, '%Y-%m').strftime('%b %Y')
        cells = ''.join(f'<td>{monthly[src][month]}</td>' for src in source_names)
        lines.append(f'          <tr><th scope="row">{label}</th>{cells}</tr>')
    lines += [
        '        </tbody>',
        '      </table>',
        '    </div>',
        '  </details>',
        '</section>',
        """<script src="{{ '/assets/js/source-race.js' | relative_url }}" defer></script>""",
    ]
    return '\n'.join(lines) + '\n'


def generate_race_plot(output_path=DEFAULT_OUTPUT, **options):
    """Save the section; options are those of render_race_plot."""
    content = render_race_plot(**options)
    if content is None:
        return
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'  ✓ Saved: {output_path}')


def main():
    parser = argparse.ArgumentParser(
        description='Generate the homepage section comparing top news sources over time',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run source_race_plot.py              # Generate
  uv run source_race_plot.py --top 15     # Show top 15 sources
        """,
    )
    parser.add_argument('--db', default=DEFAULT_DB)
    parser.add_argument('--output', default=DEFAULT_OUTPUT)
    parser.add_argument('--top', type=int, default=DEFAULT_TOP_N, dest='top_n',
                        help='Include sources that ever ranked this high in any month (default: 5)')
    parser.add_argument('--lookback', type=int, default=DEFAULT_LOOKBACK)
    args = parser.parse_args()

    if not os.path.exists(args.db):
        print(f'Error: database not found: {args.db}')
        sys.exit(1)

    generate_race_plot(
        db_path=args.db,
        output_path=args.output,
        top_n=args.top_n,
        lookback_months=args.lookback,
    )


if __name__ == '__main__':
    main()
