#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for link categorization, using a fake in place of Claude and a
temporary database. No API key is needed and nothing goes over the network.
"""
import contextlib
import io
import os
import tempfile
import unittest

from db_schema import create_schema
from link_categorizer import categorize_links, find_uncategorized


class FakeClaude:
    """Replays one scripted reply per call and records what it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.asked = []

    def __call__(self, titles, model, retry=False):
        self.asked.append((list(titles), model, retry))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class LinkCategorizerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = os.path.join(self.dir.name, 'links.db')
        create_schema(self.db).close()

    def add(self, *titles):
        """Store links so that the first title given is the newest."""
        conn = create_schema(self.db)
        for i, title in enumerate(titles):
            conn.execute('''
                INSERT INTO links (date, date_unix, title, url, source, link_type,
                                   episode_date, episode_date_unix, episode_title)
                VALUES (?1, unixepoch(?1), ?2, ?3, 'Example', 'showlink', ?1, unixepoch(?1), 'Episode')
            ''', (f'2026-01-{28 - i:02}', title, f'https://example.com/{i}'))
        conn.commit()
        conn.close()

    def stored(self):
        """(title, category, model) for every link, newest first."""
        conn = create_schema(self.db)
        rows = conn.execute('SELECT title, ai_category, ai_model FROM links ORDER BY date DESC').fetchall()
        conn.close()
        return rows

    def categories(self):
        return [row[1] for row in self.stored()]

    def run_with(self, fake, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            result = categorize_links(self.db, ask=fake, **kwargs)
        self.output = out.getvalue()
        return result


class TestMatching(LinkCategorizerTest):
    def test_saves_category_and_model(self):
        self.add('A new GPU', 'A new game')
        result = self.run_with(FakeClaude({1: 'Hardware/Chips', 2: 'Gaming'}), model='some-model')
        self.assertEqual(self.stored(), [('A new GPU', 'Hardware/Chips', 'some-model'),
                                         ('A new game', 'Gaming', 'some-model')])
        self.assertEqual(result.categorized, 2)
        self.assertEqual(result.leftovers, [])

    def test_title_with_invisible_word_joiner(self):
        """U+2060 in a title used to make the match fail silently."""
        self.add('OpenAI\u2060 raids Apple')
        self.run_with(FakeClaude({1: 'AI/Machine Learning'}))
        self.assertEqual(self.categories(), ['AI/Machine Learning'])

    def test_links_sharing_a_title_are_answered_separately(self):
        self.add('Weekly roundup', 'Weekly roundup')
        self.run_with(FakeClaude({1: 'Gaming', 2: 'IPO'}))
        self.assertEqual(self.categories(), ['Gaming', 'IPO'])

    def test_categorized_links_are_never_sent_or_changed(self):
        self.add('Done')
        self.run_with(FakeClaude({1: 'Gaming'}))
        fake = FakeClaude()
        result = self.run_with(fake)
        self.assertEqual(fake.asked, [])
        self.assertEqual(result.categorized, 0)
        self.assertEqual(self.categories(), ['Gaming'])


class TestUnusableAnswers(LinkCategorizerTest):
    def test_only_unanswered_links_are_asked_again(self):
        self.add('A', 'B', 'C')
        # B gets an invented category, C gets nothing
        fake = FakeClaude({1: 'Gaming', 2: 'Quantum'}, {1: 'IPO', 2: 'FinTech'})
        self.run_with(fake)
        self.assertEqual([(titles, retry) for titles, _, retry in fake.asked],
                         [(['A', 'B', 'C'], False), (['B', 'C'], True)])
        self.assertEqual(self.categories(), ['Gaming', 'IPO', 'FinTech'])
        self.assertIn('Quantum', self.output)

    def test_gives_up_after_three_attempts_without_guessing(self):
        self.add('A', 'B')
        fake = FakeClaude({1: 'Gaming'}, {}, {1: 'Quantum'})
        result = self.run_with(fake)
        self.assertEqual(len(fake.asked), 3)
        self.assertEqual(self.categories(), ['Gaming', None])
        self.assertEqual(result.categorized, 1)
        self.assertEqual([title for _, title in result.leftovers], ['B'])

    def test_errors_count_as_attempts(self):
        self.add('A')
        self.run_with(FakeClaude(ValueError('unreadable JSON'), ConnectionError('down'), {1: 'Gaming'}))
        self.assertEqual(self.categories(), ['Gaming'])

    def test_persistent_error_is_reported_not_raised(self):
        self.add('A')
        result = self.run_with(FakeClaude(*[ConnectionError('down')] * 3))
        self.assertEqual(self.categories(), [None])
        self.assertEqual(len(result.leftovers), 1)
        self.assertIn('down', result.error)

    def test_recovered_error_is_not_reported(self):
        self.add('A')
        result = self.run_with(FakeClaude(ConnectionError('down'), {1: 'Gaming'}))
        self.assertIsNone(result.error)

    def test_numbers_outside_the_list_are_ignored(self):
        self.add('A')
        self.run_with(FakeClaude({0: 'IPO', 2: 'IPO', 1: 'Gaming'}))
        self.assertEqual(self.categories(), ['Gaming'])

    def test_next_run_repairs_a_failed_one(self):
        self.add('A')
        self.run_with(FakeClaude({}, {}, {}))
        self.assertEqual(self.categories(), [None])
        self.run_with(FakeClaude({1: 'Gaming'}))
        self.assertEqual(self.categories(), ['Gaming'])


class TestBatches(LinkCategorizerTest):
    def test_batches_are_independent(self):
        self.add('A', 'B', 'C')
        fake = FakeClaude({}, {}, {}, {1: 'Gaming'})  # first batch never answered
        result = self.run_with(fake, batch_size=2)
        self.assertEqual(self.categories(), [None, None, 'Gaming'])
        self.assertEqual([title for _, title in result.leftovers], ['A', 'B'])

    def test_finished_batches_survive_an_interruption(self):
        self.add('A', 'B')

        def interrupted(titles, model, retry=False):
            if titles == ['B']:
                raise KeyboardInterrupt
            return {1: 'Gaming'}

        with self.assertRaises(KeyboardInterrupt):
            self.run_with(interrupted, batch_size=1)
        self.assertEqual(self.categories(), ['Gaming', None])

    def test_limit_takes_the_newest(self):
        self.add('new', 'old')
        self.run_with(FakeClaude({1: 'Gaming'}), limit=1)
        self.assertEqual(self.categories(), ['Gaming', None])

    def test_find_uncategorized_skips_blank_titles(self):
        self.add('A', '')
        self.assertEqual([title for _, title in find_uncategorized(self.db)], ['A'])


if __name__ == '__main__':
    unittest.main()
