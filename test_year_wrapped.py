#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the Wrapped report: real database, fake Claude. No network."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import year_wrapped
from db_schema import create_schema
from year_wrapped import count_year, write_report


def summarize(stats):
    return f"The story of {stats.year}."


class WrappedTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = os.path.join(folder.name, 'links.db')
        self.docs = Path(folder.name)
        create_schema(self.db).close()
        self.added = 0

    def add(self, title='A story', date='2025-03-07', link_type='showlink', episode='Friday', source='WSJ',
            category=None, url=None):
        self.added += 1
        conn = create_schema(self.db)
        conn.execute('''
            INSERT INTO links (date, date_unix, title, url, source, link_type,
                               episode_date, episode_date_unix, episode_title, ai_category)
            VALUES (?1, unixepoch(?1), ?2, ?3, ?4, ?5, ?1, unixepoch(?1), ?6, ?7)
        ''', (date, title, url or f'https://example.com/{self.added}', source, link_type, episode, category))
        conn.commit()
        conn.close()


class TestCountYear(WrappedTestCase):
    def test_episode_with_show_links_and_longreads_counts_once(self):
        self.add()
        self.add(link_type='longread')
        stats = count_year(2025, self.db)
        self.assertEqual((stats.episodes, stats.show_episodes, stats.longread_episodes), (1, 1, 1))
        self.assertEqual((stats.show_links, stats.longreads), (1, 1))

    def test_episode_with_only_longreads_counts(self):
        self.add(date='2025-03-06', episode='Thursday')
        self.add(link_type='longread')
        stats = count_year(2025, self.db)
        self.assertEqual((stats.episodes, stats.show_episodes, stats.longread_episodes), (2, 1, 1))

    def test_two_episodes_on_one_day_cover_one_day(self):
        self.add(episode='Morning')
        self.add(episode='Evening')
        stats = count_year(2025, self.db)
        self.assertEqual((stats.episodes, stats.days_covered), (2, 1))

    def test_company_mention_is_a_link_whose_title_names_it(self):
        self.add('OpenAI sues openai impostor')
        self.add('Pineapples are up', source='Apple', episode='Apple day', url='https://example.com/apple')
        self.assertEqual(count_year(2025, self.db).companies, [('OpenAI', 1)])

    def test_other_years_are_left_out(self):
        self.add(date='2024-12-31')
        self.add(date='2025-01-01')
        self.add(date='2026-01-01')
        stats = count_year(2025, self.db)
        self.assertEqual((stats.show_links, stats.last_date), (1, '2025-01-01'))

    def test_rankings_put_ties_in_name_order(self):
        for source in ('Wired', 'FT', 'WSJ', 'WSJ', None):
            self.add(source=source)
        self.assertEqual(count_year(2025, self.db).show_sources, [('WSJ', 2), ('FT', 1), ('Wired', 1)])

    def test_uncategorized_links_are_not_a_topic(self):
        self.add(category='IPO')
        self.add()
        self.assertEqual(count_year(2025, self.db).categories, [('IPO', 1)])

    def test_year_without_links_is_an_error(self):
        with self.assertRaisesRegex(ValueError, '2025'):
            count_year(2025, self.db)


class TestWriteReport(WrappedTestCase):
    def write(self, summarize=summarize):
        return write_report(2025, self.db, self.docs, summarize)

    def test_report_holds_the_numbers_and_the_summary(self):
        self.add('OpenAI ships', category='IPO')
        self.add('Read this', link_type='longread', source='FT')
        page = self.write().read_text()
        for expected in ('| **Total Episodes** | **1 episodes** |', '| 🥇 | **WSJ** | 1 |', '| 🥇 | **FT** | 1 |',
                         '[IPO](categories/ipo.html)', '**OpenAI**', 'The story of 2025.',
                         'Covers episodes through March 07, 2025', 'Claude Sonnet 5.6'):
            self.assertIn(expected, page)

    def test_year_without_longreads_companies_or_categories(self):
        self.add('Nothing special')
        page = self.write().read_text()
        self.assertNotIn('Most Mentioned', page)
        self.assertNotIn('Top Longreads Source', page)

    def test_same_data_and_summary_give_the_same_page(self):
        self.add()
        self.assertEqual(self.write().read_bytes(), self.write().read_bytes())

    def test_failed_summary_keeps_the_existing_report(self):
        self.add()
        report = self.docs / '2025-wrapped.md'
        report.write_text('old')

        def fail(stats):
            raise RuntimeError('no answer')

        with self.assertRaises(RuntimeError):
            self.write(fail)
        self.assertEqual(report.read_text(), 'old')


class TestCommand(unittest.TestCase):
    def test_failed_year_is_named_and_the_others_are_written(self):
        def write(year):
            if year == 2024:
                raise RuntimeError('no answer')
            return Path(f'{year}-wrapped.md')

        output = io.StringIO()
        with patch.object(sys, 'argv', ['year_wrapped.py', '2024', '2025']), \
                patch('year_wrapped.write_report', side_effect=write), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), \
                self.assertRaises(SystemExit) as failure:
            year_wrapped.main()
        self.assertIn('2024', str(failure.exception.code))
        self.assertIn('2025-wrapped.md', output.getvalue())


if __name__ == '__main__':
    unittest.main()
