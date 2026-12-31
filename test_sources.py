#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for source names."""
import sqlite3
import unittest

from db_schema import ensure_schema
from sources import ALIASES, DOMAINS, NAMES, _fold, source_of, update_stored_sources

URL = 'https://example.com/story'


class TestSourceOf(unittest.TestCase):
    def check(self, expected, *names):
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(source_of(name, URL), expected)

    def test_spelling_does_not_matter(self):
        self.check('9to5Mac', '9to5 Mac', '9 to 5 Mac', '9TO5MAC')
        self.check('The Atlantic', 'Atlantic', 'the Atlantic', ' The  Atlantic ')
        self.check("Tom's Hardware", 'TomsHardware', 'Tom’s Hardware')
        self.check('TechCrunch', 'techcrunch', 'Tech Crunch')
        self.check('USA Today', 'USAToday')
        self.check('TheWrap', 'The Wrap')
        self.check('The Verge', 'TheVerge', 'the verge', 'THE VERGE')

    def test_other_names_for_the_same_source(self):
        """'The New York Times' was once missing, so the race chart showed the paper twice"""
        self.check('NYTimes', 'The New York Times', 'New York Times', 'NY Times', 'NYT')
        self.check('Washington Post', 'The Washington Post', 'WashingtonPost', 'WaPo')
        self.check('VentureBeat', 'Venture Beat')
        self.check('AP', 'Associated Press', 'The Associated Press', 'AP News')
        self.check('New York Magazine', 'NYMag', 'NY Mag')
        self.check('Quartz', 'QZ')
        self.check('BBC', 'BBC News', 'BBCNews')
        self.check('MIT Technology Review', 'Technology Review')

    def test_twitter_and_x_are_one_source(self):
        self.check('Twitter/X', 'Twitter', 'X', 'Twitter/X', 'X / @someone', 'Someone/Twitter')
        for url in ('https://x.com/a/status/1', 'https://twitter.com/a'):
            self.assertEqual(source_of(None, url), 'Twitter/X')

    def test_sections_stay_separate(self):
        for name in ('NYTimes Magazine', 'Bloomberg Opinion', 'Bloomberg Businessweek', 'Motherboard', 'CNN Business'):
            self.check(name, name)

    def test_listed_side_of_a_pair_wins(self):
        self.check('Bloomberg', 'Matt Levine/Bloomberg', 'Bloomberg/Matt Levine', 'Matt Levine | Bloomberg', 'Matt Levine - Bloomberg')
        self.check('Six Colors', 'Jason Snell/Six Colors')
        self.check('AVC', 'Fred Wilson/AVC')
        self.check('Motherboard', 'Motherboard/Vice', 'Vice/Motherboard')

    def test_unlisted_name_is_kept_whole(self):
        for name in ('Ming-Chi Kuo', '24/7WallStreet', 'Tim Berners-Lee', 'Nobody/Knows', '@jack'):
            self.check(name, name)

    def test_name_wins_over_the_address(self):
        self.assertEqual(source_of('Motherboard', 'https://www.vice.com/a'), 'Motherboard')
        self.assertEqual(source_of('Unheard Of', 'https://www.wsj.com/a'), 'Unheard Of')

    def test_address_decides_without_a_name(self):
        for name in (None, '', '  '):
            self.assertEqual(source_of(name, 'https://www.wsj.com/a'), 'WSJ')
            self.assertEqual(source_of(name, 'https://WSJ.com/a'), 'WSJ')
            self.assertIsNone(source_of(name, URL))
            self.assertIsNone(source_of(name, 'not an address'))


class TestLists(unittest.TestCase):
    def test_every_name_means_one_source(self):
        names = NAMES + [alias for aliases in ALIASES.values() for alias in aliases]
        folded = [_fold(name) for name in names]
        self.assertEqual([n for n, f in zip(names, folded) if folded.count(f) > 1 or not f], [])

    def test_aliases_and_domains_lead_to_listed_names(self):
        self.assertEqual((set(ALIASES) | set(DOMAINS.values())) - set(NAMES), set())


class TestUpdateStoredSources(unittest.TestCase):
    def test_renames_and_fills_in_then_has_nothing_left_to_do(self):
        conn = sqlite3.connect(':memory:')
        self.addCleanup(conn.close)
        ensure_schema(conn)
        for i, (source, url) in enumerate([('X', URL), ('Twitter', URL), ('Twitter', URL), (None, 'https://wsj.com/a'),
                                           (None, URL), ('Ming-Chi Kuo', URL)]):
            conn.execute('''INSERT INTO links (date, date_unix, title, url, source, link_type, episode_date, episode_date_unix)
                            VALUES (?, 0, 't', ?, ?, 'showlink', '', 0)''', (str(i), url, source))
        self.assertEqual(update_stored_sources(conn), {
            ('X', 'Twitter/X'): 1, ('Twitter', 'Twitter/X'): 2, (None, 'WSJ'): 1})
        self.assertEqual([row[0] for row in conn.execute('SELECT source FROM links ORDER BY id')],
                         ['Twitter/X', 'Twitter/X', 'Twitter/X', 'WSJ', None, 'Ming-Chi Kuo'])
        self.assertEqual(update_stored_sources(conn), {})


if __name__ == '__main__':
    unittest.main()
