#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the site build: a real build into a temporary folder."""
import contextlib
import io
import os
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import rebuild_all
from archive import read_archive
from db_schema import create_schema
from rebuild_all import build_site
from year_wrapped import write_report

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

    def add(self, title, link_type, category, source='WSJ', episode_title=None):
        conn = create_schema(self.db)
        conn.execute('''
            INSERT INTO links (date, date_unix, title, url, source, link_type, episode_date, episode_date_unix, ai_category,
                               episode_title)
            VALUES (?1, unixepoch('now'), ?2, ?2, ?5, ?3, ?1, unixepoch('now'), ?4, ?6)
        ''', (date.today().isoformat(), title, link_type, category, source, episode_title))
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
            '_includes/categories/sidebar.html', '_includes/source-race.html', 'index.md']))
        for name in result.written:
            self.assertTrue((self.docs / name).stat().st_size, name)

    def test_second_build_changes_nothing(self):
        """Includes the race chart data"""
        written = self.build().written
        again = self.build()
        self.assertEqual((again.written, sorted(again.unchanged)), ([], sorted(written)))

    def test_writes_only_pages_affected_by_a_new_link(self):
        self.build()
        self.add('Third', 'showlink', 'IPO')
        self.assertEqual(sorted(self.build().written), sorted([
            f'all-links-{YEAR}.md', 'categories/ipo.md', '_includes/source-race.html', 'index.md']))

    def test_failed_page_keeps_its_old_version_and_the_rest_are_written(self):
        self.build()
        before = (self.docs / '_includes/source-race.html').read_bytes()
        self.add('Third', 'showlink', 'IPO')
        with patch('rebuild_all.render_race_plot', side_effect=RuntimeError('boom')):
            result = self.build()
        self.assertEqual(result.failed, {'_includes/source-race.html': 'RuntimeError: boom'})
        self.assertEqual((self.docs / '_includes/source-race.html').read_bytes(), before)
        self.assertIn('Third', (self.docs / 'categories/ipo.md').read_text())
        self.assertIn('index.md', result.written)
        self.assertEqual(self.build().written, ['_includes/source-race.html'])  # The next build repairs it

    def test_leaves_wrapped_reports_alone_and_links_to_them(self):
        self.build()
        report = self.docs / f'{YEAR}-wrapped.md'
        report.write_text('old')
        self.build()
        self.assertEqual(report.read_text(), 'old')
        self.assertIn(f'{YEAR}-wrapped.html', (self.docs / 'index.md').read_text())


    def test_text_from_the_notes_is_escaped_on_every_page(self):
        """Template code would stop the Jekyll build, and HTML would become part of the page"""
        def hostile(name):
            return name + ' {% raw %} {{ x }} <i>'

        for link_type in ('showlink', 'longread'):
            self.add(hostile(f'A {link_type}'), link_type, 'IPO', hostile('Source'), hostile('Episode'))
        result = self.build()
        self.assertEqual(result.failed, {})
        report = write_report(YEAR, read_archive(self.db), self.docs, lambda stats: hostile('Summary'))

        holds_source = []
        for name in [*result.written, report.name]:
            page = (self.docs / name).read_text()
            with self.subTest(page=name):
                self.assertNotIn('{% raw', page)
                self.assertNotIn('{{ x', page)
                self.assertNotRegex(page, r'(?<!\\)<i>')
            if re.search('Source (&#123;|{)', page):
                holds_source.append(name)
        self.assertEqual(sorted(holds_source), sorted([
            f'all-links-{YEAR}.md', f'longreads-{YEAR}.md', 'categories/ipo.md',
            '_includes/source-race.html', 'index.md', f'{YEAR}-wrapped.md']))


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
