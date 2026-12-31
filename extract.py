#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily update for The Ride Home links: downloads the podcast feed, stores the
links of recent episodes, categorizes them and rebuilds the site.
"""
import argparse
import os
import sys
import time
from datetime import date

import feedparser

from episode_ingest import ingest_episodes
from link_categorizer import categorize_links
from rebuild_all import build_site

FEED_URL = 'https://feeds.megaphone.fm/ridehome'
FETCH_ATTEMPTS = 3
FETCH_PAUSE = 5  # seconds


def fetch_episodes():
	"""Download the feed and return its episodes. Exits with an error if it stays unreadable or empty."""
	for attempt in range(1, FETCH_ATTEMPTS + 1):
		if attempt > 1:
			time.sleep(FETCH_PAUSE)
		try:
			feed = feedparser.parse(FEED_URL)
			if feed.entries:
				return feed.entries
			problem = getattr(feed, 'bozo_exception', None) or 'no episodes in it'
		except Exception as e:  # feedparser lets some download errors through, such as a corrupted reply
			problem = e
		print(f"⚠ Attempt {attempt} of {FETCH_ATTEMPTS} to read the feed failed: {problem}")

	sys.exit("❌ Could not read the feed; nothing was changed")


def report_ingest(result):
	"""Print what ingest did, and warn about notes it couldn't read"""
	for change in result.changes:
		print(f"  {change}")
	print(f"✓ {count_links(result.added)} added, {result.corrected} corrected")
	if result.renamed:
		print(f"✓ Source renamed on {count_links(result.renamed)}")

	if result.without_links:
		print("Episodes without links:")
		for episode in result.without_links:
			print(f"  - {episode}")

	if result.unreadable:
		warn('Episode notes', '\n'.join(
			["The notes mention links or longreads, but none could be read:"]
			+ [f"- {episode}" for episode in result.unreadable]))


def categorize():
	"""Categorize everything outstanding. Problems are only warnings, since the next run tries again."""
	try:
		result = categorize_links()
		if result.categorized:
			print(f"✓ Categorized {count_links(result.categorized)}")
		if result.leftovers:
			message = f"{count_links(len(result.leftovers))} still uncategorized; the next run will try again."
			if result.error:
				message += f" Last error: {result.error}"
			warn('Link categorization', '\n'.join([message] + [f"- {title}" for _, title in result.leftovers]))
	except Exception as e:
		warn('Link categorization', f"Categorization failed: {e}")


def count_links(n):
	return f"{n} link" if n == 1 else f"{n} links"


def warn(title, message):
	annotate('warning', title, message)


def annotate(level, title, message):
	"""Print a 'warning' or 'error', as an annotation on the run when in GitHub Actions"""
	if os.environ.get('GITHUB_ACTIONS') == 'true':
		escaped = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
		print(f"::{level} title={title}::{escaped}")
	else:
		print(f"⚠ {title}: {message}")


def publish():
	"""Build the site. A page that can't be built fails the run, after the others are written."""
	result = build_site()
	print(result.summary())
	if result.failed:
		annotate('error', 'Site build', '\n'.join(
			["These pages failed and keep their previous version:"]
			+ [f"- {name}: {error}" for name, error in result.failed.items()]))
		sys.exit("❌ The site is only partly up to date")


def main():
	parser = argparse.ArgumentParser(
		description='Update The Ride Home links from the podcast feed',
		formatter_class=argparse.RawDescriptionHelpFormatter,
		epilog="""
Examples:
  ./extract.py                                # Update from the last 14 days of episodes
  ./extract.py --dry-run                      # Show what would change, without saving
  ./extract.py --date 2026-11-10 2026-01-30   # Only the episodes from these days
		"""
	)
	parser.add_argument('--dry-run', action='store_true',
		help='List links that would be added or corrected, then stop')
	parser.add_argument('--date', nargs='+', type=date.fromisoformat, metavar='YYYY-MM-DD',
		help='Process the episodes from these days (Pacific time), however old')
	args = parser.parse_args()

	print("=== Reading episodes ===")
	result = ingest_episodes(fetch_episodes(), dates=args.date, dry_run=args.dry_run)
	report_ingest(result)
	if args.dry_run:
		print("Dry run: nothing was saved")
		return

	print("\n=== Categorizing links ===")
	categorize()
	print("\n=== Building the site ===")
	publish()


if __name__ == '__main__':
	main()
