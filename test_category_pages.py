#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the category pages."""
import unittest

from fake_links import link
from generate_category_pages import get_all_categories, render_category_page

AI = 'AI/Machine Learning'


class TestCategoryPage(unittest.TestCase):
    def render(self, *links):
        return render_category_page(list(links), AI)

    def test_years_and_months_as_headers_in_the_order_of_the_links(self):
        page = self.render(link('L1', '2025-12-15', category=AI), link('L2', '2025-12-10', category=AI),
                           link('L3', '2025-01-20', category=AI), link('L4', '2024-01-05', category=AI))
        lines = [line.split(']')[0] for line in page.splitlines() if line.startswith(('#', '- '))]
        self.assertEqual(lines, ['## 2025', '### December', '- [L1', '- [L2', '### January', '- [L3',
                                 '## 2024', '### January', '- [L4'])

    def test_source_follows_the_link_if_there_is_one(self):
        page = self.render(link('With', url='https://a.com', source='WSJ', category=AI),
                           link('Without', url='https://b.com', source=None, category=AI))
        self.assertIn('- [With](https://a.com) (WSJ)\n- [Without](https://b.com)\n', page)

    def test_other_categories_are_left_out(self):
        self.assertNotIn('- [', self.render(link(category='IPO'), link(category=None)))

    def test_front_matter_has_the_title(self):
        page = self.render(link(category=AI))
        self.assertTrue(page.startswith('---\n'))
        self.assertIn('title: AI/Machine Learning', page)

    def test_categories_with_links_by_name(self):
        links = [link(category=category) for category in ('IPO', None, 'Gaming', 'IPO')]
        self.assertEqual(get_all_categories(links), ['Gaming', 'IPO'])


if __name__ == '__main__':
    unittest.main()
