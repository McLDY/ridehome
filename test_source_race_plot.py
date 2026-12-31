#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the Source Trends section: the table the browser script draws the chart from."""
import unittest
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

from fake_links import link
from source_race_plot import render_race_plot

TODAY = date(2026, 1, 15)


def links(day, **counts):
    return [link(date=day, source=source.replace('_', ' ')) for source, count in counts.items() for _ in range(count)]


class TestRenderRacePlot(unittest.TestCase):
    def table(self, links):
        soup = BeautifulSoup(render_race_plot(links, TODAY), 'html.parser')
        return [[cell.get_text() for cell in row.find_all(['th', 'td'])] for row in soup.select('table tr')]

    def sources(self, links):
        return self.table(links)[0][1:]

    def test_a_column_per_source_by_total_and_a_row_per_month(self):
        rows = self.table(links('2026-01-02', WSJ=2, Bloomberg=1) + links('2025-12-31', Bloomberg=7))
        self.assertEqual(rows[0], ['Month', 'Bloomberg', 'WSJ'])
        self.assertEqual(rows[-2:], [['Dec 2025', '7', '0'], ['Jan 2026', '1', '2']])
        self.assertEqual((len(rows), rows[1][0]), (25, 'Feb 2024'))

    def test_links_outside_the_months_shown_do_not_count(self):
        """The window once began up to a month before the first month shown"""
        rows = self.table(links('2024-01-31', WSJ=100, Old=100) + links('2024-02-01', WSJ=1, FT=2))
        self.assertEqual(rows[:2], [['Month', 'FT', 'WSJ'], ['Feb 2024', '2', '1']])

    def test_source_that_led_only_one_month_is_included(self):
        steady = links('2026-01-02', A=9, B=9, C=9, D=9, E=9, F=1)
        self.assertNotIn('F', self.sources(steady))
        self.assertIn('F', self.sources(steady + links('2025-06-01', F=1)))

    def test_tie_for_the_last_place_goes_to_the_higher_total_then_the_name(self):
        tied = links('2026-01-02', A=9, B=9, C=9, D=9, F=1, E=1)
        self.assertEqual(self.sources(tied), ['A', 'B', 'C', 'D', 'E'])
        more = links('2025-06-01', A=9, B=9, C=9, D=9, G=9, F=1)
        self.assertEqual(self.sources(tied + more), ['A', 'B', 'C', 'D', 'G', 'F'])

    def test_escapes_source_names(self):
        self.assertIn('A &amp; B &lt;em&gt;', render_race_plot([link(date='2026-01-02', source='A & B <em>')], TODAY))

    def test_no_blank_lines_that_would_end_the_html_block_in_markdown(self):
        self.assertNotIn('\n\n', render_race_plot(links('2026-01-02', WSJ=1), TODAY))

    def test_none_without_sources(self):
        self.assertIsNone(render_race_plot([], TODAY))
        self.assertIsNone(render_race_plot([link(date='2026-01-02', source=None)], TODAY))

    def test_every_script_hook_is_in_the_markup(self):
        content = render_race_plot(links('2026-01-02', WSJ=1), TODAY)
        for hook in ('id="source-race"', 'class="race-data"', '/assets/js/source-race.js'):
            self.assertIn(hook, content)
        self.assertTrue(Path('docs/assets/js/source-race.js').exists())


if __name__ == '__main__':
    unittest.main()
