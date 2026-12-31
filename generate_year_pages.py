#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate year-based markdown pages from database.
Content for all-links-YYYY.md and longreads-YYYY.md; rebuild_all.py writes the files.
"""
import sqlite3
from datetime import datetime


# Configuration for each page type
PAGE_CONFIGS = {
    'showlinks': {
        'output_prefix': 'all-links',
        'link_type': 'showlink',
        'header_template': 'showlinks-header.md',
        'deprecation_notice': None,  # Removed: already in header include
        'header_spacing': '\n\n',  # Double newline after date header
        'frontmatter': None,
        'include_episode_title': True,  # Show episode titles for showlinks
    },
    'longreads': {
        'output_prefix': 'longreads',
        'link_type': 'longread',
        'header_template': 'longreads-header.md',
        'deprecation_notice': None,
        'header_spacing': '\n',  # Single newline after date header
        'frontmatter': '---\ntitle: Weekend Longreads {year}\n---\n',
        'include_episode_title': False,  # No episode titles for longreads
    }
}


def get_available_years(db_path='ridehome.db'):
    """
    Query database for all years with data.

    Returns:
        dict: {link_type: [year1, year2, ...]}
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT link_type, strftime('%Y', date) as year
        FROM links
        GROUP BY link_type, year
        ORDER BY year DESC
    """)

    results = {}
    for link_type, year in cursor.fetchall():
        if link_type not in results:
            results[link_type] = []
        results[link_type].append(int(year))

    conn.close()
    return results


def get_links_for_year(db_path, year, link_type):
    """
    Query all links for a given year and type.

    Returns:
        list of dicts with keys: date, title, url, source, episode_title
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT date, title, url, source, episode_title
        FROM links
        WHERE link_type = ?
          AND strftime('%Y', date) = ?
        ORDER BY date DESC, date_unix DESC, id
    """, (link_type, str(year)))

    links = []
    for row in cursor.fetchall():
        links.append({
            'date': row[0],
            'title': row[1],
            'url': row[2],
            'source': row[3],
            'episode_title': row[4]
        })

    conn.close()
    return links


def format_date_header(date_str, year, episode_title=None, include_episode_title=False):
    """
    Format date header from ISO date string with optional episode title.

    Args:
        date_str: ISO format date string (YYYY-MM-DD)
        year: Year to include in output
        episode_title: Optional episode title to append
        include_episode_title: If True, include episode title in header

    Returns:
        str: Formatted header like "**Monday, January 06 2026 - Episode Title**"
    """
    dt = datetime.fromisoformat(date_str)
    header = f"**{dt.strftime('%A, %B %d')} {year}**"

    if include_episode_title and episode_title:
        header = f"**{dt.strftime('%A, %B %d')} {year} - {episode_title}**"

    return header


def group_links_by_episode(links):
    """
    Group links by episode. Two episodes can share a date.

    Returns:
        dict: {(date_str, episode_title): [link1, link2, ...]}, in the order given
    """
    grouped = {}
    for link in links:
        grouped.setdefault((link['date'], link.get('episode_title')), []).append(link)

    return grouped


def generate_markdown_content(year, link_type, links, config, db_path='ridehome.db'):
    """
    Generate complete markdown content for a year page.

    Returns:
        str: Complete markdown file content
    """
    parts = []

    # Add frontmatter if specified
    if config['frontmatter']:
        parts.append(config['frontmatter'].format(year=year))
        parts.append('')

    # Add Jekyll include directive
    parts.append(f"{{% include_relative _includes/{config['header_template']} %}}")
    parts.append('')

    # Add deprecation notice if specified
    if config['deprecation_notice']:
        parts.append(config['deprecation_notice'])
        parts.append('')

    # Add AUTO-GENERATED marker
    parts.append('<!-- AUTO-GENERATED CONTENT BELOW -->')
    parts.append('')

    # Start two-column layout with sidebar
    parts.append('<div class="page-with-sidebar" markdown="1">')
    parts.append('<div class="page-main-content" markdown="1">')
    parts.append('')

    # One section per episode, newest first (the order of `links`)
    for (date, episode_title), date_links in group_links_by_episode(links).items():
        # Date header
        header = format_date_header(
            date,
            year,
            episode_title=episode_title,
            include_episode_title=config.get('include_episode_title', False)
        )
        parts.append(header)
        parts.append(config['header_spacing'].rstrip())  # Remove trailing newlines (we'll add them consistently)

        # Links as markdown list
        for link in date_links:
            title = link['title']
            url = link['url']
            source = link['source']

            if source:
                parts.append(f"  * [{title}]({url}) ({source})")
            else:
                parts.append(f"  * [{title}]({url})")

        # Triple newline between entries
        parts.append('')
        parts.append('')
        parts.append('')

    # Close main content div
    parts.append('</div>')  # .page-main-content
    parts.append('')

    # Add category sidebar (only for showlinks)
    if link_type == 'showlink':
        parts.append('{% include categories/sidebar.html %}')

    parts.append('</div>')  # .page-with-sidebar
    parts.append('')

    return '\n'.join(parts)


def render_year_page(db_path, year, page_type):
    """Return the content of one year page; page_type is a key of PAGE_CONFIGS."""
    config = PAGE_CONFIGS[page_type]
    links = get_links_for_year(db_path, year, config['link_type'])
    return generate_markdown_content(year, config['link_type'], links, config, db_path)
