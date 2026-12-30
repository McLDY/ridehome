#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the Claude call: prompt numbering and reply parsing. No network."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from claude_categorizer import ask_claude, parse_reply


class TestParseReply(unittest.TestCase):
    def test_continues_the_prefilled_bracket(self):
        self.assertEqual(parse_reply('{"number": 1, "category": "Gaming"}]'), {1: 'Gaming'})

    def test_complete_array_in_a_code_block(self):
        self.assertEqual(parse_reply('```json\n[{"number": 2, "category": "IPO"}]\n```'), {2: 'IPO'})

    def test_malformed_items_are_skipped(self):
        reply = '[{"number": 1}, "x", {"number": "two", "category": "IPO"}, {"number": "3", "category": "IPO"}]'
        self.assertEqual(parse_reply(reply), {3: 'IPO'})

    def test_unreadable_reply_raises_value_error(self):
        for reply in ('Sorry, I cannot', '{"number": 1, "category": "Gam', ''):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                parse_reply(reply)


class TestAskClaude(unittest.TestCase):
    def ask(self, titles, **kwargs):
        reply = SimpleNamespace(content=[SimpleNamespace(text='{"number": 1, "category": "Gaming"}]')])
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test-key'}), patch('anthropic.Anthropic') as client:
            create = client.return_value.messages.create
            create.return_value = reply
            answer = ask_claude(titles, 'some-model', **kwargs)
        return answer, create.call_args.kwargs

    def test_sends_one_numbered_line_per_title(self):
        answer, request = self.ask(['First', 'Second\nline'])
        self.assertEqual(answer, {1: 'Gaming'})
        self.assertEqual(request['model'], 'some-model')
        self.assertIn('1. First\n2. Second line\n', request['messages'][0]['content'])

    def test_retry_prompt_is_stricter(self):
        _, first = self.ask(['A'])
        _, again = self.ask(['A'], retry=True)
        self.assertGreater(len(again['system']), len(first['system']))

    def test_missing_key_is_an_error(self):
        with patch.dict(os.environ, clear=True), self.assertRaisesRegex(ValueError, 'ANTHROPIC_API_KEY'):
            ask_claude(['A'], 'some-model')


if __name__ == '__main__':
    unittest.main()
