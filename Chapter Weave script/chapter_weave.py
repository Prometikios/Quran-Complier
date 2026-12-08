#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chapter Weave - read one chapter of the Qur'an from many books at once.

You give it a chapter (name or number). It reads each book's page ranges
from library.json, cuts those pages out of the book's PDF, adds a footer strip
(author, title, publisher, edition, PDF page) under every page, and merges
everything into ONE pdf named after the chapter.

Folder layout it expects
------------------------
    SomeParent/
        Holy bookshelf/            <- the book PDFs live here
        <this script's folder>/    <- chapter_weave.py AND library.json live here
    The finished PDF is written into SomeParent/ (the parent folder).

Usage
-----
    python chapter_weave.py                    # asks you which chapter
    python chapter_weave.py Bakara             # one chapter
    python chapter_weave.py Bakara Nisa 3      # several chapters (one pdf each)
    python chapter_weave.py 2-4                # a range of chapters by number
    python chapter_weave.py Bakara --books esed,ates   # only some books
    python chapter_weave.py Bakara --intro --extras    # add intro / appendix pages
    python chapter_weave.py --check            # test the whole library, no pdf made
    python chapter_weave.py --list             # show the books in the library
    python chapter_weave.py --selftest         # make a small test pdf (footer check)
    python chapter_weave.py --fix-rotation "book.pdf"   # make a copy of a PDF with its page
                                             # rotation baked in (original untouched)

Options
-------
    --books A,B      only these books (library key, or part of title/author)
    --intro          also include each book's "introduction" pages
    --extras         also include each book's "extras" pages
    --library PATH   use another folder for the book PDFs
    --json PATH      use another library.json
    --out PATH       write the result somewhere else
    --skip-broken    skip books that fail validation instead of stopping
    --fix-rotation F write F_fixed.pdf next to F: every page that is only shown upright
                     through a "rotate" flag gets the rotation applied for real.
                     F may be a path, or just a file name inside the books folder.
                     Page numbers do not change, so library.json stays valid.
