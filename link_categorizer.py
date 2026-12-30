#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gives every uncategorized link in the database a category.

A link stays uncategorized until a usable answer arrives. Nothing is ever
guessed, so whatever one run leaves behind, the next one picks up.
"""
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field

from categories import TOPIC_CATEGORIES
from claude_categorizer import DEFAULT_MODEL, ask_claude

MAX_ATTEMPTS = 3


@dataclass
class CategorizationResult:
    categorized: int = 0
    leftovers: list = field(default_factory=list)  # (id, title) of links still uncategorized
    error: str = None  # last error in a batch that was left incomplete


def find_uncategorized(db_path='ridehome.db', limit=None):
    """Return (id, title) for uncategorized links, newest first."""
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute('''
            SELECT id, title FROM links
            WHERE ai_category IS NULL AND TRIM(COALESCE(title, '')) != ''
            ORDER BY date_unix DESC, id
            LIMIT ?
        ''', (-1 if limit is None else limit,)).fetchall()


def categorize_links(db_path='ridehome.db', ask=ask_claude, model=DEFAULT_MODEL,
                     limit=None, batch_size=100):
    """
    Categorize uncategorized links and save each valid answer as it arrives.

    `ask(titles, model, retry=False)` returns {position: category}, counting
    from 1. It may raise, leave positions out or invent categories: each batch
    is asked up to MAX_ATTEMPTS times, resending only the unanswered links.
    """
    links = find_uncategorized(db_path, limit)
    result = CategorizationResult()

    with closing(sqlite3.connect(db_path)) as conn:
        for start in range(0, len(links), batch_size):
            pending = links[start:start + batch_size]
            error = None

            for attempt in range(MAX_ATTEMPTS):
                try:
                    answers = ask([title for _, title in pending], model, retry=attempt > 0)
                    error = None
                except Exception as e:
                    print(f"  ⚠ Attempt {attempt + 1} of {MAX_ATTEMPTS} failed: {e}")
                    error = str(e) or type(e).__name__
                    continue

                unanswered = []
                for position, (link_id, title) in enumerate(pending, 1):
                    category = answers.get(position)
                    if category in TOPIC_CATEGORIES:
                        _save(conn, link_id, category, model)
                        result.categorized += 1
                    else:
                        if category is not None:
                            print(f"  ⚠ Not a known category: {category!r} for {title!r}")
                        unanswered.append((link_id, title))
                conn.commit()

                pending = unanswered
                if not pending:
                    break

            result.leftovers.extend(pending)
            if pending and error:
                result.error = error

    return result


def _save(conn, link_id, category, model):
    conn.execute('''
        UPDATE links
        SET ai_category = ?, ai_categorized_at = CURRENT_TIMESTAMP, ai_model = ?
        WHERE id = ?
    ''', (category, model, link_id))
