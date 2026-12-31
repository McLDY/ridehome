#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate year-based markdown pages from the archive.
Content for all-links-YYYY.md and longreads-YYYY.md; rebuild_all.py writes the files.
"""
from datetime import datetime

from archive import group_by_episode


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


def generate_markdown_content(year, links, config):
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
    for (date, episode_title), date_links in group_by_episode(links).items():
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
            if link.source:
                parts.append(f"  * [{link.title}]({link.url}) ({link.source})")
            else:
                parts.append(f"  * [{link.title}]({link.url})")

        # Triple newline between entries
        parts.append('')
        parts.append('')
        parts.append('')

    # Close main content div
    parts.append('</div>')  # .page-main-content
    parts.append('')

    # Add category sidebar (only for showlinks)
    if config['link_type'] == 'showlink':
        parts.append('{% include categories/sidebar.html %}')

    parts.append('</div>')  # .page-with-sidebar
    parts.append('')

    return '\n'.join(parts)


def render_year_page(links, year, page_type):
    """Return the content of one year page; page_type is a key of PAGE_CONFIGS."""
    config = PAGE_CONFIGS[page_type]
    links = [link for link in links if link.year == year and link.link_type == config['link_type']]
    return generate_markdown_content(year, links, config)
