"""Đọc và ghi file Excel (.xlsx) tối giản, chỉ dùng thư viện chuẩn của Python.

ghi(path, [(ten_sheet, [hang, ...]), ...])  hàng đầu là tiêu đề; ô nhận str, int, float, date, None
doc(path) -> [[giá trị, ...], ...]            sheet đầu tiên; số giữ nguyên kiểu số
"""
import datetime as dt, re, zipfile
from xml.sax.saxutils import escape

_EPOCH = dt.date(1899, 12, 30)


def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref, v, header):
    if v is None or v == "":
        return ""
    if isinstance(v, dt.datetime):
        v = v.date()
    if isinstance(v, dt.date):
        return f'<c r="{ref}" s="3"><v>{(v - _EPOCH).days}</v></c>'
    if isinstance(v, bool):
        v = "Có" if v else "Không"
    if isinstance(v, (int, float)):
        style = 2 if isinstance(v, int) or float(v).is_integer() else 4
        return f'<c r="{ref}" s="{style}"><v>{v}</v></c>'
    s = escape(str(v)).replace("\n", "&#10;")
    bold = ' s="1"' if header else ""
    return f'<c r="{ref}" t="inlineStr"{bold}><is><t xml:space="preserve">{s}</t></is></c>'


def _sheet(rows):
    widths = {}
    for r in rows:
        for i, v in enumerate(r):
            n = 12 if isinstance(v, (dt.date, int, float)) else len(str(v or ""))
            widths[i] = min(max(widths.get(i, 8), n + 2), 60)
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in sorted(widths.items()))
    body = []
    for ri, r in enumerate(rows):
        cells = "".join(_cell(f"{_col(ci)}{ri + 1}", v, ri == 0) for ci, v in enumerate(r))
        body.append(f'<row r="{ri + 1}">{cells}</row>')
    pane = ('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
            'state="frozen"/></sheetView></sheetViews>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'{pane}{"<cols>" + cols + "</cols>" if cols else ""}<sheetData>{"".join(body)}</sheetData></worksheet>')


_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
           '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
           '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
           '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
           '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
           '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
           '<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
           '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
           '<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
           '</styleSheet>')


def _safe_name(name, used):
    n = re.sub(r"[\[\]:*?/\\]", " ", name)[:31] or "Sheet"
    base, k = n, 2
    while n in used:
        n = f"{base[:28]} {k}"
        k += 1
    used.add(n)
    return n


def ghi(path, sheets):
    used = set()
    names = [_safe_name(n, used) for n, _ in sheets]
    ct = "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                 'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                 for i in range(len(sheets)))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   f'{ct}</Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                   'officeDocument" Target="xl/workbook.xml"/></Relationships>')
        sh = "".join(f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names))
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                   f'<sheets>{sh}</sheets></workbook>')
        rels = "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                       f'relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(sheets)))
        rels += (f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/'
                 '2006/relationships/styles" Target="styles.xml"/>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        z.writestr("xl/styles.xml", _STYLES)
        for i, (_, rows) in enumerate(sheets):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", _sheet(rows))


# ---------- đọc ----------
def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _ref_col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def doc(path):
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
                shared.append("".join(t.text or "" for t in si.iter() if _local(t.tag) == "t"))
        # sheet đầu tiên theo workbook.xml
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        first = next(e for e in wb.iter() if _local(e.tag) == "sheet")
        rid = next(v for k, v in first.attrib.items() if _local(k) == "id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(e.get("Target") for e in rels if e.get("Id") == rid)
        target = target.lstrip("/")
        target = target if target.startswith("xl/") else "xl/" + target
        root = ET.fromstring(z.read(target))
    rows = []
    for row in (e for e in root.iter() if _local(e.tag) == "row"):
        out = []
        for c in row:
            if _local(c.tag) != "c":
                continue
            idx = _ref_col(c.get("r")) if c.get("r") else len(out)
            t = c.get("t")
            v = None
            for ch in c:
                if _local(ch.tag) == "v":
                    v = ch.text
                elif _local(ch.tag) == "is":
                    v = "".join(x.text or "" for x in ch.iter() if _local(x.tag) == "t")
            if v is not None and t == "s":
                v = shared[int(v)]
            elif v is not None and t not in ("inlineStr", "str", "s", "b"):
                f = float(v)
                v = int(f) if f.is_integer() else f
            while len(out) < idx:
                out.append(None)
            out.append(v)
        rows.append(out)
    return rows


def serial_to_date(x):
    return _EPOCH + dt.timedelta(days=int(x))
