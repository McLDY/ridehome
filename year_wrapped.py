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
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from categories import category_page
from claude_summarizer import MODEL_NAME, ask_claude_for_summary

# Pacific timezone for The Ride Home podcast
PACIFIC_TZ = ZoneInfo("America/Los_Angeles")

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


def count_year(year, db_path='ridehome.db'):
    """Return the YearStats of a year. Raises ValueError if it has no links."""
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute('''
            SELECT date, episode_title, link_type, title, source, ai_category
            FROM links WHERE date LIKE ? ORDER BY date, date_unix, id
        ''', (f'{year}-%',)).fetchall()
    if not rows:
        raise ValueError(f"No links stored for {year}")

    shows = [row for row in rows if row[2] == 'showlink']
    longreads = [row for row in rows if row[2] == 'longread']
    titles = [(row[0], row[3]) for row in rows]
    return YearStats(
        year=year,
        episodes=_count_episodes(rows),
        show_episodes=_count_episodes(shows),
        longread_episodes=_count_episodes(longreads),
        days_covered=len({row[0] for row in shows}),
        show_links=len(shows),
        longreads=len(longreads),
        show_sources=_ranking(row[4] for row in shows),
        longread_sources=_ranking(row[4] for row in longreads),
        categories=_ranking(row[5] for row in rows),
        companies=_ranking(company for _, title in titles for company in COMPANIES
                           if re.search(rf'\b{company}\b', title, re.I)),
        titles=titles,
        last_date=rows[-1][0],
    )


def _count_episodes(rows):
    # Two episodes can share a day
    return len({(row[0], row[1]) for row in rows})


def _ranking(names):
    """Count the names that aren't empty; ties go in name order"""
    return sorted(Counter(filter(None, names)).items(), key=lambda item: (-item[1], item[0]))


def summarize_year(stats):
    """Ask Claude for the closing paragraph"""
    def names(ranking):
        return [name for name, _ in ranking[:10]]

    return ask_claude_for_summary(stats.year, stats.titles, {
        'Topics': names(stats.categories),
        'Companies named in titles': names(stats.companies),
    })


def write_report(year, db_path='ridehome.db', docs_dir='docs', summarize=summarize_year):
    """Write the report and return its path. If anything fails, the existing report stays."""
    stats = count_year(year, db_path)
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
    if stats.show_sources:
        facts.append("📰 **Top Daily News Source:** {} with {} links".format(*stats.show_sources[0]))
    if stats.longread_sources:
        facts.append("📖 **Top Longreads Source:** {} ({} articles)".format(*stats.longread_sources[0]))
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
        + _table(['Rank', 'Source', 'Links'], _top_ten(stats.show_sources)),
        "## 📚 Top 10 Sources - Weekend Longreads\n\n"
        + _table(['Rank', 'Source', 'Articles'], _top_ten(stats.longread_sources)),
        "## 🎯 Top Topics (AI Categorization)\n\n" + topics,
        f"## 🏢 Big Tech Company Mentions\n\nLinks whose title names the company in {year}:\n\n" + companies,
        "## 💡 Fun Facts\n\n" + '\n'.join(f'- {fact}' for fact in facts),
        "## 📈 Key Takeaways\n\n" + summary,
        f"_Covers episodes through {last_date}. Summary written by {MODEL_NAME}._",
    ]
    return '\n\n---\n\n'.join(sections) + '\n'


def _average(links, episodes):
    return links / episodes if episodes else 0


def _top_ten(ranking):
    """Return (rank, name, count) rows, with medals for the first three"""
    return [(MEDALS[place], f'**{name}**', count) if place < 3 else (place + 1, name, count)
            for place, (name, count) in enumerate(ranking[:10])]


def _table(headers, rows):
    lines = [headers, ['---'] * len(headers), *rows]
    return '\n'.join('| ' + ' | '.join(str(cell).replace('|', '\\|') for cell in line) + ' |' for line in lines)


def main():
    parser = argparse.ArgumentParser(description='Write the Wrapped report of one or more years')
    parser.add_argument('years', nargs='*', type=int, metavar='YEAR', help='Default: the current year')
    years = parser.parse_args().years or [datetime.now(PACIFIC_TZ).year]

    failed = []
    for year in years:
        try:
            print(f"✅ {write_report(year)}")
        except Exception as e:
            print(f"❌ {year}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(str(year))
    if failed:
        sys.exit(f"❌ These years failed and keep their previous report: {', '.join(failed)}")


if __name__ == '__main__':
    main()