"""
from __future__ import annotations

import argparse
import difflib
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
VERSION = "4"
MIN_PYMUPDF = (1, 24, 3)       # needed for Page.remove_rotation()

SCRIPT_DIR = Path(__file__).resolve().parent
LIBRARY_FOLDER_NAME = "Holy bookshelf"
LIBRARY_JSON_NAME = "library.json"
DEFAULT_JSON_PATH = SCRIPT_DIR / LIBRARY_JSON_NAME          # next to the script
DEFAULT_LIBRARY_DIR = SCRIPT_DIR.parent / LIBRARY_FOLDER_NAME   # the PDFs
DEFAULT_OUT_DIR = SCRIPT_DIR.parent          # the parent folder, not the script folder

DEFAULT_TYPE_ORDER = ["meal", "meal-tefsir", "tefsir"]

# The 114 canonical chapter names, in mushaf order (number = position).
CANON = [
    "Fâtiha", "Bakara", "Âl-i İmrân", "Nisâ", "Mâide", "En'âm", "A'râf", "Enfâl",
    "Tevbe", "Yûnus", "Hûd", "Yûsuf", "Ra'd", "İbrâhim", "Hicr", "Nahl", "İsrâ",
    "Kehf", "Meryem", "Tâhâ", "Enbiyâ", "Hac", "Mü'minûn", "Nûr", "Furkân",
    "Şuarâ", "Neml", "Kasas", "Ankebût", "Rûm", "Lokmân", "Secde", "Ahzâb",
    "Sebe'", "Fâtır", "Yâsîn", "Sâffât", "Sâd", "Zümer", "Mü'min", "Fussilet",
    "Şûrâ", "Zuhruf", "Duhân", "Câsiye", "Ahkâf", "Muhammed", "Fetih", "Hucurât",
    "Kâf", "Zâriyât", "Tûr", "Necm", "Kamer", "Rahmân", "Vâkıa", "Hadîd",
    "Mücâdele", "Haşr", "Mümtehine", "Saf", "Cuma", "Münâfikûn", "Tegâbün",
    "Talâk", "Tahrîm", "Mülk", "Kalem", "Hâkka", "Meâric", "Nûh", "Cin",
    "Müzzemmil", "Müddessir", "Kıyâmet", "İnsân", "Mürselât", "Nebe'", "Nâziât",
    "Abese", "Tekvîr", "İnfitâr", "Mutaffifîn", "İnşikâk", "Burûc", "Târık",
    "A'lâ", "Gâşiye", "Fecr", "Beled", "Şems", "Leyl", "Duhâ", "Şerh", "Tîn",
    "Alak", "Kadr", "Beyyine", "Zelzele", "Âdiyât", "Kâria", "Tekâsür", "Asr",
    "Hümeze", "Fîl", "Kureyş", "Mâûn", "Kevser", "Kâfirûn", "Nasr", "Tebbet",
    "İhlâs", "Felak", "Nâs",
]
CANON_SET = set(CANON)

# Extra spellings people commonly type (normalised form -> canonical name).
# Add your own here if you like.
ALIASES = {
    "alimran": "Âl-i İmrân",
    "imran": "Âl-i İmrân",
    "kadir": "Kadr",
    "ahkaf": "Ahkâf",
}

PROBLEM_LIMIT = 12   # how many problems per book are printed before "... and N more"


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
_TR_MAP = str.maketrans({"İ": "i", "I": "i", "ı": "i"})


def norm(text: str) -> str:
    """Loose form for matching: no accents, no case, i/ı/İ/I equal, no punctuation."""
    s = str(text).translate(_TR_MAP).casefold()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s)


CANON_NORM = {c: norm(c) for c in CANON}
assert len(set(CANON_NORM.values())) == 114, "canonical names collide after normalising"


def is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        return ""


def yes(prompt: str, default: bool = True) -> bool:
    suffix = " [Y/n] " if default else " [y/N] "
    ans = ask(prompt + suffix).lower()
    if not ans:
        return default
    return ans in ("y", "yes", "e", "evet")


def fmt_ranges(ranges) -> str:
    return ", ".join(f"{a}-{b}" if a != b else f"{a}" for a, b in ranges)


def clear_console():
    """Start with a clean console (only when running in a real terminal)."""
    try:
        if sys.stdout.isatty():
            os.system("cls" if os.name == "nt" else "clear")
    except Exception:                                    # noqa: BLE001
        pass


def safe_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip().rstrip(".")
    return cleaned or "chapter"


# --------------------------------------------------------------------------
# Step 1: make sure PyMuPDF is installed (before asking anything else)
# --------------------------------------------------------------------------
def _try_import_pymupdf():
    for modname in ("pymupdf", "fitz"):
        if importlib.util.find_spec(modname) is None:
            continue
        try:
            mod = importlib.import_module(modname)
        except Exception:
            continue
        if hasattr(mod, "TextWriter") and hasattr(mod, "open"):
            return mod
    return None


def _pymupdf_version(mod):
    text = str(getattr(mod, "VersionBind", "") or getattr(mod, "__version__", ""))
    nums = [int(x) for x in re.findall(r"\d+", text)[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def ensure_dependencies():
    """Return the PyMuPDF module. If it is missing, offer to install it."""
    mod = _try_import_pymupdf()
    outdated = mod is not None and _pymupdf_version(mod) < MIN_PYMUPDF
    if mod is not None and not outdated:
        return mod

    cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "pymupdf"]
    shown = f'"{sys.executable}" -m pip install --upgrade pymupdf' if " " in sys.executable \
        else " ".join(cmd)
    if outdated:
        have = ".".join(map(str, _pymupdf_version(mod)))
        need = ".".join(map(str, MIN_PYMUPDF))
        print(f"The installed PyMuPDF ({have}) is too old - version {need} or newer is needed.")
        print("To update it, this terminal command is needed:\n")
    else:
        print("The module 'PyMuPDF' is needed but is not installed on this computer.")
        print("To install it, this terminal command is needed:\n")
    print(f"    {shown}\n")
    if not sys.stdin or not sys.stdin.isatty():
        print("Run the command above yourself, then start this script again.")
        sys.exit(1)
    if not yes("Run it for you now?"):
        print("OK. Run the command above yourself, then start this script again.")
        sys.exit(1)

    code = subprocess.call(cmd)
    importlib.invalidate_caches()
    mod = _try_import_pymupdf()
    if code != 0 or mod is None or _pymupdf_version(mod) < MIN_PYMUPDF:
        print("\nThat did not work (or Python needs to be restarted to see the new "
              "version). Try running the command above in a terminal yourself, then "
              "start this script again.")
        sys.exit(1)
    print("PyMuPDF is ready.\n")
    return mod


# --------------------------------------------------------------------------
# Step 2: the library (library.json + the PDFs)
# --------------------------------------------------------------------------
def normalize_ranges(value):
    """Turn a JSON value into [(start, end), ...]. Returns (ranges, error_text)."""
    if value is None:
        return [], None
    if not isinstance(value, (list, tuple)):
        return [], "must be a list of [start, end] pairs"
    if len(value) == 2 and all(is_int(x) for x in value):      # a single flat pair
        value = [value]
    out = []
    for item in value:
        if not (isinstance(item, (list, tuple)) and len(item) == 2
                and all(is_int(x) for x in item)):
            return [], f"bad range {item!r} - expected [start, end]"
        out.append((int(item[0]), int(item[1])))
    return out, None


class Book:
    def __init__(self, key: str, meta: dict):
        self.key = key
        self.meta = meta

    def get(self, field: str, default=""):
        value = self.meta.get(field, default)
        return default if value is None else value

    @property
    def title(self) -> str:
        return str(self.get("title", self.key))

    @property
    def author(self) -> str:
        return str(self.get("author", ""))

    @property
    def type(self) -> str:
        return str(self.get("type", ""))

    @property
    def label(self) -> str:
        return f"{self.author} - {self.title}" if self.author else self.title

    def chapter_ranges(self, chapter: str):
        chapters = self.meta.get("chapters")
        if not isinstance(chapters, dict) or chapter not in chapters:
            return None
        ranges, err = normalize_ranges(chapters[chapter])
        return None if err or not ranges else ranges

    def extra_ranges(self, field: str):
        ranges, err = normalize_ranges(self.meta.get(field))
        return [] if err else ranges


class Library:
    def __init__(self, folder: Path, pm, json_path: Path = DEFAULT_JSON_PATH):
        self.folder = folder
        self.json_path = json_path
        self.pm = pm
        self.type_order = list(DEFAULT_TYPE_ORDER)
        self.books: list[Book] = []
        self._docs = {}
        self._open_errors = {}

    # ---- loading -------------------------------------------------------
    @classmethod
    def load(cls, folder: Path, pm, jpath: Path = DEFAULT_JSON_PATH) -> "Library":
        if not jpath.is_file():
            sys.exit(f"Could not find {LIBRARY_JSON_NAME} here:\n  {jpath}\n"
                     f"It must sit in the same folder as this script.")
        try:
            with open(jpath, encoding="utf-8-sig") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            sys.exit(f"{LIBRARY_JSON_NAME} is not valid JSON:\n  line {exc.lineno}, "
                     f"column {exc.colno}: {exc.msg}")
        if not isinstance(data, dict) or not isinstance(data.get("books"), dict):
            sys.exit(f'{LIBRARY_JSON_NAME} must contain a "books" object.')

        lib = cls(folder, pm, jpath)
        order = data.get("type_order")
        if isinstance(order, list) and all(isinstance(t, str) for t in order):
            lib.type_order = order
        for key, meta in data["books"].items():
            if isinstance(meta, dict):
                lib.books.append(Book(key, meta))
            else:
                print(f"Warning: book '{key}' is not an object - ignored.")
        # stable sort: by type order, then the order in the JSON file
        rank = {t: i for i, t in enumerate(lib.type_order)}
        lib.books.sort(key=lambda b: rank.get(b.type, len(rank)))
        return lib

    # ---- pdf access ----------------------------------------------------
    def type_rank(self, book: Book) -> int:
        try:
            return self.type_order.index(book.type)
        except ValueError:
            return len(self.type_order)

    def pdf_path(self, book: Book) -> Path:
        return self.folder / str(book.get("filename", ""))

    def doc(self, book: Book):
        """Open (and cache) the book's PDF. Raises on failure."""
        if book.key in self._docs:
            return self._docs[book.key]
        if book.key in self._open_errors:
            raise RuntimeError(self._open_errors[book.key])
        path = self.pdf_path(book)
        try:
            doc = self.pm.open(str(path))
            if getattr(doc, "needs_pass", False):
                raise RuntimeError("the PDF is password protected")
            _ = doc.page_count
        except Exception as exc:                        # noqa: BLE001
            self._open_errors[book.key] = str(exc)
            raise RuntimeError(str(exc)) from exc
        self._docs[book.key] = doc
        return doc

    def close(self):
        for d in self._docs.values():
            try:
                d.close()
            except Exception:                           # noqa: BLE001
                pass
        self._docs.clear()

    # ---- selecting books -----------------------------------------------
    def select(self, tokens: list[str]):
        if not tokens:
            return list(self.books), []
        chosen, unknown = [], []
        for tok in tokens:
            nt = norm(tok)
            if not nt:
                continue
            hits = [b for b in self.books if nt == norm(b.key)]
            if not hits:
                hits = [b for b in self.books
                        if nt in norm(b.key) or nt in norm(b.title) or nt in norm(b.author)]
            if not hits:
                unknown.append(tok)
            for b in hits:
                if b not in chosen:
                    chosen.append(b)
        chosen.sort(key=lambda b: self.books.index(b))
        return chosen, unknown


