# ridehome

RSS feed parser for [The Ride Home](https://www.ridehome.info/podcast/techmeme-ride-home/) podcast.

Extracts daily show links and Friday longreads from the podcast RSS feed, generating static markdown pages and providing analytics capabilities.

**Live site**: [pberry.github.io/ridehome](https://pberry.github.io/ridehome/)

---

## Features

- **RSS Parsing**: Extracts links from podcast feed HTML content
- **Dual Content Types**: Show links (daily) + Weekend longreads (Fridays)
- **Robust HTML Parsing**: Handles 2,221+ episodes with inconsistent formatting
- **Analytics Database**: SQLite schema with 12,700+ links
- **Static Site Generation**: Markdown output for GitHub Pages
- **Year Wrapped Reports**: Spotify-style yearly summaries
- **Historical Archive**: Complete data from April 2018 to present

---

## Quick Start

```bash
# Install dependencies (requires uv: https://docs.astral.sh/uv/)
uv sync

# Extract links from RSS feed
uv run ./extract.py

# Rebuild all generated markdown files from database
uv run rebuild_all.py

# Generate year wrapped report
uv run year_wrapped.py 2025   # Calls Claude for the closing paragraph

# View output
ls docs/
```

---

## Project Structure

**Core Components** (platform-agnostic):
```
extract.py              # Daily update command
episode_ingest.py       # Stores links from recent episodes
html_parser.py          # HTML parsing logic
sources.py              # Source names: one per publication, however it is spelled
db_schema.py            # SQLite schema
archive.py              # Reads every stored link for the pages
categories.py           # Category names, slugs and page addresses
link_categorizer.py     # Categorizes every uncategorized link, saves, retries
claude_categorizer.py   # The Claude call used by link_categorizer.py
source_race_plot.py     # Data for the homepage's Source Trends chart
year_wrapped.py         # Yearly summary generator
claude_summarizer.py    # Claude call for the yearly summary
rebuild_all.py          # Builds the site: writes every page that changed
```

**Content**:
```
docs/                   # GitHub Pages site output
  all-links-YYYY.md     # Show links by year (2018-2025)
  longreads-YYYY.md     # Friday longreads (2022-2025)
  YYYY-wrapped.md       # Yearly summary reports
```

**Tests**:
```
test_html_parser.py     # HTML parsing tests
test_episode_ingest.py  # Ingest tests (made-up episodes, temp database)
page_text.py            # Writes a link onto a page, escaped
fake_links.py           # Made-up links for page tests
test_archive.py         # Archive tests
test_page_text.py       # Escaping tests
test_sources.py         # Source name tests
test_link_categorizer.py # Categorization tests (fake Claude, temp database)
test_rebuild_all.py     # Site build tests (whole site in a temp folder)
```

---

## Testing

```bash
# Run all tests
uv run python -m unittest discover -p "test_*.py"
```

Tests are based on real RSS feed edge cases and parsing bugs discovered over 7+ years.

---

## Architecture Diagram

```mermaid
flowchart TD
    %% Data Source
    RSS[("RSS Feed<br/>feeds.megaphone.fm/ridehome<br/>2,221 episodes")]

    %% Extraction Layer
    RSS --> EXTRACT["extract.py<br/>Feed Parser"]
    EXTRACT --> HTML_CONTENT["HTML Content<br/>&lt;content:encoded&gt;<br/>(Human-created, inconsistent)"]

    %% HTML Parsing Layer
    HTML_CONTENT --> PARSER["html_parser.py<br/>Pattern Matching"]
    PARSER --> SHOWLINKS_SECTION["Show Links Section<br/>(find_links_section)"]
    PARSER --> LONGREADS_SECTION["Longreads Section<br/>(find_longreads_section)"]

    %% Parsing Details
    SHOWLINKS_SECTION -.->|"Pattern: 'Links:' + &lt;ul&gt;"| SHOWLINKS_UL["&lt;ul&gt; element"]
    SHOWLINKS_SECTION -.->|"Fallback: First &lt;ul&gt;"| SHOWLINKS_UL
    LONGREADS_SECTION -.->|"Pattern: 'Weekend Longreads'"| LONGREADS_UL["&lt;ul&gt; element"]

    %% Data Conversion
    SHOWLINKS_UL --> CONVERT["episode_ingest.py<br/>Match and Correct Links"]
    LONGREADS_UL --> CONVERT

    %% Database Layer (Single Source of Truth)
    CONVERT --> DB[("SQLite Database<br/>ridehome.db<br/>13,851 links")]

    %% Generation Pipeline
    DB --> ARCHIVE["archive.py<br/>Every Link, Newest First"]
    ARCHIVE --> GEN_YEAR["generate_year_pages.py<br/>Yearly Files"]
    ARCHIVE --> GEN_CAT["generate_category_pages.py<br/>Topic Categories"]
    ARCHIVE --> GEN_WRAP["year_wrapped.py<br/>Annual Reports"]
    ARCHIVE --> GEN_INDEX["generate_index.py<br/>Homepage"]

    %% Output Files
    GEN_YEAR --> MD_SHOWLINKS["docs/all-links-YYYY.md<br/>Show Links by Year"]
    GEN_YEAR --> MD_LONGREADS["docs/longreads-YYYY.md<br/>Longreads by Year"]
    GEN_CAT --> MD_CATEGORIES["docs/categories/*.md<br/>14 Topic Categories"]
    GEN_WRAP --> MD_WRAPPED["docs/YYYY-wrapped.md<br/>Year-End Stats"]
    GEN_INDEX --> MD_INDEX["docs/index.md<br/>Homepage"]

    %% GitHub Pages
    MD_SHOWLINKS --> PAGES["GitHub Pages<br/>pberry.github.io/ridehome"]
    MD_LONGREADS --> PAGES
    MD_CATEGORIES --> PAGES
    MD_WRAPPED --> PAGES
    MD_INDEX --> PAGES

    %% Orchestration
    EXTRACT -.->|"Then builds the site"| REBUILD["rebuild_all.py<br/>Orchestrator"]
    REBUILD -.->|"Coordinates"| GEN_YEAR
    REBUILD -.->|"Coordinates"| GEN_CAT
    REBUILD -.->|"Coordinates"| GEN_INDEX

    %% Styling
    classDef source fill:#268bd2,stroke:#073642,color:#fdf6e3
    classDef process fill:#859900,stroke:#073642,color:#fdf6e3
    classDef parser fill:#b58900,stroke:#073642,color:#fdf6e3
    classDef database fill:#d33682,stroke:#073642,color:#fdf6e3
    classDef output fill:#2aa198,stroke:#073642,color:#fdf6e3
    classDef website fill:#6c71c4,stroke:#073642,color:#fdf6e3

    class RSS source
    class EXTRACT,CONVERT,ARCHIVE,REBUILD process
    class HTML_CONTENT,PARSER,SHOWLINKS_SECTION,LONGREADS_SECTION,SHOWLINKS_UL,LONGREADS_UL parser
    class DB database
    class GEN_YEAR,GEN_CAT,GEN_WRAP,GEN_INDEX,MD_SHOWLINKS,MD_LONGREADS,MD_CATEGORIES,MD_WRAPPED,MD_INDEX output
    class PAGES website
```

**Key Architecture Points:**

1. **Database-First Design (v2.0.0)**: SQLite is the single source of truth; all markdown files are generated artifacts
2. **HTML Parsing Complexity**: Human-created RSS content is highly inconsistent (45% standard, 26% no links, 5% no headers)
3. **Pattern Matching**: Two-step structural check (find paragraphs → filter by `<ul>` next sibling → choose shortest)
4. **One Site Build**: `rebuild_all.py` builds every page on each daily run. A page that fails keeps its previous version and fails the run; new links are still committed
5. **Incremental Updates**: Files are only written when their content differs. Wrapped reports are only written by `year_wrapped.py`

---

## Documentation

- **[CLAUDE.md](./CLAUDE.md)** - Project context and architecture
- **[CHANGELOG.md](./CHANGELOG.md)** - Version history

---

## Data

**Current Stats** (as of Dec 2025):
- **12,707 links** extracted (12,058 showlinks + 649 longreads)
- **1,800+ episodes** parsed (April 2018 - Dec 2025)
- **600+ unique sources** identified
- **7.7 years** of data

**Date Range**: April 16, 2018 → December 19, 2025

---

## Contributing

This is a personal learning project, but contributions are welcome!

**Areas for contribution**:
- Parser improvements for edge cases
- Enhanced analytics queries
- UI improvements for GitHub Pages site
- Additional deployment options

---

## License

MIT (see LICENSE file)
