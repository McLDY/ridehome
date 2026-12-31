#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builds the site: every generated page in docs/, from the database.

Only pages whose content changed are written. A page that fails keeps its
previous version, the others are still written, and the result names it.
"""
import argparse
import sys
import traceback
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from categories import category_slug
from generate_category_pages import get_all_categories, render_category_page, render_sidebar
from generate_index import generate_index_content
from generate_year_pages import PAGE_CONFIGS, get_available_years, render_year_page
from year_wrapped import generate_markdown_report, generate_wrapped_report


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


def build_site(db_path='ridehome.db', docs_dir='docs', wrapped=False):
    """
    Bring every page up to date and return a BuildResult.

    Existing Wrapped reports are only rebuilt when asked. Raises only if the
    database can't be read at all.
    """
    docs = Path(docs_dir)
    result = BuildResult()
    for name, render in _pages(str(db_path), docs, wrapped):
        try:
            content = render()
            if content is None:
                continue  # Not enough data for this page yet
            changed = _write_if_changed(docs / name, content)
        except (Exception, SystemExit) as e:  # year_wrapped exits when a year page is missing
            traceback.print_exc()
            result.failed[name] = f"{type(e).__name__}: {e}"
        else:
            (result.written if changed else result.unchanged).append(name)
    return result


def _pages(db_path, docs, wrapped):
    """Yield (name, function returning the content). Later pages may read earlier ones."""
    years = get_available_years(db_path)
    for page_type, config in PAGE_CONFIGS.items():
        for year in years.get(config['link_type'], []):
            yield f"{config['output_prefix']}-{year}.md", partial(render_year_page, db_path, year, page_type)

    categories = get_all_categories(db_path)
    for category in categories:
        yield f'categories/{category_slug(category)}.md', partial(render_category_page, db_path, category)
    yield '_includes/categories/sidebar.html', partial(render_sidebar, categories)

    if wrapped:
        for report in sorted(docs.glob('*-wrapped.md'), reverse=True):  # Reads the year pages
            yield report.name, partial(_render_wrapped, report.name.split('-')[0], db_path, docs)

    yield 'assets/source-race.svg', partial(_render_race_chart, db_path)
    yield 'index.md', partial(generate_index_content, db_path, str(docs))  # Links to the pages that exist


def _render_wrapped(year, db_path, docs):
    return generate_markdown_report(generate_wrapped_report(int(year), db_path, docs))


def _render_race_chart(db_path):
    from source_race_plot import render_race_plot  # Here so a matplotlib problem only costs the chart
    return render_race_plot(db_path)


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
  ./rebuild_all.py --wrapped       # Also rebuild the existing Wrapped reports
  ./rebuild_all.py --db custom.db  # Use another database
        """
    )
    parser.add_argument('--db', default='ridehome.db', help='Database path (default: ridehome.db)')
    parser.add_argument('--docs', default='docs', help='Docs directory (default: docs)')
    parser.add_argument('--wrapped', action='store_true', help='Also rebuild the existing Wrapped reports')
    args = parser.parse_args()

    for path in (args.db, args.docs):
        if not Path(path).exists():
            sys.exit(f"❌ Not found: {path}")

    result = build_site(args.db, args.docs, wrapped=args.wrapped)
    print(result.summary())
    if result.failed:
        sys.exit(f"❌ These pages failed and keep their previous version: {', '.join(result.failed)}")


if __name__ == '__main__':
    main()
