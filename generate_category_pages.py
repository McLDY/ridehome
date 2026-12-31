#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Content for the category pages and sidebar; rebuild_all.py writes the files.
"""
import sqlite3
from datetime import datetime

from categories import category_page


MONTH_NAMES = [
    '', 'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
]


def get_links_for_category(db_path, category_name):
    """
    Query database for links in a category, grouped by year and month.

    Returns:
        dict: {year: {month: [links]}} with years and months in descending order
    """
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()

        cursor.execute('''
            SELECT date, title, url, source
            FROM links
            WHERE ai_category = ?
            ORDER BY date_unix DESC
        ''', (category_name,))

        rows = cursor.fetchall()

    result = {}
    for row in rows:
        date_str, title, url, source = row
        date = datetime.strptime(date_str, '%Y-%m-%d')
        year = date.year
        month = date.month

        if year not in result:
            result[year] = {}
        if month not in result[year]:
            result[year][month] = []

        result[year][month].append({
            'date': date_str,
            'title': title,
            'url': url,
            'source': source
        })

    return result


def generate_category_markdown(grouped_links, category_name):
    """
    Generate markdown content for a category page.

    Args:
        grouped_links: dict {year: {month: [links]}}
        category_name: str category name for the page title

    Returns:
        str: Complete markdown content with front matter
    """
    lines = []

    # Jekyll front matter
    lines.append('---')
    lines.append(f'title: {category_name}')
    lines.append('layout: category')
    lines.append('---')
    lines.append('')

    # Include header
    lines.append('{% include categories/header.md %}')
    lines.append('')

    # Years in descending order
    for year in sorted(grouped_links.keys(), reverse=True):
        lines.append(f'## {year}')
        lines.append('')

        # Months in descending order
        for month in sorted(grouped_links[year].keys(), reverse=True):
            month_name = MONTH_NAMES[month]
            lines.append(f'### {month_name}')
            lines.append('')

            # Links within month (already sorted by date descending from DB query)
            for link in grouped_links[year][month]:
                if link['source']:
                    lines.append(f"- [{link['title']}]({link['url']}) ({link['source']})")
                else:
                    lines.append(f"- [{link['title']}]({link['url']})")

            lines.append('')

    return '\n'.join(lines)


def get_all_categories(db_path):
    """Get list of all categories that have links."""
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT ai_category
            FROM links
            WHERE ai_category IS NOT NULL
            ORDER BY ai_category
        ''')
        return [row[0] for row in cursor.fetchall()]


def render_category_page(db_path, category):
    """Return the content of a category's page."""
    return generate_category_markdown(get_links_for_category(db_path, category), category)


def render_sidebar(categories):
    """Return the category sidebar shared by pages at different depths."""
    lines = []
    lines.append('<aside class="category-sidebar">')
    lines.append('  <h2>Categories</h2>')
    lines.append('  <ul>')

    for category in categories:
        lines.append(f'    <li><a href="/ridehome/{category_page(category)}">{category}</a></li>')

    lines.append('  </ul>')
    lines.append('</aside>')

    return '\n'.join(lines) + '\n'