# --------------------------------------------------------------------------
# Step 3: validation  (used by --check and automatically before every run)
# --------------------------------------------------------------------------
class Report:
    def __init__(self, book: Book):
        self.book = book
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.pages = None
        self.chapter_count = 0

    @property
    def ok(self) -> bool:
        return not self.errors


def suggest(name: str) -> str:
    near = difflib.get_close_matches(name, CANON, n=1, cutoff=0.6)
    if not near:
        n = norm(name)
        near = [c for c in CANON if CANON_NORM[c] == n]
    return f" (did you mean '{near[0]}'?)" if near else ""


def validate_book(lib: Library, book: Book) -> Report:
    rep = Report(book)
    meta = book.meta

    for field in ("filename", "title", "author", "type"):
        if not isinstance(meta.get(field), str) or not meta.get(field).strip():
            rep.errors.append(f'missing or empty "{field}"')

    if isinstance(meta.get("type"), str) and meta["type"] not in lib.type_order:
        rep.warnings.append(f'type "{meta["type"]}" is not in "type_order" - '
                            f"the book will be placed last")
    year = meta.get("publication_year")
    if year is not None and not is_int(year):
        rep.warnings.append('"publication_year" should be a number')

    # the PDF itself
    pages = None
    fname = meta.get("filename")
    if isinstance(fname, str) and fname.strip():
        path = lib.pdf_path(book)
        if not path.is_file():
            rep.errors.append(f"file not found: {fname}")
        else:
            try:
                pages = lib.doc(book).page_count
                rep.pages = pages
            except RuntimeError as exc:
                rep.errors.append(f"cannot open the PDF: {exc}")

    def check_ranges(label: str, ranges):
        for a, b in ranges:
            if a < 1 or b < a:
                rep.errors.append(f"{label}: bad range [{a}, {b}] (start must be >= 1 "
                                  f"and not after the end)")
            elif pages is not None and b > pages:
                rep.errors.append(f"{label}: range [{a}, {b}] goes past the last page "
                                  f"({pages} pages)")

    chapters = meta.get("chapters")
    if not isinstance(chapters, dict) or not chapters:
        rep.errors.append('"chapters" must be an object with at least one chapter')
        chapters = {}
    for name, value in chapters.items():
        if name not in CANON_SET:
            rep.errors.append(f"unknown chapter name '{name}'{suggest(name)} - chapter "
                              f"names must match the standard list exactly")
            continue
        ranges, err = normalize_ranges(value)
        if err:
            rep.errors.append(f"{name}: {err}")
        elif not ranges:
            rep.errors.append(f"{name}: has no page range")
        else:
            check_ranges(name, ranges)
    rep.chapter_count = sum(1 for n in chapters if n in CANON_SET)

    for field in ("introduction", "extras"):
        if field in meta:
            ranges, err = normalize_ranges(meta[field])
            if err:
                rep.errors.append(f"{field}: {err}")
            else:
                check_ranges(field, ranges)

    order = meta.get("chapters_order")
    if isinstance(order, list) and chapters:
        if set(order) != set(chapters):
            rep.warnings.append('"chapters_order" does not list exactly the same '
                                'chapters as "chapters"')
    return rep


