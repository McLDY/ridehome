"""Made-up links for tests."""
from archive import Link


def link(title='A story', date='2025-03-07', link_type='showlink', episode_title='Friday', source='WSJ',
         category=None, url='https://example.com/story', published=0, stored_at='2025-03-07 20:00:00'):
    return Link(title, url, link_type, date, published, episode_title, source, category, stored_at)
