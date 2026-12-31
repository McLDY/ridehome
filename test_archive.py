#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for reading the archive."""
import os
import tempfile
import unittest

from archive import Link, group_by_episode, ranking, read_archive
from db_schema import create_schema
from fake_links import link


class TestReadArchive(unittest.TestCase):
    def read(self, *rows):
        """Each row is (title, date, published)"""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'links.db')
            conn = create_schema(path)
            conn.executemany('''
                INSERT INTO links (title, url, date, date_unix, link_type, episode_date, episode_date_unix, episode_title,
                                   source, ai_category, created_at)
                VALUES (?1, 'https://example.com/' || ?1, ?2, ?3, 'longread', ?2, ?3, 'Friday', 'WSJ', 'IPO', '2025-01-02 03:04:05')
            ''', rows)
            conn.commit()
            conn.close()
            return read_archive(path)

    def test_every_column_lands_in_its_field(self):
        self.assertEqual(self.read(('A', '2025-01-01', 7)), [
            Link(title='A', url='https://example.com/A', link_type='longread', date='2025-01-01', published=7,
                 episode_title='Friday', source='WSJ', category='IPO', stored_at='2025-01-02 03:04:05')])

    def test_newest_episode_first_and_notes_order_within(self):
        links = self.read(('old', '2025-01-01', 5), ('morning 1', '2025-01-02', 6), ('evening 1', '2025-01-02', 8),
                          ('evening 2', '2025-01-02', 8), ('morning 2', '2025-01-02', 6))
        self.assertEqual([link.title for link in links], ['evening 1', 'evening 2', 'morning 1', 'morning 2', 'old'])

    def test_empty_archive(self):
        self.assertEqual(self.read(), [])


class TestLinks(unittest.TestCase):
    def test_year_and_month(self):
        self.assertEqual((link(date='2025-03-07').year, link(date='2025-03-07').month), (2025, '2025-03'))

    def test_episodes_on_one_day_stay_apart(self):
        a, b, c = link(episode_title='Evening'), link(episode_title='Morning'), link(episode_title='Evening', title='Late')
        self.assertEqual(list(group_by_episode([a, b, c]).values()), [[a, c], [b]])

    def test_ranking_skips_empty_names_and_puts_ties_in_name_order(self):
        self.assertEqual(ranking(['Wired', 'FT', None, 'WSJ', 'WSJ', '']), [('WSJ', 2), ('FT', 1), ('Wired', 1)])


if __name__ == '__main__':
    unittest.main()
