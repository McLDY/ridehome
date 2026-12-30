#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Asks Claude to categorize numbered titles.

This module only makes the call and reads the reply. Choosing links, checking
categories, retrying and saving belong to link_categorizer.
"""
import json
import os

from dotenv import load_dotenv

from categories import TOPIC_CATEGORIES

# Load ANTHROPIC_API_KEY from .env if present
load_dotenv()

DEFAULT_MODEL = 'claude-haiku-4-5-20251001'


def ask_claude(titles, model=DEFAULT_MODEL, retry=False):
    """
    Return {position: category} for the titles, counting from 1.

    Positions may be missing and categories may be invented. Raises if the
    call fails, the API key is missing or the reply is unreadable.
    """
    api_key = os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY is not set")

    import anthropic
    message = anthropic.Anthropic(api_key=api_key).messages.create(
        model=model,
        max_tokens=8000,
        system=_system_prompt(retry),
        messages=[
            {"role": "user", "content": _user_prompt(titles)},
            {"role": "assistant", "content": "["}  # Prefill to force a JSON array
        ]
    )
    return parse_reply(message.content[0].text)


def parse_reply(text):
    """Read {number: category} from a reply. Raises ValueError if it isn't JSON."""
    if '[' not in text:
        text = '[' + text  # Claude continued from the prefilled bracket
    items, _ = json.JSONDecoder().raw_decode(text[text.index('['):])

    answers = {}
    for item in items:
        try:
            answers[int(item['number'])] = item['category']
        except (KeyError, TypeError, ValueError):
            continue  # Counts as unanswered
    return answers


def _system_prompt(retry):
    categories_list = "\n".join(f"- {category}" for category in TOPIC_CATEGORIES)
    prompt = f"""You are analyzing tech news article titles from The Ride Home podcast.
Your task is to categorize each title into ONE of these topic categories:

{categories_list}

CRITICAL: You MUST use these EXACT category strings. Do not create variations.
- Use "Security/Privacy" NOT "Privacy/Security"
- Use "E-commerce/Retail" NOT "Retail/E-commerce"
- Use "Regulation/Policy" NOT "Policy/Regulation"
- The order of words matters - copy the exact string from the list above

Guidelines:
- Choose the MOST specific category that fits
- If multiple categories could apply, pick the primary focus
- Use "Other Tech News" only if none of the categories fit
- Consider the main subject, not just keyword matches
- Look at context: "Tesla lawsuit" → Regulation/Policy, not Automotive

Be consistent and accurate. Focus on the primary topic of each article."""

    if retry:
        prompt += """

WARNING: The previous answer for these titles was missing, unreadable or used an unknown category.
Answer for EVERY number, using ONLY the exact category strings listed above."""

    return prompt


def _user_prompt(titles):
    # Keep each title on one line so the numbering stays unambiguous
    numbered = "\n".join(f"{i}. {' '.join(title.split())}" for i, title in enumerate(titles, 1))
    return f"""Categorize these {len(titles)} tech news titles.

{numbered}

Return ONLY a JSON array, with no code block or commentary. Give one object per title,
identified by its number above. Do not repeat the title:
[
  {{"number": 1, "category": "Category Name"}},
  {{"number": 2, "category": "Category Name"}}
]"""