def print_report(rep: Report, verbose: bool = True):
    b = rep.book
    status = "OK  " if rep.ok else "FAIL"
    pages = f"{rep.pages} pages" if rep.pages is not None else "pages unknown"
    print(f"[{status}] {b.key}: {b.label} | {pages} | {rep.chapter_count}/114 chapters")
    if verbose:
        for tag, items in (("error", rep.errors), ("warning", rep.warnings)):
            for msg in items[:PROBLEM_LIMIT]:
                print(f"        {tag}: {msg}")
            if len(items) > PROBLEM_LIMIT:
                print(f"        ... and {len(items) - PROBLEM_LIMIT} more {tag}s")


def run_check(lib: Library) -> int:
    print(f"Library file: {lib.json_path}")
    print(f"Books folder: {lib.folder}\n")
    if not lib.books:
        print("No books found in library.json.")
        return 1
    bad = 0
    for book in lib.books:
        rep = validate_book(lib, book)
        print_report(rep)
        bad += 0 if rep.ok else 1
    print()
    if bad:
        print(f"{bad} of {len(lib.books)} book(s) have problems. "
              f"Fix library.json (or the file names) and run --check again.")
        return 1
    print(f"All {len(lib.books)} book(s) are fine.")
    return 0


# --------------------------------------------------------------------------
# Step 4: chapter names typed by the user
# --------------------------------------------------------------------------
def resolve_chapters(text: str):
    """Return (list_of_canonical_names, error_message)."""
    names: list[str] = []
    for token in re.split(r"[,;]+", text):
        token = token.strip()
        if not token:
            continue
        m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", token)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if not (1 <= a <= b <= 114):
                return [], f"'{token}': numbers must be between 1 and 114, low to high."
            names.extend(CANON[a - 1:b])
            continue
        if re.fullmatch(r"\d+", token):
            n = int(token)
            if not 1 <= n <= 114:
                return [], f"'{token}': chapter numbers go from 1 to 114."
            names.append(CANON[n - 1])
            continue
        key = norm(token)
        if not key:
            return [], f"'{token}' is not a chapter name."
        if key in ALIASES:
            names.append(ALIASES[key])
            continue
        exact = [c for c in CANON if CANON_NORM[c] == key]
        if exact:
            names.append(exact[0])
            continue
        prefix = [c for c in CANON if CANON_NORM[c].startswith(key)] if len(key) >= 2 else []
        if len(prefix) == 1:
            names.append(prefix[0])
            continue
        if prefix:
            return [], f"'{token}' could be: {', '.join(prefix)}. Type a bit more."
        close = difflib.get_close_matches(key, list(CANON_NORM.values()), n=4, cutoff=0.6)
        back = {v: k for k, v in CANON_NORM.items()}
        tip = f" Did you mean: {', '.join(back[c] for c in close)}?" if close else ""
        return [], f"I don't know a chapter called '{token}'.{tip}"
    if not names:
        return [], "No chapter given."
    seen, unique = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            unique.append(n)
    return unique, None


