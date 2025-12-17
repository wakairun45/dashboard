#!/usr/bin/env python3

import os
import sys
import sqlite3
import datetime
import hashlib
import random
import uuid
import cmd
import math
import subprocess
import zipfile
import shlex
from contextlib import contextmanager
from copy import deepcopy

# --- DEPENDENCY CHECK ---
try:
    import toml
except ImportError:
    print("[!] Missing 'toml'. Install via: pip install toml")
    sys.exit(1)

HAS_RICH = False
try:
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, BarColumn, TextColumn
    from rich.layout import Layout
    from rich.panel import Panel
    from rich import box
    HAS_RICH = True
except ImportError:
    print("[!] 'rich' library not found. Running in text-only mode (install 'rich' for UI).")

# --- PATHS & CONSTANTS ---
BASE_DIR = os.getcwd()
HUB_DIR = os.path.join(BASE_DIR, "hub")
DATA_DIR = os.path.join(HUB_DIR, "data")
CONFIG_DIR = os.path.join(DATA_DIR, "config")
DB_FILE = os.path.join(DATA_DIR, "hub.sqlite")
NOTES_DIR = os.path.join(HUB_DIR, "notes")
BACKUPS_DIR = os.path.join(DATA_DIR, "backups")
REVIEWS_DIR = os.path.join(DATA_DIR, "reviews")
PAPERS_DIR = os.path.join(HUB_DIR, "papers")

if os.name == 'posix':
    EDITOR = os.environ.get("EDITOR", "vim")
    PDF_VIEWER = os.environ.get("PDF_VIEWER", "xdg-open")
else:
    EDITOR = os.environ.get("EDITOR", "notepad")
    PDF_VIEWER = "start"

# --- ENSURE DIRECTORIES EXIST ---
def ensure_dirs():
    """Create all necessary directories"""
    for d in [HUB_DIR, DATA_DIR, CONFIG_DIR, NOTES_DIR, BACKUPS_DIR, REVIEWS_DIR, PAPERS_DIR]:
        os.makedirs(d, exist_ok=True)

# --- CONFIG & DEFAULTS ---
class Config:
    DEFAULTS = {
        "values": {
            "priority_order": ["Health", "Mastery", "Connection", "Solvency"],
            "alignment_threshold": 60
        },
        "media": {
            "daily_budget": 60,
            "cost_per_minute": 1,
            "cooldown_minutes": 15,
            "blackout_hours": [23, 0, 1, 2, 3, 4, 5, 6, 7],
            "productive_sources": ["nhk", "podcast", "coursera"]
        },
        "habits": {
            "morning": ["Drink Water", "Exercise", "Plan Day"],
            "night": ["Journal", "Read", "No Screens"],
            "reward_credits": 1
        },
        "contracts": {
            "rules": [
                {"trigger": "media:open", "source": "youtube", "condition": "bio_logged == 0", "msg": "Log Biometrics first."},
                {"trigger": "media:open", "source": "youtube", "condition": "pomodoro_count < 2", "msg": "Complete 2 Pomodoros first."}
            ]
        },
        "pomodoro": {"focus_minutes": 25, "reward_credits": 5},
        "biometrics": {"reward_credits": 2}
    }

    @staticmethod
    def load(section):
        cfg = deepcopy(Config.DEFAULTS.get(section, {}))
        path = os.path.join(CONFIG_DIR, f"{section}.toml")
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    cfg.update(toml.load(f))
            except Exception as e:
                print(f"[!] Error loading {section}.toml: {e}")
        return cfg

# --- UI DESIGN SYSTEM ---
class UI:
    """Consistent ASCII decorations for all sections"""
    
    ICONS = {
        "proj":     "[ ]",
        "note":     "[#]", 
        "learn":    "[?]",
        "vocab":    "[A]",
        "habit":    "[+]",
        "intent":   "[>]",
        "bio":      "[~]",
        "media":    "[|]",
        "pom":      "[@]",
        "search":   "[/]",
        "biblio":   "[B]",
        "ok":       "[*]",
        "err":      "[!]",
        "info":     "[i]",
    }
    
    HEADERS = {
        "proj": """
  ____  ____   ___      _ _____ ____ _____ ____  
 |  _ \\|  _ \\ / _ \\    | | ____/ ___|_   _/ ___| 
 | |_) | |_) | | | |_  | |  _|| |     | | \\___ \\ 
 |  __/|  _ <| |_| | |_| | |__| |___  | |  ___) |
 |_|   |_| \\_\\\\___/ \\___/|_____\\____| |_| |____/ """,
        
        "note": """
  _   _  ___ _____ _____ ____  
 | \\ | |/ _ \\_   _| ____/ ___| 
 |  \\| | | | || | |  _| \\___ \\ 
 | |\\  | |_| || | | |___ ___) |
 |_| \\_|\\___/ |_| |_____|____/ """,

        "learn": """
  _     _____    _    ____  _   _ 
 | |   | ____|  / \\  |  _ \\| \\ | |
 | |   |  _|   / _ \\ | |_) |  \\| |
 | |___| |___ / ___ \\|  _ <| |\\  |
 |_____|_____/_/   \\_\\_| \\_\\_| \\_|""",

        "vocab": """
 __     _____   ____    _    ____  
 \\ \\   / / _ \\ / ___|  / \\  | __ ) 
  \\ \\ / / | | | |     / _ \\ |  _ \\ 
   \\ V /| |_| | |___ / ___ \\| |_) |
    \\_/  \\___/ \\____/_/   \\_\\____/ """,

        "habit": """
  _   _    _    ____ ___ _____ ____  
 | | | |  / \\  | __ )_ _|_   _/ ___| 
 | |_| | / _ \\ |  _ \\| |  | | \\___ \\ 
 |  _  |/ ___ \\| |_) | |  | |  ___) |
 |_| |_/_/   \\_\\____/___| |_| |____/ """,

        "intent": """
  ___ _   _ _____ _____ _   _ _____ ____  
 |_ _| \\ | |_   _| ____| \\ | |_   _/ ___| 
  | ||  \\| | | | |  _| |  \\| | | | \\___ \\ 
  | || |\\  | | | | |___| |\\  | | |  ___) |
 |___|_| \\_| |_| |_____|_| \\_| |_| |____/ """,

        "bio": """
  ____ ___ ___  
 | __ )_ _/ _ \\ 
 |  _ \\| | | | |
 | |_) | | |_| |
 |____/___\\___/ """,

        "search": """
  ____  _____    _    ____   ____ _   _ 
 / ___|| ____|  / \\  |  _ \\ / ___| | | |
 \\___ \\|  _|   / _ \\ | |_) | |   | |_| |
  ___) | |___ / ___ \\|  _ <| |___|  _  |
 |____/|_____/_/   \\_\\_| \\_\\\\____|_| |_|""",
    }

    # Simpler mini headers for inline use
    MINI = {
        "proj":   ">> PROJECTS",
        "note":   ">> NOTES", 
        "learn":  ">> FLASHCARDS",
        "vocab":  ">> VOCABULARY",
        "habit":  ">> HABITS",
        "intent": ">> INTENTS",
        "bio":    ">> BIOMETRICS",
        "search": ">> SEARCH",
        "pom":    ">> POMODORO",
        "media":  ">> MEDIA",
        "biblio": ">> BIBLIOGRAPHY",
    }

    @staticmethod
    def header(section, style="mini"):
        """Print a styled header for a section"""
        if style == "big" and section in UI.HEADERS:
            print(UI.HEADERS[section])
        else:
            icon = UI.ICONS.get(section, "[*]")
            title = UI.MINI.get(section, section.upper())
            print(f"\n{icon} {title}")
        print("─" * 60)

    @staticmethod
    def box(content, title="", width=60):
        """Draw a simple ASCII box around content"""
        lines = content.split('\n')
        max_len = max(len(line) for line in lines) if lines else 0
        w = max(width, max_len + 4, len(title) + 4)
        
        # Top border
        if title:
            pad = (w - len(title) - 2) // 2
            print(f"┌{'─' * pad} {title} {'─' * (w - pad - len(title) - 3)}┐")
        else:
            print(f"┌{'─' * (w - 2)}┐")
        
        # Content
        for line in lines:
            print(f"│ {line:<{w-4}} │")
        
        # Bottom border
        print(f"└{'─' * (w - 2)}┘")

    @staticmethod
    def table_row(cols, widths):
        """Format a table row with fixed column widths"""
        parts = []
        for col, w in zip(cols, widths):
            parts.append(f"{str(col):<{w}}"[:w])
        return " │ ".join(parts)

    @staticmethod 
    def progress_bar(value, max_val, width=20, filled="█", empty="░"):
        """Create an ASCII progress bar"""
        if max_val <= 0:
            pct = 0
        else:
            pct = min(1.0, value / max_val)
        filled_len = int(pct * width)
        return filled * filled_len + empty * (width - filled_len)

    @staticmethod
    def status_icon(status):
        """Return an icon based on status"""
        icons = {
            "done": "[✓]",
            "pending": "[ ]",
            "active": "[*]",
            "archived": "[~]",
            "ok": "[+]",
            "error": "[!]",
            "warning": "[?]",
        }
        return icons.get(status, "[·]")

# --- DB LAYER ---
class DB:
    _conn = None
    _migrated = False
    
    @classmethod
    def connect(cls):
        if cls._conn is None:
            ensure_dirs()
            cls._conn = sqlite3.connect(DB_FILE, check_same_thread=False)
            cls._conn.row_factory = sqlite3.Row
            cls._conn.execute("PRAGMA journal_mode=WAL;")
            cls._conn.execute("PRAGMA foreign_keys=ON;")
        # Run migrations once per session
        if not cls._migrated:
            cls._migrated = True
            cls._run_migrations()
        return cls._conn

    @classmethod
    def _run_migrations(cls):
        """Run all migrations - safe to run multiple times"""
        conn = cls._conn
        # Projects & intents
        conn.execute('CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY, name TEXT UNIQUE, status TEXT, value_tag TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS intents (id INTEGER PRIMARY KEY, date TEXT, text TEXT, type TEXT, priority INTEGER, status TEXT DEFAULT "pending", project_id INTEGER, created_at TEXT)')
        # Pomodoro
        conn.execute('''CREATE TABLE IF NOT EXISTS pomodoro_sessions (
            id INTEGER PRIMARY KEY, session_id TEXT, start_ts TEXT, end_ts TEXT, planned INTEGER, actual INTEGER,
            completed INTEGER, category TEXT, project_id INTEGER, intent_id INTEGER, micro_journal TEXT)''')
        # Media + ledger
        conn.execute('''CREATE TABLE IF NOT EXISTS media_sessions (
            id INTEGER PRIMARY KEY, session_id TEXT, source TEXT, start_ts TEXT, end_ts TEXT, minutes INTEGER,
            productive INTEGER, rating INTEGER, mood_after INTEGER)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS media_ledger (
            date TEXT PRIMARY KEY, budget INTEGER, used INTEGER, carryover INTEGER)''')
        # Vocab
        conn.execute('''CREATE TABLE IF NOT EXISTS vocab (
            id INTEGER PRIMARY KEY, word TEXT UNIQUE, lang TEXT, difficulty REAL, first_seen TEXT, last_seen TEXT, count INTEGER DEFAULT 0)''')
        # Notes + decay
        conn.execute('''CREATE TABLE IF NOT EXISTS notes_meta (
            id INTEGER PRIMARY KEY, slug TEXT UNIQUE, file_path TEXT, title TEXT, tags TEXT, words INTEGER,
            updated_ts TEXT, last_review_ts TEXT, decay_score REAL DEFAULT 1.0)''')
        # Standard
        conn.execute('CREATE TABLE IF NOT EXISTS biometrics (id INTEGER PRIMARY KEY, ts TEXT, sleep REAL, mood INTEGER, energy INTEGER)')
        conn.execute('CREATE TABLE IF NOT EXISTS habit_logs (id INTEGER PRIMARY KEY, ts TEXT, routine TEXT, habit TEXT, completed INTEGER)')
        conn.execute('CREATE TABLE IF NOT EXISTS cards (id INTEGER PRIMARY KEY, deck_id TEXT, front TEXT, back TEXT, tags TEXT, due TEXT, interval INTEGER DEFAULT 0, ease REAL DEFAULT 2.5)')
        conn.execute('CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, card_id INTEGER, ts TEXT, grade INTEGER)')
        conn.execute("CREATE TABLE IF NOT EXISTS credits (id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0)")
        conn.execute("INSERT OR IGNORE INTO credits (id, balance) VALUES (1, 0)")
        conn.execute("CREATE TABLE IF NOT EXISTS credit_ledger (ts TEXT, amount INTEGER, reason TEXT)")
        
        # Achievements table
        conn.execute('''CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY, 
            achievement_id TEXT UNIQUE, 
            name TEXT, 
            description TEXT,
            unlocked_at TEXT)''')
        
        # Weekly reviews metadata
        conn.execute('''CREATE TABLE IF NOT EXISTS weekly_reviews (
            id INTEGER PRIMARY KEY,
            week TEXT UNIQUE,
            file_path TEXT,
            created_at TEXT,
            focus_hours REAL,
            intents_completed INTEGER,
            intents_total INTEGER,
            habit_rate REAL,
            notes_reviewed INTEGER)''')
        
        # Bibliography / Paper management
        conn.execute('''CREATE TABLE IF NOT EXISTS bibliography (
            id INTEGER PRIMARY KEY,
            cite_key TEXT UNIQUE,
            title TEXT,
            authors TEXT,
            year INTEGER,
            status TEXT DEFAULT 'unread',
            methodology TEXT,
            pdf_path TEXT,
            notes_slug TEXT,
            project_id INTEGER,
            tags TEXT,
            abstract TEXT,
            added_at TEXT,
            updated_at TEXT)''')
        
        # Schema migrations for existing databases
        cls._migrate_add_columns(conn)
        conn.commit()

    @classmethod
    def _migrate_add_columns(cls, conn):
        """Add new columns to existing tables - safe to run multiple times"""
        # Notes: add project_id
        cursor = conn.execute("PRAGMA table_info(notes_meta)")
        notes_cols = {row[1] for row in cursor.fetchall()}
        if 'project_id' not in notes_cols:
            conn.execute("ALTER TABLE notes_meta ADD COLUMN project_id INTEGER")
            print("[DB] Migration: Added project_id to notes_meta")
        
        # Intents: add estimate_mins, actual_mins, completed_at
        cursor = conn.execute("PRAGMA table_info(intents)")
        intent_cols = {row[1] for row in cursor.fetchall()}
        if 'estimate_mins' not in intent_cols:
            conn.execute("ALTER TABLE intents ADD COLUMN estimate_mins INTEGER")
            print("[DB] Migration: Added estimate_mins to intents")
        if 'actual_mins' not in intent_cols:
            conn.execute("ALTER TABLE intents ADD COLUMN actual_mins INTEGER")
            print("[DB] Migration: Added actual_mins to intents")
        if 'completed_at' not in intent_cols:
            conn.execute("ALTER TABLE intents ADD COLUMN completed_at TEXT")
            print("[DB] Migration: Added completed_at to intents")
        
        # Projects: add deadline
        cursor = conn.execute("PRAGMA table_info(projects)")
        proj_cols = {row[1] for row in cursor.fetchall()}
        if 'deadline' not in proj_cols:
            conn.execute("ALTER TABLE projects ADD COLUMN deadline TEXT")
            print("[DB] Migration: Added deadline to projects")

    @classmethod
    @contextmanager
    def transaction(cls):
        conn = cls.connect()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise

    @staticmethod
    def migrate():
        # For backwards compatibility - now runs automatically
        DB.connect()

# --- CONTRACTS ---
class Contracts:
    @staticmethod
    def check(trigger, **ctx):
        rules = Config.load("contracts").get("rules", [])
        metrics = Analytics.get_snapshot()
        
        for rule in rules:
            if rule.get("trigger") != trigger:
                continue
            
            match = True
            for k, v in rule.items():
                if k in ['trigger', 'condition', 'msg']:
                    continue
                if ctx.get(k) != v:
                    match = False
                    break
            
            if not match:
                continue
            
            condition = rule.get("condition", "")
            if condition:
                try:
                    # Safe(r) eval for specific metrics
                    allowed_locals = metrics.copy()
                    if eval(condition, {"__builtins__": None}, allowed_locals):
                        return False, rule.get("msg", "Contract violation")
                except Exception as e:
                    print(f"[!] Contract evaluation error: {e}")
        
        return True, ""

# --- MEDIA ECONOMY ---
class MediaEcon:
    @staticmethod
    def ensure_today():
        today = datetime.date.today().isoformat()
        cfg = Config.load("media")
        with DB.transaction() as conn:
            conn.execute("INSERT OR IGNORE INTO media_ledger (date, budget, used, carryover) VALUES (?,?,?,?)",
                         (today, cfg.get("daily_budget", 60), 0, 0))

    @staticmethod
    def get_budget():
        MediaEcon.ensure_today()
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            row = conn.execute("SELECT budget, used, carryover FROM media_ledger WHERE date=?", (today,)).fetchone()
            if row:
                return row['budget'], row['used'], row['carryover']
        cfg = Config.load("media")
        return cfg.get("daily_budget", 60), 0, 0

    @staticmethod
    def log_usage(minutes):
        MediaEcon.ensure_today()
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            conn.execute("UPDATE media_ledger SET used = used + ? WHERE date=?", (minutes, today))
            cost = int(minutes * Config.load("media").get("cost_per_minute", 1))
            if cost > 0:
                Credits.spend(cost, f"media:{today}")

