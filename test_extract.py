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


class TestCategorizeAndRebuild(unittest.TestCase):
    def finish(self, added, result, env=None):
        """Run the step with a canned categorization result; return (rebuilt, output)."""
        outcome = {'side_effect': result} if isinstance(result, Exception) else {'return_value': result}
        with patch('extract.categorize_links', **outcome), \
                patch('extract.rebuild_site') as rebuild, \
                patch.dict(os.environ, env or {}, clear=True), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            extract.categorize_and_rebuild(added)
        return rebuild.call_count, out.getvalue()

    def test_rebuilds_once_when_links_were_added(self):
        self.assertEqual(self.finish(3, CategorizationResult(categorized=3))[0], 1)

    def test_rebuilds_when_only_old_links_were_repaired(self):
        self.assertEqual(self.finish(0, CategorizationResult(categorized=1))[0], 1)

    def test_no_rebuild_when_nothing_changed(self):
        self.assertEqual(self.finish(0, CategorizationResult()), (0, ''))

    def test_leftovers_become_a_github_warning(self):
        result = CategorizationResult(leftovers=[(1, 'First'), (2, '50%\nsecond')], error='no key')
        rebuilt, output = self.finish(0, result, {'GITHUB_ACTIONS': 'true'})
        self.assertEqual(rebuilt, 0)
        warnings = [line for line in output.splitlines() if line.startswith('::warning')]
        self.assertEqual(len(warnings), 1)
        self.assertIn('title=Link categorization::2 links still uncategorized', warnings[0])
        self.assertIn('no key', warnings[0])
        self.assertIn('First', warnings[0])
        self.assertIn('50%25%0Asecond', warnings[0])

    def test_leftovers_are_plain_text_outside_github(self):
        output = self.finish(0, CategorizationResult(leftovers=[(1, 'First')]))[1]
        self.assertNotIn('::warning', output)
        self.assertIn('1 link still uncategorized', output)

    def test_new_links_are_published_even_if_categorizing_crashes(self):
        rebuilt, output = self.finish(2, RuntimeError('database is locked'))
        self.assertEqual(rebuilt, 1)
        self.assertIn('database is locked', output)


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
    def run_main(self, *argv, result=None):
        with patch.object(sys, 'argv', ['extract.py', *argv]), \
                patch('extract.fetch_episodes', return_value=['episode']), \
                patch('extract.ingest_episodes', return_value=result or IngestResult()) as ingest, \
                patch('extract.categorize_and_rebuild') as finish, \
                patch('extract.update_homepage_status') as status, \
                patch.dict(os.environ, {'GITHUB_ACTIONS': 'true'}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            extract.main()
        return ingest, finish, status, out.getvalue()

    def test_additions_and_corrections_both_count_as_changes(self):
        ingest, finish, status, _ = self.run_main(result=IngestResult(added=2, corrected=1))
        ingest.assert_called_once_with(['episode'], dates=None, dry_run=False)
        finish.assert_called_once_with(3)
        status.assert_called_once_with()

    def test_dry_run_stops_after_reporting(self):
        ingest, finish, status, output = self.run_main('--dry-run', result=IngestResult(added=1, changes=['+ A']))
        ingest.assert_called_once_with(['episode'], dates=None, dry_run=True)
        finish.assert_not_called()
        status.assert_not_called()
        self.assertIn('+ A', output)

    def test_dates(self):
        ingest = self.run_main('--date', '2026-11-10', '2026-01-30')[0]
        ingest.assert_called_once_with(['episode'], dates=[date(2026, 11, 10), date(2026, 1, 30)], dry_run=False)

    def test_warns_only_about_unreadable_notes(self):
        output = self.run_main(result=IngestResult(unreadable=['Broken'], without_links=['Broken', 'Special']))[3]
        warnings = [line for line in output.splitlines() if line.startswith('::warning')]
        self.assertEqual(len(warnings), 1)
        self.assertIn('Broken', warnings[0])
        self.assertNotIn('Special', warnings[0])
        self.assertIn('Special', output)


if __name__ == '__main__':
    unittest.main()
