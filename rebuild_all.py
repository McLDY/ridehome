#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builds the site: every generated page in docs/, from the database. The Wrapped
reports are the exception; year_wrapped writes those on request.

Only pages whose content changed are written. A page that fails keeps its
previous version, the others are still written, and the result names it.
"""
import argparse
import sys
import traceback
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from archive import read_archive
from categories import category_slug
from generate_category_pages import get_all_categories, render_category_page, render_sidebar
from generate_index import generate_index_content
from generate_year_pages import PAGE_CONFIGS, render_year_page
from source_race_plot import render_race_plot


@dataclass
class BuildResult:
    """Page names are paths inside the docs folder."""
    written: list = field(default_factory=list)
    unchanged: list = field(default_factory=list)
    failed: dict = field(default_factory=dict)  # page name: what went wrong

    def summary(self):
        lines = [f"  ✓ {name}" for name in self.written]
        lines += [f"  ❌ {name}: {error}" for name, error in self.failed.items()]
        lines.append(f"Site build: {len(self.written)} written, {len(self.unchanged)} unchanged, {len(self.failed)} failed")
        return '\n'.join(lines)


def build_site(db_path='ridehome.db', docs_dir='docs'):
    """
    Bring every page up to date and return a BuildResult.

    Raises only if the database can't be read at all.
    """
    docs = Path(docs_dir)
    result = BuildResult()
    for name, render in _pages(read_archive(db_path), docs):
        try:
            content = render()
            if content is None:
                continue  # Not enough data for this page yet
            changed = _write_if_changed(docs / name, content)
        except Exception as e:
            traceback.print_exc()
            result.failed[name] = f"{type(e).__name__}: {e}"
        else:
            (result.written if changed else result.unchanged).append(name)
    return result


def _pages(links, docs):
    """Yield (name, function returning the content). Later pages may read earlier ones."""
    for page_type, config in PAGE_CONFIGS.items():
        for year in sorted({link.year for link in links if link.link_type == config['link_type']}, reverse=True):
            yield f"{config['output_prefix']}-{year}.md", partial(render_year_page, links, year, page_type)

    categories = get_all_categories(links)
    for category in categories:
        yield f'categories/{category_slug(category)}.md', partial(render_category_page, links, category)
    yield '_includes/categories/sidebar.html', partial(render_sidebar, categories)

    yield '_includes/source-race.html', partial(render_race_plot, links)
    yield 'index.md', partial(generate_index_content, links, str(docs))  # Links to the pages that exist


def _write_if_changed(path, content):
    """Return whether the file had to be written"""
    data = content.encode('utf-8')
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def main():
    parser = argparse.ArgumentParser(
        description='Rebuild the generated pages from the database',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  ./rebuild_all.py                 # Write every page that changed
  ./rebuild_all.py --db custom.db  # Use another database
        """
    )
    parser.add_argument('--db', default='ridehome.db', help='Database path (default: ridehome.db)')
    parser.add_argument('--docs', default='docs', help='Docs directory (default: docs)')
    args = parser.parse_args()

    for path in (args.db, args.docs):
        if not Path(path).exists():
            sys.exit(f"❌ Not found: {path}")

    result = build_site(args.db, args.docs)
    print(result.summary())
    if result.failed:
        sys.exit(f"❌ These pages failed and keep their previous version: {', '.join(result.failed)}")


if __name__ == '__main__':
    main()
