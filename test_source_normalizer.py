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

    def test_washington_post_and_venturebeat_have_one_name(self):
        for name in ('The Washington Post', 'WashingtonPost', 'WaPo', 'Washington Post'):
            self.assertEqual(normalize_source(name), 'Washington Post', name)
        for name in ('Venture Beat', 'VentureBeat', 'Venturebeat'):
            self.assertEqual(normalize_source(name), 'VentureBeat', name)

    def test_sections_stay_separate(self):
        self.assertEqual(normalize_source('NYTimes Magazine'), 'NYTimes Magazine')


if __name__ == '__main__':
    unittest.main()