# --------------------------------------------------------------------------
# Step 5: building the PDF
# --------------------------------------------------------------------------
FOOTER_TEST_TEXT = "ĞÜŞİÖÇğüşıöçâîû—·"
FONT_CANDIDATES = [
    # Windows
    r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
]


def font_supports(font, text: str) -> bool:
    try:
        return all(font.has_glyph(ord(c)) for c in text)
    except Exception:                                    # noqa: BLE001
        return False


def load_font(pm):
    """Pick a font that can print Turkish letters. Returns a pymupdf.Font."""
    candidates = []
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            candidates.append(("file", path))
    candidates.append(("name", "helv"))                  # built-in fallback
    best = None
    for kind, ref in candidates:
        try:
            font = pm.Font(fontfile=ref) if kind == "file" else pm.Font(ref)
        except Exception:                                # noqa: BLE001
            continue
        if font_supports(font, FOOTER_TEST_TEXT):
            return font
        best = best or font
    return best


def make_safe(text: str, font) -> str:
    """Replace characters the font cannot draw by plain look-alikes."""
    out = []
    for ch in text:
        try:
            has = font.has_glyph(ord(ch))
        except Exception:                                # noqa: BLE001
            has = True
        if has:
            out.append(ch)
        else:
            base = "".join(c for c in unicodedata.normalize("NFKD", ch)
                           if not unicodedata.combining(c))
            out.append(base if base.isascii() and base else "?")
    return "".join(out)


def footer_lines(book: Book):
    title = book.title
    sub = str(book.get("subtitle", "")).strip()
    if sub:
        title = f"{title}: {sub}"
    line1 = " — ".join(x for x in (book.author, title) if x)
    pieces = [str(book.get("publisher", "")).strip(), str(book.get("edition", "")).strip()]
    year = book.get("publication_year", "")
    if year and str(year) not in pieces[1]:
        pieces.append(str(year))
    line2 = " · ".join(p for p in pieces if p)
    return line1, line2


GRAY = (0.25, 0.25, 0.25)
RULE = (0.6, 0.6, 0.6)


def add_stamped_page(pm, out, src, pno: int, font, line1: str, line2: str):
    """Copy page `pno` of `src` into `out` with a footer strip underneath."""
    sp = src[pno]
    if sp.rotation:
        # Many scans store the page turned (e.g. 180 degrees) and rely on the page's
        # "rotate" flag to show it upright. Bake that flag into the page first, as the
        # PyMuPDF documentation recommends, so the copy keeps looking upright.
        sp.remove_rotation()
        sp = src[pno]
    w, h = sp.rect.width, sp.rect.height

    fs = max(6.0, min(12.0, w * 0.0155))
    text1 = make_safe(line1, font)
    text2 = make_safe(line2, font)
    width_limit = w * 0.94
    while fs > 4.5 and max(font.text_length(text1, fontsize=fs),
                           font.text_length(text2, fontsize=fs)) > width_limit:
        fs -= 0.25
    strip = fs * 3.1

    page = out.new_page(width=w, height=h + strip)
    page.show_pdf_page(pm.Rect(0, 0, w, h), src, pno)

    page.draw_line(pm.Point(w * 0.05, h + 1), pm.Point(w * 0.95, h + 1),
                   color=RULE, width=0.4)
    tw = pm.TextWriter(page.rect, color=GRAY)
    lines = [(text1, h + fs * 1.25)]
    if text2:
        lines.append((text2, h + fs * 2.3))
    for text, baseline in lines:
        x = max(2.0, (w - font.text_length(text, fontsize=fs)) / 2)
        tw.append(pm.Point(x, baseline), text, font=font, fontsize=fs)
    tw.write_text(page)


