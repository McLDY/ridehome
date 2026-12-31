#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the extract.py command. No network, no real database."""
import contextlib
import io
import os
import sys
import unittest
import zlib
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import extract
from episode_ingest import IngestResult
from link_categorizer import CategorizationResult
from rebuild_all import BuildResult


class TestCategorize(unittest.TestCase):
    def categorize(self, result, env=None):
        """Run the step with a canned categorization result; return its output."""
        outcome = {'side_effect': result} if isinstance(result, Exception) else {'return_value': result}
        with patch('extract.categorize_links', **outcome), \
                patch.dict(os.environ, env or {}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            extract.categorize()
        return out.getvalue()

    def test_silent_when_there_is_nothing_to_do(self):
        self.assertEqual(self.categorize(CategorizationResult()), '')

    def test_leftovers_become_a_github_warning(self):
        result = CategorizationResult(leftovers=[(1, 'First'), (2, '50%\nsecond')], error='no key')
        output = self.categorize(result, {'GITHUB_ACTIONS': 'true'})
        warnings = [line for line in output.splitlines() if line.startswith('::warning')]
        self.assertEqual(len(warnings), 1)
        self.assertIn('title=Link categorization::2 links still uncategorized', warnings[0])
        self.assertIn('no key', warnings[0])
        self.assertIn('First', warnings[0])
        self.assertIn('50%25%0Asecond', warnings[0])

    def test_leftovers_are_plain_text_outside_github(self):
        output = self.categorize(CategorizationResult(leftovers=[(1, 'First')]))
        self.assertNotIn('::warning', output)
        self.assertIn('1 link still uncategorized', output)

    def test_a_crash_is_only_a_warning(self):
        """New links must still be published"""
        self.assertIn('database is locked', self.categorize(RuntimeError('database is locked')))


class TestFetchEpisodes(unittest.TestCase):
    GOOD = SimpleNamespace(entries=['episode'])

    def fetch(self, *replies):
        with patch('extract.feedparser.parse', side_effect=list(replies)) as parse, \
                patch('extract.time.sleep'), contextlib.redirect_stdout(io.StringIO()):
            return extract.fetch_episodes(), parse.call_count

    def test_retries_a_corrupted_download(self):
        """December 30, 2026: a garbled response crashed two runs"""
        self.assertEqual(self.fetch(zlib.error('invalid block type'), self.GOOD), (['episode'], 2))

    def test_retries_a_feed_without_episodes(self):
        self.assertEqual(self.fetch(SimpleNamespace(entries=[], bozo_exception='timed out'), self.GOOD), (['episode'], 2))

    def test_fails_the_run_after_three_attempts(self):
        with self.assertRaises(SystemExit) as failure:
            self.fetch(*[SimpleNamespace(entries=[])] * 3)
        self.assertIn('feed', str(failure.exception.code))


class TestMain(unittest.TestCase):
    def run_main(self, *argv, result=None, build=None):
        with patch.object(sys, 'argv', ['extract.py', *argv]), \
                patch('extract.fetch_episodes', return_value=['episode']), \
                patch('extract.ingest_episodes', return_value=result or IngestResult()) as ingest, \
                patch('extract.categorize') as self.categorize, \
                patch('extract.build_site', return_value=build or BuildResult()) as self.build, \
                patch.dict(os.environ, {'GITHUB_ACTIONS': 'true'}), \
                contextlib.redirect_stdout(io.StringIO()) as self.out:
            extract.main()
        return ingest, self.out.getvalue()

    def test_builds_the_site_even_when_no_link_changed(self):
        """So a page that failed last time is repaired"""
        ingest, _ = self.run_main()
        ingest.assert_called_once_with(['episode'], dates=None, dry_run=False)
        self.categorize.assert_called_once_with()
        self.build.assert_called_once_with()

    def test_failed_page_fails_the_run_and_is_named(self):
        with self.assertRaises(SystemExit) as failure:
            self.run_main(build=BuildResult(failed={'index.md': 'KeyError: x'}))
        self.assertTrue(failure.exception.code)
        errors = [line for line in self.out.getvalue().splitlines() if line.startswith('::error')]
        self.assertEqual(len(errors), 1)
        self.assertIn('index.md: KeyError: x', errors[0])

    def test_dry_run_stops_after_reporting(self):
        ingest, output = self.run_main('--dry-run', result=IngestResult(added=1, changes=['+ A']))
        ingest.assert_called_once_with(['episode'], dates=None, dry_run=True)
        self.categorize.assert_not_called()
        self.build.assert_not_called()
        self.assertIn('+ A', output)

    def test_dates(self):
        ingest = self.run_main('--date', '2026-11-10', '2026-01-30')[0]
        ingest.assert_called_once_with(['episode'], dates=[date(2026, 11, 10), date(2026, 1, 30)], dry_run=False)

    def test_warns_only_about_unreadable_notes(self):
        output = self.run_main(result=IngestResult(unreadable=['Broken'], without_links=['Broken', 'Special']))[1]
        warnings = [line for line in output.splitlines() if line.startswith('::warning')]
        self.assertEqual(len(warnings), 1)
        self.assertIn('Broken', warnings[0])
        self.assertNotIn('Special', warnings[0])
        self.assertIn('Special', output)


if __name__ == '__main__':
    unittest.main()