# --- ANALYTICS ---
class Analytics:
    @staticmethod
    def get_snapshot():
        today = datetime.date.today().isoformat()
        metrics = {}
        with DB.transaction() as conn:
            metrics['pomodoro_count'] = conn.execute("SELECT COUNT(*) FROM pomodoro_sessions WHERE completed=1 AND start_ts LIKE ?", (f"{today}%",)).fetchone()[0]
            metrics['bio_logged'] = conn.execute("SELECT COUNT(*) FROM biometrics WHERE ts LIKE ?", (f"{today}%",)).fetchone()[0]
            metrics['credits'] = conn.execute("SELECT balance FROM credits WHERE id=1").fetchone()[0]
        return metrics

    @staticmethod
    def get_recovery_index():
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            bio = conn.execute("SELECT sleep, mood, energy FROM biometrics WHERE ts LIKE ? ORDER BY ts DESC LIMIT 1", (f"{today}%",)).fetchone()
            poms = conn.execute("SELECT COUNT(*) FROM pomodoro_sessions WHERE completed=1 AND start_ts LIKE ?", (f"{today}%",)).fetchone()[0]
            media_bad = conn.execute("SELECT COALESCE(SUM(minutes),0) FROM media_sessions WHERE productive=0 AND start_ts LIKE ?", (f"{today}%",)).fetchone()[0]
            
        if not bio:
            return 50, "Unknown (Log Bio)"
            
        base = (bio['sleep'] * 5) + (bio['mood'] * 3) + (bio['energy'] * 3)
        load = (poms * 2) + (media_bad * 0.2)
        recovery = max(0, min(100, base - load))
        status = "[+] Fresh" if recovery >= 60 else "[~] Draining" if recovery >= 30 else "[-] Burnout Risk"
        return recovery, status

    @staticmethod
    def get_fragmentation():
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            media_opens = conn.execute("SELECT COUNT(*) FROM media_sessions WHERE start_ts LIKE ?", (f"{today}%",)).fetchone()[0]
            pom_switches = conn.execute("SELECT COUNT(DISTINCT category) FROM pomodoro_sessions WHERE start_ts LIKE ?", (f"{today}%",)).fetchone()[0]
        frag_score = media_opens + (pom_switches * 2)
        return frag_score, f"{frag_score} switches"

    @staticmethod
    def value_alignment():
        today = datetime.date.today().isoformat()
        conf = Config.load("values")
        priorities = conf.get("priority_order", [])
        with DB.transaction() as conn:
            rows = conn.execute("""
                SELECT p.value_tag, SUM(ps.actual) as minutes
                FROM pomodoro_sessions ps
                JOIN projects p ON ps.project_id = p.id
                WHERE ps.start_ts LIKE ? AND ps.completed=1
                GROUP BY p.value_tag
            """, (f"{today}%",)).fetchall()
        
        total = sum(r['minutes'] for r in rows) or 0
        if total == 0: return 0
        
        aligned = 0
        for r in rows:
            tag = r['value_tag'] or ""
            if tag in priorities:
                weight = (len(priorities) - priorities.index(tag))
                aligned += r['minutes'] * weight
        
        max_weight = len(priorities) if priorities else 1
        return int((aligned / (total * max_weight)) * 100)

    @staticmethod
    def vocab_trends():
        with DB.transaction() as conn:
            total = conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
            recent = conn.execute("SELECT COUNT(*) FROM vocab WHERE first_seen >= ?", ((datetime.date.today() - datetime.timedelta(days=7)).isoformat(),)).fetchone()[0]
            weak = conn.execute("SELECT word, count FROM vocab ORDER BY count ASC LIMIT 10").fetchall()
        return {"total": total, "new_week": recent, "weak": weak}

