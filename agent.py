"""
MS Teams Assignment Scraper — agent.py v3
==========================================
Complete redesign to fix the core navigation bug.

THE BUG IN v2:
  After clicking into assignment detail (e.g. "course done" in SE-CT class),
  clicking the outer Teams "Assignments" nav returned to the SE-CT class page
  instead of "All Assignments". Any assignment in another class (OST) was
  then invisible — 0 items forever.

THE FIX:
  1. Navigate to All Assignments ONCE at the start.
  2. Use the iframe's OWN back button to return from detail → list.
     This preserves the "All" filter and expanded Past Due state.
  3. Never click the outer Teams nav again mid-session.
  4. On hard failure, recover via page.goto(root URL), NOT page.reload()
     (reload restores the class-specific URL from browser history).

BONUS:
  • Network response interception gives clean JSON for instructions/files.
    DOM text parsing is kept as a fallback.
  • Files are downloaded via the browser's authenticated session
    (page.request) before falling back to UI click-and-download.
"""

import sqlite3
import hashlib
import time
import os
import re
import json
import logging
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)-8s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------------------------
DB_FILE      = "assignments.db"
TEAMS_URL    = "https://teams.microsoft.com/v2/"
MAX_ATTEMPTS = 3

KNOWN_FILE_EXTS = {
    "pdf","doc","docx","ppt","pptx","xls","xlsx","csv","txt",
    "zip","rar","7z","png","jpg","jpeg","gif","svg","mp4",
    "mp3","wav","py","ipynb","java","js","ts","html","css",
}

IFRAME_PATTERNS = [
    "assignments.edu.cloud.microsoft",
    "assignmentsservice",
    "assignments.teams.microsoft",
    "assignments.cloud.microsoft",
    "cloud.microsoft",
]

SECTION_TERMINATORS = [
    "Reference materials","My work","Rubric","Grades",
    "Submitted","Student work","Add work","Comments",
]


# ===========================================================================
# UTILITIES
# ===========================================================================

def sanitize_filename(name: str) -> str:
    cleaned = name.strip().replace("/","_").replace("\\","_")
    cleaned = re.sub(r'[<>:"|?*\x00-\x1f]', "_", cleaned)
    return cleaned or "file"

def safe_sleep(seconds: float, reason: str = ""):
    if reason:
        log.debug(f"sleep({seconds}s) — {reason}")
    time.sleep(seconds)


# ===========================================================================
# DATABASE
# ===========================================================================

def db_execute(query: str, params: tuple = (), *, fetch: str = "none"):
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        cur.execute(query, params)
        conn.commit()
        if fetch == "one":  return cur.fetchone()
        if fetch == "all":  return cur.fetchall()
        return cur.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    db_execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id            TEXT PRIMARY KEY,
            title         TEXT NOT NULL,
            course        TEXT NOT NULL,
            due_date_raw  TEXT,
            points        TEXT,
            instructions  TEXT,
            attachments   TEXT,
            has_deep_data INTEGER DEFAULT 0,
            status        TEXT    DEFAULT 'PENDING',
            error_log     TEXT,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    log.info("DB initialised.")

def upsert_assignment(title: str, course: str, due: str, points: str) -> str:
    aid = hashlib.md5(f"{title.strip().lower()}-{course.strip().lower()}".encode()).hexdigest()
    db_execute("""
        INSERT INTO assignments (id,title,course,due_date_raw,points,status,has_deep_data)
        VALUES (?,?,?,?,?,'PENDING',0)
        ON CONFLICT(id) DO UPDATE SET
            title=excluded.title, course=excluded.course,
            due_date_raw=excluded.due_date_raw, points=excluded.points
    """, (aid, title, course, due, points))
    return aid


# ===========================================================================
# NETWORK INTERCEPTION
# Passively captures assignment API JSON. Used as primary data source when
# available; DOM parsing is the fallback.
# ===========================================================================