def build_pdf(pm, plan, out_path: Path, title: str, font) -> int:
    """
    plan = [(book, src_doc, [page numbers, 1-based], parts), ...]
    Returns the number of pages written.
    """
    out = pm.open()
    toc = []
    for book, src, pages, _parts in plan:
        line1, line2 = footer_lines(book)
        first = out.page_count + 1
        for number in pages:
            add_stamped_page(pm, out, src, number - 1, font, line1, line2)
        toc.append([1, book.label, first])
    if out.page_count == 0:
        out.close()
        return 0
    try:
        out.set_toc(toc)
        out.set_metadata({"title": title, "author": "Chapter Weave", "subject": title})
    except Exception:                                    # noqa: BLE001
        pass

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.stem + ".tmp.pdf")
    total = out.page_count
    try:
        out.save(str(tmp), garbage=4, deflate=True)
        out.close()
        os.replace(tmp, out_path)
    except PermissionError:
        raise RuntimeError(f"cannot write {out_path.name} - is it open in a PDF viewer? "
                           f"Close it and try again.")
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return total


def expand(ranges):
    pages = []
    for a, b in ranges:
        pages.extend(range(a, b + 1))
    return pages


def make_plan(lib: Library, chapter: str, books, intro: bool, extras: bool):
    """
    Returns (plan, missing). plan = [(book, src_doc, pages, parts), ...] in the final
    order: translation-only books first, then meal-tefsirs, then tefsirs (the order in
    "type_order"); inside one type the book with FEWER sliced pages comes first.
    If two books of the same type have the same number of pages, the book that is
    shorter overall comes first.
    missing = books that do not have this chapter.
    """
    plan, missing = [], []
    for idx, book in enumerate(books):
        ranges = book.chapter_ranges(chapter)
        if ranges is None:
            missing.append(book)
            continue
        parts = []
        if intro:
            parts += book.extra_ranges("introduction")
        parts += ranges
        if extras:
            parts += book.extra_ranges("extras")
        pages = expand(parts)
        plan.append((lib.type_rank(book), len(pages), lib.doc(book).page_count, idx,
                     book, pages, parts))
    plan.sort(key=lambda t: t[:4])
    return [(b, lib.doc(b), pages, parts) for *_k, b, pages, parts in plan], missing


def print_plan(chapter: str, plan, missing):
    print(f"\n{chapter}")
    for i, (book, _src, pages, parts) in enumerate(plan, 1):
        print(f"  {i}. {book.label}: {len(pages)} page(s)  [{fmt_ranges(parts)}]")
    if missing:
        print("  Not in this chapter: " + "; ".join(b.label for b in missing))


def ask_exclusions(plan):
    """Let the user drop books from the list. Returns the (possibly shorter) plan."""
    while plan:
        text = ask("\nTo leave some books out, type their numbers (e.g. 2 5).\n"
                   "Press Enter to export as listed: ")
        if not text:
            return plan
        tokens = [t for t in re.split(r"[\s,;]+", text) if t]
        if not all(t.isdigit() and 1 <= int(t) <= len(plan) for t in tokens):
            print(f"Please type numbers between 1 and {len(plan)}, separated by spaces.")
            continue
        drop = {int(t) - 1 for t in tokens}
        plan = [item for i, item in enumerate(plan) if i not in drop]
        return plan
    return plan


