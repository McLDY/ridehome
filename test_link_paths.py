#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for relative vs absolute link paths.

Site is deployed at pberry.github.io/ridehome/ (subpath).
Links in generated pages must be relative: a link starting with / resolves to
pberry.github.io/ instead of pberry.github.io/ridehome/. The category sidebar is
shared by pages at different depths, so its links start with /ridehome/ instead.
"""
import re
import unittest

from fake_links import link
from generate_category_pages import render_sidebar
from generate_index import format_recent_shows_section
from generate_year_pages import render_year_page


class TestLinkPaths(unittest.TestCase):
    def test_homepage_category_links_are_relative(self):
        page = format_recent_shows_section([link(category=category) for category in
                                            ('AI/Machine Learning', 'Cloud/Enterprise', 'Security/Privacy')])
        self.assertEqual(re.findall(r'href="([^"]*categories/[^"]*)"', page), [
            'categories/ai-machine-learning.html', 'categories/cloud-enterprise.html', 'categories/security-privacy.html'])

    def test_no_category_link_while_uncategorized(self):
        self.assertNotIn('categories/', format_recent_shows_section([link(category=None)]))

    def test_only_show_link_pages_have_the_category_sidebar(self):
        links = [link(), link(link_type='longread')]
        self.assertIn('{% include categories/sidebar.html %}', render_year_page(links, 2025, 'showlinks'))
        self.assertNotIn('sidebar.html', render_year_page(links, 2025, 'longreads'))

    def test_sidebar_links_use_the_base_path(self):
        self.assertEqual(re.findall(r'<li><a href="([^"]*)"', render_sidebar(['Gaming', 'IPO'])),
                         ['/ridehome/categories/gaming.html', '/ridehome/categories/ipo.html'])


if __name__ == '__main__':
    unittest.main()