class ApiInterceptor:
    def __init__(self):
        self._log: list[dict] = []

    def attach(self, page):
        page.on("response", self._handle)
        log.info("API interceptor active.")

    def _handle(self, response):
        try:
            if response.status != 200:
                return
            ct = response.headers.get("content-type", "")
            if "json" not in ct:
                return
            url = response.url
            if not any(k in url.lower() for k in ("assignment","educationassignment")):
                return
            data = response.json()
            self._log.append({"url": url, "data": data})
            log.debug(f"  [NET] {url[:90]}")
        except Exception:
            pass

    def clear(self):
        self._log.clear()

    # ── Data extraction ────────────────────────────────────────────────────

    def find_assignment_data(self, title: str) -> dict | None:
        """Return the most recently captured JSON object matching `title`."""
        title_lc = title.lower()
        for entry in reversed(self._log):
            data = entry["data"]
            obj  = self._search_for_assignment(data, title_lc)
            if obj:
                return obj
        return None

    def _search_for_assignment(self, data, title_lc: str):
        if isinstance(data, dict):
            dn = str(data.get("displayName", data.get("name", ""))).lower()
            if title_lc in dn or dn in title_lc:
                return data
            # Recurse into 'value' list (Graph API collection)
            for val in data.values():
                result = self._search_for_assignment(val, title_lc)
                if result:
                    return result
        elif isinstance(data, list):
            for item in data:
                result = self._search_for_assignment(item, title_lc)
                if result:
                    return result
        return None

    def parse_instructions(self, obj: dict) -> str:
        inst = obj.get("instructions", {})
        if isinstance(inst, dict):
            content = inst.get("content", "")
            if content:
                return re.sub(r"<[^>]+>", " ", content).strip()
        return ""

    def parse_files(self, obj: dict) -> list[dict]:
        """Return list of {name, url} from Graph API assignment resources."""
        files = []
        resources = obj.get("resources", obj.get("attachments", []))
        for res in resources:
            r    = res.get("resource", res) if isinstance(res, dict) else {}
            name = r.get("displayName") or r.get("name", "")
            url  = (r.get("fileUrl")
                    or r.get("webUrl")
                    or r.get("downloadUrl")
                    or r.get("@microsoft.graph.downloadUrl", ""))
            if name and url:
                files.append({"name": name, "url": url})
        return files


# ===========================================================================
# IFRAME HELPERS
# ===========================================================================

def get_frame(page):
    """Locate the Teams assignments iframe by trying multiple URL patterns."""
    log.debug("Locating iframe…")
    # Strategy 1: frame_locator with known URL patterns
    for pattern in IFRAME_PATTERNS:
        fl = page.frame_locator(f"iframe[src*='{pattern}']")
        try:
            fl.locator("body").wait_for(state="visible", timeout=5_000)
            log.debug(f"  iframe: {pattern!r}")
            return fl
        except PWTimeout:
            continue
    # Strategy 2: inspect live page.frames
    for frame in page.frames:
        if not frame.url:
            continue
        for pattern in IFRAME_PATTERNS:
            if pattern in frame.url:
                fl = page.frame_locator(f"iframe[src*='{pattern}']")
                try:
                    fl.locator("body").wait_for(state="visible", timeout=3_000)
                    log.debug(f"  iframe via frames: {frame.url[:60]}")
                    return fl
                except PWTimeout:
                    pass
    raise RuntimeError("Assignments iframe not found. Is Teams loaded?")


def expand_all_sections(frame) -> int:
    """
    Click every expand accordion element (Past Due, View assignments, etc.)
    Returns number of elements clicked.
    """
    pattern = re.compile(
        r"view\s+assignments|past\s+due|see\s+all|show\s+more|view\s+all", re.I
    )
    clicked = 0
    for role in ("button", "link", "tab"):
        for el in frame.get_by_role(role, name=pattern).all():
            try:
                if el.is_visible():
                    txt = el.inner_text(timeout=500).strip()
                    el.click()
                    safe_sleep(2, f"expand [{role}] '{txt}'")
                    clicked += 1
            except Exception as exc:
                log.debug(f"  expand [{role}]: {exc}")

    # Broad fallback: text-content search in any clickable element
    if clicked == 0:
        for el in frame.locator("[role='button'],[role='link'],button,a").all():
            try:
                if not el.is_visible():
                    continue
                txt = el.inner_text(timeout=400).strip()
                if pattern.search(txt):
                    el.click()
                    safe_sleep(2, f"expand [fallback] '{txt}'")
                    clicked += 1
            except Exception:
                continue

    log.debug(f"  Expanded {clicked} section(s).")
    return clicked