# --------------------------------------------------------------------------
# Fix rotation (works on any PDF, not tied to the library)
# --------------------------------------------------------------------------
def run_fix_rotation(pm, target: str, folder_arg: str | None) -> int:
    given = Path(target.strip('"').strip("'")).expanduser()
    books_dir = Path(folder_arg.strip('"')).expanduser() if folder_arg else DEFAULT_LIBRARY_DIR
    src_path = given if given.is_file() else books_dir / given.name
    if not src_path.is_file():
        print(f"File not found: {given}")
        print(f"(also looked in: {books_dir})")
        return 1
    dst_path = src_path.with_name(src_path.stem + "_fixed.pdf")
    if src_path.resolve() == dst_path.resolve():
        print("That file already is a '_fixed' copy.")
        return 1

    print(f"Opening {src_path.name} ...")
    try:
        doc = pm.open(str(src_path))
    except Exception as exc:                             # noqa: BLE001
        print(f"Cannot open the PDF: {exc}")
        return 1
    total = doc.page_count
    rotated = [i for i in range(total) if doc[i].rotation]
    if not rotated:
        print(f"None of the {total} pages uses a rotation flag - nothing to fix.")
        doc.close()
        return 0
    print(f"{len(rotated)} of {total} pages use a rotation flag. Applying it ...")
    if dst_path.exists() and sys.stdin and sys.stdin.isatty():
        if not yes(f"{dst_path.name} already exists. Overwrite it?"):
            doc.close()
            return 1
    for n, i in enumerate(rotated, 1):
        doc[i].remove_rotation()
        if n % 500 == 0:
            print(f"  {n}/{len(rotated)} pages ...")
    tmp = dst_path.with_name(dst_path.stem + ".tmp.pdf")
    print("Saving (this can take a while for big books) ...")
    try:
        doc.save(str(tmp), garbage=3, deflate=True)
        doc.close()
        os.replace(tmp, dst_path)
    except PermissionError:
        print(f"Cannot write {dst_path.name} - is it open in a PDF viewer?")
        return 1
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    print(f"\nDone: {dst_path}")
    print("Open it and check a few pages. If it looks right, keep the original "
          "somewhere safe and give the new file the old name that library.json uses.")
    return 0


# --------------------------------------------------------------------------
# Self test (checks the footer / rotation without needing your library)
# --------------------------------------------------------------------------
def run_selftest(pm, out_dir: Path) -> int:
    src = pm.open()
    sizes = [(420, 595, 0), (420, 595, 180), (595, 842, 270)]
    for i, (w, h, rot) in enumerate(sizes, 1):
        pg = src.new_page(width=w, height=h)
        pg.insert_text((40, 80), f"Test page {i} (rotation {rot})", fontsize=22)
        pg.draw_rect(pm.Rect(20, 20, w - 20, h - 20), color=(0, 0, 1), width=1)
        if rot:
            pg.set_rotation(rot)
    fake = Book("selftest", {
        "title": "Kur'an-ı Kerim Meali", "subtitle": "Gerekçeli Meal-Tefsir",
        "author": "Şükrü Çağlayan Öğüt", "publisher": "Işık Yayınları",
        "edition": "3. baskı, İstanbul 2024", "publication_year": 2024})
    font = load_font(pm)
    path = out_dir / "selftest.pdf"
    n = build_pdf(pm, [(fake, src, [1, 2, 3], [(1, 3)])], path, "Self test", font)
    print(f"Wrote {n} page(s): {path}")
    print("Open it and check that: every page has the blue frame and its text readable, "
          "the footer strip under each page shows the Turkish letters "
          "(ş ğ ı İ ö ü ç) correctly, and the rotated pages look upright.")
    return 0


# --------------------------------------------------------------------------
# Main flow
# --------------------------------------------------------------------------
def locate_library(arg: str | None) -> Path:
    if arg:
        folder = Path(arg.strip('"').strip("'")).expanduser()
    else:
        folder = DEFAULT_LIBRARY_DIR
    if folder.is_dir():
        return folder
    print(f'The library folder was not found:\n  {folder}')
    print(f'It should be a folder called "{LIBRARY_FOLDER_NAME}" next to this '
          f"script's folder.")
    if sys.stdin and sys.stdin.isatty():
        typed = ask("Type the path of your library folder (or press Enter to quit): ")
        typed = typed.strip('"').strip("'")
        if typed and Path(typed).expanduser().is_dir():
            return Path(typed).expanduser()
    sys.exit(1)


