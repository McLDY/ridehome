#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for category names, slugs and page addresses, and the homepage's category list."""
import os
import re
import tempfile
import unittest

from categories import CATEGORIES, category_page, category_slug
from db_schema import create_schema
from generate_index import generate_index_content


class TestCategoryIdentity(unittest.TestCase):
    def test_every_category_keeps_its_published_address(self):
        """These addresses are public; changing one breaks links to the site."""
        self.assertEqual({name: category_slug(name) for name in CATEGORIES}, {
            'AI/Machine Learning': 'ai-machine-learning',
            'Automotive/Mobility': 'automotive-mobility',
            'Cloud/Enterprise': 'cloud-enterprise',
            'Crypto/Blockchain': 'crypto-blockchain',
            'E-commerce/Retail': 'e-commerce-retail',
            'FinTech': 'fintech',
            'Gaming': 'gaming',
            'Hardware/Chips': 'hardware-chips',
            'IPO': 'ipo',
            'Other Tech News': 'other-tech-news',
            'Regulation/Policy': 'regulation-policy',
            'Security/Privacy': 'security-privacy',
            'Social Media': 'social-media',
            'Streaming/Entertainment': 'streaming-entertainment',
        })

    def test_page_address_is_relative_to_the_site_root(self):
        self.assertEqual(category_page('Hardware/Chips'), 'categories/hardware-chips.html')


class TestHomepageCategories(unittest.TestCase):
    def test_lists_categories_with_links_by_their_real_names(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, 'links.db')
            conn = create_schema(db)
            conn.executemany('''
                INSERT INTO links (date, date_unix, title, url, link_type, episode_date, episode_date_unix, ai_category)
                VALUES ('2026-11-10', 1, ?1, ?1, 'showlink', '2026-11-10', 1, ?2)
            ''', [('a', 'IPO'), ('b', 'FinTech'), ('c', 'IPO'), ('d', None)])
            conn.commit()
            conn.close()
            # A leftover page for a category without links must not be listed
            os.makedirs(os.path.join(folder, 'docs', 'categories'))
            open(os.path.join(folder, 'docs', 'categories', 'retired.md'), 'w').close()

            page = generate_index_content(db, os.path.join(folder, 'docs'))

        column = page.split('<h3>Categories</h3>')[1].split('</ul>')[0]
        self.assertEqual(re.findall(r'<a href="(.*?)">(.*?)</a>', column),
                         [('categories/fintech.html', 'FinTech'), ('categories/ipo.html', 'IPO')])


if __name__ == '__main__':
    unittest.main()