def poll_for_items(frame, min_items: int = 1, timeout: int = 20) -> int:
    """Poll until at least `min_items` listitems appear. Returns actual count."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        n = frame.get_by_role("listitem").count()
        if n >= min_items:
            return n
        time.sleep(0.5)
    return frame.get_by_role("listitem").count()


# ===========================================================================
# BACK NAVIGATION (THE CORE FIX)
# ===========================================================================

def click_back_in_frame(frame, page) -> bool:
    """
    Navigate from the assignment detail view back to the list view using
    the iframe's own back button / breadcrumb.

    WHY THIS MATTERS:
      The old code clicked the outer Teams "Assignments" nav, which took
      Teams to the class-specific page the detail view belonged to.
      Clicking the iframe's own back button preserves the "All" filter
      and the expanded Past-Due accordion state.

    Returns True if a back element was found and clicked.
    """
    BACK_SELECTORS = [
        # Explicit aria-labels
        "button[aria-label*='back' i]",
        "button[aria-label*='Back' i]",
        "button[aria-label*='return' i]",
        "[role='button'][aria-label*='back' i]",
        "a[aria-label*='back' i]",
        # Teams-specific data-tid attributes
        "[data-tid*='back' i]",
        "[data-tid*='return' i]",
        # Breadcrumb patterns
        "[class*='breadcrumb'] button",
        "[class*='breadcrumb'] a",
        "[class*='Back'] button",
        # Chevron / arrow icon buttons (often first button in header)
        "header button:first-child",
        "[role='banner'] button:first-child",
    ]
    for sel in BACK_SELECTORS:
        try:
            el = frame.locator(sel).first
            if el.is_visible(timeout=1_000):
                el.click()
                log.debug(f"  Back via selector: {sel!r}")
                return True
        except Exception:
            continue

    log.warning("  No iframe back button found — will re-navigate to All Assignments.")
    return False


# ===========================================================================
# PARSING HELPERS
# ===========================================================================

def _is_metadata(line: str) -> bool:
    patterns = [
        r"^\d+\s*(points?|pts?)$",
        r"^due\b",
        r"^\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}",
        r"^(past\s+due|submitted|assigned|graded|returned|missing|no\s+due\s+date)$",
    ]
    lw = line.strip().lower()
    return any(re.match(p, lw, re.I) for p in patterns)


def parse_listitem(text: str) -> tuple:
    """Parse a Teams listitem into (title, course, due, points)."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) < 2:
        return None, None, None, None

    title = lines[0]
    if len(title) < 3 or re.fullmatch(r"[\d/\-\s:,]+", title):
        return None, None, None, None

    rest  = lines[1:]
    # Points
    pts_m = re.search(r"(\d+)\s*(points?|pts?)", "\n".join(rest), re.I)
    points = pts_m.group(0) if pts_m else ""

    # Course: last non-metadata line
    course = None
    for line in reversed(rest):
        if not _is_metadata(line):
            course = line
            break
    if not course:
        course = rest[-1] if rest else title

    # Due: everything between title and course, excluding pure metadata
    try:
        ci        = len(rest) - 1 - list(reversed(rest)).index(course)
        due_lines = [l for l in rest[:ci] if not _is_metadata(l)]
    except ValueError:
        due_lines = []
    due = " | ".join(due_lines)

    return title, course, due, points


def dom_parse_detail(frame) -> tuple[str, list[str]]:
    """
    Fallback: extract instructions + reference file names from DOM text.
    Used when the API interceptor has no matching response.
    """
    raw = frame.locator("body").inner_text(timeout=10_000)

    def extract_section(text: str, label: str) -> str:
        m = re.search(rf"(?i)\b{re.escape(label)}\s*[:\n\r]", text)
        if not m:
            return ""
        tail = text[m.end():]
        end  = len(tail)
        for marker in SECTION_TERMINATORS:
            idx = tail.lower().find(marker.lower())
            if 0 < idx < end:
                end = idx
        return tail[:end].strip()

    instructions = extract_section(raw, "Instructions") or "None"

    ref_files: list[str] = []
    ref_block = extract_section(raw, "Reference materials")
    if ref_block:
        seen: set[str] = set()
        file_re = re.compile(r"([A-Za-z0-9][A-Za-z0-9 _\-\(\)\[\]\.,]*\.([A-Za-z0-9]{1,8}))")
        for line in ref_block.splitlines():
            for fname, ext in file_re.findall(line.strip()):
                fname = fname.strip()
                if ext.lower() in KNOWN_FILE_EXTS and fname not in seen:
                    ref_files.append(fname)
                    seen.add(fname)

    return instructions, ref_files


