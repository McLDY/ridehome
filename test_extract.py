#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for what extract.py does after storing links. No network, no real database."""
import contextlib
import io
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import extract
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
        self.assertIn('2 links still uncategorized', warnings[0])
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


class TestMain(unittest.TestCase):
    """How the command-line options map to steps."""

    def run_main(self, *argv, added=(2, 1)):
        feed = SimpleNamespace(entries=['entry'])
        with patch.object(sys, 'argv', ['extract.py', *argv]), \
                patch('extract.feedparser.parse', return_value=feed), \
                patch('extract.update_mode', side_effect=list(added)) as update, \
                patch('extract.print_mode'), \
                patch('extract.categorize_and_rebuild') as finish, \
                patch('extract.update_homepage_status') as status, \
                contextlib.redirect_stdout(io.StringIO()):
            extract.main()
        return update, finish, status

    def test_all_stores_both_types_then_finishes_once(self):
        update, finish, status = self.run_main('--type', 'all', '--yes')
        self.assertEqual(update.call_count, 2)
        finish.assert_called_once_with(3)
        status.assert_called_once_with()

    def test_single_type_also_finishes(self):
        _, finish, _ = self.run_main('--type', 'longreads', added=[0])
        finish.assert_called_once_with(0)

    def test_print_and_skip_db_never_categorize(self):
        for option in ('--print', '--skip-db'):
            with self.subTest(option=option):
                _, finish, status = self.run_main(option)
                finish.assert_not_called()
                status.assert_not_called()


if __name__ == '__main__':
    unittest.main()
