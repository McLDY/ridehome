#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Settles the source of a link: one name per publication, however the host spells it.

To merge or rename a source, edit the lists below. The next daily run applies
them to every stored link. Sections keep their own name, so Bloomberg Opinion
is not Bloomberg.
"""
import re
from collections import Counter
from urllib.parse import urlsplit

# Preferred spellings. Capitals, spaces, punctuation and a leading "The" don't
# matter when matching, so only other names for a source need an alias.
NAMES = [
    '404 Media', '9to5Google', '9to5Mac', 'a16z', 'ABC News', 'Above Avalon', 'Adweek', 'Aeon',
    'AlexDanco.com', 'Amazon', 'Amazon Day One Blog', 'AnandTech', 'Android Authority', 'Android Central',
    'Android Police', 'Anthropic', 'AP', 'Apple', 'AppleInsider', 'Apple Newsroom', 'Apple Podcasts',
    'Ars Technica', 'Asymco', 'The Athletic', 'The Atlantic', 'AVC', 'Axios', 'BBC', 'Benedict Evans',
    'Big Technology', 'Billboard', 'BleepingComputer', 'The Block', 'Bloomberg', 'Bloomberg Businessweek',
    'Bloomberg Law', 'Bloomberg Opinion', 'Business Insider', 'Business Wire', 'BuzzFeed',
    'BuzzFeed News', 'CBS News', 'Chainalysis', 'Cheddar', 'CityLab', 'CJR', 'Cloudflare Blog', 'CNBC',
    'CNET', 'CNN', 'CNN Business', 'CoinDesk', 'Cointelegraph', 'Counterpoint', 'Counterpoint Research',
    'Crunchbase', 'Crunchbase News', 'Crypto Briefing', 'CryptoNews', 'Cult of Mac', 'CyberScoop',
    'Daily Beast', 'The Daily Dot', 'Daring Fireball', 'Deadline', 'The Decoder', 'Decrypt', 'The Deep View',
    'Digiday', 'Digital Trends', 'The Economic Times', 'The Economist', 'EFF', 'Electrek', 'Emojipedia',
    'Engadget', 'Eurogamer', 'Every', 'Facebook', 'Facebook Newsroom', 'Fast Company', 'Forbes', 'Fortune',
    'Fortune Crypto', 'FT', 'Futurism', 'Game File', 'GamesBeat', 'GamesIndustry.biz',
    'GameSpot', 'GeekWire', 'Gizmodo', 'GoodEReader', 'Google', 'GQ', 'Grub Street', 'GSMArena',
    'The Guardian', 'The Hill',
    'The Hollywood Reporter', 'How-To Geek', 'Huffington Post', 'IDC', 'IEEE Spectrum', 'iFixit', 'IGN',
    'iMore', 'Implicator.ai', 'Inc.', 'The Independent', 'The Information', 'Input',
    'Insider', 'Intelligencer', 'The Intercept', 'The Interface', 'Jalopnik', 'The Keyword', 'Kotaku',
    'Krebs on Security', 'Laptop Mag', 'Latent Space', 'LA Times', 'Longreads', 'Loop Ventures', 'MacRumors',
    'MacStories', 'Macworld', 'Margins', 'Marker', 'MarketWatch', 'The Markup', 'Mashable', 'MatthewBall.vc',
    'Matthew Green', 'Medium', 'Mel Magazine', 'Meta', 'Microsoft', 'MIT Technology Review', 'Monday Note',
    'Moneycontrol', 'Motherboard', 'Music Ally', 'Music Business Worldwide', 'Nature', 'NBC News',
    'Neowin', 'New Atlas', 'Newcomer', 'New Scientist', 'The New Stack', 'The New Yorker',
    'New York Magazine', 'Nextgov', 'Nieman Lab', 'Nikkei Asia', 'Nikkei Asian Review', 'Not Boring', 'NPR',
    'Nvidia', 'NY Daily News', 'NYPost', 'NYTimes', 'NYTimes DealBook', 'NYTimes Magazine', 'NYTimes Opinion',
    'OneZero', 'OpenAI', 'The Outline', 'Outside', 'Paleofuture', 'PC Gamer', 'PCMag', 'PetaPixel', 'Podcast',
    'Pew Research Center', 'Platformer', 'Politico', 'Politico Magazine', 'Polygon', 'ProPublica', 'Protocol',
    'Puck', 'Quanta Magazine', 'Quartz', 'Read Max', 'Recode', 'The Record', 'The Register', 'Rest of World',
    'Reuters', 'The Ringer', 'Road to VR', 'Rolling Stone', 'RunTimeWire', 'San Francisco Chronicle',
    'Scientific American', 'Search Engine Journal', 'Search Engine Land', 'Search Engine Roundtable',
    'Semafor', 'SemiAnalysis', 'Sifted', 'SiliconANGLE', 'Silicon Republic', 'Simon Willison',
    'Six Colors', 'SlashGear', 'Slate',
    'Social Media Today', 'South China Morning Post', 'Spyglass', 'Steven Sinofsky', 'Stratechery',
    'The Streamable', 'Sydney Morning Herald', 'TechCrunch', 'TechDirt', 'Tech.eu', 'Tech in Asia',
    'Techmeme', 'TechRadar', 'TechSpot', 'TestingCatalog', 'TheWrap', 'Thurrott.com',
    'Time', 'TNW', "Tom's Guide", "Tom's Hardware", 'TubeFilter', 'Twitter/X', 'Upload', 'UploadVR', 'UX Collective',
    'USA Today', 'Vanity Fair', 'Variety', 'VentureBeat', 'The Verge', 'Vice', 'Video Games Chronicle',
    'Vox', 'Vulture', 'Washington Post', 'Wikipedia', 'Windows Central', 'Wired', 'Worldcoin',
    'WSJ', 'XDA Developers', 'Yahoo Finance', 'Y Combinator', 'YouTube', 'ZDNet',
]

# Other names, abbreviations and typos
ALIASES = {
    'a16z': ['Andreessen Horowitz'],
    'AP': ['Associated Press', 'AP News'],
    'Ars Technica': ['ArsTechica', 'Ars'],
    'BBC': ['BBC News'],
    'Bloomberg': ['Bloomberg News', 'Bloomberg | Quint', 'Boomberg'],
    'Bloomberg Businessweek': ['Businessweek'],
    'Every': ['Every.to'],
    'Fast Company': ['Fact Company'],
    'FT': ['The Financial Times'],
    'The Hollywood Reporter': ['THR'],
    'IEEE Spectrum': ['iee Spectrum'],
    'Input': ['Input Magazine'],
    'LA Times': ['The Los Angeles Times'],
    'MIT Technology Review': ['Technology Review'],
    'Motherboard': ['Vice/Motherboard'],
    'New York Magazine': ['NYMag', 'NY Magazine'],
    'Nieman Lab': ['NeimanLab'],
    'NYTimes': ['The New York Times', 'NYT'],
    'NYTimes DealBook': ['Dealbook/NYT'],
    'Quanta Magazine': ['Quanta'],
    'Quartz': ['QZ'],
    'Simon Willison': ["Simon Willison's Blog", "Simon Willison's Weblog"],
    'South China Morning Post': ['SCMP'],
    'Stratechery': ['Stretechery'],
    'Thurrott.com': ['Thurrott'],
    'Twitter/X': ['Twitter', 'X', 'Twitter Thread'],
    'Video Games Chronicle': ['VGC'],
    'Washington Post': ['WaPo'],
    'Wired': ['WiredUK'],
    'WSJ': ['The Wall Street Journal', 'Wall Street Jounal'],
    'XDA Developers': ['XDA'],
}

# Used only when the notes give no name. "www." doesn't matter.
DOMAINS = {
    '9to5google.com': '9to5Google',
    '9to5mac.com': '9to5Mac',
    'aeon.co': 'Aeon',
    'apnews.com': 'AP',
    'arstechnica.com': 'Ars Technica',
    'axios.com': 'Axios',
    'bbc.co.uk': 'BBC',
    'bbc.com': 'BBC',
    'bloomberg.com': 'Bloomberg',
    'cnbc.com': 'CNBC',
    'daringfireball.net': 'Daring Fireball',
    'economist.com': 'The Economist',
    'eff.org': 'EFF',
    'every.to': 'Every',
    'fastcompany.com': 'Fast Company',
    'forbes.com': 'Forbes',
    'ft.com': 'FT',
    'gq.com': 'GQ',
    'nature.com': 'Nature',
    'newyorker.com': 'The New Yorker',
    'nymag.com': 'New York Magazine',
    'nytimes.com': 'NYTimes',
    'podcasts.apple.com': 'Apple Podcasts',
    'politico.com': 'Politico',
    'quantamagazine.org': 'Quanta Magazine',
    'qz.com': 'Quartz',
    'restofworld.org': 'Rest of World',
    'reuters.com': 'Reuters',
    'rollingstone.com': 'Rolling Stone',
    'scientificamerican.com': 'Scientific American',
    'spectrum.ieee.org': 'IEEE Spectrum',
    'stratechery.com': 'Stratechery',
    'techcrunch.com': 'TechCrunch',
    'techmeme.com': 'Techmeme',
    'technologyreview.com': 'MIT Technology Review',
    'theatlantic.com': 'The Atlantic',
    'theguardian.com': 'The Guardian',
    'theinformation.com': 'The Information',
    'theverge.com': 'The Verge',
    'twitter.com': 'Twitter/X',
    'variety.com': 'Variety',
    'vice.com': 'Vice',
    'vox.com': 'Vox',
    'vulture.com': 'Vulture',
    'washingtonpost.com': 'Washington Post',
    'wired.com': 'Wired',
    'wsj.com': 'WSJ',
    'x.com': 'Twitter/X',
    'youtube.com': 'YouTube',
}


def source_of(name, url):
    """
    Return the source of a link credited to `name` in the notes, or None.

    The name wins over the address. A name that isn't listed is kept as written,
    except that a pair such as "Author/Publication" gives the listed one.
    """
    name = ' '.join((name or '').split())
    if not name:
        return DOMAINS.get((urlsplit(url).hostname or '').removeprefix('www.'))
    if _fold(name) in _BY_FOLDED_NAME:
        return _BY_FOLDED_NAME[_fold(name)]
    # A hyphen separates only with spaces around it: Ming-Chi Kuo is one name
    for part in re.split(r'[/|]| - ', name):
        if _fold(part) in _BY_FOLDED_NAME:
            return _BY_FOLDED_NAME[_fold(part)]
    return name


def update_stored_sources(conn):
    """Apply the lists to every stored link. Returns {(old, new): number of links}."""
    changes = Counter()
    for row_id, old, url in conn.execute('SELECT id, source, url FROM links').fetchall():
        new = source_of(old, url)
        if new != old:
            conn.execute('UPDATE links SET source = ? WHERE id = ?', (new, row_id))
            changes[old, new] += 1
    return changes


def _fold(name):
    name = re.sub(r'^([Tt]he\s+|THE\s+|The(?=[A-Z]))', '', name.strip())
    return re.sub(r'[\W_]', '', name.lower())


_BY_FOLDED_NAME = {_fold(name): name for name in NAMES}
_BY_FOLDED_NAME.update({_fold(alias): name for name, aliases in ALIASES.items() for alias in aliases})
