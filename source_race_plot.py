#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Source race: the homepage section comparing the top news sources month by month.

Content for a plain HTML table of links per month; rebuild_all.py writes the file.
docs/assets/js/source-race.js reads that table and draws the interactive chart;
without JavaScript the table remains.
"""
from collections import Counter
from datetime import datetime

import archive
from page_text import escape_html

TOP_N = 5              # show sources that ranked this high in any month
LOOKBACK_MONTHS = 24   # including the current month


def render_race_plot(links, today=None):
    """Return the section's HTML, or None without any sources to show."""
    months = _last_months(today or archive.today())
    shown = [link for link in links if link.source and months[0] <= link.month <= months[-1]]
    counts = Counter((link.month, link.source) for link in shown)
    by_total = [source for source, _ in archive.ranking(link.source for link in shown)]

    # A source that led in one month belongs in the race even if its total is low
    top = set()
    for month in months:
        ranked = sorted(by_total, key=lambda source: -counts[month, source])  # ties stay in order of total
        top.update(source for source in ranked[:TOP_N] if counts[month, source])
    sources = [source for source in by_total if source in top]
    if not sources:
        return None

    # No blank lines: this is included in a Markdown page
    lines = [
        '<section class="source-race-section" id="source-race" aria-labelledby="race-heading">',
        '  <h2 id="race-heading">Source Trends</h2>',
        f'  <p class="status-updated">Links per month for sources that reached the top {TOP_N} '
        f'in any of the last {LOOKBACK_MONTHS} months.</p>',
        '  <details class="race-data" open>',
        '    <summary>Data table</summary>',
        '    <div class="race-table-scroll">',
        '      <table>',
        '        <thead>',
        '          <tr><th scope="col">Month</th>'
        + ''.join(f'<th scope="col">{escape_html(src)}</th>' for src in sources) + '</tr>',
        '        </thead>',
        '        <tbody>',
    ]
    for month in months:
        label = datetime.strptime(month, '%Y-%m').strftime('%b %Y')
        cells = ''.join(f'<td>{counts[month, src]}</td>' for src in sources)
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


def _last_months(today):
    """Return the months shown as YYYY-MM, oldest first."""
    current = today.year * 12 + today.month - 1
    return [f'{n // 12:04d}-{n % 12 + 1:02d}' for n in range(current - LOOKBACK_MONTHS + 1, current + 1)]
