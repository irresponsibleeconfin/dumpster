#!/usr/bin/env python3
"""Move blocks of planned content between rows of an .xlsx workbook without
touching logged data, styles or anything else in the file.

Edits the XML inside the workbook directly, so formatting that other libraries
drop is preserved. All instructions come from a JSON file, never from this code.

Usage: xlsx_move_rows.py input.xlsx instructions.json output.xlsx

Instructions (every list is optional):
  {"Sheet name": {
     "copy":    [{"from": 10, "to": 24, "cols": ["D", "E"], "height_from": 11}],
     "set":     {"E5": "text", "F5": 12, "G5": {"formula": "SUM(A1:A3)"}, "H5": null},
     "heights": {"23": 63.75}}}
"copy" always reads the original row, so overlapping moves are safe.
"set" runs after "copy". null empties a cell and keeps its style.
"""
import json
import re
import sys
import zipfile
from xml.sax.saxutils import escape

CELL = re.compile(r'<c r="([A-Z]+)(\d+)"([^>]*?)(?:/>|>(.*?)</c>)', re.S)
ROW = re.compile(r'<row r="(\d+)"([^>]*)>(.*?)</row>', re.S)


def col_number(col):
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n


class SharedStrings:
    def __init__(self, xml):
        self.xml, self.added = xml, {}
        self.count = len(re.findall(r'<si>|<si/>', xml))

    def index(self, text):
        if text not in self.added:
            self.added[text] = self.count + len(self.added)
        return self.added[text]

    def render(self):
        extra = ''.join(f'<si><t xml:space="preserve">{escape(t)}</t></si>' for t in self.added)
        xml = self.xml.replace('</sst>', extra + '</sst>')
        xml = re.sub(r'(<sst[^>]*?) count="\d+"', r'\1', xml, count=1)
        return re.sub(r'(<sst[^>]*?) uniqueCount="\d+"', r'\1', xml, count=1)


def style_of(attrs):
    m = re.search(r' s="\d+"', attrs)
    return m.group(0) if m else ''


def make_cell(ref, style, value, strings):
    if value is None:
        return f'<c r="{ref}"{style}/>'
    if isinstance(value, dict):
        return f'<c r="{ref}"{style}><f>{escape(value["formula"])}</f></c>'
    if isinstance(value, bool):
        return f'<c r="{ref}"{style} t="b"><v>{int(value)}</v></c>'
    if isinstance(value, (int, float)):
        return f'<c r="{ref}"{style}><v>{value}</v></c>'
    return f'<c r="{ref}"{style} t="s"><v>{strings.index(value)}</v></c>'


def edit_sheet(xml, spec, strings):
    attrs, cells = {}, {}
    for num, a, body in ROW.findall(xml):
        attrs[int(num)] = a
        cells[int(num)] = {c: (m, b) for c, _, m, b in CELL.findall(body)}
    old_attrs = dict(attrs)
    old_cells = {r: dict(c) for r, c in cells.items()}
    rendered = {}

    for job in spec.get('copy', []):
        src, dst = job['from'], job['to']
        for col in job['cols']:
            a, b = old_cells[src][col]
            if b and 't="shared"' in b:
                raise SystemExit(f'{col}{src} uses a shared formula; cannot copy it safely')
            rendered[(dst, col)] = f'<c r="{col}{dst}"{a}/>' if not b else f'<c r="{col}{dst}"{a}>{b}</c>'
        if 'height_from' in job:
            size = ''.join(re.findall(r' (?:ht|customHeight)="[^"]*"', old_attrs[job['height_from']]))
            attrs[dst] = re.sub(r' (?:ht|customHeight)="[^"]*"', '', attrs[dst]) + size

    for ref, value in spec.get('set', {}).items():
        col, row = re.match(r'([A-Z]+)(\d+)$', ref).groups()
        row = int(row)
        base = rendered.get((row, col))
        a = CELL.match(base).group(3) if base else cells[row].get(col, ('', ''))[0]
        rendered[(row, col)] = make_cell(ref, style_of(a), value, strings)

    for row, height in spec.get('heights', {}).items():
        row = int(row)
        attrs[row] = re.sub(r' (?:ht|customHeight)="[^"]*"', '', attrs[row]) + f' ht="{height}" customHeight="1"'

    touched = {r for r, _ in rendered} | {r for r in attrs if attrs[r] != old_attrs[r]}

    def rebuild(m):
        row = int(m.group(1))
        if row not in touched:
            return m.group(0)
        out = {}
        for c in CELL.finditer(m.group(3)):
            out[c.group(1)] = c.group(0)
        for (r, col), cell in rendered.items():
            if r == row:
                out[col] = cell
        body = ''.join(out[c] for c in sorted(out, key=col_number))
        return f'<row r="{row}"{attrs[row]}>{body}</row>'

    return ROW.sub(rebuild, xml)


def main(src, spec_path, dst):
    spec = json.load(open(spec_path, encoding='utf-8'))
    with zipfile.ZipFile(src) as z:
        infos = z.infolist()
        data = {i.filename: z.read(i.filename) for i in infos}
    text = lambda name: data[name].decode('utf-8')
    rels = {}
    for tag in re.findall(r'<Relationship [^>]*>', text('xl/_rels/workbook.xml.rels')):
        rels[re.search(r'Id="([^"]+)"', tag).group(1)] = re.search(r'Target="([^"]+)"', tag).group(1)
    paths = {}
    for tag in re.findall(r'<sheet [^>]*>', text('xl/workbook.xml')):
        target = rels[re.search(r'r:id="([^"]+)"', tag).group(1)]
        paths[re.search(r'name="([^"]+)"', tag).group(1)] = 'xl/' + target.replace('/xl/', '')

    strings = SharedStrings(text('xl/sharedStrings.xml'))
    for sheet, job in spec.items():
        data[paths[sheet]] = edit_sheet(text(paths[sheet]), job, strings).encode('utf-8')
    data['xl/sharedStrings.xml'] = strings.render().encode('utf-8')

    # The saved calculation order is now out of date: Excel rebuilds it on opening.
    if data.pop('xl/calcChain.xml', None) is not None:
        data['[Content_Types].xml'] = re.sub(r'<Override [^>]*calcChain[^>]*/>', '', text('[Content_Types].xml')).encode()
        data['xl/_rels/workbook.xml.rels'] = re.sub(r'<Relationship [^>]*calcChain[^>]*/>', '', text('xl/_rels/workbook.xml.rels')).encode()
    wb = text('xl/workbook.xml')
    if 'fullCalcOnLoad' not in wb:
        wb = re.sub(r'<calcPr ', '<calcPr fullCalcOnLoad="1" ', wb)
    data['xl/workbook.xml'] = wb.encode('utf-8')

    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for i in infos:
            if i.filename in data:
                z.writestr(i.filename, data[i.filename])


if __name__ == '__main__':
    main(*sys.argv[1:4])