# --- NOTE DECAY ---
class Notes:
    @staticmethod
    def compute_decay(last_review_ts, updated_ts):
        if not last_review_ts:
            last = datetime.datetime.fromisoformat(updated_ts) if updated_ts else datetime.datetime.now()
        else:
            last = datetime.datetime.fromisoformat(last_review_ts)
        days = (datetime.datetime.now() - last).days
        decay = 1.0 / (1.0 + (days / 7.0))
        return round(decay, 3)

    @staticmethod
    def parse_yaml_frontmatter(yaml_str):
        """Simple YAML frontmatter parser (handles common cases)"""
        data = {}
        for line in yaml_str.strip().split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip()
                value = value.strip()
                
                # Handle quoted strings
                if (value.startswith('"') and value.endswith('"')) or \
                   (value.startswith("'") and value.endswith("'")):
                    value = value[1:-1]
                # Handle arrays [item1, item2]
                elif value.startswith("[") and value.endswith("]"):
                    items = value[1:-1].split(",")
                    value = [item.strip().strip("'\"") for item in items if item.strip()]
                # Handle booleans
                elif value.lower() == "true":
                    value = True
                elif value.lower() == "false":
                    value = False
                # Handle numbers
                elif value.isdigit():
                    value = int(value)
                # Handle ISO dates (keep as string)
                
                data[key] = value
        return data

    @staticmethod
    def yaml_to_toml_frontmatter(content):
        """Convert YAML frontmatter (---) to TOML frontmatter (+++)"""
        # Check if it's YAML frontmatter
        if not content.startswith("---"):
            return content, False
        
        parts = content.split("---", 2)
        if len(parts) < 3:
            return content, False
        
        yaml_str = parts[1]
        body = parts[2]
        
        # Parse YAML
        data = Notes.parse_yaml_frontmatter(yaml_str)
        
        # Convert to TOML
        toml_lines = []
        for key, value in data.items():
            if isinstance(value, list):
                # Array format
                items = ", ".join(f'"{item}"' for item in value)
                toml_lines.append(f'{key} = [{items}]')
            elif isinstance(value, bool):
                toml_lines.append(f'{key} = {str(value).lower()}')
            elif isinstance(value, int):
                toml_lines.append(f'{key} = {value}')
            else:
                # Escape quotes in string values
                value = str(value).replace('"', '\\"')
                toml_lines.append(f'{key} = "{value}"')
        
        toml_fm = "\n".join(toml_lines)
        new_content = f"+++\n{toml_fm}\n+++{body}"
        return new_content, True

    @staticmethod
    def import_file(source_path, section, convert_yaml=True, project_id=None):
        """Import a markdown file into a section, optionally converting YAML to TOML"""
        if not os.path.exists(source_path):
            return print(f"[X] File not found: {source_path}")
        
        # Read source file
        with open(source_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Convert YAML frontmatter if present
        converted = False
        if convert_yaml:
            content, converted = Notes.yaml_to_toml_frontmatter(content)
        
        # Add project_id to frontmatter if provided
        if project_id and "+++" in content:
            parts = content.split("+++", 2)
            if len(parts) >= 3:
                fm_content = parts[1].strip()
                if f"project_id" not in fm_content:
                    fm_content += f"\nproject_id = {project_id}"
                content = f"+++\n{fm_content}\n+++{parts[2]}"
        
        # Ensure section directory exists
        section_dir = os.path.join(NOTES_DIR, section)
        os.makedirs(section_dir, exist_ok=True)
        
        # Destination path
        filename = os.path.basename(source_path)
        dest_path = os.path.join(section_dir, filename)
        
        # Check for existing file
        if os.path.exists(dest_path):
            overwrite = input(f"  File exists: {filename}. Overwrite? (y/n): ").strip().lower()
            if overwrite != 'y':
                return print("[X] Import cancelled")
        
        # Write converted content
        with open(dest_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        conv_note = " (YAML->TOML)" if converted else ""
        print(f"[Note] Imported{conv_note}: {filename}")
        
        # Index the file
        Notes.index_file(dest_path, project_id=project_id)

    @staticmethod
    def import_batch(source_pattern, section, project_id=None):
        """Import multiple files matching a glob pattern"""
        import glob
        files = glob.glob(os.path.expanduser(source_pattern))
        
        if not files:
            return print(f"[X] No files matching: {source_pattern}")
        
        print(f"[Note] Importing {len(files)} files to '{section}/'")
        for path in files:
            if path.endswith('.md'):
                Notes.import_file(path, section, project_id=project_id)

    @staticmethod
    def list_notes(section=None, project_id=None):
        """List indexed notes, optionally filtered by section/tag or project"""
        with DB.transaction() as conn:
            if project_id:
                rows = conn.execute("""
                    SELECT n.slug, n.title, n.tags, n.words, n.decay_score, n.file_path, n.project_id, p.name as proj_name
                    FROM notes_meta n
                    LEFT JOIN projects p ON n.project_id = p.id
                    WHERE n.project_id = ?
                    ORDER BY n.decay_score ASC
                """, (project_id,)).fetchall()
            elif section:
                rows = conn.execute("""
                    SELECT n.slug, n.title, n.tags, n.words, n.decay_score, n.file_path, n.project_id, p.name as proj_name
                    FROM notes_meta n
                    LEFT JOIN projects p ON n.project_id = p.id
                    WHERE n.tags LIKE ? OR n.file_path LIKE ?
                    ORDER BY n.decay_score ASC
                """, (f"%{section}%", f"{section}/%")).fetchall()
            else:
                rows = conn.execute("""
                    SELECT n.slug, n.title, n.tags, n.words, n.decay_score, n.file_path, n.project_id, p.name as proj_name
                    FROM notes_meta n
                    LEFT JOIN projects p ON n.project_id = p.id
                    ORDER BY n.decay_score ASC
                """).fetchall()
        
        # Header
        filter_text = f" [{section}]" if section else ""
        UI.header("note")
        
        if not rows:
            print(f"  (No notes indexed{filter_text})")
            print("  Use: note <section> or note import <section> <path>")
            print()
            return
        
        print(f"  {'Slug':<10} {'Title':<28} {'Section':<12} {'Decay':<12} {'Project'}")
        print(f"  {'─'*10} {'─'*28} {'─'*12} {'─'*12} {'─'*12}")
        
        for r in rows:
            decay_pct = int(r['decay_score'] * 100)
            decay_bar = UI.progress_bar(decay_pct, 100, width=8)
            section_path = os.path.dirname(r['file_path']) or "root"
            proj = r['proj_name'] or "─"
            title = r['title'][:26] + ".." if len(r['title']) > 28 else r['title']
            
            print(f"  {r['slug']:<10} {title:<28} {section_path:<12} {decay_bar} {decay_pct:>3}% {proj}")
        
        print(f"\n  Total: {len(rows)} notes")

    @staticmethod
    def create(section, project_id=None):
        title = input("Title: ")
        
        # Ask for project if not provided
        if project_id is None:
            project_id = Projects.picker("Link to project? (ID or blank): ")
        
        fname = f"{title.replace(' ', '_').lower()}.md"
        section_dir = os.path.join(NOTES_DIR, section)
        os.makedirs(section_dir, exist_ok=True)
        path = os.path.join(section_dir, fname)
        
        # Build frontmatter with optional project
        fm_lines = [
            f'title = "{title}"',
            f'tags = ["{section}"]',
            f'created = "{datetime.datetime.now()}"'
        ]
        if project_id:
            fm_lines.append(f'project_id = {project_id}')
        
        tpl = f"+++\n{chr(10).join(fm_lines)}\n+++\n\n# {title}\n\n"
        
        if not os.path.exists(path):
            with open(path, "w") as f:
                f.write(tpl)
        
        subprocess.call([EDITOR, path])
        Notes.index_file(path, project_id=project_id)

    @staticmethod
    def index_file(path, project_id=None):
        if not os.path.exists(path): return
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        title = os.path.basename(path)
        fm = {}
        parts = content.split("+++")
        if len(parts) >= 3:
            try:
                fm = toml.loads(parts[1])
                title = fm.get("title", title)
                # Check if project_id is in frontmatter
                if project_id is None and "project_id" in fm:
                    project_id = fm.get("project_id")
            except: pass
        
        slug = hashlib.md5(os.path.relpath(path, NOTES_DIR).encode()).hexdigest()[:8]
        tags = ",".join(fm.get("tags", [])) if fm else ""
        words = len(content.split())
        now = datetime.datetime.now().isoformat()
        
        with DB.transaction() as conn:
            existing = conn.execute("SELECT id, last_review_ts, project_id FROM notes_meta WHERE slug=?", (slug,)).fetchone()
            last_review = existing['last_review_ts'] if existing else None
            # Keep existing project_id if not overriding
            if project_id is None and existing:
                project_id = existing['project_id']
            decay = Notes.compute_decay(last_review, now)
            conn.execute("""INSERT OR REPLACE INTO notes_meta
                          (slug, file_path, title, tags, words, updated_ts, last_review_ts, decay_score, project_id)
                          VALUES (?,?,?,?,?,?,?,?,?)""",
                          (slug, os.path.relpath(path, NOTES_DIR), title, tags, words, now, last_review, decay, project_id))
        
        proj_note = ""
        if project_id:
            with DB.transaction() as conn:
                p = conn.execute("SELECT name FROM projects WHERE id=?", (project_id,)).fetchone()
                if p:
                    proj_note = f" [{p['name']}]"
        print(f"[Note] Indexed '{title}'{proj_note} (decay {decay})")

    @staticmethod
    def link_to_project(slug, project_id):
        """Link an existing note to a project"""
        with DB.transaction() as conn:
            row = conn.execute("SELECT title FROM notes_meta WHERE slug=?", (slug,)).fetchone()
            if not row:
                return print(f"[X] Note '{slug}' not found")
            conn.execute("UPDATE notes_meta SET project_id=? WHERE slug=?", (project_id, slug))
        
        proj_name = ""
        with DB.transaction() as conn:
            p = conn.execute("SELECT name FROM projects WHERE id=?", (project_id,)).fetchone()
            if p:
                proj_name = p['name']
        print(f"[OK] Linked '{row['title']}' to project '{proj_name}'")

    @staticmethod
    def review_note(slug):
        with DB.transaction() as conn:
            row = conn.execute("SELECT id, title, file_path FROM notes_meta WHERE slug=?", (slug,)).fetchone()
            if not row: return print("Note not found.")
            path = os.path.join(NOTES_DIR, row['file_path'])
            if os.path.exists(path):
                subprocess.call([EDITOR, path])
            
            now = datetime.datetime.now().isoformat()
            decay = Notes.compute_decay(now, now)
            conn.execute("UPDATE notes_meta SET last_review_ts=?, decay_score=?, updated_ts=? WHERE slug=?", (now, decay, now, slug))
        print(f"[OK] Reviewed '{row['title']}'")

    @staticmethod
    def review_queue(limit=5):
        with DB.transaction() as conn:
            rows = conn.execute("SELECT slug, title, decay_score FROM notes_meta ORDER BY decay_score ASC LIMIT ?", (limit,)).fetchall()
        return rows

# --- VOCAB SYSTEM ---
class Vocab:
    @staticmethod
    def add(word, lang="jp"):
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            row = conn.execute("SELECT id FROM vocab WHERE word=?", (word,)).fetchone()
            if row:
                conn.execute("UPDATE vocab SET count=count+1, last_seen=? WHERE id=?", (today, row['id']))
                print(f"  [+] Updated: {word}")
            else:
                conn.execute("INSERT INTO vocab (word, lang, difficulty, first_seen, last_seen, count) VALUES (?,?,?,?,?,1)", (word, lang, 2.5, today, today))
                print(f"  [+] Added: {word}")

    @staticmethod
    def stats():
        t = Analytics.vocab_trends()
        
        UI.header("vocab")
        
        print(f"  Total words:     {t['total']}")
        print(f"  New this week:   {t['new_week']}")
        print()
        
        if t['weak']:
            print("  Words needing practice:")
            print(f"  {'─'*30}")
            for w in t['weak'][:5]:
                bar = UI.progress_bar(w['count'], 10, width=10)
                print(f"  {w['word']:<20} {bar} ({w['count']})")
        print()

# --- BIOMETRICS ---
class Biometrics:
    @staticmethod
    def log():
        UI.header("bio")
        try:
            sleep = float(input("  Sleep (hours): "))
            mood = int(input("  Mood (1-10):   "))
            energy = int(input("  Energy (1-10): "))
        except ValueError: 
            return print("  [!] Invalid input")
        
        ts = datetime.datetime.now().isoformat()
        with DB.transaction() as conn:
            conn.execute("INSERT INTO biometrics (ts, sleep, mood, energy) VALUES (?,?,?,?)", (ts, sleep, mood, energy))
        
        reward = Config.load("biometrics").get("reward_credits", 2)
        Credits.add(reward, "biometrics")
        print(f"[OK] Logged | +{reward} credits")

# --- HABITS ---
class Habits:
    @staticmethod
    def check(routine="morning"):
        cfg = Config.load("habits")
        habit_list = cfg.get(routine, [])
        if not habit_list: 
            return print(f"  [!] No {routine} habits configured in hub/data/config/habits.toml")
        
        UI.header("habit")
        print(f"  Routine: {routine.upper()}")
        print()
        
        completed = 0
        ts = datetime.datetime.now().isoformat()
        
        with DB.transaction() as conn:
            for i, habit in enumerate(habit_list, 1):
                response = input(f"  {i}. [ ] {habit} (y/n): ").strip().lower()
                done = 1 if response == 'y' else 0
                completed += done
                conn.execute("INSERT INTO habit_logs (ts, routine, habit, completed) VALUES (?,?,?,?)", (ts, routine, habit, done))
                if done:
                    print(f"       [✓] Done!")
        
        reward = cfg.get("reward_credits", 1) * completed
        total = len(habit_list)
        
        print()
        progress = UI.progress_bar(completed, total, width=20)
        print(f"  Result: {progress} {completed}/{total}")
        
        if completed == total:
            print(f"  [★] PERFECT! +{reward} credits")
        else:
            print(f"  [+] +{reward} credits")
        
        Credits.add(reward, f"habits:{routine}")
        print()

# --- MEDIA ---
class Media:
    active = None
    
    @staticmethod
    def open(source):
        if Media.active: return print("[X] Close current session first.")
        
        h = datetime.datetime.now().hour
        if h in Config.load("media").get("blackout_hours", []):
            return print("[NIGHT] Blackout hour. No media allowed.")
        
        ok, msg = Contracts.check("media:open", source=source)
        if not ok: return print(f"[LOCKED] {msg}")
        
        MediaEcon.ensure_today()
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            ledger = conn.execute("SELECT budget, used FROM media_ledger WHERE date=?", (today,)).fetchone()
            budget, used = ledger['budget'], ledger['used']
        
        if (budget - used) < 1 and source not in Config.load("media").get("productive_sources", []):
            if not Credits.spend(1, f"media_overage:{source}"):
                return print("[X] Budget exceeded & insufficient credits.")
        
        Media.active = {"start": datetime.datetime.now(), "source": source}
        print(f"[>] Started {source}")

    @staticmethod
    def close():
        if not Media.active: return print("[X] No active media session.")
        mins = int((datetime.datetime.now() - Media.active['start']).total_seconds() / 60)
        
        with DB.transaction() as conn:
            sid = str(uuid.uuid4())[:8]
            is_productive = int(Media.active['source'] in Config.load("media").get("productive_sources", []))
            conn.execute("INSERT INTO media_sessions (session_id, source, start_ts, end_ts, minutes, productive, rating, mood_after) VALUES (?,?,?,?,?,?,?,?)",
                         (sid, Media.active['source'], Media.active['start'].isoformat(), datetime.datetime.now().isoformat(), mins, is_productive, 0, 0))
        
        MediaEcon.log_usage(mins)
        Media.active = None
        print(f"[STOP] Logged {mins}m")

# --- PROJECTS & INTENTS ---
class Projects:
    @staticmethod
    def create(name, tag=None):
        with DB.transaction() as conn:
            conn.execute("INSERT OR IGNORE INTO projects (name, status, value_tag) VALUES (?,?,?)", (name, "active", tag or ""))
        print(f"[Proj] Project '{name}' created.")

    @staticmethod
    def list_all():
        """List all projects with summary stats"""
        UI.header("proj")
        
        with DB.transaction() as conn:
            rows = conn.execute("""
                SELECT p.id, p.name, p.status, p.value_tag,
                       COALESCE(SUM(ps.actual), 0) as total_mins,
                       COUNT(DISTINCT ps.id) as pom_count,
                       (SELECT COUNT(*) FROM intents i WHERE i.project_id = p.id AND i.status = 'done') as done_intents,
                       (SELECT COUNT(*) FROM intents i WHERE i.project_id = p.id AND i.status = 'pending') as open_intents,
                       (SELECT COUNT(*) FROM notes_meta n WHERE n.project_id = p.id) as note_count
                FROM projects p
                LEFT JOIN pomodoro_sessions ps ON ps.project_id = p.id AND ps.completed = 1
                GROUP BY p.id
                ORDER BY p.status ASC, total_mins DESC
            """).fetchall()
        
        if not rows:
            print("  (No projects yet - use: proj new <name> <value>)")
            print()
            return
        
        # Header
        print(f"  {'ID':<4} {'Status':<6} {'Name':<20} {'Value':<12} {'Focus':<12} {'Progress':<12} {'Notes'}")
        print(f"  {'─'*4} {'─'*6} {'─'*20} {'─'*12} {'─'*12} {'─'*12} {'─'*5}")
        
        for r in rows:
            status = "active" if r['status'] == 'active' else "arch"
            icon = UI.status_icon(r['status'])
            tag = r['value_tag'] or "─"
            hours = r['total_mins'] / 60
            total_intents = r['done_intents'] + r['open_intents']
            progress = f"{r['done_intents']}/{total_intents}" if total_intents else "─"
            notes = f"{r['note_count']}" if r['note_count'] else "─"
            
            print(f"  {r['id']:<4} {icon:<6} {r['name']:<20} {tag:<12} {hours:>5.1f}h {r['pom_count']:>3}p  {progress:<12} {notes}")
        
        print()

    @staticmethod
    def stats(project_id):
        """Show detailed stats for a single project"""
        with DB.transaction() as conn:
            proj = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            if not proj:
                return print(f"[X] Project {project_id} not found")
            
            pom_stats = conn.execute("""
                SELECT COUNT(*) as count, 
                       COALESCE(SUM(actual), 0) as total_mins,
                       COALESCE(AVG(actual), 0) as avg_mins
                FROM pomodoro_sessions 
                WHERE project_id=? AND completed=1
            """, (project_id,)).fetchone()
            
            intent_stats = conn.execute("""
                SELECT status, COUNT(*) as count
                FROM intents WHERE project_id=?
                GROUP BY status
            """, (project_id,)).fetchall()
            
            # Notes linked to project
            notes = conn.execute("""
                SELECT slug, title, decay_score
                FROM notes_meta
                WHERE project_id=?
                ORDER BY decay_score ASC
            """, (project_id,)).fetchall()
            
            recent_poms = conn.execute("""
                SELECT start_ts, actual, category, micro_journal
                FROM pomodoro_sessions
                WHERE project_id=? AND completed=1
                ORDER BY start_ts DESC LIMIT 5
            """, (project_id,)).fetchall()
            
            daily = conn.execute("""
                SELECT DATE(start_ts) as day, SUM(actual) as mins
                FROM pomodoro_sessions
                WHERE project_id=? AND completed=1 AND start_ts >= DATE('now', '-7 days')
                GROUP BY DATE(start_ts)
                ORDER BY day
            """, (project_id,)).fetchall()
        
        print(f"\n{'=' * 50}")
        print(f"  PROJECT: {proj['name']}")
        print(f"  Status: {proj['status']}  |  Value: {proj['value_tag'] or '(none)'}")
        print(f"{'=' * 50}")
        
        hours = pom_stats['total_mins'] / 60
        print(f"\n  [Focus Time]")
        print(f"    Total: {hours:.1f} hours ({pom_stats['count']} sessions)")
        print(f"    Avg session: {pom_stats['avg_mins']:.0f} minutes")
        
        print(f"\n  [Intents]")
        intent_map = {r['status']: r['count'] for r in intent_stats}
        print(f"    Done: {intent_map.get('done', 0)}  |  Pending: {intent_map.get('pending', 0)}")
        
        if notes:
            print(f"\n  [Notes] ({len(notes)} linked)")
            for n in notes[:5]:  # Show up to 5
                decay_bar = "#" * int(n['decay_score'] * 5)
                print(f"    {n['slug']} | {n['title'][:30]:<30} | {decay_bar}")
            if len(notes) > 5:
                print(f"    ... and {len(notes) - 5} more")
        
        if daily:
            print(f"\n  [Last 7 Days]")
            for d in daily:
                bar = "#" * min(20, int(d['mins'] / 10))
                print(f"    {d['day']}: {bar} {d['mins']}m")
        
        if recent_poms:
            print(f"\n  [Recent Sessions]")
            for p in recent_poms:
                ts = p['start_ts'][:10]
                note = (p['micro_journal'] or "")[:30]
                print(f"    {ts} | {p['actual']:3}m | {p['category']:<10} | {note}")
        print()

    @staticmethod
    def archive(project_id):
        """Archive a project (soft delete)"""
        with DB.transaction() as conn:
            result = conn.execute("UPDATE projects SET status='archived' WHERE id=?", (project_id,))
            if result.rowcount == 0:
                return print(f"[X] Project {project_id} not found")
        print(f"[OK] Project {project_id} archived")

    @staticmethod
    def activate(project_id):
        """Re-activate an archived project"""
        with DB.transaction() as conn:
            result = conn.execute("UPDATE projects SET status='active' WHERE id=?", (project_id,))
            if result.rowcount == 0:
                return print(f"[X] Project {project_id} not found")
        print(f"[OK] Project {project_id} activated")

    @staticmethod
    def delete(project_id):
        """Permanently delete a project (keeps linked data orphaned)"""
        with DB.transaction() as conn:
            proj = conn.execute("SELECT name FROM projects WHERE id=?", (project_id,)).fetchone()
            if not proj:
                return print(f"[X] Project {project_id} not found")
            conn.execute("UPDATE pomodoro_sessions SET project_id=NULL WHERE project_id=?", (project_id,))
            conn.execute("UPDATE intents SET project_id=NULL WHERE project_id=?", (project_id,))
            conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
        print(f"[OK] Project '{proj['name']}' deleted (history preserved)")

    @staticmethod
    def picker(prompt="Project ID (blank to skip): "):
        """Interactive project picker - returns project_id or None"""
        with DB.transaction() as conn:
            rows = conn.execute("SELECT id, name FROM projects WHERE status='active' ORDER BY name").fetchall()
        
        if not rows:
            return None
        
        print("  [Projects]")
        for r in rows:
            print(f"    {r['id']:3}. {r['name']}")
        
        choice = input(f"  {prompt}").strip()
        if not choice:
            return None
        try:
            pid = int(choice)
            if any(r['id'] == pid for r in rows):
                return pid
            print(f"  [!] Invalid project ID")
            return None
        except ValueError:
            return None


class Intents:
    @staticmethod
    def add(text, priority=1, project_id=None, estimate_mins=None):
        with DB.transaction() as conn:
            conn.execute("""INSERT INTO intents 
                (date, text, priority, project_id, created_at, type, estimate_mins) 
                VALUES (?,?,?,?,?,?,?)""",
                (datetime.date.today().isoformat(), text, priority, project_id, 
                 datetime.datetime.now().isoformat(), "daily", estimate_mins))
        
        proj_note = ""
        if project_id:
            with DB.transaction() as conn:
                p = conn.execute("SELECT name FROM projects WHERE id=?", (project_id,)).fetchone()
                if p:
                    proj_note = f" [{p['name']}]"
        
        est_note = f" (~{estimate_mins}m)" if estimate_mins else ""
        print(f"  [+] Intent added:{proj_note}{est_note} {text}")

    @staticmethod
    def add_interactive():
        """Interactive intent creation with project selection and time estimate"""
        text = input("  Intent: ").strip()
        if not text:
            return print("  [!] No text provided")
        
        project_id = Projects.picker("  Link to project? (ID or blank): ")
        
        try:
            priority = int(input("  Priority (1-5, default 1): ").strip() or "1")
        except ValueError:
            priority = 1
        
        # Time estimate
        est_input = input("  Estimate (e.g. 30m, 1h, 1.5h, or blank): ").strip()
        estimate_mins = Intents._parse_time(est_input)
        
        Intents.add(text, priority, project_id, estimate_mins)
    
    @staticmethod
    def _parse_time(time_str):
        """Parse time string like '30m', '1h', '1.5h' to minutes"""
        if not time_str:
            return None
        
        time_str = time_str.lower().strip()
        
        try:
            if 'h' in time_str:
                hours = float(time_str.replace('h', ''))
                return int(hours * 60)
            elif 'm' in time_str:
                return int(time_str.replace('m', ''))
            else:
                # Assume minutes if just a number
                return int(time_str)
        except ValueError:
            return None

    @staticmethod
    def list_all():
        today = datetime.date.today().isoformat()
        
        UI.header("intent")
        print(f"  Date: {today}")
        print()
        
        with DB.transaction() as conn:
            rows = conn.execute("""
                SELECT i.id, i.text, i.status, i.priority, i.estimate_mins, i.actual_mins, p.name 
                FROM intents i 
                LEFT JOIN projects p ON i.project_id = p.id 
                WHERE i.date=? 
                ORDER BY i.priority DESC
            """, (today,)).fetchall()
        
        if not rows:
            print("  (No intents today)")
            print("  Use: intent add")
            print()
            return
        
        done = sum(1 for r in rows if r['status'] == 'done')
        total = len(rows)
        
        for r in rows:
            icon = UI.status_icon(r['status'])
            proj = f"({r['name']})" if r['name'] else ""
            pri = "!" * min(r['priority'], 5) if r['priority'] > 1 else ""
            text = r['text'][:40] + ".." if len(r['text']) > 40 else r['text']
            
            # Time estimate/actual
            time_str = ""
            if r['estimate_mins']:
                if r['actual_mins']:
                    time_str = f"[{r['actual_mins']}m/{r['estimate_mins']}m]"
                else:
                    time_str = f"[~{r['estimate_mins']}m]"
            
            print(f"  {r['id']:>3}. {icon} {text:<42} {time_str:<14} {proj} {pri}")
        
        # Progress bar
        print()
        progress = UI.progress_bar(done, total, width=30)
        print(f"  Progress: {progress} {done}/{total}")
        
        # Show estimation accuracy if we have data
        with DB.transaction() as conn:
            accuracy_data = conn.execute("""
                SELECT estimate_mins, actual_mins 
                FROM intents 
                WHERE date = ? AND status = 'done' AND estimate_mins > 0 AND actual_mins > 0
            """, (today,)).fetchall()
        
        if accuracy_data:
            total_est = sum(r['estimate_mins'] for r in accuracy_data)
            total_act = sum(r['actual_mins'] for r in accuracy_data)
            if total_est > 0:
                ratio = total_act / total_est
                if ratio <= 1:
                    accuracy = ratio * 100
                else:
                    accuracy = (1 / ratio) * 100
                print(f"  Estimate accuracy: {accuracy:.0f}% (est {total_est}m, actual {total_act}m)")
        print()

    @staticmethod
    def complete(iid):
        """Mark intent as complete, prompting for actual time if estimated"""
        with DB.transaction() as conn:
            intent = conn.execute(
                "SELECT text, estimate_mins FROM intents WHERE id=?", (iid,)
            ).fetchone()
            
            if not intent:
                return print(f"  [!] Intent {iid} not found")
            
            actual_mins = None
            
            if intent['estimate_mins']:
                # Ask for actual time
                print(f"  Intent: {intent['text']}")
                print(f"  Estimated: {intent['estimate_mins']}m")
                actual_input = input("  Actual time (e.g. 30m, 1h, or Enter to skip): ").strip()
                actual_mins = Intents._parse_time(actual_input)
                
                if actual_mins:
                    # Calculate accuracy
                    est = intent['estimate_mins']
                    ratio = actual_mins / est
                    if ratio <= 1:
                        accuracy = ratio * 100
                    else:
                        accuracy = (1 / ratio) * 100
                    
                    diff = actual_mins - est
                    diff_str = f"+{diff}m" if diff > 0 else f"{diff}m"
                    print(f"  Accuracy: {accuracy:.0f}% ({diff_str})")
            
            # Update the intent
            conn.execute("""
                UPDATE intents 
                SET status='done', actual_mins=?, completed_at=? 
                WHERE id=?
            """, (actual_mins, datetime.datetime.now().isoformat(), iid))
        
        Credits.add(10, "intent_complete")
        print(f"  [✓] Intent {iid} completed (+10 credits)")
    
    @staticmethod
    def estimation_stats():
        """Show historical estimation accuracy"""
        UI.header("intent")
        print("  ⏱️ ESTIMATION ACCURACY")
        print()
        
        with DB.transaction() as conn:
            # Last 30 days
            data = conn.execute("""
                SELECT date, text, estimate_mins, actual_mins
                FROM intents
                WHERE status = 'done' AND estimate_mins > 0 AND actual_mins > 0
                AND date >= DATE('now', '-30 days')
                ORDER BY date DESC
            """).fetchall()
            
            # Overall stats
            all_time = conn.execute("""
                SELECT COUNT(*) as count, 
                       SUM(estimate_mins) as total_est,
                       SUM(actual_mins) as total_act
                FROM intents
                WHERE status = 'done' AND estimate_mins > 0 AND actual_mins > 0
            """).fetchone()
        
        if not data:
            print("  (No estimation data yet)")
            print("  Use: intent add with time estimates")
            print()
            return
        
        # Calculate stats
        total_est = sum(r['estimate_mins'] for r in data)
        total_act = sum(r['actual_mins'] for r in data)
        
        under = sum(1 for r in data if r['actual_mins'] < r['estimate_mins'])
        over = sum(1 for r in data if r['actual_mins'] > r['estimate_mins'])
        exact = len(data) - under - over
        
        print(f"  Last 30 days: {len(data)} tasks with estimates")
        print()
        
        if total_est > 0:
            ratio = total_act / total_est
            if ratio <= 1:
                accuracy = ratio * 100
            else:
                accuracy = (1 / ratio) * 100
            
            print(f"  Total estimated: {total_est}m ({total_est/60:.1f}h)")
            print(f"  Total actual:    {total_act}m ({total_act/60:.1f}h)")
            print(f"  Overall accuracy: {accuracy:.0f}%")
            print()
            print(f"  Under-estimated: {over} ({over/len(data)*100:.0f}%)")
            print(f"  Over-estimated:  {under} ({under/len(data)*100:.0f}%)")
            print(f"  On target:       {exact} ({exact/len(data)*100:.0f}%)")
        
        print()
        print("  Recent tasks:")
        print(f"  {'─'*60}")
        
        for r in data[:10]:
            text = r['text'][:30] + ".." if len(r['text']) > 30 else r['text']
            est = r['estimate_mins']
            act = r['actual_mins']
            diff = act - est
            diff_str = f"+{diff}m" if diff > 0 else f"{diff}m"
            
            if act <= est:
                acc = (act / est) * 100
            else:
                acc = (est / act) * 100
            
            print(f"  {r['date']} | {text:<32} | {est:>3}m→{act:>3}m | {acc:>3.0f}%")
        
        print()

class Pomodoro:
    active = None
    
    @staticmethod
    def start():
        cat = input("Category: ").strip() or "general"
        project_id = Projects.picker()
        
        mins = Config.load("pomodoro").get("focus_minutes", 25)
        sid = str(uuid.uuid4())[:8]
        Pomodoro.active = {"id": sid, "start": datetime.datetime.now(), "project_id": project_id}
        
        with DB.transaction() as conn:
            conn.execute("""INSERT INTO pomodoro_sessions 
                           (session_id, start_ts, planned, completed, category, project_id) 
                           VALUES (?,?,?,?,?,?)""",
                         (sid, datetime.datetime.now().isoformat(), mins, 0, cat, project_id))
        
        proj_note = ""
        if project_id:
            with DB.transaction() as conn:
                p = conn.execute("SELECT name FROM projects WHERE id=?", (project_id,)).fetchone()
                if p:
                    proj_note = f" [{p['name']}]"
        
        print(f"[Pom] Focus {mins}m{proj_note}")

    @staticmethod
    def stop():
        if not Pomodoro.active: return print("[X] No active pomodoro")
        s = Pomodoro.active
        mins = math.ceil((datetime.datetime.now() - s["start"]).total_seconds() / 60)
        note = input("Note: ").strip()
        with DB.transaction() as conn:
            conn.execute("UPDATE pomodoro_sessions SET end_ts=?, actual=?, completed=1, micro_journal=? WHERE session_id=?",
                         (datetime.datetime.now().isoformat(), mins, note, s["id"]))
        reward = Config.load("pomodoro").get("reward_credits", 5)
        Credits.add(reward, "focus")
        Pomodoro.active = None
        print(f"[Pom] Done ({mins}m) | +{reward} credits")

# --- SRS LEARNING ---
class SRS:
    @staticmethod
    def list_decks():
        """Show all decks with card counts and due counts"""
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            rows = conn.execute("""
                SELECT deck_id, 
                       COUNT(*) as total,
                       SUM(CASE WHEN due <= ? THEN 1 ELSE 0 END) as due
                FROM cards 
                GROUP BY deck_id
                ORDER BY deck_id
            """, (today,)).fetchall()
        
        UI.header("learn")
        
        if not rows:
            print("  (No decks yet)")
            print("  Use: card add <deck> <front> | <back>")
            print()
            return
        
        print(f"  {'Deck':<20} {'Cards':>8} {'Due':>8} {'Status'}")
        print(f"  {'─'*20} {'─'*8} {'─'*8} {'─'*20}")
        
        total_cards = 0
        total_due = 0
        
        for r in rows:
            deck = r['deck_id'] or "(no deck)"
            due = r['due'] or 0
            total_cards += r['total']
            total_due += due
            
            if due > 0:
                status = f"[!] {due} to review"
            else:
                status = "[✓] up to date"
            
            print(f"  {deck:<20} {r['total']:>8} {due:>8} {status}")
        
        print(f"  {'─'*20} {'─'*8} {'─'*8}")
        print(f"  {'TOTAL':<20} {total_cards:>8} {total_due:>8}")
        print()

    @staticmethod
    def learn(deck=None):
        """Review due cards, optionally filtered by deck"""
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            if deck:
                cards = conn.execute(
                    "SELECT * FROM cards WHERE due <= ? AND deck_id = ? LIMIT 10",
                    (today, deck)
                ).fetchall()
            else:
                cards = conn.execute(
                    "SELECT * FROM cards WHERE due <= ? LIMIT 10",
                    (today,)
                ).fetchall()
        
        if not cards:
            if deck:
                return print(f"[SRS] No reviews due in '{deck}'")
            return print("[SRS] No reviews due")
        
        deck_note = f" [{deck}]" if deck else ""
        print(f"\n[SRS] Starting review{deck_note} ({len(cards)} cards)")
        
        for c in cards:
            deck_label = f"[{c['deck_id']}] " if c['deck_id'] and not deck else ""
            print(f"\n[?] {deck_label}{c['front']}")
            input("   [Enter to reveal]")
            print(f"[A] {c['back']}")
            try:
                grade = int(input("   Grade (0-5): "))
                grade = max(0, min(5, grade))
            except:
                grade = 0
            
            ivl, ease = c['interval'], c['ease']
            if grade >= 3:
                ivl = 1 if ivl == 0 else int(ivl * ease)
                ease += 0.1
            else:
                ivl = 1
                ease = max(1.3, ease - 0.2)
            
            new_due = (datetime.date.today() + datetime.timedelta(days=ivl)).isoformat()
            with DB.transaction() as conn:
                conn.execute("UPDATE cards SET interval=?, ease=?, due=? WHERE id=?", (ivl, ease, new_due, c['id']))
                conn.execute("INSERT INTO reviews (card_id, ts, grade) VALUES (?,?,?)", (c['id'], datetime.datetime.now().isoformat(), grade))
        
        Credits.add(len(cards), "srs_review")
        print(f"\n[OK] Reviewed {len(cards)} cards (+{len(cards)} credits)")

    @staticmethod
    def add_card(deck, front, back, tags=""):
        """Add a new card to a deck"""
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            conn.execute(
                "INSERT INTO cards (deck_id, front, back, tags, due, interval, ease) VALUES (?,?,?,?,?,?,?)",
                (deck, front, back, tags, today, 0, 2.5)
            )
        print(f"  [+] Card added to '{deck}'")

    @staticmethod
    def import_csv(deck, filepath, skip_duplicates=True):
        """Import cards from CSV/TSV file. Supports Anki exports and common formats.
        
        Supported formats:
        - CSV: front,back[,tags]
        - TSV: front<tab>back[<tab>tags] (Anki default export)
        - Headers: front/question/term, back/answer/definition
        """
        import csv
        
        filepath = os.path.expanduser(filepath)
        if not os.path.exists(filepath):
            return print(f"  [!] File not found: {filepath}")
        
        today = datetime.date.today().isoformat()
        added = 0
        skipped = 0
        duplicates = 0
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                # Read sample to detect format
                sample = f.read(2048)
                f.seek(0)
                
                # Detect delimiter (TSV vs CSV)
                tab_count = sample.count('\t')
                comma_count = sample.count(',')
                delimiter = '\t' if tab_count > comma_count else ','
                
                # Check for common header names
                sample_lower = sample.lower()
                has_header = any(h in sample_lower for h in ['front', 'back', 'question', 'answer', 'term', 'definition'])
                
                reader = csv.reader(f, delimiter=delimiter)
                
                # Parse header or use defaults
                if has_header:
                    header = next(reader)
                    header_lower = [h.lower().strip() for h in header]
                    
                    front_idx = next((i for i, h in enumerate(header_lower) if h in ['front', 'question', 'term', 'word', '0']), 0)
                    back_idx = next((i for i, h in enumerate(header_lower) if h in ['back', 'answer', 'definition', 'meaning', '1']), 1)
                    tags_idx = next((i for i, h in enumerate(header_lower) if h in ['tags', 'tag', 'category']), None)
                else:
                    front_idx, back_idx = 0, 1
                    tags_idx = 2 if (delimiter == ',' and comma_count >= 2) or (delimiter == '\t' and tab_count >= 2) else None
                
                # Collect all rows first for preview
                rows_to_import = []
                for row in reader:
                    if len(row) < 2:
                        skipped += 1
                        continue
                    
                    front = row[front_idx].strip()
                    back = row[back_idx].strip()
                    tags = row[tags_idx].strip() if tags_idx and len(row) > tags_idx else ""
                    
                    if not front or not back:
                        skipped += 1
                        continue
                    
                    rows_to_import.append((front, back, tags))
                
                if not rows_to_import:
                    return print(f"  [!] No valid cards found in file")
                
                # Show preview
                fmt_name = "TSV" if delimiter == '\t' else "CSV"
                print(f"  Format: {fmt_name} | {len(rows_to_import)} cards found")
                print()
                print(f"  Preview (first 3):")
                print(f"  {'─'*50}")
                for front, back, tags in rows_to_import[:3]:
                    f_preview = front[:20] + ".." if len(front) > 20 else front
                    b_preview = back[:20] + ".." if len(back) > 20 else back
                    print(f"    {f_preview:<22} → {b_preview}")
                if len(rows_to_import) > 3:
                    print(f"    ... and {len(rows_to_import) - 3} more")
                print()
                
                # Confirm import
                confirm = input("  Import these cards? (y/n): ").strip().lower()
                if confirm != 'y':
                    return print("  [~] Import cancelled")
                
                # Get existing cards for duplicate detection
                existing_fronts = set()
                if skip_duplicates:
                    with DB.transaction() as conn:
                        existing = conn.execute(
                            "SELECT front FROM cards WHERE deck_id=?", (deck,)
                        ).fetchall()
                        existing_fronts = {r['front'].lower() for r in existing}
                
                # Import cards
                with DB.transaction() as conn:
                    for front, back, tags in rows_to_import:
                        # Check for duplicates
                        if skip_duplicates and front.lower() in existing_fronts:
                            duplicates += 1
                            continue
                        
                        conn.execute(
                            "INSERT INTO cards (deck_id, front, back, tags, due, interval, ease) VALUES (?,?,?,?,?,?,?)",
                            (deck, front, back, tags, today, 0, 2.5)
                        )
                        added += 1
                        existing_fronts.add(front.lower())  # Track for batch duplicates
            
            print()
            print(f"  [+] Imported {added} cards to '{deck}'")
            if duplicates:
                print(f"  [~] Skipped {duplicates} duplicates")
            if skipped:
                print(f"  [~] Skipped {skipped} invalid rows")
                
        except Exception as e:
            print(f"  [!] Import error: {e}")

    @staticmethod
    def stats(deck=None):
        """Show SRS statistics"""
        today = datetime.date.today().isoformat()
        with DB.transaction() as conn:
            if deck:
                total = conn.execute("SELECT COUNT(*) FROM cards WHERE deck_id=?", (deck,)).fetchone()[0]
                due = conn.execute("SELECT COUNT(*) FROM cards WHERE deck_id=? AND due <= ?", (deck, today)).fetchone()[0]
                reviewed_today = conn.execute("""
                    SELECT COUNT(*) FROM reviews r 
                    JOIN cards c ON r.card_id = c.id 
                    WHERE c.deck_id = ? AND DATE(r.ts) = ?
                """, (deck, today)).fetchone()[0]
            else:
                total = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
                due = conn.execute("SELECT COUNT(*) FROM cards WHERE due <= ?", (today,)).fetchone()[0]
                reviewed_today = conn.execute("SELECT COUNT(*) FROM reviews WHERE DATE(ts) = ?", (today,)).fetchone()[0]
        
        deck_note = f" [{deck}]" if deck else ""
        print(f"\n[SRS] Statistics{deck_note}")
        print(f"  Total cards: {total}")
        print(f"  Due today: {due}")
        print(f"  Reviewed today: {reviewed_today}")
        print()

    @staticmethod
    def export_csv(deck, filepath):
        """Export a deck to CSV file"""
        import csv
        
        with DB.transaction() as conn:
            cards = conn.execute(
                "SELECT front, back, tags, interval, ease FROM cards WHERE deck_id=?",
                (deck,)
            ).fetchall()
        
        if not cards:
            return print(f"  [!] No cards in deck '{deck}'")
        
        try:
            os.makedirs(os.path.dirname(filepath) or '.', exist_ok=True)
            with open(filepath, 'w', encoding='utf-8', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['front', 'back', 'tags', 'interval', 'ease'])
                for c in cards:
                    writer.writerow([c['front'], c['back'], c['tags'], c['interval'], c['ease']])
            
            print(f"  [+] Exported {len(cards)} cards to {filepath}")
        except Exception as e:
            print(f"  [!] Export error: {e}")

    @staticmethod
    def list_cards(deck):
        """List all cards in a deck"""
        today = datetime.date.today().isoformat()
        
        with DB.transaction() as conn:
            cards = conn.execute("""
                SELECT id, front, back, tags, due, interval 
                FROM cards 
                WHERE deck_id=?
                ORDER BY due ASC
            """, (deck,)).fetchall()
        
        UI.header("learn")
        print(f"  Deck: {deck}")
        print()
        
        if not cards:
            print(f"  (No cards in '{deck}')")
            print()
            return
        
        print(f"  {'ID':<5} {'Front':<25} {'Back':<25} {'Due':<12} {'Int'}")
        print(f"  {'─'*5} {'─'*25} {'─'*25} {'─'*12} {'─'*5}")
        
        for c in cards:
            front = c['front'][:23] + ".." if len(c['front']) > 25 else c['front']
            back = c['back'][:23] + ".." if len(c['back']) > 25 else c['back']
            due_date = c['due'] or "new"
            is_due = "!" if c['due'] and c['due'] <= today else ""
            print(f"  {c['id']:<5} {front:<25} {back:<25} {due_date:<12} {c['interval']}d {is_due}")
        
        print(f"\n  Total: {len(cards)} cards")

# --- BIBLIOGRAPHY / PAPER MANAGEMENT ---
class Bibliography:
    """Manage academic papers with PDF linking and review notes"""
    
    STATUSES = ['unread', 'reading', 'read', 'annotated', 'archived']
    
    @staticmethod
    def scan_pdfs():
        """Scan PAPERS_DIR and return list of PDF files"""
        if not os.path.exists(PAPERS_DIR):
            os.makedirs(PAPERS_DIR, exist_ok=True)
            return []
        
        pdfs = []
        for root, dirs, files in os.walk(PAPERS_DIR):
            for f in files:
                if f.lower().endswith('.pdf'):
                    full_path = os.path.join(root, f)
                    rel_path = os.path.relpath(full_path, PAPERS_DIR)
                    pdfs.append((rel_path, full_path))
        
        return sorted(pdfs, key=lambda x: x[0].lower())
    
    @staticmethod
    def get_linked_pdfs():
        """Get set of PDF paths that are already linked to entries"""
        with DB.transaction() as conn:
            rows = conn.execute("SELECT pdf_path FROM bibliography WHERE pdf_path IS NOT NULL").fetchall()
        return {r['pdf_path'] for r in rows if r['pdf_path']}
    
    @staticmethod
    def get_unlinked_pdfs():
        """Get PDFs in folder that aren't linked to any entry"""
        all_pdfs = Bibliography.scan_pdfs()
        linked = Bibliography.get_linked_pdfs()
        
        unlinked = []
        for rel_path, full_path in all_pdfs:
            if full_path not in linked and rel_path not in linked:
                unlinked.append((rel_path, full_path))
        
        return unlinked
    
    @staticmethod
    def generate_cite_key(title, authors, year):
        """Generate a cite key like 'smith2024attention'"""
        # Get first author's last name
        if authors:
            first_author = authors.split(',')[0].split(' and ')[0].strip()
            # Get last word as surname
            parts = first_author.split()
            surname = parts[-1] if parts else "unknown"
            surname = ''.join(c for c in surname.lower() if c.isalnum())
        else:
            surname = "unknown"
        
        # Get first significant word from title
        if title:
            stop_words = {'a', 'an', 'the', 'of', 'in', 'on', 'for', 'to', 'and', 'or'}
            words = title.lower().split()
            keyword = next((w for w in words if w not in stop_words and len(w) > 2), words[0] if words else "paper")
            keyword = ''.join(c for c in keyword if c.isalnum())
        else:
            keyword = "paper"
        
        year_str = str(year) if year else ""
        
        return f"{surname}{year_str}{keyword}"
    
    @staticmethod
    def fuzzy_match_pdf(cite_key, title):
        """Try to find a matching PDF by cite_key or title"""
        pdfs = Bibliography.scan_pdfs()
        
        if not pdfs:
            return None
        
        # Normalize search terms
        search_terms = []
        if cite_key:
            search_terms.append(cite_key.lower())
        if title:
            # Add title words
            words = [w.lower() for w in title.split() if len(w) > 3]
            search_terms.extend(words[:5])  # First 5 significant words
        
        best_match = None
        best_score = 0
        
        for rel_path, full_path in pdfs:
            filename = os.path.splitext(rel_path)[0].lower()
            filename_parts = set(filename.replace('_', ' ').replace('-', ' ').split())
            
            # Count matching terms
            score = sum(1 for term in search_terms if term in filename or any(term in p for p in filename_parts))
            
            if score > best_score:
                best_score = score
                best_match = full_path
        
        # Only return if we have a reasonable match (at least 2 terms)
        return best_match if best_score >= 2 else None
    
    @staticmethod
    def select_pdf_fzf():
        """Use fzf to select a PDF from the papers folder"""
        pdfs = Bibliography.scan_pdfs()
        
        if not pdfs:
            print(f"  [!] No PDFs found in {PAPERS_DIR}")
            return None
        
        if subprocess.call(["which", "fzf"], stdout=subprocess.DEVNULL) != 0:
            # Fallback to manual selection
            print(f"\n  Available PDFs:")
            for i, (rel_path, _) in enumerate(pdfs[:20], 1):
                print(f"    {i}. {rel_path}")
            if len(pdfs) > 20:
                print(f"    ... and {len(pdfs) - 20} more")
            
            try:
                choice = input("\n  Enter number (or blank to skip): ").strip()
                if choice:
                    idx = int(choice) - 1
                    if 0 <= idx < len(pdfs):
                        return pdfs[idx][1]
            except (ValueError, IndexError):
                pass
            return None
        
        # Use fzf
        pdf_list = "\n".join(rel_path for rel_path, _ in pdfs)
        
        try:
            result = subprocess.run(
                ["fzf", "--height=40%", "--prompt=Select PDF: ", "--preview=echo {}"],
                input=pdf_list,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0 and result.stdout.strip():
                selected = result.stdout.strip()
                # Find full path
                for rel_path, full_path in pdfs:
                    if rel_path == selected:
                        return full_path
        except Exception as e:
            print(f"  [!] fzf error: {e}")
        
        return None
    
    @staticmethod
    def add(title, authors=None, year=None, methodology=None, cite_key=None, project_id=None, tags=None):
        """Add a new bibliography entry"""
        if not cite_key:
            cite_key = Bibliography.generate_cite_key(title, authors, year)
        
        # Check for duplicate
        with DB.transaction() as conn:
            existing = conn.execute("SELECT 1 FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone()
            if existing:
                print(f"  [!] Entry '{cite_key}' already exists")
                return None
        
        now = datetime.datetime.now().isoformat()
        
        with DB.transaction() as conn:
            conn.execute("""
                INSERT INTO bibliography (cite_key, title, authors, year, methodology, project_id, tags, added_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (cite_key, title, authors, year, methodology, project_id, tags, now, now))
        
        print(f"  [+] Added: {cite_key}")
        print(f"      Title: {title}")
        
        # Try to auto-link PDF
        pdf_path = Bibliography.fuzzy_match_pdf(cite_key, title)
        if pdf_path:
            with DB.transaction() as conn:
                conn.execute("UPDATE bibliography SET pdf_path=? WHERE cite_key=?", (pdf_path, cite_key))
            print(f"  [+] Auto-linked PDF: {os.path.basename(pdf_path)}")
        else:
            print(f"  [~] No PDF auto-matched. Use: biblio link {cite_key}")
        
        return cite_key
    
    @staticmethod
    def add_interactive():
        """Interactive entry creation"""
        UI.header("biblio")
        print("  Add Bibliography Entry")
        print()
        
        title = input("  Title: ").strip()
        if not title:
            return print("  [!] Title is required")
        
        authors = input("  Authors (comma-separated): ").strip()
        
        year_input = input("  Year: ").strip()
        year = int(year_input) if year_input.isdigit() else None
        
        methodology = input("  Methodology (e.g., Qualitative, ERA, Peircean): ").strip() or None
        tags = input("  Tags (comma-separated): ").strip() or None
        
        project_id = Projects.picker("  Link to project? (ID or blank): ")
        
        cite_key_suggestion = Bibliography.generate_cite_key(title, authors, year)
        cite_key_input = input(f"  Cite key [{cite_key_suggestion}]: ").strip()
        cite_key = cite_key_input if cite_key_input else cite_key_suggestion
        
        # Add entry
        result = Bibliography.add(title, authors, year, methodology, cite_key, project_id, tags)
        
        if result:
            # Ask about PDF linking
            print()
            link_pdf = input("  Link PDF now? (y/n): ").strip().lower()
            if link_pdf == 'y':
                Bibliography.link_pdf_interactive(cite_key)
            
            # Ask about generating note
            print()
            gen_note = input("  Generate review note? (y/n): ").strip().lower()
            if gen_note == 'y':
                Bibliography.generate_note(cite_key)
    
    @staticmethod
    def link_pdf(cite_key, pdf_path=None):
        """Link a PDF to a bibliography entry"""
        with DB.transaction() as conn:
            entry = conn.execute("SELECT * FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone()
        
        if not entry:
            return print(f"  [!] Entry '{cite_key}' not found")
        
        if pdf_path:
            # Direct path provided
            if not os.path.isabs(pdf_path):
                pdf_path = os.path.join(PAPERS_DIR, pdf_path)
            
            if not os.path.exists(pdf_path):
                return print(f"  [!] PDF not found: {pdf_path}")
        
        with DB.transaction() as conn:
            conn.execute("UPDATE bibliography SET pdf_path=?, updated_at=? WHERE cite_key=?",
                        (pdf_path, datetime.datetime.now().isoformat(), cite_key))
        
        print(f"  [+] Linked: {cite_key} -> {os.path.basename(pdf_path)}")
    
    @staticmethod
    def link_pdf_interactive(cite_key):
        """Interactive PDF linking with fzf"""
        with DB.transaction() as conn:
            entry = conn.execute("SELECT * FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone()
        
        if not entry:
            return print(f"  [!] Entry '{cite_key}' not found")
        
        print(f"  Linking PDF for: {entry['title']}")
        pdf_path = Bibliography.select_pdf_fzf()
        
        if pdf_path:
            Bibliography.link_pdf(cite_key, pdf_path)
        else:
            print("  [~] No PDF selected")
    
    @staticmethod
    def import_folder():
        """Scan folder and create entries for unlinked PDFs"""
        UI.header("biblio")
        print("  Import PDFs from folder")
        print(f"  Scanning: {PAPERS_DIR}")
        print()
        
        unlinked = Bibliography.get_unlinked_pdfs()
        
        if not unlinked:
            print("  [~] No unlinked PDFs found")
            return
        
        print(f"  Found {len(unlinked)} unlinked PDFs:")
        print()
        
        for i, (rel_path, full_path) in enumerate(unlinked[:10], 1):
            print(f"    {i}. {rel_path}")
        if len(unlinked) > 10:
            print(f"    ... and {len(unlinked) - 10} more")
        
        print()
        print("  Options:")
        print("    1. Import all (create entries from filenames)")
        print("    2. Import one by one (interactive)")
        print("    3. Cancel")
        
        choice = input("  Choice [1-3]: ").strip()
        
        if choice == "1":
            Bibliography._batch_import(unlinked)
        elif choice == "2":
            Bibliography._interactive_import(unlinked)
    
    @staticmethod
    def _batch_import(pdfs):
        """Batch import PDFs, extracting metadata from filenames"""
        imported = 0
        
        for rel_path, full_path in pdfs:
            filename = os.path.splitext(os.path.basename(rel_path))[0]
            
            # Try to parse filename patterns like "Author2024_Title" or "Title - Author (2024)"
            title = filename.replace('_', ' ').replace('-', ' ')
            authors = None
            year = None
            
            # Extract year if present
            import re
            year_match = re.search(r'(19|20)\d{2}', filename)
            if year_match:
                year = int(year_match.group())
            
            cite_key = Bibliography.generate_cite_key(title, authors, year)
            
            # Ensure unique cite_key
            base_key = cite_key
            counter = 1
            with DB.transaction() as conn:
                while conn.execute("SELECT 1 FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone():
                    cite_key = f"{base_key}{counter}"
                    counter += 1
            
            now = datetime.datetime.now().isoformat()
            
            with DB.transaction() as conn:
                conn.execute("""
                    INSERT INTO bibliography (cite_key, title, year, pdf_path, added_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (cite_key, title, year, full_path, now, now))
            
            imported += 1
            print(f"  [+] {cite_key}: {title[:40]}...")
        
        print(f"\n  [OK] Imported {imported} papers")
        print("  Use 'biblio edit <cite_key>' to add details")
    
    @staticmethod
    def _interactive_import(pdfs):
        """Import PDFs one by one with user input"""
        for rel_path, full_path in pdfs:
            filename = os.path.splitext(os.path.basename(rel_path))[0]
            
            print(f"\n  PDF: {rel_path}")
            print(f"  {'─'*50}")
            
            skip = input("  Import? (y/n/q to quit): ").strip().lower()
            if skip == 'q':
                break
            if skip != 'y':
                continue
            
            title = input(f"  Title [{filename}]: ").strip() or filename
            authors = input("  Authors: ").strip() or None
            year_input = input("  Year: ").strip()
            year = int(year_input) if year_input.isdigit() else None
            methodology = input("  Methodology: ").strip() or None
            
            cite_key = Bibliography.generate_cite_key(title, authors, year)
            
            now = datetime.datetime.now().isoformat()
            
            with DB.transaction() as conn:
                conn.execute("""
                    INSERT INTO bibliography (cite_key, title, authors, year, methodology, pdf_path, added_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (cite_key, title, authors, year, methodology, full_path, now, now))
            
            print(f"  [+] Added: {cite_key}")
    
    @staticmethod
    def list_all(status=None, project_id=None):
        """List bibliography entries"""
        UI.header("biblio")
        print("  BIBLIOGRAPHY")
        print()
        
        with DB.transaction() as conn:
            if status and project_id:
                rows = conn.execute("""
                    SELECT b.*, p.name as project_name 
                    FROM bibliography b
                    LEFT JOIN projects p ON b.project_id = p.id
                    WHERE b.status = ? AND b.project_id = ?
                    ORDER BY b.year DESC, b.cite_key
                """, (status, project_id)).fetchall()
            elif status:
                rows = conn.execute("""
                    SELECT b.*, p.name as project_name 
                    FROM bibliography b
                    LEFT JOIN projects p ON b.project_id = p.id
                    WHERE b.status = ?
                    ORDER BY b.year DESC, b.cite_key
                """, (status,)).fetchall()
            elif project_id:
                rows = conn.execute("""
                    SELECT b.*, p.name as project_name 
                    FROM bibliography b
                    LEFT JOIN projects p ON b.project_id = p.id
                    WHERE b.project_id = ?
                    ORDER BY b.year DESC, b.cite_key
                """, (project_id,)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT b.*, p.name as project_name 
                    FROM bibliography b
                    LEFT JOIN projects p ON b.project_id = p.id
                    ORDER BY b.year DESC, b.cite_key
                """).fetchall()
        
        if not rows:
            print("  (No entries)")
            print(f"  Add papers to: {PAPERS_DIR}")
            print("  Then use: biblio import")
            print()
            return
        
        # Status icons
        status_icons = {
            'unread': '[ ]',
            'reading': '[~]',
            'read': '[*]',
            'annotated': '[+]',
            'archived': '[-]'
        }
        
        print(f"  {'Key':<20} {'Year':>5} {'Status':<6} {'PDF':>3} {'Title':<35}")
        print(f"  {'─'*20} {'─'*5} {'─'*6} {'─'*3} {'─'*35}")
        
        for r in rows:
            icon = status_icons.get(r['status'], '[ ]')
            year = r['year'] or '?'
            has_pdf = '✓' if r['pdf_path'] else '-'
            title = r['title'][:33] + ".." if len(r['title'] or '') > 35 else (r['title'] or '')
            cite = r['cite_key'][:18] + ".." if len(r['cite_key']) > 20 else r['cite_key']
            
            print(f"  {cite:<20} {year:>5} {icon:<6} {has_pdf:>3} {title}")
        
        print()
        print(f"  Total: {len(rows)} entries")
        
        # Summary by status
        with DB.transaction() as conn:
            status_counts = conn.execute("""
                SELECT status, COUNT(*) as c FROM bibliography GROUP BY status
            """).fetchall()
        
        if status_counts:
            counts = {r['status']: r['c'] for r in status_counts}
            parts = [f"{s}: {counts.get(s, 0)}" for s in Bibliography.STATUSES if counts.get(s, 0) > 0]
            if parts:
                print(f"  Status: {', '.join(parts)}")
        print()
    
    @staticmethod
    def set_status(cite_key, status):
        """Update entry status"""
        if status not in Bibliography.STATUSES:
            return print(f"  [!] Invalid status. Use: {', '.join(Bibliography.STATUSES)}")
        
        with DB.transaction() as conn:
            result = conn.execute(
                "UPDATE bibliography SET status=?, updated_at=? WHERE cite_key=?",
                (status, datetime.datetime.now().isoformat(), cite_key)
            )
        
        if result.rowcount > 0:
            print(f"  [+] {cite_key} -> {status}")
        else:
            print(f"  [!] Entry '{cite_key}' not found")
    
    @staticmethod
    def open_pdf(cite_key):
        """Open the linked PDF"""
        with DB.transaction() as conn:
            entry = conn.execute("SELECT pdf_path, title FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone()
        
        if not entry:
            return print(f"  [!] Entry '{cite_key}' not found")
        
        if not entry['pdf_path']:
            return print(f"  [!] No PDF linked to '{cite_key}'")
        
        pdf_path = entry['pdf_path']
        if not os.path.exists(pdf_path):
            return print(f"  [!] PDF not found: {pdf_path}")
        
        print(f"  Opening: {entry['title']}")
        
        if os.name == 'posix':
            subprocess.Popen([PDF_VIEWER, pdf_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.startfile(pdf_path)
    
    @staticmethod
    def generate_note(cite_key):
        """Generate a markdown review note for a paper"""
        with DB.transaction() as conn:
            entry = conn.execute("SELECT * FROM bibliography WHERE cite_key=?", (cite_key,)).fetchone()
        
        if not entry:
            return print(f"  [!] Entry '{cite_key}' not found")
        
        # Create note content
        title = entry['title'] or cite_key
        authors = entry['authors'] or "Unknown"
        year = entry['year'] or "?"
        methodology = entry['methodology'] or "TBD"
        
        content = f'''+++
title = "{title}"
tags = ["paper", "review"]
cite_key = "{cite_key}"
+++

# {title}

**Authors:** {authors}  
**Year:** {year}  
**Methodology:** {methodology}

---

## Summary

(Brief summary of the paper's main argument and contribution)



## Key Concepts

- 



## Methodology

(How did they approach the problem?)



## Main Findings

1. 
2. 
3. 

## Strengths

- 

## Weaknesses / Limitations

- 

## Relevance to My Work

(How does this connect to NOEMATON / your research?)



## Key Quotes

> "..." (p. )

## Questions / Follow-up

- 

## References to Explore

- 

---

*Review created: {datetime.date.today().isoformat()}*
'''
        
        # Save to notes folder
        note_filename = f"paper_{cite_key}.md"
        note_path = os.path.join(NOTES_DIR, note_filename)
        
        # Don't overwrite existing
        if os.path.exists(note_path):
            print(f"  [~] Note already exists: {note_path}")
            edit = input("  Open in editor? (y/n): ").strip().lower()
            if edit == 'y':
                subprocess.call([EDITOR, note_path])
            return
        
        with open(note_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Update bibliography with notes link
        slug = f"paper_{cite_key}"
        with DB.transaction() as conn:
            conn.execute("UPDATE bibliography SET notes_slug=? WHERE cite_key=?", (slug, cite_key))
        
        # Index the note
        Notes.index_file(note_path)
        
        print(f"  [+] Created review note: {note_filename}")
        
        # Open in editor
        edit = input("  Open in editor? (y/n): ").strip().lower()
        if edit == 'y':
            subprocess.call([EDITOR, note_path])
    
    @staticmethod
    def search(query):
        """Search bibliography by title, author, methodology"""
        query_lower = query.lower()
        
        with DB.transaction() as conn:
            rows = conn.execute("""
                SELECT * FROM bibliography
                WHERE LOWER(title) LIKE ? 
                   OR LOWER(authors) LIKE ?
                   OR LOWER(methodology) LIKE ?
                   OR LOWER(cite_key) LIKE ?
                   OR LOWER(tags) LIKE ?
                ORDER BY year DESC
            """, (f"%{query_lower}%",) * 5).fetchall()
        
        UI.header("biblio")
        print(f"  Search: '{query}'")
        print()
        
        if not rows:
            print("  (No matches)")
            return
        
        for r in rows:
            year = r['year'] or '?'
            has_pdf = '✓' if r['pdf_path'] else '-'
            print(f"  [{r['cite_key']}] ({year}) {r['title'][:50]}")
            if r['authors']:
                print(f"      Authors: {r['authors'][:60]}")
            if r['methodology']:
                print(f"      Methodology: {r['methodology']}")
            print()
        
        print(f"  Found: {len(rows)} entries")
    
    @staticmethod
    def stats():
        """Show bibliography statistics"""
        UI.header("biblio")
        print("  BIBLIOGRAPHY STATS")
        print()
        
        with DB.transaction() as conn:
            total = conn.execute("SELECT COUNT(*) FROM bibliography").fetchone()[0]
            with_pdf = conn.execute("SELECT COUNT(*) FROM bibliography WHERE pdf_path IS NOT NULL").fetchone()[0]
            with_notes = conn.execute("SELECT COUNT(*) FROM bibliography WHERE notes_slug IS NOT NULL").fetchone()[0]
            
            by_status = conn.execute("""
                SELECT status, COUNT(*) as c FROM bibliography GROUP BY status ORDER BY c DESC
            """).fetchall()
            
            by_methodology = conn.execute("""
                SELECT methodology, COUNT(*) as c FROM bibliography 
                WHERE methodology IS NOT NULL 
                GROUP BY methodology ORDER BY c DESC
            """).fetchall()
            
            by_year = conn.execute("""
                SELECT year, COUNT(*) as c FROM bibliography 
                WHERE year IS NOT NULL 
                GROUP BY year ORDER BY year DESC
                LIMIT 10
            """).fetchall()
        
        print(f"  Total entries:    {total}")
        print(f"  With PDF:         {with_pdf}")
        print(f"  With notes:       {with_notes}")
        print()
        
        # Unlinked PDFs
        unlinked = len(Bibliography.get_unlinked_pdfs())
        if unlinked:
            print(f"  Unlinked PDFs:    {unlinked}")
            print(f"  (Use: biblio import)")
            print()
        
        if by_status:
            print("  By Status:")
            for r in by_status:
                status = r['status'] or 'unset'
                bar = UI.progress_bar(r['c'], total, width=15)
                print(f"    {status:<12} {bar} {r['c']}")
            print()
        
        if by_methodology:
            print("  By Methodology:")
            for r in by_methodology[:5]:
                print(f"    {r['methodology']:<20} {r['c']}")
            print()
        
        if by_year:
            print("  By Year:")
            for r in by_year:
                print(f"    {r['year']}  {'█' * min(r['c'], 20)} {r['c']}")
        
        print()


# --- HYBRID SEARCH ENGINE (FZF) ---
class Search:
    @staticmethod
    def run_fzf_dashboard():
        if subprocess.call(["which", "fzf"], stdout=subprocess.DEVNULL) != 0:
            return print("[X] 'fzf' is not installed.")

        # Command to run OURSELVES in worker mode
        prog = os.path.abspath(sys.argv[0])
        py_cmd = f"{sys.executable} {prog}"
        
        reload_cmd = f"{py_cmd} internal_search {{q}}"
        preview_cmd = f"{py_cmd} internal_preview {{1}} {{2}}"

        # Hybrid Toggle Logic: Switch prompts and files
        transform_logic = (
            f"[[ ! $FZF_PROMPT =~ Global ]] && "
            f"echo 'rebind(change)+change-prompt(1. Global> )+disable-search+transform-query:echo {{q}} > /tmp/lifeos-fzf-f; cat /tmp/lifeos-fzf-r' || "
            f"echo 'unbind(change)+change-prompt(2. Fuzzy> )+enable-search+transform-query:echo {{q}} > /tmp/lifeos-fzf-r; cat /tmp/lifeos-fzf-f'"
        )

        cmd = [
            "fzf", "--ansi", "--disabled",
            "--bind", f"start:reload:{reload_cmd}",
            "--bind", f"change:reload:sleep 0.1; {reload_cmd} || true",
            "--bind", f"ctrl-t:transform:{transform_logic}",
            "--prompt", "1. Global> ",
            "--delimiter", ":",
            "--header", "CTRL-T: Switch Mode | ENTER: View",
            "--preview", preview_cmd,
            "--preview-window", "up,60%,border-bottom,+{2}+3/3,~3"
        ]

        try:
            subprocess.call("rm -f /tmp/lifeos-fzf-{r,f}", shell=True)
            subprocess.run(cmd)
        except KeyboardInterrupt: pass

    @staticmethod
    def worker_search(query):
        """Worker: Outputs unified 'path:line:content'"""
        q_lower = query.lower()
        with DB.transaction() as conn:
            # Search intents
            rows = conn.execute("SELECT id, text, status FROM intents WHERE text LIKE ?", (f"%{query}%",)).fetchall()
            for r in rows:
                print(f"db:intent:{r['id']}:1: [Intent] {r['text']} ({r['status']})")
            
            # Search cards
            rows = conn.execute("SELECT id, front FROM cards WHERE front LIKE ? OR back LIKE ?", (f"%{query}%", f"%{query}%")).fetchall()
            for r in rows:
                print(f"db:card:{r['id']}:1: [Card] {r['front'][:50]}")
            
            # Search bibliography
            rows = conn.execute("""
                SELECT cite_key, title, authors, year, methodology 
                FROM bibliography 
                WHERE title LIKE ? OR authors LIKE ? OR cite_key LIKE ? OR methodology LIKE ?
            """, (f"%{query}%",) * 4).fetchall()
            for r in rows:
                year = r['year'] or '?'
                print(f"db:biblio:{r['cite_key']}:1: [Paper] ({year}) {r['title'][:50]}")
        
        # Search notes with ripgrep
        if query and os.path.exists(NOTES_DIR):
            try:
                subprocess.run(
                    ["rg", "--column", "--line-number", "--no-heading", "--color=always", "--smart-case", query, NOTES_DIR],
                    check=False
                )
            except FileNotFoundError:
                for root, _, files in os.walk(NOTES_DIR):
                    for file in files:
                        if file.endswith(".md"):
                            path = os.path.join(root, file)
                            try:
                                with open(path, 'r', errors='ignore') as f:
                                    for i, line in enumerate(f):
                                        if q_lower in line.lower():
                                            print(f"{path}:{i+1}:{line.strip()}")
                            except: pass
        
        # Search PDFs in papers folder (filename only)
        if query and os.path.exists(PAPERS_DIR):
            for root, _, files in os.walk(PAPERS_DIR):
                for file in files:
                    if file.lower().endswith('.pdf') and q_lower in file.lower():
                        path = os.path.join(root, file)
                        print(f"{path}:1: [PDF] {file}")

    @staticmethod
    def worker_preview(target, line):
        """Worker: Generates content for Preview Window"""
        if target.startswith("db:"):
            parts = target.split(":")
            if len(parts) >= 3:
                kind, iid = parts[1], parts[2]
                with DB.transaction() as conn:
                    if kind == "intent":
                        r = conn.execute("SELECT * FROM intents WHERE id=?", (iid,)).fetchone()
                        if r: print(f"[Target] INTENT #{r['id']}\nStatus: {r['status']}\n\n{r['text']}")
                    elif kind == "card":
                        r = conn.execute("SELECT * FROM cards WHERE id=?", (iid,)).fetchone()
                        if r: print(f"[Card] FLASHCARD #{r['id']}\n\n[FRONT]\n{r['front']}\n\n[BACK]\n{r['back']}")
                    elif kind == "biblio":
                        r = conn.execute("SELECT * FROM bibliography WHERE cite_key=?", (iid,)).fetchone()
                        if r:
                            print(f"[Paper] {r['cite_key']}")
                            print(f"\nTitle: {r['title']}")
                            print(f"Authors: {r['authors'] or '-'}")
                            print(f"Year: {r['year'] or '-'}")
                            print(f"Status: {r['status']}")
                            print(f"Methodology: {r['methodology'] or '-'}")
                            if r['pdf_path']:
                                print(f"\nPDF: {os.path.basename(r['pdf_path'])}")
                            if r['notes_slug']:
                                print(f"Notes: {r['notes_slug']}")
            return

        if os.path.exists(target):
            if subprocess.call(["which", "bat"], stdout=subprocess.DEVNULL) == 0:
                subprocess.call(["bat", "--color=always", "--style=numbers", "--highlight-line", str(line), target])
            else:
                try:
                    with open(target, 'r') as f:
                        lines = f.readlines()
                        start = max(0, int(line) - 10)
                        end = min(len(lines), int(line) + 20)
                        for i in range(start, end):
                            print(f"{'-> ' if i+1==int(line) else '   '} {lines[i].rstrip()}")
                except: print("Error reading file.")

# --- DASHBOARD (RICH) ---
class Dashboard:
    # Default ASCII mascots - customizable in config/dashboard.toml
    MASCOTS = {
        "default": """
    /\\_/\\  
   ( o.o ) 
    > ^ <
   /|   |\\
  (_|   |_)""",
        "cat": """
   /\\_/\\  
  ( o.o ) 
   > ^ <""",
        "robot": """
   [o_o]
   /|  |\\
   d|  |b""",
        "owl": """
   (o,o)
   {'"'}
   -"-"-""",
        "ghost": """
    .---.
   /     \\
  |  O O  |
  |   __  |
   \\ \\__//
    '---'""",
        "coffee": """
      )  )
     (  (
   .------.
   |      |]
   \\      /
    `----'""",
        "moon": """
      _.._
    .'    `
   /  o    \\
   |      |
   \\      /
    '.__..'""",
        "pixel": """
  ######
  # '' #
  # -- #
  ######
    ##""",
        "fox": """
   /\\   /\\
  //\\\\_//\\\\
  \\_     _/
   / * * \\
   \\_\\O/_/
    /   \\""",
        "star": """
      *
     /|\\
    / | \\
   *--+--*
    \\ | /
     \\|/
      *""",
    }

    @staticmethod
    def get_greeting():
        hour = datetime.datetime.now().hour
        if hour < 6:
            return "Night owl mode", "moon"
        elif hour < 12:
            return "Good morning", "coffee"
        elif hour < 17:
            return "Good afternoon", "robot"
        elif hour < 21:
            return "Good evening", "owl"
        else:
            return "Night mode", "ghost"

    @staticmethod
    def get_mascot():
        """Get mascot from config or use time-based default"""
        try:
            cfg_path = os.path.join(CONFIG_DIR, "dashboard.toml")
            if os.path.exists(cfg_path):
                with open(cfg_path, 'r') as f:
                    cfg = toml.load(f)
                    mascot_name = cfg.get("mascot", "auto")
                    if mascot_name == "auto":
                        _, mascot_name = Dashboard.get_greeting()
                    custom = cfg.get("custom_mascot", "")
                    if custom:
                        return custom
                    return Dashboard.MASCOTS.get(mascot_name, Dashboard.MASCOTS["default"])
        except:
            pass
        _, mascot_name = Dashboard.get_greeting()
        return Dashboard.MASCOTS.get(mascot_name, Dashboard.MASCOTS["default"])

    @staticmethod
    def show():
        if not HAS_RICH:
            return Dashboard.show_text()
        console = Console()
        
        # FETCH ALL DATA
        rec, rec_status = Analytics.get_recovery_index()
        budget, used, carry = MediaEcon.get_budget()
        frag, frag_s = Analytics.get_fragmentation()
        credits = Credits.get()
        greeting, _ = Dashboard.get_greeting()
        mascot = Dashboard.get_mascot()
        today = datetime.date.today().isoformat()
        
        # Get today's intents
        with DB.transaction() as conn:
            intents = conn.execute("""
                SELECT i.id, i.text, i.status, p.name as proj
                FROM intents i
                LEFT JOIN projects p ON i.project_id = p.id
                WHERE i.date = ?
                ORDER BY i.priority DESC LIMIT 5
            """, (today,)).fetchall()
            
            # Today's pomodoro count
            pom_today = conn.execute(
                "SELECT COUNT(*) FROM pomodoro_sessions WHERE completed=1 AND DATE(start_ts)=?",
                (today,)
            ).fetchone()[0]
            
            # Today's focus minutes
            focus_today = conn.execute(
                "SELECT COALESCE(SUM(actual),0) FROM pomodoro_sessions WHERE completed=1 AND DATE(start_ts)=?",
                (today,)
            ).fetchone()[0]
            
            # Active projects
            projs = conn.execute("SELECT id, name, value_tag FROM projects WHERE status='active'").fetchall()
        
        # HEADER with mascot
        header_grid = Table.grid(expand=True)
        header_grid.add_column(width=20)
        header_grid.add_column(ratio=1)
        
        # Mascot panel
        mascot_text = f"[cyan]{mascot}[/]"
        
        # Status summary
        rec_color = "green" if rec > 60 else "yellow" if rec > 30 else "red"
        status_lines = f"""[bold]{greeting}![/]

[cyan]Recovery:[/] [{rec_color}]{'█' * int(rec/10)}{'░' * (10-int(rec/10))}[/] [{rec_color}]{int(rec)}%[/]
[magenta]Media:[/]    [{'green' if used < budget else 'red'}]{'█' * min(10,int(used*10/budget) if budget else 10)}{'░' * max(0,10-int(used*10/budget) if budget else 0)}[/] {used}/{budget}m
[yellow]Focus:[/]    {pom_today} poms ({focus_today}m today)
[blue]Credits:[/]  [bold]${credits}[/]
[dim]Frag:[/]     {frag_s}"""
        
        header_grid.add_row(mascot_text, status_lines)
        
        # - Intents & Queue side by side
        mid_grid = Table.grid(expand=True, padding=(0, 1))
        mid_grid.add_column(ratio=1)
        mid_grid.add_column(ratio=1)
        
        # Today's Intents
        intent_table = Table(box=None, show_header=False, expand=True, padding=(0,1))
        if intents:
            for i in intents:
                icon = "[green]✓[/]" if i['status'] == 'done' else "[dim]○[/]"
                proj = f"[dim]({i['proj']})[/]" if i['proj'] else ""
                text = i['text'][:35] + "..." if len(i['text']) > 35 else i['text']
                intent_table.add_row(f"{icon} {text} {proj}")
        else:
            intent_table.add_row("[dim]No intents today[/]")
            intent_table.add_row("[dim]Use: intent add[/]")
        
        # Review Queue
        queue_table = Table(box=None, show_header=False, expand=True, padding=(0,1))
        review_notes = Notes.review_queue(4)
        if review_notes:
            for r in review_notes:
                decay_pct = int(r['decay_score'] * 100)
                decay_color = "green" if decay_pct > 60 else "yellow" if decay_pct > 30 else "red"
                title = r['title'][:30] + "..." if len(r['title']) > 30 else r['title']
                queue_table.add_row(f"[{decay_color}]●[/] {title}", f"[{decay_color}]{decay_pct}%[/]")
        else:
            queue_table.add_row("[dim]No notes to review[/]")
        
        mid_grid.add_row(
            Panel(intent_table, title="[bold]Today's Intents[/]", border_style="green", padding=(0,1)),
            Panel(queue_table, title="[bold]Review Queue[/]", border_style="yellow", padding=(0,1))
        )
        
        # Projects
        proj_table = Table(box=box.SIMPLE, expand=True, show_header=True, padding=(0,1))
        proj_table.add_column("ID", style="dim", width=4)
        proj_table.add_column("Project", style="bold")
        proj_table.add_column("Value", style="cyan", width=12)
        proj_table.add_column("Focus", justify="right", width=8)
        
        if projs:
            for p in projs:
                with DB.transaction() as conn:
                    poms = conn.execute(
                        "SELECT COALESCE(SUM(actual),0) FROM pomodoro_sessions WHERE project_id=? AND completed=1",
                        (p['id'],)
                    ).fetchone()[0]
                hours = poms / 60
                tag = p['value_tag'] or "-"
                proj_table.add_row(str(p['id']), p['name'], tag, f"{hours:.1f}h")
        else:
            proj_table.add_row("-", "[dim]No active projects[/]", "-", "-")
        
        # RENDER
        console.print()
        console.print(Panel(header_grid, border_style="blue", padding=(1, 2)))
        console.print(mid_grid)
        console.print(Panel(proj_table, title="[bold]Active Projects[/]", border_style="white", padding=(0,1)))
        console.print()

    @staticmethod
    def show_text():
        """Fallback text dashboard without rich"""
        rec, rec_status = Analytics.get_recovery_index()
        budget, used, _ = MediaEcon.get_budget()
        credits = Credits.get()
        greeting, _ = Dashboard.get_greeting()
        mascot = Dashboard.get_mascot()
        today = datetime.date.today().isoformat()
        
        print("\n" + "=" * 50)
        print(mascot)
        print("=" * 50)
        print(f" {greeting}!")
        print(f" Recovery: {'#' * int(rec/10)}{'.' * (10-int(rec/10))} {int(rec)}% {rec_status}")
        print(f" Media:    {used}/{budget}m")
        print(f" Credits:  ${credits}")
        print("=" * 50)
        
        # Today's intents
        print("\n[Intents Today]")
        with DB.transaction() as conn:
            intents = conn.execute(
                "SELECT text, status FROM intents WHERE date=? ORDER BY priority DESC LIMIT 5",
                (today,)
            ).fetchall()
        if intents:
            for i in intents:
                icon = "[x]" if i['status'] == 'done' else "[ ]"
                print(f"  {icon} {i['text'][:40]}")
        else:
            print("  (none)")
        
        # Review queue
        print("\n[Review Queue]")
        for r in Notes.review_queue(3):
            print(f"  {r['slug']} | {r['title'][:30]} | {r['decay_score']:.2f}")
        
        # Projects
        print("\n[Projects]")
        with DB.transaction() as conn:
            projs = conn.execute("SELECT id, name FROM projects WHERE status='active'").fetchall()
        for p in projs:
            print(f"  {p['id']}. {p['name']}")
        print()

# STREAKS & ACHIEVEMENTS ---
class Streaks:
    """Track consecutive day streaks for various activities"""
    
    @staticmethod
    def get_streak(activity):
        """Calculate current streak for an activity"""
        today = datetime.date.today()
        streak = 0
        
        with DB.transaction() as conn:
            if activity == "bio":
                # Days with biometrics logged
                for i in range(365):  # Check up to a year back
                    check_date = (today - datetime.timedelta(days=i)).isoformat()
                    has_entry = conn.execute(
                        "SELECT 1 FROM biometrics WHERE DATE(ts) = ?", (check_date,)
                    ).fetchone()
                    if has_entry:
                        streak += 1
                    elif i > 0:  # Don't break on today if not logged yet
                        break
                        
            elif activity == "habit":
                # Days with at least one habit routine completed
                for i in range(365):
                    check_date = (today - datetime.timedelta(days=i)).isoformat()
                    has_entry = conn.execute(
                        "SELECT 1 FROM habit_logs WHERE DATE(ts) = ? AND completed = 1", (check_date,)
                    ).fetchone()
                    if has_entry:
                        streak += 1
                    elif i > 0:
                        break
                        
            elif activity == "pomodoro":
                # Days with at least one completed pomodoro
                for i in range(365):
                    check_date = (today - datetime.timedelta(days=i)).isoformat()
                    has_entry = conn.execute(
                        "SELECT 1 FROM pomodoro_sessions WHERE DATE(start_ts) = ? AND completed = 1", (check_date,)
                    ).fetchone()
                    if has_entry:
                        streak += 1
                    elif i > 0:
                        break
                        
            elif activity == "srs":
                # Days with at least one SRS review
                for i in range(365):
                    check_date = (today - datetime.timedelta(days=i)).isoformat()
                    has_entry = conn.execute(
                        "SELECT 1 FROM reviews WHERE DATE(ts) = ?", (check_date,)
                    ).fetchone()
                    if has_entry:
                        streak += 1
                    elif i > 0:
                        break
                        
            elif activity == "intent":
                # Days with at least one intent completed
                for i in range(365):
                    check_date = (today - datetime.timedelta(days=i)).isoformat()
                    has_entry = conn.execute(
                        "SELECT 1 FROM intents WHERE date = ? AND status = 'done'", (check_date,)
                    ).fetchone()
                    if has_entry:
                        streak += 1
                    elif i > 0:
                        break
        
        return streak
    
    @staticmethod
    def get_best_streak(activity):
        """Calculate the longest streak ever for an activity"""
        with DB.transaction() as conn:
            if activity == "bio":
                dates = conn.execute("SELECT DISTINCT DATE(ts) as d FROM biometrics ORDER BY d").fetchall()
            elif activity == "habit":
                dates = conn.execute("SELECT DISTINCT DATE(ts) as d FROM habit_logs WHERE completed=1 ORDER BY d").fetchall()
            elif activity == "pomodoro":
                dates = conn.execute("SELECT DISTINCT DATE(start_ts) as d FROM pomodoro_sessions WHERE completed=1 ORDER BY d").fetchall()
            elif activity == "srs":
                dates = conn.execute("SELECT DISTINCT DATE(ts) as d FROM reviews ORDER BY d").fetchall()
            elif activity == "intent":
                dates = conn.execute("SELECT DISTINCT date as d FROM intents WHERE status='done' ORDER BY d").fetchall()
            else:
                return 0
        
        if not dates:
            return 0
        
        dates = [datetime.date.fromisoformat(r['d']) for r in dates if r['d']]
        if not dates:
            return 0
            
        best = 1
        current = 1
        
        for i in range(1, len(dates)):
            if (dates[i] - dates[i-1]).days == 1:
                current += 1
                best = max(best, current)
            else:
                current = 1
        
        return best

    @staticmethod
    def show():
        """Display all current streaks"""
        UI.header("habit")
        print("  🔥 CURRENT STREAKS")
        print()
        
        activities = [
            ("bio", "Biometrics", "Log sleep/mood/energy"),
            ("habit", "Habits", "Complete any routine"),
            ("pomodoro", "Focus", "Complete 1+ pomodoro"),
            ("srs", "Learning", "Review flashcards"),
            ("intent", "Intents", "Complete 1+ intent"),
        ]
        
        print(f"  {'Activity':<15} {'Current':>10} {'Best':>10}")
        print(f"  {'─'*15} {'─'*10} {'─'*10}")
        
        for act_id, act_name, _ in activities:
            current = Streaks.get_streak(act_id)
            best = Streaks.get_best_streak(act_id)
            
            # Fire emoji for active streaks
            fire = "🔥" if current >= 3 else "  "
            record = "⭐" if current == best and current > 0 else "  "
            
            print(f"  {fire}{act_name:<13} {current:>8}d {best:>8}d {record}")
        
        print()
        
        # Check and display achievements
        Achievements.check_and_show()


class Achievements:
    """Track and award achievements/milestones"""
    
    DEFINITIONS = {
        # Pomodoro achievements
        "pom_10": ("First Steps", "Complete 10 pomodoros", lambda: Achievements._count("pomodoro_sessions", "completed=1") >= 10),
        "pom_100": ("Century", "Complete 100 pomodoros", lambda: Achievements._count("pomodoro_sessions", "completed=1") >= 100),
        "pom_500": ("Deep Worker", "Complete 500 pomodoros", lambda: Achievements._count("pomodoro_sessions", "completed=1") >= 500),
        "pom_1000": ("Grandmaster", "Complete 1000 pomodoros", lambda: Achievements._count("pomodoro_sessions", "completed=1") >= 1000),
        
        # Streak achievements
        "streak_7_bio": ("Week Warrior", "7-day bio logging streak", lambda: Streaks.get_best_streak("bio") >= 7),
        "streak_30_bio": ("Monthly Master", "30-day bio logging streak", lambda: Streaks.get_best_streak("bio") >= 30),
        "streak_7_pom": ("Focus Week", "7-day pomodoro streak", lambda: Streaks.get_best_streak("pomodoro") >= 7),
        "streak_30_pom": ("Focus Month", "30-day pomodoro streak", lambda: Streaks.get_best_streak("pomodoro") >= 30),
        
        # SRS achievements
        "cards_100": ("Card Collector", "Create 100 flashcards", lambda: Achievements._count("cards", "1=1") >= 100),
        "reviews_500": ("Dedicated Learner", "Complete 500 reviews", lambda: Achievements._count("reviews", "1=1") >= 500),
        
        # Intent achievements
        "intents_50": ("Goal Setter", "Complete 50 intents", lambda: Achievements._count("intents", "status='done'") >= 50),
        "intents_200": ("Achiever", "Complete 200 intents", lambda: Achievements._count("intents", "status='done'") >= 200),
        
        # Project achievements
        "project_first": ("Project Manager", "Create your first project", lambda: Achievements._count("projects", "1=1") >= 1),
        "project_5": ("Multi-tasker", "Have 5 projects", lambda: Achievements._count("projects", "1=1") >= 5),
        
        # Note achievements
        "notes_10": ("Note Taker", "Index 10 notes", lambda: Achievements._count("notes_meta", "1=1") >= 10),
        "notes_50": ("Knowledge Base", "Index 50 notes", lambda: Achievements._count("notes_meta", "1=1") >= 50),
        
        # Credits achievements
        "credits_500": ("Saver", "Accumulate 500 credits", lambda: Achievements._get_total_credits() >= 500),
        "credits_2000": ("Wealthy", "Accumulate 2000 credits", lambda: Achievements._get_total_credits() >= 2000),
    }
    
    @staticmethod
    def _count(table, condition):
        with DB.transaction() as conn:
            return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {condition}").fetchone()[0]
    
    @staticmethod
    def _get_total_credits():
        with DB.transaction() as conn:
            result = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM credit_ledger WHERE amount > 0").fetchone()[0]
            return result or 0
    
    @staticmethod
    def check_all():
        """Check all achievements and unlock new ones"""
        newly_unlocked = []
        
        with DB.transaction() as conn:
            existing = {r['achievement_id'] for r in conn.execute("SELECT achievement_id FROM achievements").fetchall()}
            
            for ach_id, (name, desc, check_fn) in Achievements.DEFINITIONS.items():
                if ach_id not in existing:
                    try:
                        if check_fn():
                            conn.execute(
                                "INSERT INTO achievements (achievement_id, name, description, unlocked_at) VALUES (?,?,?,?)",
                                (ach_id, name, desc, datetime.datetime.now().isoformat())
                            )
                            newly_unlocked.append((name, desc))
                    except:
                        pass
        
        return newly_unlocked
    
    @staticmethod
    def check_and_show():
        """Check achievements and display results"""
        newly_unlocked = Achievements.check_all()
        
        # Show newly unlocked
        if newly_unlocked:
            print("  🏆 NEW ACHIEVEMENTS UNLOCKED!")
            print(f"  {'─'*40}")
            for name, desc in newly_unlocked:
                print(f"  ⭐ {name}: {desc}")
            print()
        
        # Show all achievements
        with DB.transaction() as conn:
            unlocked = conn.execute("SELECT * FROM achievements ORDER BY unlocked_at DESC").fetchall()
        
        total = len(Achievements.DEFINITIONS)
        got = len(unlocked)
        
        print(f"  🏆 ACHIEVEMENTS ({got}/{total})")
        print(f"  {'─'*40}")
        
        if unlocked:
            for a in unlocked[:5]:  # Show last 5
                date = a['unlocked_at'][:10] if a['unlocked_at'] else ""
                print(f"  [✓] {a['name']:<20} {date}")
            if len(unlocked) > 5:
                print(f"  ... and {len(unlocked) - 5} more")
        else:
            print("  (No achievements yet - keep going!)")
        
        # Show next achievements to unlock
        print()
        print("  📋 NEXT TO UNLOCK:")
        shown = 0
        for ach_id, (name, desc, _) in Achievements.DEFINITIONS.items():
            if shown >= 3:
                break
            with DB.transaction() as conn:
                exists = conn.execute("SELECT 1 FROM achievements WHERE achievement_id=?", (ach_id,)).fetchone()
            if not exists:
                print(f"  [ ] {name}: {desc}")
                shown += 1
        print()


# WEEKLY REVIEW ---
class WeeklyReview:
    """Generate and store weekly review reports"""
    
    @staticmethod
    def get_week_string(date=None):
        """Get ISO week string like 2024-W50"""
        if date is None:
            date = datetime.date.today()
        return f"{date.isocalendar()[0]}-W{date.isocalendar()[1]:02d}"
    
    @staticmethod
    def get_week_dates(week_string=None):
        """Get start and end dates for a week"""
        if week_string is None:
            week_string = WeeklyReview.get_week_string()
        
        year, week = int(week_string[:4]), int(week_string[6:])
        # Monday of that week
        start = datetime.date.fromisocalendar(year, week, 1)
        end = start + datetime.timedelta(days=6)
        return start, end
    
    @staticmethod
    def generate(week_string=None):
        """Generate a weekly review report"""
        if week_string is None:
            week_string = WeeklyReview.get_week_string()
        
        start_date, end_date = WeeklyReview.get_week_dates(week_string)
        start_str = start_date.isoformat()
        end_str = end_date.isoformat()
        
        # Collect all data
        with DB.transaction() as conn:
            # Pomodoro stats
            pom_data = conn.execute("""
                SELECT COUNT(*) as count, COALESCE(SUM(actual), 0) as mins,
                       category, p.name as project_name, p.value_tag
                FROM pomodoro_sessions ps
                LEFT JOIN projects p ON ps.project_id = p.id
                WHERE DATE(ps.start_ts) BETWEEN ? AND ? AND ps.completed = 1
                GROUP BY ps.category, ps.project_id
            """, (start_str, end_str)).fetchall()
            
            total_poms = sum(r['count'] for r in pom_data)
            total_mins = sum(r['mins'] for r in pom_data)
            
            # By project
            by_project = conn.execute("""
                SELECT p.name, p.value_tag, COUNT(*) as poms, COALESCE(SUM(ps.actual), 0) as mins
                FROM pomodoro_sessions ps
                JOIN projects p ON ps.project_id = p.id
                WHERE DATE(ps.start_ts) BETWEEN ? AND ? AND ps.completed = 1
                GROUP BY ps.project_id
                ORDER BY mins DESC
            """, (start_str, end_str)).fetchall()
            
            # By value tag
            by_value = conn.execute("""
                SELECT p.value_tag, COUNT(*) as poms, COALESCE(SUM(ps.actual), 0) as mins
                FROM pomodoro_sessions ps
                JOIN projects p ON ps.project_id = p.id
                WHERE DATE(ps.start_ts) BETWEEN ? AND ? AND ps.completed = 1
                GROUP BY p.value_tag
                ORDER BY mins DESC
            """, (start_str, end_str)).fetchall()
            
            # Intents
            intents_completed = conn.execute(
                "SELECT COUNT(*) FROM intents WHERE date BETWEEN ? AND ? AND status = 'done'",
                (start_str, end_str)
            ).fetchone()[0]
            intents_total = conn.execute(
                "SELECT COUNT(*) FROM intents WHERE date BETWEEN ? AND ?",
                (start_str, end_str)
            ).fetchone()[0]
            
            # With estimates
            estimate_data = conn.execute("""
                SELECT text, estimate_mins, actual_mins 
                FROM intents 
                WHERE date BETWEEN ? AND ? AND status = 'done' AND estimate_mins > 0
            """, (start_str, end_str)).fetchall()
            
            # Habits
            habit_completed = conn.execute(
                "SELECT COUNT(*) FROM habit_logs WHERE DATE(ts) BETWEEN ? AND ? AND completed = 1",
                (start_str, end_str)
            ).fetchone()[0]
            habit_total = conn.execute(
                "SELECT COUNT(*) FROM habit_logs WHERE DATE(ts) BETWEEN ? AND ?",
                (start_str, end_str)
            ).fetchone()[0]
            
            # Bio averages
            bio_data = conn.execute("""
                SELECT AVG(sleep) as avg_sleep, AVG(mood) as avg_mood, AVG(energy) as avg_energy,
                       MIN(mood) as min_mood, MAX(mood) as max_mood
                FROM biometrics WHERE DATE(ts) BETWEEN ? AND ?
            """, (start_str, end_str)).fetchone()
            
            # SRS reviews
            srs_reviews = conn.execute(
                "SELECT COUNT(*) FROM reviews WHERE DATE(ts) BETWEEN ? AND ?",
                (start_str, end_str)
            ).fetchone()[0]
            
            # Notes reviewed
            notes_reviewed = conn.execute(
                "SELECT COUNT(*) FROM notes_meta WHERE DATE(last_review_ts) BETWEEN ? AND ?",
                (start_str, end_str)
            ).fetchone()[0]
            
            # Credits earned
            credits_earned = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM credit_ledger WHERE DATE(ts) BETWEEN ? AND ? AND amount > 0",
                (start_str, end_str)
            ).fetchone()[0]
            
            # Daily breakdown
            daily_data = conn.execute("""
                SELECT DATE(start_ts) as day, COUNT(*) as poms, SUM(actual) as mins
                FROM pomodoro_sessions
                WHERE DATE(start_ts) BETWEEN ? AND ? AND completed = 1
                GROUP BY DATE(start_ts)
                ORDER BY day
            """, (start_str, end_str)).fetchall()
        
        # Build report
        report = []
        report.append(f"# Weekly Review: {week_string}")
        report.append(f"**Period:** {start_str} to {end_str}")
        report.append(f"**Generated:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
        report.append("")
        report.append("---")
        report.append("")
        
        # Summary
        report.append("## 📊 Summary")
        report.append("")
        hours = total_mins / 60
        report.append(f"- **Focus Time:** {hours:.1f} hours ({total_poms} pomodoros)")
        intent_rate = (intents_completed / intents_total * 100) if intents_total > 0 else 0
        report.append(f"- **Intents:** {intents_completed}/{intents_total} completed ({intent_rate:.0f}%)")
        habit_rate = (habit_completed / habit_total * 100) if habit_total > 0 else 0
        report.append(f"- **Habits:** {habit_completed}/{habit_total} ({habit_rate:.0f}%)")
        report.append(f"- **SRS Reviews:** {srs_reviews}")
        report.append(f"- **Notes Reviewed:** {notes_reviewed}")
        report.append(f"- **Credits Earned:** {credits_earned}")
        report.append("")
        
        # Daily breakdown
        report.append("## 📅 Daily Breakdown")
        report.append("")
        report.append("| Day | Poms | Hours | Graph |")
        report.append("|-----|------|-------|-------|")
        
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        daily_dict = {r['day']: r for r in daily_data}
        
        for i in range(7):
            day = start_date + datetime.timedelta(days=i)
            day_str = day.isoformat()
            data = daily_dict.get(day_str)
            
            if data:
                poms = data['poms']
                mins = data['mins']
                h = mins / 60
                bar = "█" * min(10, int(h))
            else:
                poms, h, bar = 0, 0, ""
            
            report.append(f"| {day_names[i]} {day_str[5:]} | {poms} | {h:.1f}h | {bar} |")
        
        report.append("")
        
        # By project
        if by_project:
            report.append("## 🎯 Time by Project")
            report.append("")
            report.append("| Project | Value | Hours | Poms |")
            report.append("|---------|-------|-------|------|")
            for r in by_project:
                h = r['mins'] / 60
                tag = r['value_tag'] or "-"
                report.append(f"| {r['name']} | {tag} | {h:.1f}h | {r['poms']} |")
            report.append("")
        
        # By value
        if by_value:
            report.append("## 💎 Time by Value")
            report.append("")
            for r in by_value:
                tag = r['value_tag'] or "(untagged)"
                h = r['mins'] / 60
                pct = (r['mins'] / total_mins * 100) if total_mins > 0 else 0
                bar = "█" * int(pct / 10)
                report.append(f"- **{tag}:** {h:.1f}h ({pct:.0f}%) {bar}")
            report.append("")
        
        # Estimation accuracy
        if estimate_data:
            report.append("## ⏱️ Estimation Accuracy")
            report.append("")
            total_est = sum(r['estimate_mins'] for r in estimate_data)
            total_act = sum(r['actual_mins'] or 0 for r in estimate_data)
            if total_est > 0:
                accuracy = min(100, (total_act / total_est) * 100) if total_act <= total_est else (total_est / total_act) * 100
                report.append(f"- Estimated: {total_est}m | Actual: {total_act}m | Accuracy: {accuracy:.0f}%")
            report.append("")
        
        # Biometrics
        if bio_data and bio_data['avg_sleep']:
            report.append("## 🧘 Wellbeing")
            report.append("")
            report.append(f"- **Avg Sleep:** {bio_data['avg_sleep']:.1f}h")
            report.append(f"- **Avg Mood:** {bio_data['avg_mood']:.1f}/10 (range: {bio_data['min_mood']}-{bio_data['max_mood']})")
            report.append(f"- **Avg Energy:** {bio_data['avg_energy']:.1f}/10")
            report.append("")
        
        # Reflection prompts
        report.append("## 🤔 Reflection")
        report.append("")
        report.append("### What went well this week?")
        report.append("")
        report.append("- ")
        report.append("")
        report.append("### What could be improved?")
        report.append("")
        report.append("- ")
        report.append("")
        report.append("### Key insight or lesson learned:")
        report.append("")
        report.append("> ")
        report.append("")
        report.append("### Top priority for next week:")
        report.append("")
        report.append("1. ")
        report.append("")
        report.append("---")
        report.append(f"*Generated by LifeOS v18.5*")
        
        return "\n".join(report), {
            "focus_hours": hours,
            "intents_completed": intents_completed,
            "intents_total": intents_total,
            "habit_rate": habit_rate,
            "notes_reviewed": notes_reviewed,
        }
    
    @staticmethod
    def save(week_string=None):
        """Generate and save a weekly review"""
        if week_string is None:
            week_string = WeeklyReview.get_week_string()
        
        os.makedirs(REVIEWS_DIR, exist_ok=True)
        
        # Generate report
        content, stats = WeeklyReview.generate(week_string)
        
        # Save to file
        filepath = os.path.join(REVIEWS_DIR, f"{week_string}.md")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Save metadata to DB
        with DB.transaction() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO weekly_reviews 
                (week, file_path, created_at, focus_hours, intents_completed, intents_total, habit_rate, notes_reviewed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                week_string, 
                filepath, 
                datetime.datetime.now().isoformat(),
                stats['focus_hours'],
                stats['intents_completed'],
                stats['intents_total'],
                stats['habit_rate'],
                stats['notes_reviewed']
            ))
        
        return filepath
    
    @staticmethod
    def list_reviews():
        """List all saved weekly reviews"""
        UI.header("note")
        print("  📋 WEEKLY REVIEWS")
        print()
        
        with DB.transaction() as conn:
            reviews = conn.execute("""
                SELECT week, focus_hours, intents_completed, intents_total, habit_rate, created_at
                FROM weekly_reviews
                ORDER BY week DESC
                LIMIT 20
            """).fetchall()
        
        if not reviews:
            print("  (No reviews yet - use: review generate)")
            print()
            return
        
        print(f"  {'Week':<10} {'Focus':>8} {'Intents':>12} {'Habits':>10} {'Created'}")
        print(f"  {'─'*10} {'─'*8} {'─'*12} {'─'*10} {'─'*12}")
        
        for r in reviews:
            intent_str = f"{r['intents_completed']}/{r['intents_total']}"
            habit_str = f"{r['habit_rate']:.0f}%" if r['habit_rate'] else "-"
            created = r['created_at'][:10] if r['created_at'] else ""
            print(f"  {r['week']:<10} {r['focus_hours']:>6.1f}h {intent_str:>12} {habit_str:>10} {created}")
        
        print()
        print(f"  Reviews stored in: {REVIEWS_DIR}")
        print()
    
    @staticmethod
    def view(week_string):
        """Open a weekly review in editor"""
        filepath = os.path.join(REVIEWS_DIR, f"{week_string}.md")
        
        if not os.path.exists(filepath):
            # Try to generate it
            print(f"  [~] Review for {week_string} not found. Generating...")
            filepath = WeeklyReview.save(week_string)
        
        subprocess.call([EDITOR, filepath])
    
    @staticmethod
    def show_current():
        """Generate and display current week review (without saving)"""
        content, _ = WeeklyReview.generate()
        print(content)


# CREDITS & BACKUP
class Credits:
    @staticmethod
    def add(n, reason):
        with DB.transaction() as conn:
            conn.execute("UPDATE credits SET balance = balance + ? WHERE id=1", (n,))
            conn.execute("INSERT INTO credit_ledger (ts, amount, reason) VALUES (?,?,?)", (datetime.datetime.now().isoformat(), n, reason))
    
    @staticmethod
    def spend(n, reason):
        with DB.transaction() as conn:
            bal = conn.execute("SELECT balance FROM credits WHERE id=1").fetchone()[0]
            if bal < n: return False
            conn.execute("UPDATE credits SET balance = balance - ? WHERE id=1", (n,))
            conn.execute("INSERT INTO credit_ledger (ts, amount, reason) VALUES (?,?,?)", (datetime.datetime.now().isoformat(), -n, reason))
            return True

    @staticmethod
    def get():
        with DB.transaction() as conn:
            return conn.execute("SELECT balance FROM credits WHERE id=1").fetchone()[0]

class Backup:
    @staticmethod
    def create():
        ts = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
        dest = os.path.join(BACKUPS_DIR, f"lifeos_backup_{ts}.zip")
        with zipfile.ZipFile(dest, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            if os.path.exists(DB_FILE): zf.write(DB_FILE, arcname=os.path.basename(DB_FILE))
            for root, _, files in os.walk(NOTES_DIR):
                for fn in files:
                    path = os.path.join(root, fn)
                    zf.write(path, arcname=os.path.relpath(path, HUB_DIR))
        print(f"[Save] Backup: {dest}")

# CLI SHELL
class LifeShell(cmd.Cmd):
    intro = "\n[LifeOS] v18.5 — Omnibus. Type 'help' to list commands."
    
    @property
    def prompt(self):
        rec, _ = Analytics.get_recovery_index()
        bal = Credits.get()
        return f"(hub [Rec:{rec:.0f}] ${bal}) "

    def do_dashboard(self, arg): 
        """
        [View System Status]
        Displays the rich HUD with ASCII mascot, stats, intents, and projects.
        Usage:
          dashboard              -> Show dashboard
          dashboard mascot       -> List available mascots
          dashboard mascot <n>  -> Set mascot (cat/robot/owl/ghost/coffee/moon/pixel/auto)
        """
        parts = arg.split()
        
        if parts and parts[0] == "mascot":
            if len(parts) == 1:
                # List mascots
                print("\n[Dashboard] Available Mascots:")
                print("  auto    - Changes based on time of day")
                for name in Dashboard.MASCOTS.keys():
                    if name != "default":
                        print(f"  {name}")
                print("\nSet with: dashboard mascot <name>")
                print("Or add custom_mascot in hub/data/config/dashboard.toml")
                return
            else:
                # Set mascot
                mascot_name = parts[1]
                cfg_path = os.path.join(CONFIG_DIR, "dashboard.toml")
                os.makedirs(CONFIG_DIR, exist_ok=True)
                with open(cfg_path, 'w') as f:
                    f.write(f'mascot = "{mascot_name}"\n')
                print(f"[OK] Mascot set to: {mascot_name}")
                return
        
        Dashboard.show()

    def do_bio(self, arg): 
        """
        [Log Biometrics]
        Interactive prompt to log Sleep (hrs), Mood (1-10), and Energy (1-10).
        Earns credits for consistent logging.
        """
        Biometrics.log()

    def do_backup(self, arg): 
        """
        [Create Backup]
        Zips the entire 'hub/' directory (Database + Notes + Config) 
        into the 'hub/data/backups/' folder.
        """
        Backup.create()

    def do_learn(self, arg): 
        """
        [Start SRS Session]
        Review due Flashcards using Spaced Repetition.
        Usage:
          learn              -> Review all due cards
          learn <deck>       -> Review only cards from specific deck
          learn decks        -> List all decks with card counts
          learn stats        -> Show SRS statistics
          learn stats <deck> -> Show stats for specific deck
        Grades 0-5 determine when the card appears next.
        """
        parts = arg.split()
        
        if not parts:
            SRS.learn()
        elif parts[0] == "decks":
            SRS.list_decks()
        elif parts[0] == "stats":
            deck = parts[1] if len(parts) > 1 else None
            SRS.stats(deck)
        else:
            SRS.learn(deck=parts[0])

    def do_card(self, arg):
        """
        [Flashcard Management]
        Add, import, and manage SRS flashcards.
        Usage:
          card add <deck> <front> | <back>   -> Add card inline
          card add <deck>                    -> Interactive card entry
          card import <deck> <file.csv>      -> Import from CSV
          card export <deck> <file.csv>      -> Export deck to CSV
          card list <deck>                   -> List cards in deck
        CSV Format:
          front,back[,tags]  OR  question,answer[,tags]
        Examples:
          card add nahuatl tlalli | earth
          card import japanese ~/flashcards/jlpt_n5.csv
          card export nahuatl ~/backup/nahuatl.csv
        """
        parts = arg.split(maxsplit=2)
        
        if not parts:
            return print("[X] Usage: card add|import|export|list <deck> ...")
        
        cmd = parts[0]
        
        if cmd == "add":
            if len(parts) < 2:
                return print("[X] Specify a deck: card add <deck>")
            
            deck = parts[1]
            
            if len(parts) >= 3 and "|" in parts[2]:
                # Inline format: card add deck front | back
                content = parts[2]
                if "|" in content:
                    front, back = content.split("|", 1)
                    SRS.add_card(deck, front.strip(), back.strip())
                else:
                    print("[X] Use format: card add <deck> <front> | <back>")
            else:
                # Interactive mode
                print(f"[SRS] Adding card to '{deck}'")
                front = input("  Front: ").strip()
                if not front:
                    return print("[X] Front cannot be empty")
                back = input("  Back: ").strip()
                if not back:
                    return print("[X] Back cannot be empty")
                tags = input("  Tags (comma-separated, optional): ").strip()
                SRS.add_card(deck, front, back, tags)
        
        elif cmd == "import":
            if len(parts) < 3:
                return print("[X] Usage: card import <deck> <file.csv>")
            deck = parts[1]
            filepath = parts[2]
            
            UI.header("learn")
            print(f"  Importing to deck: {deck}")
            print(f"  From: {filepath}")
            print()
            SRS.import_csv(deck, filepath)
        
        elif cmd == "export":
            if len(parts) < 3:
                return print("[X] Usage: card export <deck> <file.csv>")
            deck = parts[1]
            filepath = os.path.expanduser(parts[2])
            SRS.export_csv(deck, filepath)
        
        elif cmd == "list":
            if len(parts) < 2:
                return print("[X] Usage: card list <deck>")
            deck = parts[1]
            SRS.list_cards(deck)
        
        else:
            print("[X] Unknown command. Use: card add|import|export|list")

    def do_search(self, arg): 
        """
        [Global Hybrid Search]
        Launches the FZF interface to search:
        1. Notes (via Ripgrep)
        2. Database (Intents, Flashcards)
        
        Controls:
        - Type to search files/db.
        - CTRL-T: Toggle "Fuzzy Filter" mode on results.
        - ENTER: Open file/card.
        """
        Search.run_fzf_dashboard()
    
    def do_sync(self, arg):
        """
        [Sync Data]
        1. Creates a local backup.
        2. Copies the 'hub/' directory to your configured Cloud path (e.g., Dropbox).
        Usage: sync
        """
        CLOUD_PATH = os.path.expanduser("~/Dropbox/LifeOS_Hub") 
        print("[Sync] Syncing data...")
        Backup.create()
        try:
            if not os.path.exists(CLOUD_PATH): os.makedirs(CLOUD_PATH, exist_ok=True)
            cmd = f"cp -r '{HUB_DIR}/'* '{CLOUD_PATH}/'"
            subprocess.call(cmd, shell=True)
            print(f"[OK] Synced to: {CLOUD_PATH}")
        except Exception as e: print(f"[X] Sync failed: {e}")

    def do_habit(self, arg):
        """
        [Check Habits]
        Run a checklist for a specific routine.
        Usage: 
          habit check morning
          habit check night
        """
        routine = arg.split()[1] if len(arg.split()) > 1 else "morning"
        Habits.check(routine)
    
    def do_proj(self, arg):
        """
        [Project Management]
        Manage projects with stats tracking.
        Usage:
          proj                     -> List all projects with stats
          proj new <n> <tag>    -> Create project (tag: Health/Mastery/Connection/Solvency)
          proj stats <id>          -> Detailed stats for a project
          proj archive <id>        -> Archive a project
          proj activate <id>       -> Re-activate archived project
          proj delete <id>         -> Permanently delete project
        """
        parts = arg.split()
        
        if not parts:
            Projects.list_all()
        elif parts[0] == "new" and len(parts) >= 2:
            name = parts[1]
            tag = parts[2] if len(parts) >= 3 else None
            Projects.create(name, tag)
        elif parts[0] == "stats" and len(parts) >= 2:
            Projects.stats(int(parts[1]))
        elif parts[0] == "archive" and len(parts) >= 2:
            Projects.archive(int(parts[1]))
        elif parts[0] == "activate" and len(parts) >= 2:
            Projects.activate(int(parts[1]))
        elif parts[0] == "delete" and len(parts) >= 2:
            confirm = input(f"Delete project {parts[1]}? This cannot be undone. (yes/no): ")
            if confirm.lower() == "yes":
                Projects.delete(int(parts[1]))
            else:
                print("[X] Cancelled")
        else:
            print("[X] Unknown proj command. Try 'help proj'")
    
    def do_intent(self, arg):
        """
        [Daily Intents]
        Set or complete daily goals with optional time estimates.
        Usage:
          intent                   -> List today's intents
          intent add               -> Interactive: add intent with project/priority/estimate
          intent add <text>        -> Quick add (no project link)
          intent done <id>         -> Mark intent as complete
          intent stats             -> Show estimation accuracy over time
        Examples:
          intent add
          intent add Write thesis chapter
          intent done 3
        """
        if arg == "add":
            UI.header("intent")
            Intents.add_interactive()
        elif arg.startswith("add "):
            Intents.add(arg[4:].strip())
        elif arg.startswith("done"):
            try:
                Intents.complete(int(arg.split()[1]))
            except (IndexError, ValueError):
                print("  [!] Usage: intent done <id>")
        elif arg == "stats":
            Intents.estimation_stats()
        else:
            Intents.list_all()
    
    def do_pomodoro(self, arg):
        """
        [Focus Timer]
        Start or Stop a focus session, optionally linked to a project.
        Usage:
          pomodoro start  -> Start timer (asks for category & project)
          pomodoro stop   -> Log session & add micro-journal
        """
        if arg == "start": 
            Pomodoro.start()
        elif arg == "stop": 
            Pomodoro.stop()
        else:
            print("[X] Usage: pomodoro start | pomodoro stop")
    
    def do_media(self, arg):
        """
        [Media Logger]
        Track content consumption against your daily budget.
        Usage:
          media open <source>  -> Start session (e.g., 'media open youtube')
          media close          -> End session & deduct cost from budget
        """
        if arg.startswith("open"): Media.open(arg.split(maxsplit=1)[1])
        elif arg == "close": Media.close()

    def do_note(self, arg):
        """
        [Note Taking]
        Create, import, or review Markdown notes with optional project linking.
        Usage:
          note <section>                       -> Create note (asks for project)
          note <section> proj <id>             -> Create note linked to project
          note list                            -> List all indexed notes
          note list <section>                  -> List notes in section
          note list proj <id>                  -> List notes in project
          note review <slug>                   -> Review a note (resets decay)
          note link <slug> <project_id>        -> Link existing note to project
          note index <path>                    -> Re-index a file manually
          note import <section> <path>         -> Import file, convert YAML->TOML
          note import <section> <path> proj <id> -> Import linked to project
        Examples:
          note ideas
          note research proj 1
          note import blog ~/posts/hello.md proj 2
          note link a3f2c1d8 1
        """
        parts = arg.split()
        
        if not parts:
            return print("[X] Usage: note <section> | note list | note import <section> <path>")
        
        # Parse 'proj' flag from anywhere in the args
        project_id = None
        if "proj" in parts:
            proj_idx = parts.index("proj")
            if proj_idx + 1 < len(parts):
                try:
                    project_id = int(parts[proj_idx + 1])
                    # Remove proj and its argument from parts
                    parts = parts[:proj_idx] + parts[proj_idx + 2:]
                except ValueError:
                    return print("[X] Project ID must be a number")
            else:
                return print("[X] 'proj' requires a project ID")
        
        if not parts:
            return print("[X] Missing command after parsing")
        
        cmd = parts[0]
        
        if cmd == "list":
            if len(parts) > 1:
                # Could be section name or "proj" was already parsed
                section = parts[1]
                Notes.list_notes(section=section, project_id=project_id)
            else:
                Notes.list_notes(project_id=project_id)
        elif cmd == "index" and len(parts) >= 2:
            Notes.index_file(parts[1], project_id=project_id)
        elif cmd == "review" and len(parts) >= 2:
            Notes.review_note(parts[1])
        elif cmd == "link" and len(parts) >= 3:
            slug = parts[1]
            try:
                link_proj_id = int(parts[2])
                Notes.link_to_project(slug, link_proj_id)
            except ValueError:
                print("[X] Project ID must be a number")
        elif cmd == "import" and len(parts) >= 3:
            section = parts[1]
            path = " ".join(parts[2:])
            path = os.path.expanduser(path)
            if "*" in path:
                Notes.import_batch(path, section, project_id=project_id)
            else:
                Notes.import_file(path, section, project_id=project_id)
        elif cmd == "import":
            print("[X] Usage: note import <section> <path> [proj <id>]")
        else:
            # Assume it's a section name for creating a new note
            Notes.create(cmd, project_id=project_id)

    def do_biblio(self, arg):
        """
        [Bibliography / Paper Management]
        Manage academic papers with PDF linking and review notes.
        
        Usage:
          biblio                      -> List all entries
          biblio add                  -> Add entry interactively
          biblio import               -> Import PDFs from papers folder
          biblio link <key>           -> Link PDF to entry (fzf)
          biblio open <key>           -> Open linked PDF
          biblio note <key>           -> Generate review note
          biblio status <key> <stat>  -> Set status (unread/reading/read/annotated)
          biblio search <query>       -> Search by title/author/methodology
          biblio stats                -> Show statistics
          biblio list unread          -> Filter by status
          biblio list proj <id>       -> Filter by project
        
        Paper folder: hub/papers/
        Statuses: unread, reading, read, annotated, archived
        
        Examples:
          biblio add
          biblio import
          biblio link smith2024attention
          biblio status smith2024 reading
          biblio search "peircean semiotics"
        """
        parts = arg.split()
        
        if not parts:
            Bibliography.list_all()
            return
        
        cmd = parts[0]
        
        if cmd == "add":
            Bibliography.add_interactive()
        
        elif cmd == "import":
            Bibliography.import_folder()
        
        elif cmd == "link" and len(parts) >= 2:
            cite_key = parts[1]
            if len(parts) >= 3:
                # Direct path provided
                pdf_path = " ".join(parts[2:])
                Bibliography.link_pdf(cite_key, pdf_path)
            else:
                # Interactive selection
                Bibliography.link_pdf_interactive(cite_key)
        
        elif cmd == "open" and len(parts) >= 2:
            Bibliography.open_pdf(parts[1])
        
        elif cmd == "note" and len(parts) >= 2:
            Bibliography.generate_note(parts[1])
        
        elif cmd == "status" and len(parts) >= 3:
            cite_key = parts[1]
            status = parts[2]
            Bibliography.set_status(cite_key, status)
        
        elif cmd == "search" and len(parts) >= 2:
            query = " ".join(parts[1:])
            Bibliography.search(query)
        
        elif cmd == "stats":
            Bibliography.stats()
        
        elif cmd == "list":
            # Parse filters
            status = None
            project_id = None
            
            i = 1
            while i < len(parts):
                if parts[i] == "proj" and i + 1 < len(parts):
                    try:
                        project_id = int(parts[i + 1])
                        i += 2
                    except ValueError:
                        print("  [!] Project ID must be a number")
                        return
                elif parts[i] in Bibliography.STATUSES:
                    status = parts[i]
                    i += 1
                else:
                    # Might be a status
                    status = parts[i]
                    i += 1
            
            Bibliography.list_all(status=status, project_id=project_id)
        
        elif cmd in Bibliography.STATUSES:
            # Shorthand: biblio unread
            Bibliography.list_all(status=cmd)
        
        else:
            # Maybe it's a cite_key - show details
            with DB.transaction() as conn:
                entry = conn.execute("SELECT * FROM bibliography WHERE cite_key=?", (cmd,)).fetchone()
            
            if entry:
                print(f"\n  [{entry['cite_key']}]")
                print(f"  Title: {entry['title']}")
                print(f"  Authors: {entry['authors'] or '-'}")
                print(f"  Year: {entry['year'] or '-'}")
                print(f"  Status: {entry['status']}")
                print(f"  Methodology: {entry['methodology'] or '-'}")
                print(f"  PDF: {'✓ ' + os.path.basename(entry['pdf_path']) if entry['pdf_path'] else '-'}")
                print(f"  Notes: {entry['notes_slug'] or '-'}")
                print()
            else:
                print(f"  [!] Unknown command or cite_key: {cmd}")
                print("  Use: biblio help")

    def do_vocab(self, arg):
        """
        [Vocabulary Tracker]
        Simple word counter for language learning.
        Usage:
          vocab add <word>  -> Add word or increment count
          vocab             -> Show stats (Total words, new this week)
        """
        if arg.startswith("add"): Vocab.add(arg.split(maxsplit=1)[1])
        else: Vocab.stats()
    
    def do_streaks(self, arg):
        """
        [Streaks & Achievements]
        View your current activity streaks and unlocked achievements.
        Usage:
          streaks           -> Show all streaks and achievements
        """
        Streaks.show()
    
    def do_review(self, arg):
        """
        [Weekly Review]
        Generate, view, and manage weekly review reports.
        Reviews are saved as markdown files for long-term reference.
        Usage:
          review                   -> Show current week (preview, not saved)
          review generate          -> Generate & save this week's review
          review generate 2024-W50 -> Generate specific week
          review list              -> List all saved reviews
          review view 2024-W50     -> Open specific review in editor
          review last              -> View most recent saved review
        Examples:
          review generate
          review list
          review view 2024-W48
        """
        parts = arg.split()
        
        if not parts:
            # Show current week preview
            WeeklyReview.show_current()
        elif parts[0] == "generate":
            week = parts[1] if len(parts) > 1 else None
            filepath = WeeklyReview.save(week)
            print(f"\n  [✓] Review saved to: {filepath}")
            print(f"  Open with: review view {WeeklyReview.get_week_string() if not week else week}")
        elif parts[0] == "list":
            WeeklyReview.list_reviews()
        elif parts[0] == "view" and len(parts) > 1:
            WeeklyReview.view(parts[1])
        elif parts[0] == "last":
            with DB.transaction() as conn:
                last = conn.execute("SELECT week FROM weekly_reviews ORDER BY week DESC LIMIT 1").fetchone()
            if last:
                WeeklyReview.view(last['week'])
            else:
                print("  [!] No saved reviews yet. Use: review generate")
        else:
            print("  [!] Usage: review [generate|list|view <week>|last]")
    
    def do_exit(self, arg): 
        """Exit the LifeOS shell."""
        print("[Bye] Goodbye!")
        return True
    
    def do_EOF(self, arg): 
        """Exit on Ctrl-D"""
        print("\n[Bye] Goodbye!")
        return True

# BOOTSTRAP
def setup():
    ensure_dirs()
    DB.migrate()
    print("[OK] LifeOS v18.5 ready.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        cmd_arg = sys.argv[1]
        if cmd_arg == "internal_search":
            Search.worker_search(sys.argv[2] if len(sys.argv) > 2 else "")
            sys.exit(0)
        elif cmd_arg == "internal_preview":
            Search.worker_preview(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "0")
            sys.exit(0)
        elif cmd_arg == "setup":
            setup()
            sys.exit(0)

    ensure_dirs()
    try:
        LifeShell().cmdloop()
    except KeyboardInterrupt:
        print("\n[Bye] Goodbye!")


