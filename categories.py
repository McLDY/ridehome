#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
The categories a link can have, and where each one lives on the site.

A category's name is what readers see. Its slug and page address are derived
from the name, so renaming a category moves its page and means updating the
links already stored under the old name.
"""

# In the order Claude is shown them
CATEGORIES = [
    'Regulation/Policy',
    'Security/Privacy',
    'Crypto/Blockchain',
    'Gaming',
    'Hardware/Chips',
    'AI/Machine Learning',
    'Automotive/Mobility',
    'Streaming/Entertainment',
    'E-commerce/Retail',
    'Social Media',
    'Cloud/Enterprise',
    'FinTech',
    'IPO',
    'Other Tech News'
]


def category_slug(name):
    """Return the name as used in file names and addresses: 'AI/Machine Learning' -> 'ai-machine-learning'."""
    return name.lower().replace('/', '-').replace(' ', '-')


def category_page(name):
    """Return the address of the category's page, relative to the site root."""
    return f'categories/{category_slug(name)}.html'
