# Chapter Weave

Read **one chapter of the Qur'an in many books at once.**

You type a chapter. Chapter Weave picks that chapter out of every book in your
library (translations, translation-commentaries, full tafsirs), stamps each page
with a footer saying which book it comes from, and weaves everything into **one
PDF named after the chapter** – ready for parallel, side-by-side reading. One
chapter, many voices, one file.

```
Which chapter?
(name or number, e.g. Bakara, 2, 2-4, Nisa)
 If not desired any more press Enter to quit:
> bakara

Bakara
  1. Yaşar Nuri Öztürk - Kur'an-ı Kerim Meali (Türkçe Çeviri): 41 page(s)  [395-435]
  2. Bayraktar Bayraklı - Yeni Bir Anlayışın Işığında Kur'ân Meali: 45 page(s)  [471-515]
  3. Mustafa Öztürk - Kur'an-ı Kerim Meali: 55 page(s)  [32-86]
  ...
To leave some books out, type their numbers (e.g. 2 5).
Press Enter to export as listed:
  => ../Bakara.pdf  (1574 pages, 8 book(s))
```

The repository has two scripts:

| Script | What it is for |
|---|---|
| `chapter_weave.py` | the main tool: weaves one chapter from every book into a single PDF |
| `merge_volumes.py` | a helper: joins a book that came as several volume PDFs into one PDF, before weaving |