# ===========================================================================
# FILE DOWNLOAD
# ===========================================================================

def download_via_request(page, url: str, save_path: str) -> bool:
    """Download using the browser's authenticated session (no UI needed)."""
    try:
        resp = page.request.get(url, timeout=60_000)
        if resp.ok:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, "wb") as f:
                f.write(resp.body())
            log.info(f"    Saved [request]: {save_path}")
            return True
        log.warning(f"    Request download HTTP {resp.status}: {url[:60]}")
        return False
    except Exception as exc:
        log.warning(f"    Request download failed: {exc}")
        return False


def download_via_ui(page, frame, filename: str, save_path: str) -> bool:
    """Download by locating the file card in the UI and clicking Download."""
    # Find the element by text
    label = None
    for exact in (True, False):
        candidates = frame.get_by_text(filename, exact=exact).all()
        if candidates:
            label = candidates[0]
            break
    if not label:
        log.warning(f"    UI: label not found for {filename!r}")
        return False

    try:
        label.scroll_into_view_if_needed()

        # Walk up to find a card container
        card = None
        for xpath in [
            "xpath=ancestor::*[@role='listitem'][1]",
            "xpath=ancestor::li[1]",
            "xpath=ancestor::div[contains(@class,'card')][1]",
            "xpath=ancestor::*[self::div or self::li][1]",
        ]:
            c = label.locator(xpath)
            if c.count() > 0:
                card = c.first
                break
        if not card:
            return False

        # Hover to reveal the more-options button
        card.hover()
        safe_sleep(0.3, "hover")

        more_btn = None
        for sel in [
            "button[aria-label*='more' i]",
            "button[aria-label*='option' i]",
            "button[aria-label*='action' i]",
            "[role='button'][aria-label*='more' i]",
        ]:
            b = card.locator(sel)
            if b.count() > 0 and b.first.is_visible():
                more_btn = b.first
                break
        # Positional fallback
        if not more_btn:
            all_btns = card.locator("button").all()
            for b in reversed(all_btns):
                try:
                    if b.is_visible():
                        more_btn = b
                        break
                except Exception:
                    pass
        if not more_btn:
            return False

        more_btn.click()
        safe_sleep(0.5, "menu open")

        dl_btn = None
        dl_pat = re.compile(r"download", re.I)
        for loc in [
            frame.get_by_role("menuitem", name=dl_pat),
            page.get_by_role("menuitem", name=dl_pat),
            frame.get_by_role("option",   name=dl_pat),
            page.get_by_role("option",    name=dl_pat),
        ]:
            try:
                if loc.count() > 0 and loc.first.is_visible():
                    dl_btn = loc.first
                    break
            except Exception:
                continue

        if not dl_btn:
            page.keyboard.press("Escape")
            return False

        with page.expect_download(timeout=60_000) as dl_info:
            dl_btn.click()
        dl_info.value.save_as(save_path)
        log.info(f"    Saved [UI]: {save_path}")
        return True

    except Exception as exc:
        log.error(f"    UI download error: {exc}")
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return False
    finally:
        try:
            frame.locator("body").click(force=True)
        except Exception:
            pass


# ===========================================================================
# DETAIL VIEW SCRAPING
# ===========================================================================

def wait_for_detail_view(frame, timeout: int = 20):
    """Wait for signals that we're looking at an assignment detail, not the list."""
    signals = [
        frame.get_by_text("Instructions", exact=False),
        frame.get_by_text("Reference materials", exact=False),
        frame.get_by_role("button", name=re.compile(r"back|return|close", re.I)),
        frame.get_by_role("heading"),
    ]
    per = max(3_000, int(timeout * 1000 / len(signals)))
    for sig in signals:
        try:
            sig.first.wait_for(state="visible", timeout=per)
            log.debug("  Detail view confirmed.")
            return
        except PWTimeout:
            continue
    log.warning("  Detail view not confirmed; proceeding anyway.")
    safe_sleep(2, "detail fallback wait")


