#!/usr/bin/env python3
"""Recalculate a workbook with LibreOffice and write the results back as the
stored values, leaving formulas and formatting untouched. Previews and phone
apps show stored values, so they stay correct before Excel reopens the file.

Usage: xlsx_refresh_values.py input.xlsx output.xlsx   (needs LibreOffice, openpyxl)
"""
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

import openpyxl

CELL = re.compile(r'<c r="([A-Z]+\d+)"([^>]*)>(<f[^>]*/>|<f.*?</f>)(.*?)</c>', re.S)


def sheet_paths(z):
    rels = {re.search(r'Id="([^"]+)"', t).group(1): re.search(r'Target="([^"]+)"', t).group(1)
            for t in re.findall(r'<Relationship [^>]*>', z.read('xl/_rels/workbook.xml.rels').decode())}
    return {re.search(r'name="([^"]+)"', t).group(1): 'xl/' + rels[re.search(r'r:id="([^"]+)"', t).group(1)]
            for t in re.findall(r'<sheet [^>]*>', z.read('xl/workbook.xml').decode())}


def rewrite(src, dst, change):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as b:
        names = {v: k for k, v in sheet_paths(a).items()}
        for i in a.infolist():
            raw = a.read(i.filename)
            if i.filename in names:
                raw = CELL.sub(lambda m: change(names[i.filename], m), raw.decode('utf-8')).encode('utf-8')
            b.writestr(i.filename, raw)


def main(src, dst):
    with tempfile.TemporaryDirectory() as tmp:
        bare = os.path.join(tmp, 'bare.xlsx')
        rewrite(src, bare, lambda _, m: '<c r="%s"%s>%s</c>' % (m[1], re.sub(r' t="[a-z]+"', '', m[2]), m[3]))
        out = os.path.join(tmp, 'out')
        subprocess.run(['soffice', '--headless', '--convert-to', 'xlsx', '--outdir', out, bare],
                       check=True, capture_output=True, timeout=170)
        values = openpyxl.load_workbook(os.path.join(out, 'bare.xlsx'), data_only=True)

    def store(sheet, m):
        v = values[sheet][m[1]].value
        attrs = re.sub(r' t="[a-z]+"', '', m[2])
        if v is None or isinstance(v, str):
            kind = ' t="e"' if v and v.startswith('#') else ' t="str"'
            return f'<c r="{m[1]}"{attrs}{kind}>{m[3]}<v>{escape(v or "")}</v></c>'
        if isinstance(v, bool):
            return f'<c r="{m[1]}"{attrs} t="b">{m[3]}<v>{int(v)}</v></c>'
        return f'<c r="{m[1]}"{attrs}>{m[3]}<v>{v!r}</v></c>'

    rewrite(src, dst, store)


if __name__ == '__main__':
    main(*sys.argv[1:3])
