#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for reading episode notes: a piece of HTML in, links out. Most cases come from real episodes."""
import unittest

from episode_notes import read_notes

INTRO = ('<p><strong>Apple does a big acquisition. OpenAI is racing to IPO. '
         'And, of course, the Weekend Longreads Suggestions.</strong></p>')
SHORT_INTRO = '<p><em><strong>Intro mentioning the Weekend Longreads Suggestions.</strong></em></p>'


def items(*titles):
    """A list with one link per title"""
    return '<ul>' + ''.join(f'<li><a href="https://example.com/{title.lower().replace(" ", "-")}">{title}</a> (WSJ)</li>'
                            for title in titles) + '</ul>'


class NotesTest(unittest.TestCase):
    def assertRead(self, html, show=(), long=(), unreadable=()):
        notes = read_notes(html)
        titles = {'showlink': [], 'longread': []}
        for link in notes.links:
            titles[link['link_type']].append(link['title'])
        self.assertEqual((titles['showlink'], titles['longread'], notes.unreadable),
                         (list(show), list(long), list(unreadable)))


class TestShowLinks(NotesTest):
    def test_list_below_links_header(self):
        self.assertRead(f'<p>Links:</p>\n{items("A", "B")}', show=['A', 'B'])

    def test_no_header(self):
        """The usual layout since July 2025: an intro, then the list"""
        self.assertRead('<p>Some intro text about the episode.</p>' + items('A', 'B'), show=['A', 'B'])

    def test_first_list_counts_without_a_header(self):
        self.assertRead('<p>Intro</p>' + items('A') + '<p>More text</p>' + items('B'), show=['A'])

    def test_header_wins_over_an_earlier_list(self):
        self.assertRead('<p>Bibliography:</p>' + items('Book') + '<p>Links:</p>' + items('A'), show=['A'])

    def test_every_links_header_counts(self):
        """June 6, 2022: the second list was lost"""
        self.assertRead('<p>WWDC Links:</p>' + items('A', 'B') + '<p>Non-WWDC Links:</p>' + items('C'),
                        show=['A', 'B', 'C'])

    def test_header_must_end_in_links(self):
        """April 14, 2020"""
        self.assertRead('<p>Links:</p>' + items('A') + '<p>Links to job openings:</p>' + items('Job'), show=['A'])

    def test_later_list_wins_under_the_same_header(self):
        """September 30, 2021: the first list was really sponsors"""
        self.assertRead('<p>Links:</p>' + items('Sponsor') + '<p>Links:</p>' + items('A', 'B'), show=['A', 'B'])


class TestSponsors(NotesTest):
    def test_sponsors_are_never_links(self):
        """June 10, 2024: sponsors were stored as show links"""
        for header in ('Sponsors:', 'Sponsor:', 'Sponsored:', 'Classified:'):
            with self.subTest(header=header):
                self.assertRead(f'<p>{header}</p>' + items('Ad'))
                self.assertRead(f'<p>{header}</p>' + items('Ad') + '<p>Links:</p>' + items('A'), show=['A'])

    def test_sponsor_links_are_not_show_links(self):
        self.assertRead('<p>Links:</p>' + items('A') + '<p>Sponsor Links:</p>' + items('Ad'), show=['A'])

    def test_list_without_a_header_below_sponsors(self):
        self.assertRead('<p>Sponsors:</p>' + items('Ad') + '<p>Also today</p>' + items('A'), show=['A'])

    def test_intro_that_starts_with_sponsors_is_not_a_header(self):
        intro = '<p>Sponsors are leaving Twitter in droves, and Apple may be next to stop its advertising.</p>'
        self.assertRead(intro + items('A'), show=['A'])


