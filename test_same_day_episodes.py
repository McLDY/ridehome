#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two episodes released on one day must not be merged on the generated pages."""
import os
import tempfile
import unittest

from db_schema import create_schema
from generate_index import get_most_recent_episode
from generate_year_pages import PAGE_CONFIGS, generate_markdown_content, get_links_for_year


class TestSameDayEpisodes(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = os.path.join(self.dir.name, 'links.db')
        conn = create_schema(self.db)
        conn.executemany('''
            INSERT INTO links (date, date_unix, title, url, link_type, episode_date, episode_date_unix, episode_title)
            VALUES ('2026-11-10', ?1, ?2, ?2, 'showlink', '2026-11-10', ?1, ?3)
        ''', [(100, 'M1', 'Morning'), (900, 'E1', 'Evening'), (900, 'E2', 'Evening'), (100, 'M2', 'Morning')])
        conn.commit()
        conn.close()

    def test_year_page_has_a_section_per_episode_newest_first(self):
        links = get_links_for_year(self.db, 2026, 'showlink')
        page = generate_markdown_content(2026, 'showlink', links, PAGE_CONFIGS['showlinks'], self.db)
        lines = [line.strip() for line in page.splitlines() if line.startswith('**Tuesday') or line.startswith('  * ')]
        self.assertEqual(lines, ['**Tuesday, November 10 2026 - Evening**', '* [E1](E1)', '* [E2](E2)',
                                 '**Tuesday, November 10 2026 - Morning**', '* [M1](M1)', '* [M2](M2)'])

    def test_homepage_shows_only_the_latest_episode(self):
        episode = get_most_recent_episode(self.db)
        self.assertEqual(episode['episode_title'], 'Evening')
        self.assertEqual([link['title'] for link in episode['links']], ['E1', 'E2'])


if __name__ == '__main__':
    unittest.main()