def scrape_detail(
    page, frame,
    interceptor: ApiInterceptor,
    title: str,
    task_dir: str,
) -> tuple[str, list[str]]:
    """
    Extract instructions + download files from the current detail view.

    Primary:  API interceptor JSON  (structured, reliable, no parsing needed)
    Fallback: DOM text parsing      (always works, less structured)
    """
    safe_sleep(2, "wait for API responses")

    instructions = ""
    downloaded:   list[str] = []

    # ── Primary: API data ──────────────────────────────────────────────────
    api_obj = interceptor.find_assignment_data(title)
    if api_obj:
        log.info("  Source: API interceptor")
        instructions = interceptor.parse_instructions(api_obj)
        api_files    = interceptor.parse_files(api_obj)
        log.info(f"  API files found: {[f['name'] for f in api_files]}")

        os.makedirs(task_dir, exist_ok=True)
        for fi in api_files:
            sp = os.path.join(task_dir, sanitize_filename(fi["name"]))
            ok = download_via_request(page, fi["url"], sp)
            if not ok:
                ok = download_via_ui(page, frame, fi["name"], sp)
            if ok:
                downloaded.append(sp)
    else:
        log.info("  Source: DOM fallback (API data not captured)")

    # ── Fallback / supplement: DOM ─────────────────────────────────────────
    if not instructions:
        dom_inst, dom_files = dom_parse_detail(frame)
        instructions = dom_inst
        log.info(f"  DOM files found: {dom_files}")

        os.makedirs(task_dir, exist_ok=True)
        for fname in dom_files:
            sp = os.path.join(task_dir, sanitize_filename(fname))
            if sp not in downloaded:
                if download_via_ui(page, frame, fname, sp):
                    downloaded.append(sp)

    if not instructions:
        instructions = "None"

    log.info(f"  Instructions: {len(instructions)} chars | Downloads: {len(downloaded)}")
    return instructions, downloaded


# ===========================================================================
# FIRST-TIME NAVIGATION
# ===========================================================================

def navigate_to_all_assignments(page) -> "FrameLocator":
    """
    Click the Teams Assignments nav and ensure we land on the
    global 'All assignments' view (not a class-specific filter).
    Returns a ready FrameLocator.
    """
    nav_candidates = [
        page.get_by_role("button", name=re.compile(r"^assignments$", re.I)),
        page.locator("nav").get_by_text("Assignments", exact=True),
        page.get_by_text("Assignments", exact=True),
    ]
    for loc in nav_candidates:
        try:
            loc.first.wait_for(state="visible", timeout=5_000)
            loc.first.click()
            log.debug("  Clicked Assignments nav.")
            safe_sleep(3, "nav load")
            break
        except Exception:
            continue

    frame = get_frame(page)
    safe_sleep(1, "frame hydration")

    # Click 'All' tab if it exists (prevents class-specific filtering)
    for label in ("All", "All assignments", "Assigned"):
        try:
            tab = frame.get_by_role("tab", name=re.compile(rf"^{re.escape(label)}$", re.I))
            if tab.count() > 0 and tab.first.is_visible():
                tab.first.click()
                safe_sleep(1, f"'All' tab → '{label}'")
                break
        except Exception:
            pass

    return frame


# ===========================================================================
# MAIN PIPELINE
# ===========================================================================

