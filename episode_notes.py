#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reads the links out of an episode's notes.

The notes are written by hand and vary a lot. The short line directly above a
list, its header, says what the list holds; most episodes since July 2025 have
no header above the show links. Everything known about how the host writes
notes belongs here.
"""
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from sources import source_of

# Longer lines above a list are the host's intro, not a header
MAX_HEADER = 60

SPONSORS = re.compile(r'(sponsor|classified)', re.I)
LONGREADS = re.compile(r'long\s?read', re.I)
LINKS = re.compile(r'\blinks\s*:?$', re.I)
TIMESTAMP = re.compile(r'\d+:\d\d')  # starts a line of the episode's chapter list

# Zero-width characters the host's editor leaves around titles
INVISIBLE = re.compile('[\u200b\u2060\ufeff]')


@dataclass
class Notes:
    links: list       # dicts with keys: title, url, source, link_type ('showlink' or 'longread')
    unreadable: list  # what the notes mention but don't yield: 'links', 'longreads'


def read_notes(html):
    """Return the Notes. Each address appears once; one in both sections is a show link."""
    soup = BeautifulSoup(html.replace('\n', ''), 'html5lib')
    show_lists, longreads_list = _sort_lists(soup)
    show_links = [link for section in show_lists for link in _links_in(section, 'showlink')]
    longreads = _links_in(longreads_list, 'longread') if longreads_list else []

    links = {}
    for link in show_links + longreads:
        links.setdefault(link['url'], link)

    text = soup.get_text(' ')
    unreadable = []
    if not show_links and re.search(r'\bLinks\b', text):
        unreadable.append('links')
    if not longreads and LONGREADS.search(text):
        unreadable.append('longreads')
    return Notes(list(links.values()), unreadable)


def _sort_lists(soup):
    """Return the lists of show links, and the list of longreads or None"""
    longreads = None
    named = {}  # header: list
    others = []
    for section in soup.find_all('ul'):
        if section.find_parent('ul'):
            continue
        header = _header_above(section)
        if SPONSORS.match(header):
            continue
        if LONGREADS.search(header) and not TIMESTAMP.match(header):
            longreads = section  # The last one wins, longreads come after the show links
        elif LINKS.search(header):
            # Under a repeated header the later list wins: the first was always mislabeled sponsors
            named[header.lower()] = section
        else:
            others.append(section)
    return list(named.values()) or others[:1], longreads


def _header_above(section):
    line = section.find_previous_sibling()
    text = ' '.join(line.get_text().split()) if line and line.name == 'p' else ''
    return text if len(text) <= MAX_HEADER else ''


def _links_in(section, link_type):
    links = []
    for item in section.find_all('li'):
        anchor = item.find('a')
        if not anchor or not anchor.get('href'):
            continue
        # The source follows the link: "Title (Source)"
        source = re.search(r'\(([^\)]+)\)\s*$', item.get_text())
        links.append({
            'title': INVISIBLE.sub('', anchor.get_text()).strip(),
            'url': anchor['href'],
            'source': source_of(source and source.group(1), anchor['href']),
            'link_type': link_type,
        })
    return links
