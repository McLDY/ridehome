#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reads the archive: every stored link, newest first.

The pages work on these links and never query the database, so this is the only
place that knows the columns, the order and what counts as one episode. Ingest,
source names and categorization change rows and have their own queries.
"""
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

# Pacific timezone for The Ride Home podcast
PACIFIC_TZ = ZoneInfo("America/Los_Angeles")


@dataclass(frozen=True, slots=True)
class Link:
    title: str
    url: str
    link_type: str      # 'showlink' or 'longread'
    date: str           # day of the episode, YYYY-MM-DD
    published: int      # Unix time of the episode; midnight for older ones
    episode_title: str  # None for a few older episodes
    source: str         # None if the notes give none
    category: str       # None while uncategorized
    stored_at: str      # UTC, YYYY-MM-DD HH:MM:SS

    @property
    def year(self):
        return int(self.date[:4])

    @property
    def month(self):
        """YYYY-MM"""
        return self.date[:7]


def read_archive(db_path='ridehome.db'):
    """Return every link: newest episode first, and in the order of the notes within an episode."""
    with closing(sqlite3.connect(db_path)) as conn:
        return [Link(*row) for row in conn.execute('''
            SELECT title, url, link_type, date, date_unix, episode_title, source, ai_category, created_at
            FROM links ORDER BY date DESC, date_unix DESC, id
        ''')]


def group_by_episode(links):
    """
    Return {(date, episode title): links}, in the order given.

    Two episodes can share a day. Most links were stored before feed ids were
    kept, so the id can't tell episodes apart here.
    """
    episodes = {}
    for link in links:
        episodes.setdefault((link.date, link.episode_title), []).append(link)
    return episodes


def ranking(names):
    """Count the names that aren't empty: (name, count), highest first, ties in name order."""
    return sorted(Counter(filter(None, names)).items(), key=lambda item: (-item[1], item[0]))


def today():
    """The current day where the podcast is made"""
    return datetime.now(PACIFIC_TZ).date()
