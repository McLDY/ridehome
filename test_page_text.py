#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for writing links onto pages."""
import unittest

from fake_links import link
from page_text import escape_html, escape_markdown, link_html, link_markdown


class TestMarkdown(unittest.TestCase):
    def test_source_follows_the_link_if_there_is_one(self):
        self.assertEqual(link_markdown(link('A', url='https://a.com', source='WSJ')), '[A](https://a.com) (WSJ)')
        self.assertEqual(link_markdown(link('A', url='https://a.com', source=None)), '[A](https://a.com)')

    def test_pipe_would_turn_the_line_into_a_table(self):
        """Three links showed up as raw text because of this"""
        self.assertEqual(escape_markdown('Xbox Series X|S'), r'Xbox Series X\|S')

    def test_characters_with_a_meaning_are_escaped(self):
        for text, escaped in {
            'BLACK HOLE *RIGHT* AT': r'BLACK HOLE \*RIGHT\* AT',
            '@c1truz_ thread': r'@c1truz\_ thread',
            'on <10% of accounts': r'on \<10% of accounts',
            'The [sic] `code`': r'The \[sic\] \`code\`',
            r'C:\ drive': r'C:\\ drive',
            'Streaming $$$+': r'Streaming \$\$$+',
            '~~Twitter~~ X': r'\~~Twitter\~~ X',
            'How &amp; works': 'How &amp;amp; works',
        }.items():
            with self.subTest(text):
                self.assertEqual(escape_markdown(text), escaped)

    def test_template_code_in_a_title_would_stop_the_site_build(self):
        self.assertEqual(escape_markdown('Use {{ x }} or {% y %}'), 'Use &#123;&#123; x }} or &#123;% y %}')

    def test_ordinary_punctuation_is_left_alone(self):
        text = 'Apple\'s $495M “M&A” deal -- 5.5% (really): #1, 50+ "wins"!'
        self.assertEqual(escape_markdown(text), text)

    def test_address_cannot_end_the_link_early(self):
        """Four links showed up as raw text because of parentheses"""
        self.assertEqual(link_markdown(link('A', url='https://a.com/B_(c)?d=e|f&g_h=1%20', source='X|Y')),
                         r'[A](https://a.com/B_%28c%29?d=e%7Cf&g_h=1%20) (X\|Y)')


class TestHtml(unittest.TestCase):
    def test_text_and_address_are_escaped(self):
        self.assertEqual(link_html(link('<b> & "C"', url='https://a.com/?a=1&b="2"', source='Food & Wine')),
                         '<a href="https://a.com/?a=1&amp;b=%222%22">&lt;b&gt; &amp; "C"</a> (Food &amp; Wine)')
        self.assertEqual(link_html(link('A', url='https://a.com', source=None)), '<a href="https://a.com">A</a>')

    def test_template_code_would_stop_the_site_build(self):
        self.assertEqual(escape_html('{{ x }} {% y %}'), '&#123;&#123; x }} &#123;% y %}')


if __name__ == '__main__':
    unittest.main()
