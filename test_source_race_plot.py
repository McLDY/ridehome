#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for source_race_plot.py
"""
import contextlib
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

from source_race_plot import (
    get_top_sources,
    get_ever_top_n_sources,
    get_monthly_counts,
    _all_months_in_range,
    generate_race_plot,
    render_race_plot,
)


def _make_test_db(links):
    """Create a temp SQLite DB with the links schema and insert given rows."""
    db_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    db_path = db_file.name
    db_file.close()

    conn = sqlite3.connect(db_path)
    conn.execute('''
        CREATE TABLE links (
            id INTEGER PRIMARY KEY,
            date TEXT NOT NULL,
            date_unix INTEGER NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            source TEXT,
            link_type TEXT NOT NULL,
            episode_date TEXT NOT NULL,
            episode_date_unix INTEGER NOT NULL,
            created_at TEXT
        )
    ''')
    for date_str, source in links:
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        conn.execute(
            'INSERT INTO links (date, date_unix, title, url, source, link_type, episode_date, episode_date_unix) VALUES (?,?,?,?,?,?,?,?)',
            (date_str, int(dt.timestamp()), 'Test', f'https://example.com/{date_str}', source, 'showlink', date_str, int(dt.timestamp()))
        )
    conn.commit()
    conn.close()
    return db_path


class TestAllMonthsInRange(unittest.TestCase):

    def test_length(self):
        self.assertEqual(len(_all_months_in_range(24)), 24)

    def test_sorted_oldest_first(self):
        months = _all_months_in_range(12)
        self.assertEqual(months, sorted(months))

    def test_format(self):
        for m in _all_months_in_range(3):
            self.assertRegex(m, r'^\d{4}-\d{2}$')

    def test_ends_with_current_month(self):
        months = _all_months_in_range(6)
        self.assertEqual(months[-1], datetime.now().strftime('%Y-%m'))


class TestGetTopSources(unittest.TestCase):

    def setUp(self):
        today = datetime.now().strftime('%Y-%m-%d')
        old = (datetime.now() - timedelta(days=800)).strftime('%Y-%m-%d')
        links = (
            [(today, 'Bloomberg')] * 5 +
            [(today, 'The Verge')] * 3 +
            [(today, 'TechCrunch')] +
            [(today, None)] * 10 +       # NULL — must be excluded
            [(old, 'Bloomberg')] * 100   # outside lookback — must be excluded
        )
        self.db_path = _make_test_db(links)

    def tearDown(self):
        os.unlink(self.db_path)

    def test_ordered_by_count_descending(self):
        sources = [s for s, _ in get_top_sources(self.db_path, n=3, lookback_months=24)]
        self.assertEqual(sources, ['Bloomberg', 'The Verge', 'TechCrunch'])

    def test_correct_counts(self):
        results = dict(get_top_sources(self.db_path, n=3, lookback_months=24))
        self.assertEqual(results['Bloomberg'], 5)
        self.assertEqual(results['The Verge'], 3)
        self.assertEqual(results['TechCrunch'], 1)

    def test_excludes_null_source(self):
        results = dict(get_top_sources(self.db_path, n=10, lookback_months=24))
        self.assertNotIn(None, results)

    def test_respects_lookback_window(self):
        results = dict(get_top_sources(self.db_path, n=3, lookback_months=24))
        self.assertEqual(results['Bloomberg'], 5)  # not 105

    def test_respects_top_n_limit(self):
        self.assertEqual(len(get_top_sources(self.db_path, n=2, lookback_months=24)), 2)


class TestGetMonthlyCounts(unittest.TestCase):

    def setUp(self):
        today = datetime.now()
        this_month = today.strftime('%Y-%m-%d')
        self.this_month_str = today.strftime('%Y-%m')

        # Pick a date 2 months back (safe across year boundaries)
        m = today.month - 2
        y = today.year
        if m <= 0:
            m += 12
            y -= 1
        two_months_ago = today.replace(year=y, month=m, day=1).strftime('%Y-%m-%d')
        self.two_months_ago_str = two_months_ago[:7]

        links = (
            [(this_month, 'Bloomberg')] * 4 +
            [(this_month, 'The Verge')] * 2 +
            [(two_months_ago, 'Bloomberg')] * 7
        )
        self.db_path = _make_test_db(links)

    def tearDown(self):
        os.unlink(self.db_path)

    def test_correct_counts_this_month(self):
        result = get_monthly_counts(self.db_path, ['Bloomberg', 'The Verge'], lookback_months=24)
        self.assertEqual(result['Bloomberg'][self.this_month_str], 4)
        self.assertEqual(result['The Verge'][self.this_month_str], 2)

    def test_correct_counts_earlier_month(self):
        result = get_monthly_counts(self.db_path, ['Bloomberg'], lookback_months=24)
        self.assertEqual(result['Bloomberg'][self.two_months_ago_str], 7)

    def test_zero_fill_missing_months(self):
        result = get_monthly_counts(self.db_path, ['The Verge'], lookback_months=24)
        for month, count in result['The Verge'].items():
            if month != self.this_month_str:
                self.assertEqual(count, 0, f'Expected 0 for {month}, got {count}')

    def test_all_months_present(self):
        result = get_monthly_counts(self.db_path, ['Bloomberg'], lookback_months=24)
        self.assertEqual(len(result['Bloomberg']), 24)

    def test_returns_empty_for_no_sources(self):
        self.assertEqual(get_monthly_counts(self.db_path, [], lookback_months=24), {})


class TestGetEverTopNSources(unittest.TestCase):
    """Test 'ever ranked in top N for any month' source selection."""

    def setUp(self):
        today = datetime.now()
        this_month = today.strftime('%Y-%m-%d')
        m = today.month - 1 or 12
        y = today.year if today.month > 1 else today.year - 1
        last_month = today.replace(year=y, month=m, day=1).strftime('%Y-%m-%d')
        old = (today - timedelta(days=800)).strftime('%Y-%m-%d')

        # This month: Bloomberg #1 (10), The Verge #2 (5), Reuters #3 (3),
        #             TechCrunch #4 (2), Wired #5 (1), NYTimes #6 (0 effectively)
        # Last month: NYTimes #1 (8), Bloomberg #2 (6), The Verge #3 (4),
        #             Reuters #4 (2), TechCrunch #5 (1)
        # Never top-5: OldSource (only in old data outside lookback)
        links = (
            [(this_month, 'Bloomberg')] * 10 +
            [(this_month, 'The Verge')] * 5 +
            [(this_month, 'Reuters')] * 3 +
            [(this_month, 'TechCrunch')] * 2 +
            [(this_month, 'Wired')] * 1 +
            [(last_month, 'NYTimes')] * 8 +
            [(last_month, 'Bloomberg')] * 6 +
            [(last_month, 'The Verge')] * 4 +
            [(last_month, 'Reuters')] * 2 +
            [(last_month, 'TechCrunch')] * 1 +
            [(old, 'OldSource')] * 100
        )
        self.db_path = _make_test_db(links)

    def tearDown(self):
        os.unlink(self.db_path)

    def test_includes_sources_that_peaked_in_any_month(self):
        result = get_ever_top_n_sources(self.db_path, n=5, lookback_months=24)
        # NYTimes was #1 last month, so must be included
        self.assertIn('NYTimes', result)

    def test_excludes_sources_never_in_top_n(self):
        result = get_ever_top_n_sources(self.db_path, n=5, lookback_months=24)
        # OldSource only appears outside the lookback window
        self.assertNotIn('OldSource', result)

    def test_wired_excluded_when_n_is_4(self):
        # Wired is #5 this month and never in last month, so n=4 should exclude it
        result = get_ever_top_n_sources(self.db_path, n=4, lookback_months=24)
        self.assertNotIn('Wired', result)

    def test_sorted_by_total_links_descending(self):
        result = get_ever_top_n_sources(self.db_path, n=5, lookback_months=24)
        # Bloomberg has most total links (16), should be first
        self.assertEqual(result[0], 'Bloomberg')

    def test_returns_empty_when_no_data(self):
        db = _make_test_db([])
        try:
            self.assertEqual(get_ever_top_n_sources(db, n=5, lookback_months=24), [])
        finally:
            os.unlink(db)


class TestRenderRacePlot(unittest.TestCase):
    """The table the browser script draws the chart from."""

    def render(self, links, **options):
        db_path = _make_test_db(links)
        self.addCleanup(os.unlink, db_path)
        return render_race_plot(db_path=db_path, **options)

    def links(self, *counts):
        """Links from the first of this month, enough to not be dropped as a partial month"""
        day = datetime.now().replace(day=1).strftime('%Y-%m-%d')
        return [(day, source) for source, count in counts for _ in range(count)]

    def table(self, content):
        soup = BeautifulSoup(content, 'html.parser')
        return [[cell.get_text() for cell in row.find_all(['th', 'td'])] for row in soup.select('table tr')]

    def test_table_has_a_column_per_source_and_a_row_per_month(self):
        rows = self.table(self.render(self.links(('Bloomberg', 40), ('WSJ', 15)), lookback_months=3))
        self.assertEqual(rows[0], ['Month', 'Bloomberg', 'WSJ'])
        self.assertEqual(rows[-1], [datetime.now().strftime('%b %Y'), '40', '15'])
        self.assertEqual(len(rows), 3)  # The oldest month is empty, so it is dropped

    def test_escapes_source_names(self):
        content = self.render(self.links(('A & B <em>', 60)), lookback_months=1)
        self.assertIn('A &amp; B &lt;em&gt;', content)
        self.assertEqual(self.table(content)[0], ['Month', 'A & B <em>'])

    def test_no_blank_lines_that_would_end_the_html_block_in_markdown(self):
        content = self.render(self.links(('Bloomberg', 60)), lookback_months=1)
        self.assertNotIn('\n\n', content)

    def test_none_without_data(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(self.render([]))

    def test_every_script_hook_is_in_the_markup(self):
        content = self.render(self.links(('Bloomberg', 60)), lookback_months=1)
        self.assertIn('id="source-race"', content)
        self.assertIn('class="race-data"', content)
        self.assertIn('/assets/js/source-race.js', content)
        self.assertTrue(Path('docs/assets/js/source-race.js').exists())

    def test_saves_the_file(self):
        db_path = _make_test_db(self.links(('Bloomberg', 60)))
        self.addCleanup(os.unlink, db_path)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            output = Path(folder) / 'new' / 'race.html'
            generate_race_plot(output_path=str(output), db_path=db_path, lookback_months=1)
            self.assertIn('Bloomberg', output.read_text())


if __name__ == '__main__':
    unittest.main()
