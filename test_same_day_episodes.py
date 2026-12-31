#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two episodes released on one day must not be merged on the generated pages."""
import unittest

from fake_links import link
from generate_index import get_most_recent_episode
from generate_year_pages import render_year_page

LINKS = [link(title, '2026-11-10', episode_title=episode, url=title, source=None)
         for title, episode in [('E1', 'Evening'), ('E2', 'Evening'), ('M1', 'Morning'), ('M2', 'Morning')]]


class TestSameDayEpisodes(unittest.TestCase):
    def test_year_page_has_a_section_per_episode_newest_first(self):
        page = render_year_page(LINKS, 2026, 'showlinks')
        lines = [line.strip() for line in page.splitlines() if line.startswith('**Tuesday') or line.startswith('  * ')]
        self.assertEqual(lines, ['**Tuesday, November 10 2026 - Evening**', '* [E1](E1)', '* [E2](E2)',
                                 '**Tuesday, November 10 2026 - Morning**', '* [M1](M1)', '* [M2](M2)'])

    def test_homepage_shows_only_the_latest_episode(self):
        self.assertEqual(get_most_recent_episode(LINKS), LINKS[:2])

    def test_homepage_skips_longreads_and_untitled_episodes(self):
        newer = [link(episode_title=None), link(link_type='longread')]
        self.assertEqual(get_most_recent_episode(newer + LINKS), LINKS[:2])
        self.assertEqual(get_most_recent_episode(newer), [])


if __name__ == '__main__':
    unittest.main()
