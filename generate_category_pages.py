#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Content for the category pages and sidebar; rebuild_all.py writes the files.
"""
from itertools import groupby

from categories import category_page


MONTH_NAMES = [
    '', 'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
]


def get_all_categories(links):
    """Return the categories that have links, by name."""
    return sorted({link.category for link in links if link.category})


def render_category_page(links, category):
    """Return the content of a category's page: its links by year and month, newest first."""
    lines = []

    # Jekyll front matter
    lines.append('---')
    lines.append(f'title: {category}')
    lines.append('layout: category')
    lines.append('---')
    lines.append('')

    # Include header
    lines.append('{% include categories/header.md %}')
    lines.append('')

    links = [link for link in links if link.category == category]
    for year, links_of_year in groupby(links, key=lambda link: link.year):
        lines.append(f'## {year}')
        lines.append('')

        for month, links_of_month in groupby(links_of_year, key=lambda link: link.month):
            lines.append(f'### {MONTH_NAMES[int(month[5:])]}')
            lines.append('')

            for link in links_of_month:
                if link.source:
                    lines.append(f"- [{link.title}]({link.url}) ({link.source})")
                else:
                    lines.append(f"- [{link.title}]({link.url})")

            lines.append('')

    return '\n'.join(lines)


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
