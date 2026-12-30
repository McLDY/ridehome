#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for AI categorization backfill functionality.

Run with:
    python3 test_backfill.py
"""
import unittest
import sqlite3
import os
import sys
import tempfile
from unittest.mock import patch
from db_schema import create_schema
from backfill_ai_categories import (
    MODELS,
    estimate_cost,
    backfill_categories
)
from link_categorizer import CategorizationResult


class TestDatabaseSchema(unittest.TestCase):
    """Test that base database schema includes AI categorization columns"""

    def setUp(self):
        """Create temporary database for testing"""
        self.db_fd, self.db_path = tempfile.mkstemp(suffix='.db')

    def tearDown(self):
        """Remove temporary database"""
        os.close(self.db_fd)
        os.unlink(self.db_path)

    def test_base_schema_includes_ai_columns(self):
        """Test that create_schema includes AI categorization columns"""
        # Create database with base schema
        conn = create_schema(self.db_path)

        # Verify columns exist
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(links)")
        columns = {row[1] for row in cursor.fetchall()}
        conn.close()

        self.assertIn('ai_category', columns)
        self.assertIn('ai_categorized_at', columns)
        self.assertIn('ai_model', columns)

    def test_base_schema_includes_ai_indexes(self):
        """Test that create_schema includes AI categorization indexes"""
        # Create database with base schema
        conn = create_schema(self.db_path)

        # Verify indexes exist
        cursor = conn.cursor()
        cursor.execute("PRAGMA index_list(links)")
        indexes = {row[1] for row in cursor.fetchall()}
        conn.close()

        self.assertIn('idx_links_ai_category', indexes)
        self.assertIn('idx_links_ai_categorized_at', indexes)


class TestCostEstimation(unittest.TestCase):
    """Test cost estimation"""

    def test_estimate_cost_haiku_100_titles(self):
        """Test cost estimate for 100 titles with Haiku"""
        cost = estimate_cost(100, 'haiku')
        # Should be around $0.01
        self.assertGreater(cost, 0.0)
        self.assertLess(cost, 0.02)

    def test_estimate_cost_haiku_10000_titles(self):
        """Test cost estimate for 10,000 titles with Haiku"""
        cost = estimate_cost(10000, 'haiku')
        # Should be around $0.60-$1.50
        self.assertGreater(cost, 0.5)
        self.assertLess(cost, 2.0)

    def test_estimate_cost_sonnet_more_expensive(self):
        """Test that Sonnet costs more than Haiku"""
        cost_haiku = estimate_cost(1000, 'haiku')
        cost_sonnet = estimate_cost(1000, 'sonnet')

        # Sonnet should be about 3x more expensive
        self.assertGreater(cost_sonnet, cost_haiku * 2.5)
        self.assertLess(cost_sonnet, cost_haiku * 3.5)


class TestBackfillIntegration(unittest.TestCase):
    """Integration tests for backfill process"""

    def setUp(self):
        """Create test database with uncategorized links"""
        self.db_fd, self.db_path = tempfile.mkstemp(suffix='.db')

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE links (
                id INTEGER PRIMARY KEY,
                title TEXT,
                url TEXT,
                date_unix INTEGER,
                ai_category TEXT,
                ai_categorized_at TIMESTAMP,
                ai_model TEXT
            )
        """)

        # Insert test links
        test_links = [
            (1, 'OpenAI Launches GPT-5', 'http://example.com/1', 1700000000),
            (2, 'Tesla Model 3 Sales Surge', 'http://example.com/2', 1700000001),
            (3, 'Apple Vision Pro Released', 'http://example.com/3', 1700000002),
        ]

        cursor.executemany("""
            INSERT INTO links (id, title, url, date_unix)
            VALUES (?, ?, ?, ?)
        """, test_links)

        conn.commit()
        conn.close()

    def tearDown(self):
        """Remove test database"""
        os.close(self.db_fd)
        os.unlink(self.db_path)

    def test_dry_run(self):
        """Test dry run mode"""
        result = backfill_categories(
            batch_size=100,
            limit=10,
            dry_run=True,
            db_path=self.db_path
        )

        self.assertIsNotNone(result)
        self.assertEqual(result['total'], 3)
        self.assertEqual(result['processed'], 0)
        self.assertEqual(result['cost'], 0.0)

        # Verify nothing was saved
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM links WHERE ai_category IS NOT NULL")
        count = cursor.fetchone()[0]
        conn.close()

        self.assertEqual(count, 0)

    @patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test-key'})
    @patch('backfill_ai_categories.categorize_links')
    @patch('builtins.input', return_value='y')
    def test_backfill_passes_options_and_reports(self, mock_input, mock_categorize):
        """The command hands its options over and reports what is left"""
        mock_categorize.return_value = CategorizationResult(categorized=2, leftovers=[(3, 'Apple')])

        result = backfill_categories(batch_size=50, limit=10, model='sonnet', db_path=self.db_path)

        mock_categorize.assert_called_once_with(
            self.db_path, model=MODELS['sonnet'], limit=10, batch_size=50)
        self.assertEqual((result['total'], result['processed'], result['remaining']), (3, 2, 1))

    @patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test-key'})
    @patch('backfill_ai_categories.categorize_links')
    @patch('builtins.input', return_value='n')
    def test_declining_the_prompt_does_nothing(self, mock_input, mock_categorize):
        self.assertIsNone(backfill_categories(db_path=self.db_path))
        mock_categorize.assert_not_called()


def run_tests():
    """Run all tests"""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestDatabaseSchema))
    suite.addTests(loader.loadTestsFromTestCase(TestCostEstimation))
    suite.addTests(loader.loadTestsFromTestCase(TestBackfillIntegration))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
