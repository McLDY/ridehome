#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the database schema."""
import os
import tempfile
import unittest
from contextlib import closing

from db_schema import create_schema


class TestCategorySchema(unittest.TestCase):
    def names(self, pragma):
        with tempfile.TemporaryDirectory() as folder:
            with closing(create_schema(os.path.join(folder, 'links.db'))) as conn:
                return {row[1] for row in conn.execute(f'PRAGMA {pragma}(links)')}

    def test_has_category_columns(self):
        self.assertLessEqual({'ai_category', 'ai_categorized_at', 'ai_model'}, self.names('table_info'))

    def test_has_category_indexes(self):
        self.assertLessEqual({'idx_links_ai_category', 'idx_links_ai_categorized_at'}, self.names('index_list'))


if __name__ == '__main__':
    unittest.main()