def run_pipeline(page):
    log.info("=" * 60)
    log.info("PIPELINE START")
    log.info("=" * 60)

    interceptor = ApiInterceptor()
    interceptor.attach(page)

    # ── PHASE 1: Navigate once, expand, collect list ───────────────────────
    log.info("── PHASE 1: COLLECT ASSIGNMENT LIST ──")
    frame = navigate_to_all_assignments(page)
    expand_all_sections(frame)
    safe_sleep(1, "post-expand render")

    raw_items = frame.get_by_role("listitem").all()
    log.info(f"Visible listitems: {len(raw_items)}")

    assignments: list[dict] = []
    for item in raw_items:
        try:
            text = item.inner_text(timeout=3_000).strip()
            if not text:
                continue
            preview = text.replace("\n", " | ")[:100]
            log.debug(f"  listitem: {preview}")

            title, course, due, points = parse_listitem(text)
            if not title:
                continue
            aid = upsert_assignment(title, course, due, points)
            assignments.append({"id": aid, "title": title, "course": course})
            log.info(f"  ✓ {title!r} — {course}  [{points}]")
        except Exception as exc:
            log.debug(f"  Skip: {exc}")

    log.info(f"Collected {len(assignments)} assignment(s).")

    if not assignments:
        log.error("No assignments collected. Stopping.")
        return

    total = len(assignments)

    # ── PHASE 2: Process each assignment ──────────────────────────────────
    log.info("── PHASE 2: DEEP EXTRACTION ──")

    for idx, info in enumerate(assignments):
        task_id = info["id"]
        title   = info["title"]
        course  = info["course"]

        # Skip if already processed
        row = db_execute("SELECT has_deep_data FROM assignments WHERE id=?", (task_id,), fetch="one")
        if row and row["has_deep_data"] == 1:
            log.info(f"[{idx+1}/{total}] SKIP (done): {title!r}")
            # Still need to navigate to the next item — ensure list is visible
            continue

        log.info(f"[{idx+1}/{total}] Processing: {title!r}")

        for attempt in range(1, MAX_ATTEMPTS + 1):
            log.debug(f"  Attempt {attempt}/{MAX_ATTEMPTS}")
            try:
                # ── Ensure we're in list view ──────────────────────────────
                count = poll_for_items(frame, min_items=1, timeout=15)
                if count == 0:
                    log.warning("  List empty — attempting recovery navigation.")
                    # KEY: use page.goto, NOT page.reload (reload restores class URL)
                    page.goto(TEAMS_URL, timeout=30_000)
                    try:
                        page.wait_for_load_state("networkidle", timeout=20_000)
                    except PWTimeout:
                        pass
                    safe_sleep(3, "fresh load")
                    frame = get_frame(page)
                    safe_sleep(1, "frame re-init after goto")
                    frame = navigate_to_all_assignments(page)
                    safe_sleep(1, "post-nav frame")
                    expand_all_sections(frame)
                    safe_sleep(2, "post-recovery expand")
                    count = poll_for_items(frame, min_items=1, timeout=10)

                # ── Find the assignment in the current list ────────────────
                current_items = frame.get_by_role("listitem").all()
                log.debug(f"  Items in list: {len(current_items)}")

                target = None
                for item in current_items:
                    try:
                        t = item.inner_text(timeout=1_500).strip()
                        if title in t:
                            target = item
                            break
                    except Exception:
                        continue

                if not target:
                    # Diagnostic: dump what IS visible
                    visible_titles = []
                    for item in current_items:
                        try:
                            t = item.inner_text(timeout=500).strip().splitlines()
                            if t:
                                visible_titles.append(t[0])
                        except Exception:
                            pass
                    log.warning(f"  '{title}' not found. Visible titles: {visible_titles}")
                    raise RuntimeError(f"Assignment '{title}' not found in list.")

                # ── Click into assignment ──────────────────────────────────
                interceptor.clear()
                target.scroll_into_view_if_needed()
                target.click()
                safe_sleep(1, "click settle")

                # ── Wait for detail view ───────────────────────────────────
                wait_for_detail_view(frame)

                # ── Scrape ─────────────────────────────────────────────────
                task_dir = os.path.join("downloads", task_id)
                instructions, downloaded = scrape_detail(
                    page, frame, interceptor, title, task_dir
                )

                # ── Save to DB ─────────────────────────────────────────────
                db_execute("""
                    UPDATE assignments SET
                        instructions=?, attachments=?, has_deep_data=1,
                        status='READY_FOR_AI', error_log=NULL
                    WHERE id=?
                """, (instructions, json.dumps(downloaded), task_id))
                log.info(f"  → READY_FOR_AI")

                # ── Navigate BACK inside iframe ────────────────────────────
                # This is the core fix: preserves "All" view + expanded state
                back_ok = click_back_in_frame(frame, page)
                safe_sleep(2, "back navigation settle")

                if not back_ok:
                    # Fallback: re-navigate to All Assignments
                    log.info("  Back button failed; full re-navigation…")
                    frame = navigate_to_all_assignments(page)
                    safe_sleep(1, "frame initialization")
                    expand_all_sections(frame)
                    safe_sleep(2, "re-navigate expand")

                # ── Verify list restored ───────────────────────────────────
                restored_count = poll_for_items(frame, min_items=1, timeout=12)
                log.debug(f"  Items after back: {restored_count}")
                if restored_count == 0:
                    log.warning("  List empty after back. Force recovery…")
                    page.goto(TEAMS_URL, timeout=30_000)
                    try:
                        page.wait_for_load_state("networkidle", timeout=20_000)
                    except PWTimeout:
                        pass
                    safe_sleep(3, "recovery load")
                    frame = get_frame(page)
                    safe_sleep(1, "frame re-init")
                    navigate_to_all_assignments(page)
                    expand_all_sections(frame)
                    safe_sleep(2, "recovery expand")

                break  # ← success, exit attempt loop

            except Exception as exc:
                log.error(f"  Attempt {attempt} failed: {exc}", exc_info=True)
                db_execute(
                    "UPDATE assignments SET error_log=? WHERE id=?",
                    (str(exc), task_id)
                )
                if attempt < MAX_ATTEMPTS:
                    log.info("  Recovering via full re-navigation…")
                    page.goto(TEAMS_URL, timeout=30_000)
                    try:
                        page.wait_for_load_state("networkidle", timeout=20_000)
                    except PWTimeout:
                        pass
                    safe_sleep(3, "recovery load")
                    frame = get_frame(page)
                    safe_sleep(1, "frame re-init")
                    frame = navigate_to_all_assignments(page)
                    safe_sleep(1, "post-nav frame")
                    expand_all_sections(frame)
                    safe_sleep(2, "recovery expand")
                else:
                    log.error(f"  Quarantining '{title}' after {MAX_ATTEMPTS} failures.")
                    db_execute(
                        "UPDATE assignments SET has_deep_data=-1, status='FAILED' WHERE id=?",
                        (task_id,)
                    )


