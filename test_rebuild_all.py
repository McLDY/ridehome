#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the site build: a real build into a temporary folder."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import rebuild_all
from db_schema import create_schema
from rebuild_all import build_site

YEAR = date.today().year


class TestBuildSite(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = os.path.join(folder.name, 'links.db')
        self.docs = Path(folder.name) / 'docs'
        create_schema(self.db).close()
        self.add('First', 'showlink', 'IPO')
        self.add('Second', 'longread', 'Gaming')

    def add(self, title, link_type, category):
        conn = create_schema(self.db)
        conn.execute('''
            INSERT INTO links (date, date_unix, title, url, source, link_type, episode_date, episode_date_unix, ai_category)
            VALUES (?1, unixepoch('now'), ?2, ?2, 'WSJ', ?3, ?1, unixepoch('now'), ?4)
        ''', (date.today().isoformat(), title, link_type, category))
        conn.commit()
        conn.close()

    def build(self, **options):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return build_site(self.db, self.docs, **options)

    def test_builds_every_page_from_the_database(self):
        result = self.build()
        self.assertEqual(result.failed, {})
        self.assertEqual(sorted(result.written), sorted([
            f'all-links-{YEAR}.md', f'longreads-{YEAR}.md', 'categories/gaming.md', 'categories/ipo.md',
            '_includes/categories/sidebar.html', 'assets/source-race.svg', 'index.md']))
        for name in result.written:
            self.assertTrue((self.docs / name).stat().st_size, name)

    def test_second_build_changes_nothing(self):
        """Includes the chart, which used to differ on every build"""
        written = self.build().written
        again = self.build()
        self.assertEqual((again.written, sorted(again.unchanged)), ([], sorted(written)))

    def test_writes_only_pages_affected_by_a_new_link(self):
        self.build()
        self.add('Third', 'showlink', 'IPO')
        self.assertEqual(sorted(self.build().written), sorted([
            f'all-links-{YEAR}.md', 'categories/ipo.md', 'assets/source-race.svg', 'index.md']))

    def test_failed_page_keeps_its_old_version_and_the_rest_are_written(self):
        self.build()
        before = (self.docs / 'assets/source-race.svg').read_bytes()
        self.add('Third', 'showlink', 'IPO')
        with patch('source_race_plot.render_race_plot', side_effect=RuntimeError('boom')):
            result = self.build()
        self.assertEqual(result.failed, {'assets/source-race.svg': 'RuntimeError: boom'})
        self.assertEqual((self.docs / 'assets/source-race.svg').read_bytes(), before)
        self.assertIn('Third', (self.docs / 'categories/ipo.md').read_text())
        self.assertIn('index.md', result.written)
        self.assertEqual(self.build().written, ['assets/source-race.svg'])  # The next build repairs it

    def test_wrapped_reports_are_only_rebuilt_on_request(self):
        self.build()
        report = self.docs / f'{YEAR}-wrapped.md'
        report.write_text('old')
        self.build()
        self.assertEqual(report.read_text(), 'old')
        self.assertIn(report.name, self.build(wrapped=True).written)
        self.assertIn('WSJ', report.read_text())


class TestCommand(unittest.TestCase):
    def test_exits_with_an_error_when_a_page_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, 'links.db')
            create_schema(db).close()
            with patch.object(sys, 'argv', ['rebuild_all.py', '--db', db, '--docs', folder]), \
                    patch('rebuild_all.build_site', return_value=rebuild_all.BuildResult(failed={'index.md': 'boom'})), \
                    contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as failure:
                rebuild_all.main()
        self.assertIn('index.md', str(failure.exception.code))


if __name__ == '__main__':
    unittest.main()
