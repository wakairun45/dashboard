# Dashboard

A command-line personal operating system for focus, learning, and self-tracking.

```
    /\_/\  
   ( o.o )  Type 'help' to list commands.
    > ^ <   
(hub) _
```

This is a single-file Python application that integrates productivity systems into one unified workflow: pomodoro timer, spaced repetition, habit tracking, knowledge management, bibliography, and behavioral analytics, all from your terminal.

---

## Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Core Workflows](#core-workflows)
- [Command Reference](#command-reference)
- [Configuration](#configuration)
- [Data & Backups](#data--backups)
- [Future Directions: LLM Integration](#future-directions-llm-integration)
- [Future Directions: Analytics & Insights](#future-directions-analytics--insights)

---

## Philosophy

This is built on a few principles:

1. **Single source of truth** — All your productivity data in one SQLite database
2. **Terminal-native** — No browser tabs, no Electron apps, just your shell
3. **Integrated systems** — Pomodoros link to projects link to intents link to notes
4. **Behavioral economics** — Credits, streaks, and achievements for motivation
5. **Long-term tracking** — Weekly reviews stored as markdown for years of reflection
6. **Ownership** — Your data stays local, exportable, and hackable

---

## Features

### Project & Intent Management
- **Projects** with value tags (Health, Mastery, Connection, Solvency)
- **Daily intents** with priority levels and time estimates
- **Estimation tracking** — Compare estimated vs actual time, build accuracy over time
- Project → Intent → Pomodoro → Note linking for full traceability

### Focus Sessions (Pomodoro)
- Start/stop timer with category and project linking
- Micro-journaling after each session
- Automatic credit rewards
- Fragmentation score (context switches)

### Spaced Repetition (SRS)
- SM-2 algorithm for optimal review scheduling
- Deck-based organization
- CSV/TSV import (Anki-compatible)
- Export for backup or sharing

### Knowledge Base (Notes)
- Markdown files with TOML frontmatter
- Decay scoring — surfaces notes you're forgetting
- Project linking
- Batch import from existing markdown/YAML files

### Bibliography Management
- Paper metadata (title, authors, year, methodology)
- PDF folder scanning with auto-linking
- FZF-powered PDF selection
- Auto-generated review note templates
- Status tracking (unread → reading → read → annotated)

### Vocabulary Tracker
- Word frequency counting for language learning
- Difficulty scoring based on encounters

### Biometrics & Recovery
- Daily sleep, mood, energy logging
- Recovery Index calculation
- Trend analysis over time

### Habit Tracking
- Configurable morning/evening routines
- Streak tracking
- Credit rewards for completion

### Media Budget
- Daily entertainment allowance
- Productive vs unproductive categorization
- Blackout hours enforcement
- Carryover system

### Gamification
- **Credits** — Earn by completing pomodoros, habits, reviews
- **Streaks** — Track consecutive days of activity
- **Achievements** — Unlock milestones

### Weekly Reviews
- Auto-generated markdown reports
- Stored permanently for long-term reflection
- Time by project/value, intent completion, habit rates
- Estimation accuracy analysis
- Reflection prompts

### Hybrid Search (FZF + Ripgrep)
- Unified search across notes, cards, intents, papers, PDFs
- Live preview in terminal
- Keyboard-driven navigation

---

## Installation

### Requirements

- Python 3.8+
- SQLite3 (included with Python)
- Optional: `fzf`, `ripgrep`, `bat` for enhanced search

### Setup

```bash
# Download the script
curl -O https://example.com/dashboard.py

# Or clone and copy
cp dashboard.py ~/bin/dashboard

# Make executable
chmod +x ~/bin/dashboard

# Run
python3 dashboard.py

# Or with alias in .bashrc/.zshrc
alias hub='python3 ~/bin/dashboard.py'
```

### First Run

```bash
$ python3 dashboard.py

[OK] ready.

    /\_/\  
   ( o.o ) Type 'help' to list commands.
    > ^ < 

(hub) _
```

This creates the folder structure:

```
~/hub/
├── data/
│   ├── hub.sqlite      # Main database
│   ├── config/         # TOML configuration files
│   ├── backups/        # Automatic backups
│   └── reviews/        # Weekly review markdown files
├── notes/              # Markdown knowledge base
└── papers/             # PDF storage for bibliography
```

---

## Quick Start

### Morning Routine

```bash
(hub) bio                    # Log sleep/mood/energy
(hub) habit morning          # Check off morning habits
(hub) intent add             # Set today's goals
(hub) dashboard              # See overview
```

### Deep Work Session

```bash
(hub) intent                 # Review today's goals
(hub) pomodoro start         # Begin focus session
# ... work for 25-50 minutes ...
(hub) pomodoro stop          # Log time + micro-journal
```

### Learning Session

```bash
(hub) learn japanese         # Review due flashcards
(hub) card add japanese 食べる | to eat
(hub) note review abc123     # Refresh a decaying note
```

### Research Session

```bash
(hub) biblio import          # Import new PDFs
(hub) biblio open smith2024  # Read a paper
(hub) biblio note smith2024  # Create review note
(hub) biblio status smith2024 annotated
```

### End of Week

```bash
(hub) review generate        # Create weekly review
(hub) review view 2024-W50   # Edit and reflect
(hub) streaks                # Check streaks & achievements
```

---

## Core Workflows

### Workflow 1: Project-Driven Focus

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   PROJECT                │─▶│   INTENT                 │─▶│  POMODORO          │
│  "Thesis"                   │     │ "Ch. 2"                      │     │  2.5 hours.               │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │                   │
       │                   │                   ▼
       │                   │            ┌─────────────┐
       │                   └───▶│   CREDITS                 │
       │                                 │    +25                        │
       ▼                                └─────────────┘
┌─────────────┐
│    NOTE                     │
│ "Chapter 2                │
│  Draft"                       │
└─────────────┘
```

**Commands:**
```bash
proj new "Thesis" Mastery
intent add "Write chapter 2" --project 1 --estimate 3h
pomodoro start  # Links to project
pomodoro stop
note research proj 1
```

### Workflow 2: Literature Review

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  PDF Folder.             │▶│   BIBLIO                     │ ▶ │ REVIEW NOTE.        │
│  (dump)                    │     │  Database                │     │  Template                 │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │   SEARCH                 │
                    │  (fzf+rg)                   │
                    └─────────────┘
```

**Commands:**
```bash
# Dump PDFs
cp ~/Downloads/*.pdf ~/hub/papers/

# Import and catalog
biblio import

# Search across everything
search
# Type: "semiotics" → finds papers, notes, PDFs

# Deep dive on a paper
biblio open peirce1903
biblio note peirce1903
biblio status peirce1903 annotated
```

### Workflow 3: Spaced Repetition Learning

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   IMPORT                  │ ▶│    DECK                     │ ▶│   REVIEW                   │
│  CSV/TSV                 │     │  "japanese"              │     │  SM-2 algo.               │
└─────────────┘     └─────────────┘     └─────────────┘
                                               │
                                               ▼
                                        ┌─────────────┐
                                        │  INTERVALS  │
                                        │ 1d→3d→7d... │
                                        └─────────────┘
```

**Commands:**
```bash
card import japanese ~/flashcards/jlpt_n5.csv
learn japanese
card list japanese
card export japanese ~/backup/jp.csv
```

### Workflow 4: Weekly Reflection

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   LOGGED                 │  ▶│   WEEKLY                 │ ▶│  MARKDOWN           │
│    DATA                     │     │   REVIEW                  │     │   ARCHIVE               │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
      ┌────────────────────┼────────────────────┐
      ▼                                                    ▼                                                    ▼
┌───────────┐      ┌───────────────┐     ┌───────────┐
│  Hours by.           │      │  Estimation                    │     │  Reflect  │
│  Project               │      │   Accuracy                     │     │  Prompts  │
└───────────┘      └───────────────┘     └───────────┘
```

**Commands:**
```bash
review generate          # Creates hub/data/reviews/2024-W50.md
review list              # See all past reviews
review view 2024-W48     # Open in editor
```

---

## Command Reference

### Projects

| Command | Description |
|---------|-------------|
| `proj` | List all projects |
| `proj new "Name" ValueTag` | Create project |
| `proj archive <id>` | Archive project |
| `proj stats <id>` | Detailed statistics |

### Intents

| Command | Description |
|---------|-------------|
| `intent` | List today's intents |
| `intent add` | Interactive add (with estimate) |
| `intent add "Task"` | Quick add |
| `intent done <id>` | Complete (prompts for actual time) |
| `intent stats` | Estimation accuracy over time |

### Pomodoro

| Command | Description |
|---------|-------------|
| `pomodoro start` | Begin focus session |
| `pomodoro stop` | End and log session |

### Flashcards (SRS)

| Command | Description |
|---------|-------------|
| `learn` | Review all due cards |
| `learn <deck>` | Review specific deck |
| `card add <deck>` | Add card interactively |
| `card add <deck> front \| back` | Add inline |
| `card import <deck> <file.csv>` | Import CSV/TSV |
| `card export <deck> <file.csv>` | Export deck |
| `card list <deck>` | List cards in deck |
| `decks` | List all decks with stats |

### Notes

| Command | Description |
|---------|-------------|
| `note <section>` | Create new note |
| `note list` | List all notes |
| `note list proj <id>` | Filter by project |
| `note review <slug>` | Refresh decay score |
| `note import <section> <path>` | Import markdown |
| `note link <slug> <project_id>` | Link to project |

### Bibliography

| Command | Description |
|---------|-------------|
| `biblio` | List all entries |
| `biblio add` | Add interactively |
| `biblio import` | Import from papers folder |
| `biblio link <key>` | Link PDF (fzf) |
| `biblio open <key>` | Open PDF |
| `biblio note <key>` | Generate review note |
| `biblio status <key> <status>` | Update status |
| `biblio search <query>` | Search papers |
| `biblio stats` | Statistics |
| `biblio <key>` | View entry details |

### Habits & Biometrics

| Command | Description |
|---------|-------------|
| `habit morning` | Morning routine checklist |
| `habit evening` | Evening routine checklist |
| `bio` | Log sleep/mood/energy |

### Media

| Command | Description |
|---------|-------------|
| `media open <source>` | Start media session |
| `media close` | End session |
| `media budget` | Check remaining budget |

### Analytics

| Command | Description |
|---------|-------------|
| `dashboard` | Overview panel |
| `streaks` | Current streaks & achievements |
| `review` | Preview current week |
| `review generate` | Save weekly review |
| `review list` | List saved reviews |
| `search` | FZF hybrid search |
| `backup` | Create database backup |

---

## Configuration

Configuration files are stored in `hub/data/config/` as TOML files.

### habits.toml

```toml
[morning]
habits = ["Meditate 10min", "Exercise", "Journal", "Plan day"]

[evening]
habits = ["Review day", "Prepare tomorrow", "Read 20min"]
```

### values.toml

```toml
priority_order = ["Health", "Mastery", "Connection", "Solvency"]
alignment_threshold = 60
```

### media.toml

```toml
daily_budget = 60
cost_per_minute = 1
cooldown_minutes = 15
blackout_hours = [23, 0, 1, 2, 3, 4, 5, 6, 7]
productive_sources = ["nhk", "podcast", "coursera"]
```

### dashboard.toml

```toml
mascot = "robot"  # Options: cat, robot, owl, ghost, coffee, moon, fox, star

# Or custom ASCII:
custom_mascot = """
  ▄▀▀▀▄
 █ ◉ ◉ █
  █ ▼ █
   ▀▀▀
"""
```

---

## Data & Backups

### Database Schema

All data lives in `hub/data/hub.sqlite`:

| Table | Purpose |
|-------|---------|
| `projects` | Long-term goals |
| `intents` | Daily tasks with estimates |
| `pomodoro_sessions` | Focus session logs |
| `notes_meta` | Note index with decay |
| `bibliography` | Paper metadata |
| `cards` | Flashcard content |
| `reviews` | SRS review history |
| `biometrics` | Sleep/mood/energy |
| `habit_logs` | Habit completions |
| `media_sessions` | Entertainment time |
| `credits` | Gamification currency |
| `achievements` | Unlocked milestones |
| `weekly_reviews` | Review metadata |

### Backups

```bash
(hub) backup
# Creates: hub/data/backups/hub_20241215_143022.sqlite

# Manual export
sqlite3 hub/data/hub.sqlite .dump > backup.sql
```

### Data Export

```bash
# Export flashcards
card export japanese ~/backup/japanese.csv

# Weekly reviews are already markdown
ls hub/data/reviews/
# 2024-W48.md  2024-W49.md  2024-W50.md
```

---

## Future Directions: LLM Integration

logs rich structured data about your work patterns, learning, and habits. Here are ideas for LLM-powered features:

### 1. Smart Daily Planning

```bash
(hub) plan tomorrow
```

An LLM analyzes:
- Your active projects and deadlines
- Unfinished intents from today
- Energy patterns (when you're most productive)
- Upcoming SRS reviews

Outputs a suggested schedule:

```
Based on your patterns, here's a suggested plan for tomorrow:

09:00 - Deep work: Thesis Chapter 2 (you're 68% more productive before noon)
11:00 - SRS Review: 23 cards due in japanese, nahuatl
12:00 - Break
14:00 - Literature review: 3 unread papers on semiotics
16:00 - Admin: Respond to emails (your energy typically dips here)

You've been under-sleeping (avg 6.2h). Consider an earlier bedtime.
```

### 2. Intent Decomposition

```bash
(hub) intent add "Write thesis chapter on semiotics"
  [AI] This seems like a large task. Break it down?
  
  Suggested sub-intents:
  1. Outline main arguments (30m)
  2. Draft introduction section (1h)
  3. Write on Firstness/Secondness/Thirdness (2h)
  4. Review and edit (1h)
  
  Add these? (y/n/edit):
```

### 3. Paper Summarization

```bash
(hub) biblio summarize smith2024
```

LLM reads the linked PDF and generates:
- Executive summary
- Key arguments
- Methodology assessment
- Relevance to your projects
- Suggested connections to other papers in your library

### 4. Weekly Review Assistant

```bash
(hub) review generate --with-insights
```

After generating the standard review, an LLM adds:

```markdown
## AI Insights

**Pattern detected:** Your estimation accuracy drops significantly 
after 4pm (62% vs 89% morning). Consider scheduling complex tasks earlier.

**Project health:** "Thesis" has received 12 hours this week but 
"NOEMATON" only 2 hours. Both have similar deadlines.

**Learning velocity:** Your Japanese retention rate improved 15% 
this month. The new sentence mining approach seems effective.

**Suggestion:** You've read 5 papers on semiotics but haven't 
created synthesis notes connecting them. Consider a comparison note.
```

### 5. Natural Language Commands

```bash
(hub) "I worked on my thesis for about 2 hours this morning"

  [AI] Logged:
  - Pomodoro: 120 min, category: writing, project: Thesis
  - Should I mark "Write chapter 2" intent as done?
```

### 6. Conversational Search

```bash
(hub) ask "What did Peirce say about habit formation?"

Searching notes and papers...

From your notes:
- paper_peirce1903.md: "Habit is the final logical interpretant"
- semiotics_overview.md: Discussion of habit as crystallized belief

From bibliography:
- peirce1903semiotics: Chapter 4 covers habit extensively
- bergman2009peirce: Modern interpretation of Peircean habits

Would you like me to synthesize these into a summary?
```

### 7. Flashcard Generation

```bash
(hub) biblio cards smith2024

[AI] Generated 12 flashcards from "Peircean Semiotics in Robotics":

1. Q: What are Peirce's three categories?
   A: Firstness (quality), Secondness (reaction), Thirdness (mediation)

2. Q: How does the paper define "semiotic grounding"?
   A: The process by which an agent establishes meaningful connections...

Add to deck 'philosophy'? (y/n/edit):
```

### 8. Pomodoro Micro-Journal Analysis

```bash
(hub) insights journals

[AI] Analyzing your 147 micro-journal entries...

Themes when sessions go well:
- "Flow state", "clear goal", "no interruptions"

Themes when sessions struggle:
- "Tired", "unclear on next step", "too many tabs"

Recommendation: Your best sessions follow a "clarify goal" ritual. 
Consider adding a 2-minute planning step before each pomodoro.
```

---

## Future Directions: Analytics & Insights

### 1. Energy Mapping

```bash
(hub) analytics energy

Your Peak Hours (last 30 days):

Hour     Productivity    Pomodoros
─────────────────────────────────────
06-09    ░░░░░░░░░░      12
09-12    ████████░░      89  ← PEAK
12-15    ██████░░░░      45
15-18    ███░░░░░░░      23
18-21    █████░░░░░      34
21-00    ██░░░░░░░░      15

Recommendation: Schedule deep work 09:00-12:00
```

### 2. Project Velocity

```bash
(hub) proj velocity 1

Project: Thesis

Weekly Hours (last 8 weeks):
W43  ████████░░░░░░░░  8.2h
W44  ██████████░░░░░░  10.5h
W45  ████░░░░░░░░░░░░  4.0h  ← holiday
W46  ████████████░░░░  12.3h
W47  ██████████████░░  14.1h
W48  ████████████████  16.2h ← record
W49  ██████████████░░  13.8h
W50  ████████░░░░░░░░  8.0h (in progress)

Trend: +2.1h/week avg
At this pace: ~18h/week by end of month
```

### 3. Learning Analytics

```bash
(hub) learn stats

Retention by Deck (last 30 days):

Deck        Cards   Retention   Mature
──────────────────────────────────────
japanese      234       87%       156
nahuatl        89       72%        34
philosophy     45       91%        41

Struggling cards (grade < 3 twice):
- japanese: 起きる, 届ける, 預ける
- nahuatl: tlahtoa, tlacuilo

Review load forecast:
- Tomorrow: 23 cards
- This week: 89 cards
- Next week: 112 cards
```

### 4. Habit Correlation

```bash
(hub) analytics habits

Habit Impact on Productivity:

When you meditate in morning:
- Avg pomodoros: 6.2 (+1.8 vs days without)
- Avg mood: 7.1 (+0.9)

When you exercise:
- Recovery index: +12%
- Next day energy: +1.2

When you journal:
- Intent completion: 78% (+15%)

Strongest predictor of good days: Morning meditation + 7h sleep
```

### 5. Value Alignment Trends

```bash
(hub) analytics values

Time Allocation vs Priorities:

Your stated priorities:
1. Health
2. Mastery  
3. Connection
4. Solvency

Actual allocation (last 30 days):
1. Mastery     68%  ████████████████████
2. Solvency    18%  █████
3. Health       9%  ██
4. Connection   5%  █

Gap analysis:
- Health is #1 priority but #3 in time
- Consider: Schedule explicit health blocks?
```

### 6. Bibliography Network

```bash
(hub) biblio network

Paper Citation Network:

peirce1903 ──┬── smith2024 ──── jones2023
             │
             ├── bergman2009
             │
             └── hookway2012 ── wilson2021

Clusters detected:
- Semiotics core: 8 papers
- Robotics applications: 5 papers  
- Cognitive architectures: 4 papers

Suggested next reads (highly cited, not in library):
- Deacon 1997 "The Symbolic Species"
- Hoffmeyer 2008 "Biosemiotics"
```

### 7. Estimation Calibration

```bash
(hub) intent calibration

Your Estimation Patterns:

By task type:
- Writing: You estimate 20% under (plan +20%)
- Coding: You estimate 35% under (plan +35%)
- Reading: You estimate 10% over (accurate)
- Admin: You estimate accurately

By time of day:
- Morning estimates: 92% accurate
- Afternoon estimates: 71% accurate

By energy level:
- High energy: Slight overconfidence (-8%)
- Low energy: Significant underconfidence (+25%)

Suggested: Add 30% buffer to afternoon coding estimates
```

### 8. Focus Quality Index

```bash
(hub) analytics focus

Focus Quality (last 7 days):

Day    Sessions  Completed  Avg Length  Fragmentation
───────────────────────────────────────────────────────
Mon         6        6        42min         Low
Tue         5        4        38min         Medium
Wed         3        2        25min         High ← many interruptions
Thu         7        7        45min         Low  ← best day
Fri         4        3        30min         Medium
Sat         2        2        50min         Low
Sun         1        1        25min         Low

Insights:
- Thursday had deep focus (no meetings?)
- Wednesday fragmentation correlates with 3 media opens
- Weekend sessions are longer but fewer
```
---

```
    /\_/\  
   ( o.o )  Happy focusing!
    > ^ <
```