# ===========================================================================
# JSON EXPORT
# ===========================================================================

def export_to_json(output_file: str = "assignments.json"):
    """
    Export all assignments from the database to a JSON file with complete details
    including downloaded file paths.
    """
    rows = db_execute(
        "SELECT id, title, course, due_date_raw, points, instructions, attachments, status, created_at FROM assignments ORDER BY created_at",
        fetch="all"
    )
    
    if not rows:
        log.warning("No assignments to export.")
        return
    
    assignments = []
    for row in rows:
        attachments_list = []
        if row["attachments"]:
            try:
                attachments_list = json.loads(row["attachments"])
            except (json.JSONDecodeError, TypeError):
                attachments_list = []
        
        assignment_obj = {
            "id": row["id"],
            "title": row["title"],
            "course": row["course"],
            "due_date": row["due_date_raw"],
            "points": row["points"],
            "instructions": row["instructions"],
            "downloaded_files": attachments_list,
            "status": row["status"],
            "created_at": row["created_at"],
        }
        assignments.append(assignment_obj)
    
    output_data = {
        "export_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_assignments": len(assignments),
        "assignments": assignments
    }
    
    try:
        os.makedirs(os.path.dirname(output_file) if os.path.dirname(output_file) else ".", exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        log.info(f"✓ Exported {len(assignments)} assignments to {output_file}")
    except Exception as exc:
        log.error(f"Failed to export JSON: {exc}")


# ===========================================================================
# ENTRY POINT
# ===========================================================================

def main():
    init_db()

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir    = "./playwright_session",
            headless         = False,
            accept_downloads = True,
            viewport         = {"width": 1280, "height": 900},
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(30_000)

        log.info(f"Navigating to Teams: {TEAMS_URL}")
        page.goto(TEAMS_URL, timeout=60_000)

        try:
            page.wait_for_load_state("networkidle", timeout=30_000)
        except PWTimeout:
            log.warning("networkidle timed out; Teams may still be loading.")

        # Wait for login + full Teams load
        try:
            page.get_by_text("Assignments", exact=True).first.wait_for(
                state="visible", timeout=90_000
            )
        except PWTimeout:
            log.error("Teams Assignments nav not visible. Check login status.")
            ctx.close()
            return

        page.get_by_text("Assignments", exact=True).first.click()
        safe_sleep(5, "initial Teams SPA load")

        run_pipeline(page)

        log.info("Pipeline complete.")
        safe_sleep(2, "")
        
        # Export all assignments to JSON
        export_to_json("assignments.json")
        
        ctx.close()


if __name__ == "__main__":
    main()