#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Writes the Wrapped report of a year, docs/YYYY-wrapped.md.

The numbers come from the database and the closing paragraph from Claude, so
each run costs an API call and words the paragraph anew. Review the diff before
committing.

Usage:
    uv run year_wrapped.py             # The current year
    uv run year_wrapped.py 2025
    uv run year_wrapped.py 2024 2025
"""
import argparse
import calendar
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import archive
from archive import group_by_episode, ranking
from categories import category_page
from claude_summarizer import MODEL_NAME, ask_claude_for_summary
from page_text import escape_markdown

# Companies to track, with the emoji shown beside them
COMPANIES = {
    'Apple': '🍎', 'Meta': '👤', 'Google': '🔍', 'Netflix': '🎬', 'OpenAI': '🤖',
    'Amazon': '📦', 'Anthropic': '🤖', 'Microsoft': '💼', 'Tesla': '🚗', 'Nvidia': '🎮',
}
MEDALS = ['🥇', '🥈', '🥉']


@dataclass
class YearStats:
    """What a year of stored links adds up to. Rankings are (name, count), highest first."""
    year: int
    episodes: int           # with at least one link, each counted once
    show_episodes: int      # those with show links
    longread_episodes: int  # those with longreads
    days_covered: int       # days with show links
    show_links: int
    longreads: int
    show_sources: list
    longread_sources: list
    categories: list        # uncategorized links left out
    companies: list         # links whose title names the company
    titles: list            # (date, title) in date order
    last_date: str


def count_year(year, links):
    """Return the YearStats of a year. Raises ValueError if it has no links."""
    links = sorted((link for link in links if link.year == year), key=lambda link: (link.date, link.published))
    if not links:
        raise ValueError(f"No links stored for {year}")

    shows = [link for link in links if link.link_type == 'showlink']
    longreads = [link for link in links if link.link_type == 'longread']
    return YearStats(
        year=year,
        episodes=len(group_by_episode(links)),
        show_episodes=len(group_by_episode(shows)),
        longread_episodes=len(group_by_episode(longreads)),
        days_covered=len({link.date for link in shows}),
        show_links=len(shows),
        longreads=len(longreads),
        show_sources=ranking(link.source for link in shows),
        longread_sources=ranking(link.source for link in longreads),
        categories=ranking(link.category for link in links),
        companies=ranking(company for link in links for company in COMPANIES
                          if re.search(rf'\b{company}\b', link.title, re.I)),
        titles=[(link.date, link.title) for link in links],
        last_date=links[-1].date,
    )


def summarize_year(stats):
    """Ask Claude for the closing paragraph"""
    def names(ranked):
        return [name for name, _ in ranked[:10]]

    return ask_claude_for_summary(stats.year, stats.titles, {
        'Topics': names(stats.categories),
        'Companies named in titles': names(stats.companies),
    })


def write_report(year, links, docs_dir='docs', summarize=summarize_year):
    """Write the report and return its path. If anything fails, the existing report stays."""
    stats = count_year(year, links)
    page = _render(stats, summarize(stats))
    path = Path(docs_dir) / f'{year}-wrapped.md'
    path.write_text(page, encoding='utf-8')
    return path


# Rendering

def _render(stats, summary):
    year = stats.year
    total_links = stats.show_links + stats.longreads
    average_shows = _average(stats.show_links, stats.show_episodes)
    coverage = 100 * stats.days_covered / (366 if calendar.isleap(year) else 365)
    categorized = sum(count for _, count in stats.categories)
    show_sources = _escaped(stats.show_sources)
    longread_sources = _escaped(stats.longread_sources)
    last_date = date.fromisoformat(stats.last_date).strftime('%B %d, %Y')

    if stats.categories:
        topics = f"Topics covered across {categorized:,} categorized links:\n\n" + _table(
            ['Rank', 'Topic', 'Links', 'Percentage'],
            [(medal, name, f'{count:,}', f'{100 * count / categorized:.1f}%') for medal, name, count in _top_ten(
                [(f'[{name}]({category_page(name)})', count) for name, count in stats.categories])])
    else:
        topics = f"*AI categorization not available for {year}*"

    companies = _table(['Company', 'Mentions', 'Chart'], [
        (f"{COMPANIES[name] if place else '🏆'} **{name}**", f'**{count}**', '█' * (count // 5))
        for place, (name, count) in enumerate(stats.companies)])

    facts = []
    if stats.companies:
        facts.append("🏆 **Most Mentioned Company:** {}, named in {} titles".format(*stats.companies[0]))
    if show_sources:
        facts.append("📰 **Top Daily News Source:** {} with {} links".format(*show_sources[0]))
    if longread_sources:
        facts.append("📖 **Top Longreads Source:** {} ({} articles)".format(*longread_sources[0]))
    facts += [
        f"📊 **Links Per Episode:** An average of {average_shows:.1f} daily links kept listeners informed",
        f"📅 **Consistency:** {stats.show_episodes} daily episodes means coverage on most weekdays throughout the year",
        f"🎯 **Quality Curation:** {total_links:,} total links from premium sources",
    ]

    sections = [
        f'{{% include_relative _includes/wrapped-header.md year="{year}" %}}',
        "## 📅 Episodes & Coverage\n\n" + _table(['Metric', 'Count'], [
            ('**Episodes with Show Links**', f'{stats.show_episodes} episodes'),
            ('**Episodes with Longreads**', f'{stats.longread_episodes} episodes'),
            ('**Total Episodes**', f'**{stats.episodes} episodes**'),
            ('**Year Coverage**', f'**{coverage:.1f}%** of {year}')]),
        "## 🔗 Links Shared\n\n" + _table(['Category', 'Links', 'Average per Episode'], [
            ('**Daily Show Links**', f'{stats.show_links:,}', f'{average_shows:.1f} links/episode'),
            ('**Weekend Longreads**', f'{stats.longreads:,}',
             f'{_average(stats.longreads, stats.longread_episodes):.1f} links/episode'),
            ('**TOTAL**', f'**{total_links:,}**', '-')]),
        "## 📰 Top 10 Sources - Daily Show Links\n\n"
        + _table(['Rank', 'Source', 'Links'], _top_ten(show_sources)),
        "## 📚 Top 10 Sources - Weekend Longreads\n\n"
        + _table(['Rank', 'Source', 'Articles'], _top_ten(longread_sources)),
        "## 🎯 Top Topics (AI Categorization)\n\n" + topics,
        f"## 🏢 Big Tech Company Mentions\n\nLinks whose title names the company in {year}:\n\n" + companies,
        "## 💡 Fun Facts\n\n" + '\n'.join(f'- {fact}' for fact in facts),
        "## 📈 Key Takeaways\n\n" + escape_markdown(summary),
        f"_Covers episodes through {last_date}. Summary written by {MODEL_NAME}._",
    ]
    return '\n\n---\n\n'.join(sections) + '\n'


def _average(links, episodes):
    return links / episodes if episodes else 0


def _escaped(ranked):
    return [(escape_markdown(name), count) for name, count in ranked]


def _top_ten(ranked):
    """Return (rank, name, count) rows, with medals for the first three"""
    return [(MEDALS[place], f'**{name}**', count) if place < 3 else (place + 1, name, count)
            for place, (name, count) in enumerate(ranked[:10])]


def _table(headers, rows):
    """Cells are Markdown, so names from the notes must already be escaped"""
    lines = [headers, ['---'] * len(headers), *rows]
    return '\n'.join('| ' + ' | '.join(str(cell) for cell in line) + ' |' for line in lines)


def main():
    parser = argparse.ArgumentParser(description='Write the Wrapped report of one or more years')
    parser.add_argument('years', nargs='*', type=int, metavar='YEAR', help='Default: the current year')
    years = parser.parse_args().years or [archive.today().year]
    links = archive.read_archive()

    failed = []
    for year in years:
        try:
            print(f"✅ {write_report(year, links)}")
        except Exception as e:
            print(f"❌ {year}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(str(year))
    if failed:
        sys.exit(f"❌ These years failed and keep their previous report: {', '.join(failed)}")


if __name__ == '__main__':
    main()