> **Status: early test version.** The logic is tested, but it is new and has had
> little real-world use. If something goes wrong, see [Reporting problems](#reporting-problems).

> **No books are included.** This repository contains only the script and a
> `library.json` that describes page ranges. You must supply your own PDF files.

---

## Contents

- [Requirements](#requirements)
- [Folder layout](#folder-layout)
- [Quick start](#quick-start)
- [Using it](#using-it)
- [What the output looks like](#what-the-output-looks-like)
- [How `library.json` works](#how-libraryjson-works)
- [Adding your own books](#adding-your-own-books)
- [The page ranges that ship with this repo](#the-page-ranges-that-ship-with-this-repo)
- [Fixing page rotation](#fixing-page-rotation)
- [Merging split volumes (`merge_volumes.py`)](#merging-split-volumes-merge_volumespy)
- [All options](#all-options)
- [Troubleshooting](#troubleshooting)
- [Reporting problems](#reporting-problems)

---

## Requirements

- **Python 3.8 or newer**
- **PyMuPDF 1.24.3 or newer** (`pip install pymupdf`)

You do not need to install PyMuPDF by hand. When you start the script it checks
for it. If it is missing or too old, it shows the exact terminal command and asks
whether to run it for you.

## Folder layout

`chapter_weave.py` looks for your PDFs in a folder called **`Holy bookshelf`** that
sits **next to** the script's folder. The finished PDFs are written to the **parent
folder** (the one that contains both).

If some of your books come as several volume files, put those volume files in a
folder called **`Holy volumes`** (also next to the script's folder) and use
[`merge_volumes.py`](#merging-split-volumes-merge_volumespy). It writes the merged
book into `Holy bookshelf`.

```
SomeParent/
├── Holy bookshelf/            <- your book PDFs go here (one PDF per book)
│   ├── ozturk_kuran_meali.pdf
│   ├── esed_kuran_mesaji.pdf
│   └── ...
├── Holy volumes/              <- only if a book is split into volume files
│   ├── ates_cilt_1.pdf
│   ├── ates_cilt_2.pdf
│   └── ...
├── chapter-weave/             <- this repository
│   ├── chapter_weave.py
│   ├── merge_volumes.py
│   ├── library.json           <- the page ranges (lives next to the scripts)
│   └── README.md
└── Bakara.pdf                 <- output of chapter_weave.py appears here
```

The file names in `Holy bookshelf` must match the `"filename"` values in
`library.json`. Use `--library` / `--json` / `--out` if you prefer another layout
(see [All options](#all-options)).

## Quick start

1. Put your PDFs in `Holy bookshelf` with the file names `library.json` expects.
2. Open a terminal in the script's folder and run:

   ```
   python chapter_weave.py --check
   ```

   This tests the whole library (files exist, page ranges fit inside each PDF,
   chapter names are valid) without making any PDF. Fix anything it reports.
3. Optional but recommended – check the footer and rotation handling once:

   ```
   python chapter_weave.py --selftest
   ```

   It writes `selftest.pdf` to the parent folder. Open it: every page should have a
   blue frame, a readable footer strip underneath with the Turkish letters
   (ş ğ ı İ ö ü ç) drawn correctly, and the rotated sample pages should look upright.
4. Run it for real:

   ```
   python chapter_weave.py
   ```

On Windows you may need `py chapter_weave.py` instead of `python chapter_weave.py`.

## Using it

### Interactive mode

Run `python chapter_weave.py` with no arguments. It will:

1. Clear the console and check that PyMuPDF is installed.
2. Ask which chapter you want.
3. List the books that contain the chapter, numbered, with page counts and page ranges.
4. Ask whether you want to leave some books out. Type their numbers (`3 7`) or
   press Enter to export as listed. After you leave books out, it shows the
   shortened list and exports.
5. Write `<chapter>.pdf` to the parent folder, then ask for another chapter.
   Press Enter at the chapter prompt to quit.

**How you can name a chapter:**

| You type | You get |
|---|---|
| `Bakara`, `bakara`, `BAKARA` | Bakara (case does not matter) |
| `Fatiha`, `fâtiha` | Fâtiha (accents and Turkish i/ı/İ/I do not matter) |
| `al imran`, `Âl-i İmrân` | Âl-i İmrân |
| `2` | chapter number 2 (mushaf order, 1–114) |
| `2-4` | chapters 2, 3 and 4 (one PDF each) |
| `Nisa, Maide` | both chapters (one PDF each) |
| `mu` | too short – it lists the matches and asks you to type more |

If it cannot match a name, it suggests the closest names.

### Command-line mode

Give the chapter(s) as arguments and it runs without asking questions:

```
python chapter_weave.py Bakara
python chapter_weave.py Bakara Nisa 3
python chapter_weave.py 2-4
python chapter_weave.py Bakara --books yn,esed,ates     # only some books
python chapter_weave.py Bakara --intro --extras         # add introduction / appendix pages
```

`--books` accepts a library key (like `esed_kuran_mesaji`) or any part of a book's
key, title or author. It is the command-line way to leave books out.

## What the output looks like

- **Footer strip.** Under each page, Chapter Weave adds a blank strip (so nothing of
  the original page is covered) with two centred lines:

  ```
  Author — Title: Subtitle
  Publisher · Edition [· Year]
  ```

  The year is added only if the edition text does not already contain it. The
  strip scales with the page size, and the text shrinks to fit narrow pages.
- **Book order.** Translation-only books (`meal`) come first, then
  translation-commentaries (`meal-tefsir`), then full tafsirs (`tefsir`). Inside
  one type, the book with **fewer pages** in that chapter comes first; if the page
  counts are equal, the **shorter book overall** comes first.
- **Bookmarks.** The merged PDF has one bookmark per book, so you can jump between
  books from the side panel.
- **Shared pages.** When one chapter ends and the next begins on the same page,
  that page appears in both chapters' output. That is intended.
- **File name.** The PDF is named after the chapter, for example `Bakara.pdf` or
  `Âl-i İmrân.pdf`. An existing file of the same name is replaced (close it in your
  PDF viewer first).
- **Fonts.** The footer uses a system font that supports Turkish letters (Segoe UI /
  Arial on Windows, Arial on macOS, DejaVu / Liberation / Noto on Linux). If none
  is found, it falls back to a built-in font.

## How `library.json` works

`library.json` describes every book and, for each chapter, which **PDF pages** hold
it. Page numbers are the **page positions in the PDF file** (page 1 is the first
page of the file), **not** the numbers printed on the pages. Ranges are inclusive.

```json
{
  "type_order": ["meal", "meal-tefsir", "tefsir"],
  "books": {
    "my_book_key": {
      "filename": "my_book_key.pdf",
      "title": "Kur'an-ı Kerim Meali",
      "subtitle": "Anlam ve Yorum Merkezli Çeviri",
      "author": "Mustafa Öztürk",
      "publisher": "Ankara Okulu Yayınları",
      "edition": "2. basım, Aralık 2014",
      "publication_year": 2014,
      "type": "meal",
      "chapters_order": ["Fâtiha", "Bakara", "..."],
      "introduction": [[1, 30]],
      "chapters": {
        "Fâtiha": [[31, 31]],
        "Bakara": [[32, 86]],
        "Nâs":    [[698, 698]]
      },
      "extras": []
    }
  }
}
```

| Field | Required | Meaning |
|---|---|---|
| `filename` | yes | PDF file name inside `Holy bookshelf` |
| `title`, `author` | yes | shown in the footer and the bookmarks |
| `type` | yes | `meal`, `meal-tefsir`, `tefsir` (or your own – add it to `type_order`) |
| `subtitle`, `publisher`, `edition`, `publication_year` | no | shown in the footer when present |
| `chapters` | yes | `{ "Chapter name": [[start, end], ...] }` – see below |
| `chapters_order` | no | the book's own surah order (informational) |
| `introduction` | no | pages added with `--intro` |
| `extras` | no | appendix pages added with `--extras` |
| `type_order` (top level) | no | order of the types in the output |

**A chapter can have several ranges.** Use this when pages in the middle do not
belong to it (volume covers, indexes, blank scans). Chapter Weave joins the ranges in
order:

```json
"Nisâ": [[1053, 1130], [1140, 1271]]
```

**Chapters must use the standard names exactly** (with the accents), so that every
book is addressed the same way, whatever the book itself calls the chapter.

<details>
<summary>The 114 standard chapter names (mushaf order)</summary>

1 Fâtiha, 2 Bakara, 3 Âl-i İmrân, 4 Nisâ, 5 Mâide, 6 En'âm, 7 A'râf, 8 Enfâl,
9 Tevbe, 10 Yûnus, 11 Hûd, 12 Yûsuf, 13 Ra'd, 14 İbrâhim, 15 Hicr, 16 Nahl,
17 İsrâ, 18 Kehf, 19 Meryem, 20 Tâhâ, 21 Enbiyâ, 22 Hac, 23 Mü'minûn, 24 Nûr,
25 Furkân, 26 Şuarâ, 27 Neml, 28 Kasas, 29 Ankebût, 30 Rûm, 31 Lokmân, 32 Secde,
33 Ahzâb, 34 Sebe', 35 Fâtır, 36 Yâsîn, 37 Sâffât, 38 Sâd, 39 Zümer, 40 Mü'min,
41 Fussilet, 42 Şûrâ, 43 Zuhruf, 44 Duhân, 45 Câsiye, 46 Ahkâf, 47 Muhammed,
48 Fetih, 49 Hucurât, 50 Kâf, 51 Zâriyât, 52 Tûr, 53 Necm, 54 Kamer, 55 Rahmân,
56 Vâkıa, 57 Hadîd, 58 Mücâdele, 59 Haşr, 60 Mümtehine, 61 Saf, 62 Cuma,
63 Münâfikûn, 64 Tegâbün, 65 Talâk, 66 Tahrîm, 67 Mülk, 68 Kalem, 69 Hâkka,
70 Meâric, 71 Nûh, 72 Cin, 73 Müzzemmil, 74 Müddessir, 75 Kıyâmet, 76 İnsân,
77 Mürselât, 78 Nebe', 79 Nâziât, 80 Abese, 81 Tekvîr, 82 İnfitâr, 83 Mutaffifîn,
84 İnşikâk, 85 Burûc, 86 Târık, 87 A'lâ, 88 Gâşiye, 89 Fecr, 90 Beled, 91 Şems,
92 Leyl, 93 Duhâ, 94 Şerh, 95 Tîn, 96 Alak, 97 Kadr, 98 Beyyine, 99 Zelzele,
100 Âdiyât, 101 Kâria, 102 Tekâsür, 103 Asr, 104 Hümeze, 105 Fîl, 106 Kureyş,
107 Mâûn, 108 Kevser, 109 Kâfirûn, 110 Nasr, 111 Tebbet, 112 İhlâs, 113 Felak,
114 Nâs

</details>

## Adding your own books

You can add any book, for example an English translation:

1. Copy the PDF into `Holy bookshelf`.
2. Add an entry to `library.json` (copy an existing one and edit it). Find each
   chapter's first and last PDF page and fill in `chapters`.
3. Run `python chapter_weave.py --check`. It tells you immediately about a missing
   file, a range past the last page, or a misspelled chapter name.

A book **does not have to contain all 114 chapters.** List only the chapters it
has; if you ask for a chapter a book lacks, that book is simply skipped and the
program says so. `--check` shows how many chapters each book has (`2/114 chapters`).

If you add a new `type`, add it to `type_order` to choose where it goes in the
output (types missing from `type_order` are placed last).

## The page ranges that ship with this repo

The `library.json` in this repository describes **these specific PDF files**
(page numbers refer to the pages of those exact scans):

| Key | Book | Type |
|---|---|---|
| `ozturk_kuran_meali` | Mustafa Öztürk – Kur'an-ı Kerim Meali | meal |
| `bayrakli_kuran_meali` | Bayraktar Bayraklı – Yeni Bir Anlayışın Işığında Kur'ân Meali | meal |
| `ozturk_yn_kuran_meali` | Yaşar Nuri Öztürk – Kur'an-ı Kerim Meali | meal |
| `islamoglu_hayat_kitabi` | Mustafa İslâmoğlu – Hayat Kitabı Kur'an | meal-tefsir |
| `esed_kuran_mesaji` | Muhammed Esed – Kur'an Mesajı | meal-tefsir |
| `okuyan_kuran_meal_tefsir` | Mehmet Okuyan – Kur'an Meal-Tefsir | meal-tefsir |
| `ates_cagdas_tefsir` | Süleyman Ateş – Yüce Kur'an'ın Çağdaş Tefsiri | tefsir |
| `elmalili_hak_dini_kuran_dili` | Elmalılı M. Hamdi Yazır – Hak Dini Kur'an Dili | tefsir |

If your PDF of the same book is a different scan, edition or page count, the page
numbers will not match. Either edit the ranges for your copy, or remove books you
do not have. Run `--check` to see exactly what does not fit.

## Fixing page rotation

Some scanned PDFs store every page upside down (or sideways) and rely on a hidden
"rotate" flag to show it upright. Viewers hide this, and running OCR does not change
it. Chapter Weave normalizes such pages automatically while weaving, but you can also
fix the PDF itself:

```
python chapter_weave.py --fix-rotation "my_book.pdf"
```

This writes `my_book_fixed.pdf` next to the original (the original is never
touched) with the rotation applied for real. Page numbers do not change, so
`library.json` stays valid. Check the new file, then rename it to the name
`library.json` uses. It works on any PDF and can take a while on big books.

## Merging split volumes (`merge_volumes.py`)

Some books come as separate volume files. `chapter_weave.py` needs **one PDF per
book**, so merge the volumes first. Your original files are never changed.

1. Copy the volume files of one book into the **`Holy volumes`** folder.
2. Run:

   ```
   python merge_volumes.py
   ```

3. The script clears the screen, checks PyMuPDF, and lists every PDF in the folder
   with its page count and size. The list uses **natural order**, so `Cilt 2` comes
   before `Cilt 10`. Files that cannot be used (damaged or password protected) are
   marked and cannot be chosen.
4. Choose the files: `all`, a range like `1-4`, or numbers like `1 2 5`. They are
   merged **in the order you type them**, so you can reorder. `all` and ranges keep
   the list order.
5. It shows the final order with page counts, where each volume will start, and the
   total, and asks you to confirm.
6. If some pages are shown upright only because of a hidden rotation flag, it tells
   you and asks whether to apply the rotation while merging (recommended).
7. It asks for a **name** for the merged PDF. Press Enter to accept the suggestion,
   which is taken from the shared start of the file names (`ates_cilt_1`,
   `ates_cilt_2` → `ates`). `.pdf` is added for you, and it asks before replacing an
   existing file.
8. It saves the merged PDF into **`Holy bookshelf`**, ready for `chapter_weave.py`.

**What you get:**

- **Bookmarks.** One bookmark per volume, with each volume's own bookmarks nested
  underneath and pointing to the right pages.
- **A page map.** At the end it prints where each volume starts in the merged file,
  for example `ates_cilt_3: pages 1131-1696`. These are the **PDF page numbers of the
  merged file**, which is what `library.json` needs.
- **Safety checks.** It warns if the output drive looks too small, never overwrites a
  source file, and skips damaged or protected files with a clear message.

After merging, add the book to `library.json` with `"filename"` set to the merged
file's name, and fill in the chapter ranges using the numbers of the merged PDF.
Run `python chapter_weave.py --check` to validate the entry.

**Without questions** (useful for scripts):

```
python merge_volumes.py --all --name "Ates tefsir"
python merge_volumes.py --select "1-4 7" --name "Ates tefsir" --yes
python merge_volumes.py --list
```

| Option | Meaning |
|---|---|
| `--all` | merge every usable file, in list order |
| `--select SPEC` | which files, e.g. `"1-11"`, `"1 2 5"`, `"all"` (merged in the order typed) |
| `--name NAME` | name of the merged file (`.pdf` is added if missing) |
| `--rotation apply\|keep` | apply (default) or keep the pages' rotation flags |
| `--yes` | replace an existing file without asking |
| `--volumes PATH` | folder with the volume files (default: `Holy volumes` next to the script folder) |
| `--out PATH` | folder for the result (default: `Holy bookshelf`) |
| `--list` | list the files in the volumes folder and exit |
| `--selftest` | merge a few tiny generated PDFs and check the result (writes `merge_selftest.pdf` to the parent folder) |

## All options

These are the options of `chapter_weave.py` (the options of `merge_volumes.py` are in
the section above).

| Option | Meaning |
|---|---|
| `CHAPTER ...` | chapter name(s) or number(s); without them the script asks interactively |
| `--books A,B` | only these books (library key, or part of key / title / author) |
| `--intro` | also include each book's `introduction` pages |
| `--extras` | also include each book's `extras` pages |
| `--check` | validate the whole library and exit (no PDF is made) |
| `--list` | list the books in the library and exit |
| `--selftest` | write a small `selftest.pdf` to check footer and rotation handling |
| `--fix-rotation PDF` | write a rotation-fixed copy of a PDF (see above) |
| `--library PATH` | folder with the book PDFs (default: `Holy bookshelf` next to the script folder) |
| `--json PATH` | path to `library.json` (default: next to the script) |
| `--out PATH` | folder for the result (default: the parent folder) |
| `--skip-broken` | skip books that fail validation instead of stopping |

Before every export, the books you are about to use are validated. If one has a
problem, Chapter Weave shows it and asks whether to continue without that book
(`--skip-broken` does this automatically).

## Troubleshooting

**"The module 'PyMuPDF' is needed…"** – Say yes to the install prompt, or run the
printed command yourself (`python -m pip install --upgrade pymupdf`) and start the
script again.

**"The library folder was not found"** – Create a folder called `Holy bookshelf`
next to the script's folder, or use `--library "path/to/your/folder"`.

**`--check` says "file not found"** – The PDF's name in `Holy bookshelf` must match
the `"filename"` in `library.json` exactly.

**`--check` says a range "goes past the last page"** – Your PDF has fewer pages than
the one the ranges were made for (a different scan or edition). Adjust the ranges.

**"cannot write … is it open in a PDF viewer?"** – Close the previous output PDF and
try again.

**Letters like ş ğ ı look wrong in the footer** – Run `--selftest`. If it fails,
install a font with Turkish support (for example DejaVu Sans) and report the problem.

**`merge_volumes.py` says the volumes folder was not found** – Create a folder called
`Holy volumes` next to the script's folder and put the volume PDFs in it, or use
`--volumes "path/to/folder"`.

**A volume is marked UNUSABLE** – It is damaged or password protected. Open it in a PDF
viewer to check; remove the password or re-download the file.

**The merged book's bookmarks look odd** – Volumes without bookmarks simply get one
bookmark for the whole volume. If a source volume had broken bookmarks, those entries
point to the start of their volume.

**It is slow** – Big scanned books (hundreds of MB) take time to write. Chapters with
hundreds of pages from several books can take a minute or more.

## Reporting problems

When something does not work, please include:

1. The first line the script prints (`Chapter Weave v…`) and your Python and PyMuPDF
   versions (`python --version`, `python -m pip show pymupdf`).
2. The full text of the error message.
3. The result of `python chapter_weave.py --check`.
4. For wrong-looking pages: which book, which chapter, which page, and a screenshot.
5. The result of `python chapter_weave.py --selftest` (does `selftest.pdf` look right?).
6. For `merge_volumes.py`: the result of `python merge_volumes.py --selftest`
   (it prints PASS/FAIL lines) and the page map it printed.

The footer drawing, the rotation handling and the merging of bookmarks depend on
PyMuPDF behaviour that has had little testing so far, so feedback on those is
especially welcome.
