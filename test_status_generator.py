#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for status_generator.py
"""
import unittest
from datetime import date, datetime

from fake_links import link
from status_generator import (
    get_status_data,
    format_status_section
)


class TestStatusData(unittest.TestCase):
    def test_totals_cover_everything_and_rankings_the_last_six_months(self):
        recent, old = '2026-06-01', '2026-01-01'
        links = [link(date=recent, source=source, category=category) for source, category in [
            ('TechCrunch', 'Gaming'), ('TechCrunch', 'IPO'), ('Wired', 'IPO'), ('FT', None), ('CNBC', None), (None, None)]]
        links += [link(date=old, source='Old', category='FinTech', link_type='longread')] * 9
        status = get_status_data(links, date(2026, 7, 1))
        self.assertEqual((status['total_showlinks'], status['total_longreads']), (6, 9))
        self.assertEqual(status['top_sources'], [('TechCrunch', 2), ('CNBC', 1), ('FT', 1)])
        self.assertEqual(status['top_topics'], [('IPO', 2), ('Gaming', 1)])  # Uncategorized links are never guessed

    def test_last_run_is_the_latest_stored_link_in_pacific_time(self):
        links = [link(stored_at='2026-01-02 03:00:00'), link(stored_at='2026-01-01 03:00:00'), link(stored_at=None)]
        self.assertEqual(get_status_data(links, date(2026, 1, 2))['last_run'].isoformat(), '2026-01-01T19:00:00-08:00')


class TestFormatStatusSection(unittest.TestCase):
    """Test status section formatting"""

    def test_format_status_section(self):
        """Test that status section is correctly formatted as HTML with semantic markup"""
        test_data = {
            'last_run': datetime(2025, 12, 23, 14, 30, 0),
            'total_showlinks': 12065,
            'total_longreads': 1736,
            'top_sources': [
                ('Bloomberg', 112),
                ('The Verge', 87),
                ('WSJ', 62)
            ],
            'top_topics': [
                ('AI/Machine Learning', 404),
                ('Hardware/Chips', 44),
                ('Gaming', 32)
            ]
        }

        result = format_status_section(test_data)

        # Check semantic HTML structure
        self.assertIn('<section class="status-section"', result)
        self.assertIn('aria-labelledby="status-heading"', result)
        self.assertIn('id="status-heading"', result)

        # Check time element with datetime attribute
        self.assertIn('<time datetime="2025-12-23T14:30:00"', result)
        self.assertIn('December 23, 2025', result)

        # Check grid layout structure
        self.assertIn('<div class="status-grid">', result)
        self.assertIn('<div class="status-card">', result)

        # Check data presence
        self.assertIn('12,065', result)
        self.assertIn('1,736', result)
        self.assertIn('Bloomberg', result)
        self.assertIn('112', result)
        self.assertIn('AI/Machine Learning', result)
        self.assertIn('404', result)

        # Check proper list types (ul for archive, ol for sources/topics)
        self.assertIn('<ul class="status-list">', result)
        self.assertIn('<ol class="status-list">', result)

        # Check span elements for styling
        self.assertIn('class="stat-label"', result)
        self.assertIn('stat-value', result)
        self.assertIn('stat-number', result)


if __name__ == '__main__':
    unittest.main()
