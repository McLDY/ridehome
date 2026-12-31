#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate status section for homepage showing:
- Last run date/time
- Total links archived (showlinks and longreads)
- Top 3 sources from last 6 months
- Top 3 topics from last 6 months
"""
from datetime import datetime, timedelta, timezone

from archive import PACIFIC_TZ, ranking
from categories import category_page
from page_text import escape_html


def get_status_data(links, today):
    """
    Return the archive's statistics.

    Returns:
        dict with keys: last_run, total_showlinks, total_longreads,
        top_sources, top_topics
    """
    six_months_ago = (today - timedelta(days=180)).isoformat()
    recent = [link for link in links if link.date >= six_months_ago]

    # The last time a link was stored. SQLite writes "YYYY-MM-DD HH:MM:SS" in UTC.
    last_run = max((link.stored_at for link in links if link.stored_at), default=None)
    if last_run:
        last_run = datetime.fromisoformat(last_run).replace(tzinfo=timezone.utc).astimezone(PACIFIC_TZ)
    else:
        last_run = datetime.now(PACIFIC_TZ)

    return {
        'last_run': last_run,
        'total_showlinks': sum(link.link_type == 'showlink' for link in links),
        'total_longreads': sum(link.link_type == 'longread' for link in links),
        'top_sources': ranking(link.source for link in recent)[:3],
        'top_topics': ranking(link.category for link in recent)[:3],  # uncategorized links left out
    }


def format_status_section(status_data):
    """
    Format status data as HTML with 3-column responsive grid layout.

    Args:
        status_data: dict from get_status_data()

    Returns:
        str: HTML formatted status section with semantic markup and accessibility
    """
    last_run = status_data['last_run'].strftime("%B %d, %Y at %I:%M %p %Z")

    # Build source list
    sources_html = ""
    for i, (source, count) in enumerate(status_data['top_sources'], 1):
        sources_html += f'        <li><span class="stat-label">{escape_html(source)}</span> <span class="stat-value">({count:,} links)</span></li>\n'

    # Build topics list
    topics_html = ""
    for i, (topic, count) in enumerate(status_data['top_topics'], 1):
        topics_html += f'        <li><a href="{category_page(topic)}" class="stat-label">{topic}</a> <span class="stat-value">({count:,} links)</span></li>\n'

    status = f"""<section class="status-section" aria-labelledby="status-heading">
  <h2 id="status-heading">Current Status</h2>
  <p class="status-updated">Last Updated: <time datetime="{status_data['last_run'].isoformat()}">{last_run}</time></p>

  <div class="status-grid">
    <div class="status-card">
      <h3>Archive Size</h3>
      <ul class="status-list">
        <li><span class="stat-label">Show Links</span> <span class="stat-value stat-number">{status_data['total_showlinks']:,}</span></li>
        <li><span class="stat-label">Weekend Longreads</span> <span class="stat-value stat-number">{status_data['total_longreads']:,}</span></li>
      </ul>
    </div>

    <div class="status-card">
      <h3>Top Sources <span class="stat-period">(Last 6 Months)</span></h3>
      <ol class="status-list">
{sources_html}      </ol>
    </div>

    <div class="status-card">
      <h3>Top Topics <span class="stat-period">(Last 6 Months)</span></h3>
      <ol class="status-list">
{topics_html}      </ol>
    </div>
  </div>
</section>"""

    return status
