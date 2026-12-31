#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the Wrapped summary call. No network."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from claude_summarizer import MODEL, ask_claude_for_summary


def reply(*texts, stop_reason='end_turn'):
    blocks = [SimpleNamespace(type='thinking', thinking='')]
    blocks += [SimpleNamespace(type='text', text=text) for text in texts]
    return SimpleNamespace(content=blocks, stop_reason=stop_reason)


class TestAskClaudeForSummary(unittest.TestCase):
    def ask(self, answer):
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test-key'}), patch('anthropic.Anthropic') as client:
            create = client.return_value.messages.create
            create.return_value = answer
            summary = ask_claude_for_summary(
                2025, [('2025-01-02', 'First\nstory'), ('2025-01-03', 'Second')],
                {'Topics': ['IPO', 'Gaming']})
        return summary, create.call_args.kwargs

    def test_returns_one_paragraph_without_the_thinking(self):
        self.assertEqual(self.ask(reply('One.\n\nTwo.\n'))[0], 'One. Two.')

    def test_sends_every_title_and_the_rankings(self):
        request = self.ask(reply('Fine.'))[1]
        prompt = request['messages'][0]['content']
        self.assertEqual(request['model'], MODEL)
        for expected in ('2025-01-02 First story\n', '2025-01-03 Second', 'Topics: IPO, Gaming'):
            self.assertIn(expected, prompt)

    def test_refused_cut_off_or_empty_reply_is_an_error(self):
        for answer in (reply('Half', stop_reason='refusal'), reply('Half', stop_reason='max_tokens'), reply(), reply(' ')):
            with self.subTest(answer=answer), self.assertRaises(RuntimeError):
                self.ask(answer)

    def test_missing_key_is_an_error(self):
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': ''}), self.assertRaisesRegex(ValueError, 'ANTHROPIC_API_KEY'):
            ask_claude_for_summary(2025, [], {})


if __name__ == '__main__':
    unittest.main()
