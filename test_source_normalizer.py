#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for source names."""
import unittest

from source_normalizer import normalize_source


class TestNormalizeSource(unittest.TestCase):
    def test_new_york_times_has_one_name(self):
        """'The New York Times' was missing, so the race chart showed the paper twice"""
        for name in ('The New York Times', 'New York Times', 'NY Times', 'NYT', 'NYTimes', 'the new york times '):
            self.assertEqual(normalize_source(name), 'NYTimes', name)

    def test_sections_stay_separate(self):
        self.assertEqual(normalize_source('NYTimes Magazine'), 'NYTimes Magazine')


if __name__ == '__main__':
    unittest.main()
