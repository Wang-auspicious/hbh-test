"""Read the chronicle's main story. All offsets are half-open, never bytes."""

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from struct import unpack_from
from types import SimpleNamespace
from time import perf_counter
import xml.etree.ElementTree as ET

import olefile
import win32gui
from win32com.client import Dispatch, DispatchEx


SOURCE = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
MAIN_STORY = 1
STAT_PAGES = 2
PHYSICAL_PAGE = 3
DISPLAY_PAGE = 1
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _progress(start, label):
    print(f"AC-06 {label}: {perf_counter()-start:.3f}s", flush=True)


def _binary_paragraphs():
    """Independent DOC paragraph ranges: PAPX file offsets mapped through CLX."""
    with olefile.OleFileIO(str(SOURCE)) as ole:
        data = ole.openstream("WordDocument").read()
        table = ole.openstream("1Table" if data[11] & 2 else "0Table").read()
    limit, = unpack_from("<I", data, 76)  # FibRgLw97.ccpText
    pos, size = unpack_from("<II", data, 258)  # PlcfBtePapx
    count = (size - 4) // 8
    ends = set()
    for block in unpack_from(f"<{count}I", table, pos + 4*(count+1)):
        fkp = data[512*block:512*(block+1)]
        ends.update(unpack_from(f"<{fkp[-1]}I", fkp, 4))

    pos, size = unpack_from("<II", data, 418)  # Clx
    while table[pos] == 1:
        pos += 3 + unpack_from("<H", table, pos+1)[0]
    if table[pos] != 2:
        raise ValueError("Missing DOC piece table")
    count = (unpack_from("<I", table, pos+1)[0] - 4) // 12
    positions = unpack_from(f"<{count+1}I", table, pos+5)
    pieces = []
    cuts = [0]
    offsets = sorted(ends)
    for i, (start, stop) in enumerate(zip(positions, positions[1:])):
        if start >= limit:
            break
        fc, = unpack_from("<I", table, pos+5+4*(count+1)+8*i+2)
        width = 1 if fc & 0x40000000 else 2
        base = (fc & 0x3fffffff) * width // 2
        end = base + (min(stop, limit)-start)*width
        part = data[base:end]
        if width == 1:
            part = part.decode("cp1252").encode("utf-16-le")
        pieces.append(part)
        cuts.extend(start+(v-base)//width for v in offsets if base < v <= end)
    body = b"".join(pieces)
    if len(body) != limit*2 or cuts[-1] != limit:
        raise ValueError("Incomplete DOC main story")
    for a, b in zip(cuts, cuts[1:]):
        text = body[a*2:b*2].decode("utf-16-le")
        visible = re.sub(r"\x13[^\x13-\x15]*\x14([^\x13-\x15]*)\x15", r"\1", text)
        yield SimpleNamespace(Range=SimpleNamespace(Start=a, End=b, Text=visible))


class _Paragraphs:
    """Bulk iteration from the original file; Count and indexing stay live."""
    def __init__(self, collection):
        self.collection = collection

    def __getattr__(self, name):
        return getattr(self.collection, name)

    def __call__(self, index):
        return self.collection(index)

    def __iter__(self):
        return _binary_paragraphs()


class _Range:
    """Live Word Range with shared member IDs, not cached property values."""
    def __init__(self, obj, ids):
        self._oleobj_ = obj
        self._ids = ids

    def __getattr__(self, name):
        if name in ("Start", "End", "Text"):
            return self._oleobj_.Invoke(self._ids[name], 0, 2, True)
        return getattr(Dispatch(self._oleobj_), name)

    def Information(self, kind):
        return self._oleobj_.Invoke(self._ids["Information"], 0, 3, True, kind)

    def GoTo(self, *args):
        point = self._oleobj_.Invoke(self._ids["GoTo"], 0, 1, True, *args)
        return _Range(point, self._ids)


class _Chronicle:
    def __init__(self, doc):
        self._doc = doc
        self.Paragraphs = _Paragraphs(doc.Paragraphs)
        obj = doc.Content._oleobj_
        self._ids = {k: obj.GetIDsOfNames(0, k)
                     for k in ("Start", "End", "Text", "Information", "GoTo")}
        self._range = doc._oleobj_.GetIDsOfNames(0, "Range")
        self._goto = doc._oleobj_.GetIDsOfNames(0, "GoTo")

    @property
    def Content(self):
        return _Range(self._doc.Content._oleobj_, self._ids)

    def Range(self, start, end):
        obj = self._doc._oleobj_.Invoke(self._range, 0, 1, True, start, end)
        return _Range(obj, self._ids)

    def GoTo(self, *args):
        obj = self._doc._oleobj_.Invoke(self._goto, 0, 1, True, *args)
        return _Range(obj, self._ids)

    def __getattr__(self, name):
        return getattr(self._doc, name)


@contextmanager
def open_chronicle():
    """Own a separate Word session, including cleanup on failed validation."""
    start = perf_counter()
    print("AC-06 opening isolated Word", flush=True)
    app = DispatchEx("Word.Application")
    try:
        app.Visible = False
        app.ScreenUpdating = False
        app.DisplayAlerts = 0
        app.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
        options = app.Options
        previous = options.UpdateLinksAtOpen
        try:
            options.UpdateLinksAtOpen = False
            if options.UpdateLinksAtOpen or app.AutomationSecurity != 3:
                raise RuntimeError("Word security settings not applied")
            doc = app.Documents.Open(
                FileName=str(SOURCE.resolve(strict=True)), ReadOnly=True,
                ConfirmConversions=False, AddToRecentFiles=False, Visible=False,
            )
            try:
                if not doc.ReadOnly or app.Visible:
                    raise RuntimeError("Expected hidden read-only Word")
                _progress(start, "open")
                yield _Chronicle(doc)
            finally:
                doc.Close(0)  # wdDoNotSaveChanges
        finally:
            options.UpdateLinksAtOpen = previous
    finally:
        app.Quit(0)


def _font_mapping(root):
    """Record Windows face resolution for Word's font table, including aliases."""
    names = {node.attrib[W+"name"] for node in root.iter(W+"font")}
    if not names:
        raise ValueError("Missing Word font table")
    faces = {}
    dc = win32gui.GetDC(0)
    try:
        for name in sorted(names):
            spec = win32gui.LOGFONT()
            spec.lfFaceName = name
            font = win32gui.CreateFontIndirect(spec)
            try:
                old = win32gui.SelectObject(dc, font)
                try:
                    faces[name] = win32gui.GetTextFace(dc)
                finally:
                    win32gui.SelectObject(dc, old)
            finally:
                win32gui.DeleteObject(font)
    finally:
        win32gui.ReleaseDC(0, dc)
    return faces


def _layout(doc, root):
    app = doc.Application
    sections = []
    for section in doc.Sections:
        setup = section.PageSetup
        sections.append({key: getattr(setup, key) for key in (
            "PaperSize", "PageWidth", "PageHeight", "Orientation",
            "TopMargin", "BottomMargin", "LeftMargin", "RightMargin", "Gutter",
        )})
    return dict(word_version=app.Version, build=app.Build,
                compatibility_mode=doc.CompatibilityMode, printer=app.ActivePrinter,
                windows_build=sys.getwindowsversion().build, sections_pt=sections,
                font_substitution_gdi=_font_mapping(root))


def _boundaries(doc, display=False):
    story = doc.Content
    count = doc.ComputeStatistics(STAT_PAGES)
    starts = []
    labels = []
    for number in range(1, count + 1):
        point = doc.GoTo(1, 1, number)
        starts.append(point.Start)
        if display:
            labels.append(point.Information(DISPLAY_PAGE))
            if point.Information(PHYSICAL_PAGE) != number:
                raise ValueError(f"Unresolved physical page {number}")
    if not starts or starts[0] != story.Start or story.StoryType != MAIN_STORY:
        raise ValueError("Missing first page")
    return (*starts, story.End), labels


def _paragraph_ranges(story, root):
    """XML paragraph marks are distinct from w:cr within a run."""
    body = root.find(f".//{W}document/{W}body")
    controls = {W+"tab": "\t", W+"cr": "\r"}
    breaks = {"page": "\f", "column": "\x0e", "textWrapping": "\v"}
    fields = []
    for field in story.Fields:
        result = field.Result
        fields.append((field.Code.Start-1, result.Start, result.End))
    fields.reverse()
    word = story.Start
    for para in body.findall(W+"p"):
        parts = []
        for run in para.iter(W+"r"):
            for node in run:
                if node.tag == W+"t":
                    parts.append(node.text or "")
                elif node.tag in controls:
                    parts.append(controls[node.tag])
                elif node.tag == W+"br":
                    parts.append(breaks[node.get(W+"type", "textWrapping")])
        text = "".join(parts) + "\r"
        end = word + len(text.encode("utf-16-le"))//2
        # A field consumes its instruction and delimiters but exposes only
        # its result. This chronicle has inline, non-nested hyperlinks.
        while fields and fields[-1][0] < end:
            begin, visible, stop = fields.pop()
            end += visible - begin + 1
            if begin < word or stop >= end:
                raise ValueError("Unsupported field across paragraphs")
        yield SimpleNamespace(Start=word, End=end, Text=text)
        word = end
    if fields:
        raise ValueError("Unmapped fields")


def _spans(ranges, story):
    # Field instructions consume varying Word positions. Measure each returned
    # slice separately, retaining paragraph marks and page controls verbatim.
    raw = utf16 = 0
    word = story.Start
    full = story.Text
    for r in ranges:
        start, end, text = r.Start, r.End, r.Text or ""
        if start != word or end < start or not full.startswith(text, raw):
            raise ValueError(f"Discontinuous Word range {start}:{end} at {raw}")
        units = len(text.encode("utf-16-le")) // 2
        yield dict(word_start=start, word_end=end, raw_start=raw,
                   raw_end=raw + len(text), utf16_start=utf16,
                   utf16_end=utf16 + units), text
        word = end
        raw += len(text)
        utf16 += units
    if word != story.End or raw != len(full):
        raise ValueError(f"Incomplete story at Word {word}, Unicode {raw}")


class _Pages(list):
    """Serializable page records with in-memory source evidence for verification."""


def repaginate(doc, layout):
    """Populate layout metadata and return measured natural page records."""
    if not doc.ReadOnly or Path(doc.FullName).resolve() != SOURCE.resolve():
        raise ValueError("Expected the read-only chronicle")
    start = perf_counter()
    doc.Repaginate()
    _progress(start, "repaginate 1")
    first, _ = _boundaries(doc)
    _progress(start, "first boundaries (elapsed)")
    start = perf_counter()
    doc.Repaginate()
    _progress(start, "repaginate 2")
    cuts, labels = _boundaries(doc, True)
    _progress(start, "second boundaries (elapsed)")
    if first != cuts:
        raise ValueError("Unstable Word pagination")
    start = perf_counter()
    story = doc.Content
    root = ET.fromstring(story.WordOpenXML)
    settings = _layout(doc, root)
    pages = _Pages()
    pages.paragraph_source = tuple(_paragraph_ranges(story, root))
    _progress(start, "layout and XML paragraphs")
    with olefile.OleFileIO(str(SOURCE)) as file:
        saved = file.get_metadata().num_pages
    layout.update(document_id=sha256(SOURCE.read_bytes()).hexdigest(),
                  layout_id=sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest(),
                  saved_pages=saved, actual_pages=len(labels), layout=settings,
                  offset_unit={"word": "Word Range", "utf16": "UTF-16 code unit",
                               "raw": "Unicode code point"})
    start = perf_counter()
    ranges = []
    for a, b in zip(cuts, cuts[1:]):
        r = doc.Range(a, b)
        ranges.append(SimpleNamespace(Start=a, End=b, Text=r.Text))
    for n, (span, _) in enumerate(_spans(ranges, story), 1):
        pages.append(dict(span, page=n, display_page=labels[n-1]))
    pages.page_source = tuple(ranges)
    pages.display_pages = tuple(labels)
    pages.measured_at = perf_counter()
    _progress(start, "Word page texts")
    return pages


def _intersections(span, pages, index):
    fragments = []
    while index < len(pages):
        page = pages[index]
        if page["raw_start"] >= span["raw_end"]:
            break
        a = max(page["raw_start"], span["raw_start"])
        b = min(page["raw_end"], span["raw_end"])
        if a < b:
            fragments.append(dict(page=page["page"], start=a, end=b))
        if page["raw_end"] > span["raw_end"]:
            break
        index += 1
    return fragments, index


def export_paragraphs(doc, pages):
    """Keep one record per Word paragraph; fragment offsets are story-global."""
    story = doc.StoryRanges(MAIN_STORY)
    start = perf_counter()
    _progress(pages.measured_at, "interval before paragraph export")
    rows = []
    index = 0
    for span, text in _spans(pages.paragraph_source, story):
        fragments, index = _intersections(span, pages, index)
        if not fragments:
            raise ValueError(f"No page for paragraph at {span['word_start']}")
        rows.append(dict(span, para_id=f"para_{span['word_start']}",
                         page=fragments[0]["page"], raw_para=text, fragments=fragments))
    verify_roundtrip(doc, rows, pages)
    _progress(start, "export and round trip")
    return rows


def verify_roundtrip(doc, paragraphs, pages):
    """Reject missing pages, broken partitions and non-reversible fragments."""
    story = doc.StoryRanges(MAIN_STORY)
    full = story.Text
    if len(paragraphs) != story.Paragraphs.Count or len(pages) != doc.ComputeStatistics(STAT_PAGES):
        raise ValueError("Word page or paragraph count mismatch")
    by_page = [[] for _ in pages]
    cursor = 0
    for row, (expected, original) in zip(paragraphs, _spans(pages.paragraph_source, story), strict=True):
        if (any(row[k] != v for k, v in expected.items()) or row["raw_para"] != original
                or not row["fragments"] or row["raw_start"] != cursor
                or row["page"] != row["fragments"][0]["page"]):
            raise ValueError(row["para_id"])
        pieces = []
        for f in row["fragments"]:
            n, a, b = f["page"], f["start"], f["end"]
            if not 1 <= n <= len(pages) or not cursor == a < b:
                raise ValueError(f"Invalid fragment {f}")
            page = pages[n-1]
            if a < page["raw_start"] or b != min(page["raw_end"], row["raw_end"]):
                raise ValueError(f"Wrong page intersection {f}")
            pieces.append(full[a:b])
            by_page[n-1].append(full[a:b])
            cursor = b
        if cursor != row["raw_end"] or "".join(pieces) != row["raw_para"]:
            raise ValueError(row["para_id"])
    if cursor != len(full):
        raise ValueError("Incomplete paragraph coverage")
    if len(pages) != len(pages.page_source):
        raise ValueError("Missing measured page")
    for n, (span, text) in enumerate(_spans(pages.page_source, story), 1):
        page = pages[n-1]
        if (page["page"] != n or page["display_page"] != pages.display_pages[n-1]
                or any(page[k] != v for k, v in span.items())
                or "".join(by_page[n-1]) != text):
            raise ValueError(f"Page {n} failed round trip")
    return True


def paragraph_tsv(paragraphs):
    """Return reversible TSV in memory; the candidate builder owns disk writes."""
    def escape(text):
        value = json.dumps(text, ensure_ascii=False)[1:-1]
        return re.sub(r"[\x7f-\x9f\u2028\u2029]", lambda m: f"\\u{ord(m[0]):04x}", value)

    return "".join(f"{p['page']}\t{escape(p['raw_para'])}\n" for p in paragraphs)
