#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily update for The Ride Home links: downloads the podcast feed, stores the
links of recent episodes, categorizes them and rebuilds the site.
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import date

import feedparser

from episode_ingest import ingest_episodes
from link_categorizer import categorize_links
from status_generator import get_status_data, format_status_section, update_homepage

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

	if result.without_links:
		print("Episodes without links:")
		for episode in result.without_links:
			print(f"  - {episode}")

	if result.unreadable:
		warn('Episode notes', '\n'.join(
			["The notes mention links or longreads, but none could be read:"]
			+ [f"- {episode}" for episode in result.unreadable]))


def categorize_and_rebuild(changed):
	"""Categorize everything outstanding, then rebuild the site if any link was added, corrected or categorized"""
	categorized = 0
	try:
		result = categorize_links()
		categorized = result.categorized
		if categorized:
			print(f"✓ Categorized {count_links(categorized)}")
		if result.leftovers:
			message = f"{count_links(len(result.leftovers))} still uncategorized; the next run will try again."
			if result.error:
				message += f" Last error: {result.error}"
			warn('Link categorization', '\n'.join([message] + [f"- {title}" for _, title in result.leftovers]))
	except Exception as e:
		warn('Link categorization', f"Categorization failed: {e}")

	if changed or categorized:
		rebuild_site()


def count_links(n):
	return f"{n} link" if n == 1 else f"{n} links"


def warn(title, message):
	"""Print a warning, as an annotation on the run when in GitHub Actions"""
	if os.environ.get('GITHUB_ACTIONS') == 'true':
		escaped = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
		print(f"::warning title={title}::{escaped}")
	else:
		print(f"⚠ {title}: {message}")


def rebuild_site():
	"""Regenerate markdown files from database"""
	print("\n=== Regenerating markdown files ===")
	try:
		result = subprocess.run(['python3', 'rebuild_all.py'],
			capture_output=True, text=True, check=True)
		print(result.stdout)
	except subprocess.CalledProcessError as e:
		print(f"⚠ Warning: Failed to regenerate markdown: {e}")
		print(e.stdout)
		print(e.stderr)
	except OSError as e:
		print(f"⚠ Warning: Failed to regenerate markdown: {e}")


def update_homepage_status():
	"""Refresh the status section of the homepage"""
	print("\n=== Updating homepage status ===")
	try:
		status_data = get_status_data()
		status_section = format_status_section(status_data)
		update_homepage(status_section)
		print("✓ Homepage status updated")
	except Exception as e:
		print(f"⚠ Warning: Failed to update homepage status: {e}")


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

	categorize_and_rebuild(result.added + result.corrected)
	update_homepage_status()


if __name__ == '__main__':
	main()