def generate(lib: Library, chapters, books, args, font, out_dir: Path,
             allow_exclude: bool = False) -> int:
    made = 0
    for chapter in chapters:
        plan, missing = make_plan(lib, chapter, books, args.intro, args.extras)
        print_plan(chapter, plan, missing)
        if not plan:
            print(f"  No selected book contains '{chapter}' - nothing written.")
            continue
        if allow_exclude:
            shorter = ask_exclusions(plan)
            if len(shorter) != len(plan):
                plan = shorter
                if not plan:
                    print("  Every book was left out - nothing written.")
                    continue
                print_plan(chapter, plan, [])
        out_path = out_dir / f"{safe_filename(chapter)}.pdf"
        try:
            total = build_pdf(lib.pm, plan, out_path, chapter, font)
        except RuntimeError as exc:
            print(f"  Error: {exc}")
            continue
        print(f"  => {out_path}  ({total} pages, {len(plan)} book(s))")
        made += 1
    return made


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                    # noqa: BLE001
        pass

    clear_console()
    print(f"Chapter Weave v{VERSION}\n")

    ap = argparse.ArgumentParser(
        description="Cut one chapter out of every book in your library and merge "
                    "them into a single PDF.")
    ap.add_argument("chapters", nargs="*", help="chapter name(s) or number(s)")
    ap.add_argument("--books", help="comma separated: only these books")
    ap.add_argument("--intro", action="store_true", help="include introduction pages")
    ap.add_argument("--extras", action="store_true", help="include extras pages")
    ap.add_argument("--check", action="store_true",
                    help="test the whole library, do not make a PDF")
    ap.add_argument("--list", action="store_true", help="list the books in the library")
    ap.add_argument("--selftest", action="store_true", help="make a small test PDF")
    ap.add_argument("--fix-rotation", metavar="PDF",
                    help="write a copy of this PDF with page rotation applied")
    ap.add_argument("--library", help=f'folder with the book PDFs (default: '
                                      f'"{LIBRARY_FOLDER_NAME}" next to the script folder)')
    ap.add_argument("--json", help="path of library.json (default: next to the script)")
    ap.add_argument("--out", help="folder for the result (default: the parent folder)")
    ap.add_argument("--skip-broken", action="store_true",
                    help="skip books that fail validation")
    args = ap.parse_args(argv)

    # 1. dependencies come first
    pm = ensure_dependencies()

    out_dir = Path(args.out.strip('"')).expanduser() if args.out else DEFAULT_OUT_DIR
    if args.fix_rotation:
        return run_fix_rotation(pm, args.fix_rotation, args.library)
    if args.selftest:
        return run_selftest(pm, out_dir)

    # 2. library
    jpath = Path(args.json.strip('"')).expanduser() if args.json else DEFAULT_JSON_PATH
    lib = Library.load(locate_library(args.library), pm, jpath)

    if args.list:
        print(f"Library file: {lib.json_path}")
        print(f"Books folder: {lib.folder}\n")
        for b in lib.books:
            n = len([c for c in (b.meta.get("chapters") or {}) if c in CANON_SET])
            print(f"  {b.key:<32} {b.type:<12} {n:>3}/114  {b.label}")
        return 0
    if args.check:
        return run_check(lib)

    # 3. which books
    tokens = [t for t in re.split(r"[,;]+", args.books or "") if t.strip()]
    books, unknown = lib.select(tokens)
    if unknown:
        print(f"No book matches: {', '.join(unknown)}")
        print("Available keys: " + ", ".join(b.key for b in lib.books))
        return 1
    if not books:
        print("The library has no books.")
        return 1

    # 4. validate the books we are about to use
    reports = [validate_book(lib, b) for b in books]
    broken = [r for r in reports if not r.ok]
    if broken:
        print("Some books have problems:\n")
        for r in broken:
            print_report(r)
        good = [r.book for r in reports if r.ok]
        if not good:
            print("\nNo usable books. Run with --check for the full report.")
            return 1
        interactive = sys.stdin and sys.stdin.isatty()
        if args.skip_broken or (interactive and yes("\nContinue without these books?",
                                                    default=False)):
            books = good
        else:
            print("\nStopped. Fix the problems above (or use --skip-broken).")
            return 1
    for r in reports:
        if r.ok and r.warnings:
            print(f"Note about {r.book.key}: " + "; ".join(r.warnings))

    font = load_font(pm)
    if font is None:
        print("Could not load any font for the footer.")
        return 1

    # 5. generate
    if args.chapters:
        chapters, err = resolve_chapters(",".join(args.chapters))
        if err:
            print(err)
            return 1
        made = generate(lib, chapters, books, args, font, out_dir)
        lib.close()
        return 0 if made else 1

    print(f"Books folder: {lib.folder}")
    print(f"Books: {len(books)}  |  Output folder: {out_dir}")
    while True:
        text = ask("\nWhich chapter? \n(name or number, e.g. Bakara, 2, 2-4, Nisa) \n"
                   " If not desired anymore press Enter to quit:\n")
        if not text:
            break
        chapters, err = resolve_chapters(text)
        if err:
            print(err)
            continue
        generate(lib, chapters, books, args, font, out_dir, allow_exclude=True)
    lib.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
