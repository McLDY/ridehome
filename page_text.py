#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Writes links and other plain text onto a page, as Markdown or HTML.

Titles, sources and episode titles are plain text from the show notes, wherever
they appear on a page. Everything
in them that Markdown, HTML or Jekyll's templates would act on is escaped here.
"""
import re
from html import escape

# $$ starts math and ~~ strikes text out; alone, both are ordinary characters.
# Quotes and dashes are left to Jekyll, which makes them typographic.
MARKDOWN = re.compile(r'[\\`*_\[\]<>|]|\$(?=\$)|~(?=~)')
ENTITY = re.compile(r'&(?=#?\w+;)')

# Characters that could end an address early or be taken for something else
UNSAFE_IN_ADDRESS = re.compile(r'[\s\\()<>"`{}|]')


def link_markdown(link):
    """Return [title](address), with the source behind it if there is one."""
    text = f'[{escape_markdown(link.title)}]({_address(link.url)})'
    return f'{text} ({escape_markdown(link.source)})' if link.source else text


def link_html(link):
    """Return an <a> element, with the source behind it if there is one."""
    text = f'<a href="{escape(_address(link.url))}">{escape_html(link.title)}</a>'
    return f'{text} ({escape_html(link.source)})' if link.source else text


def escape_markdown(text):
    text = MARKDOWN.sub(r'\\\g<0>', ENTITY.sub('&amp;', text))
    return text.replace('{', '&#123;')  # a backslash would not hide {% from Jekyll


def escape_html(text):
    return escape(text, quote=False).replace('{', '&#123;')


def _address(url):
    return UNSAFE_IN_ADDRESS.sub(lambda match: f'%{ord(match[0]):02X}', url)