class TestLongreads(NotesTest):
    def test_header_wordings_used_by_the_host(self):
        for header in ('Weekend Longreads Suggestions:', 'Longreads', 'The Weekend Longread Suggestions:',
                       'Weekend Longreads Suggestrions:', 'Weekend Longreads Suggestions \u2122',
                       'Weekend Longreads Suggestions for this week', '<strong>Weekend</strong> Longreads'):
            with self.subTest(header=header):
                self.assertRead(f'<p>Links:</p>{items("A")}<p>{header}</p>\n{items("L")}', show=['A'], long=['L'])

    def test_no_links_header(self):
        """November 26, 2025: the show links were lost"""
        self.assertRead(INTRO + items('A', 'B') + '<p>Weekend Longreads Suggestions:</p>' + items('L'),
                        show=['A', 'B'], long=['L'])

    def test_singular_header_below_intro_that_mentions_longreads(self):
        """January 30, 2026: the show links were read as longreads"""
        self.assertRead(INTRO + items('A') + '<p>Weekend Longread:</p>' + items('L'), show=['A'], long=['L'])

    def test_short_intro_above_links_header(self):
        """August 29, 2025: the intro was taken for the longreads header"""
        self.assertRead(SHORT_INTRO + '<p>Links:</p>' + items('A', 'B')
                        + '<p>Weekend Longreads Suggestions</p>' + items('L'), show=['A', 'B'], long=['L'])

    def test_timestamp_is_not_a_header(self):
        """September 5, 2025: a line of the chapter list was taken for the header"""
        self.assertRead('<p><strong>15:35 Longreads</strong></p><p>Links:</p>' + items('A')
                        + '<p>Weekend Longreads Suggestions:</p>' + items('L'), show=['A'], long=['L'])
        self.assertRead('<p><strong>15:35 Longreads</strong></p>' + items('A')
                        + '<p>Longreads</p>' + items('L'), show=['A'], long=['L'])

    def test_text_between_mention_and_list(self):
        self.assertRead('<p>Short text mentioning Longreads here</p><p>Some other paragraph</p>' + items('A')
                        + '<p>Longreads</p>' + items('L'), show=['A'], long=['L'])

    def test_only_longreads(self):
        self.assertRead('<p>Weekend Longreads:</p>' + items('L'), long=['L'])

    def test_link_in_both_lists_is_a_show_link(self):
        self.assertRead('<p>Links:</p>' + items('A', 'B') + '<p>Longreads</p>' + items('B', 'L'),
                        show=['A', 'B'], long=['L'])


class TestItems(NotesTest):
    def read_item(self, item):
        links = read_notes(f'<p>Links:</p><ul><li>{item}</li></ul>').links
        return [(link['title'], link['url'], link['source']) for link in links]

    def test_title_address_and_source(self):
        self.assertEqual(self.read_item('<a href="https://example.com/a">A (really)</a> (Wired)'),
                         [('A (really)', 'https://example.com/a', 'Wired')])

    def test_invisible_characters_are_dropped(self):
        self.assertEqual(self.read_item('<a href="https://example.com/a">\u2060A\u200b </a> (Wired)')[0][0], 'A')

    def test_item_without_a_link_is_skipped(self):
        self.assertEqual(self.read_item('Just text (Wired)'), [])


class TestUnreadable(NotesTest):
    def test_plain_text(self):
        """September 5, 2025: notes without any HTML"""
        self.assertRead('Intro.\n\nLinks:\n\n\nA story (Bloomberg)\n\nWeekend Longreads Suggestions:\n\nB story (FT)\n',
                        unreadable=['links', 'longreads'])

    def test_longreads_header_without_a_list(self):
        self.assertRead(items('A') + '<p>Weekend Longreads:</p><p>None today</p>',
                        show=['A'], unreadable=['longreads'])

    def test_intro_alone_mentions_longreads(self):
        self.assertRead(INTRO + items('A'), show=['A'], unreadable=['longreads'])

    def test_nothing_promised(self):
        self.assertRead('<p>A chat about startups.</p>')
        self.assertRead('')


if __name__ == '__main__':
    unittest.main()
