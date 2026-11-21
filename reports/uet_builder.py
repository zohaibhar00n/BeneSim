# Copied unchanged from kit_assets/uet_builder.py (BeneSim Prompt 12); do not change its logic.
#!/usr/bin/env python3
"""Build a UET Mining Engineering course-project / CEP report (.docx) from a JSON spec.

Usage:  python3 build_report.py spec.json [-o report.docx] [--no-pagination]

Needs only the Python standard library. Optional helpers, used when present:
  pandoc   -> LaTeX equations become real Word equations (else plain linear text)
  soffice + pdftotext -> real page numbers are pre-filled in the TOC / lists
  Pillow   -> image sizes for any format (PNG/JPEG sizes are read without it)
"""
import argparse, json, os, re, shutil, struct, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape

EMU = 914400  # per inch
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
      'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
      'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
      'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
      'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" '
      'xmlns:w10="urn:schemas-microsoft-com:office:word"')
DEFAULT_COVER = {
    "university": "University of Engineering & Technology,",
    "department": "Department of Mining Engineering.",
    "project_type": "Course Project",
    "category": "COMPLEX ENGINEERING PROBLEM",
}

# ----------------------------------------------------------------- XML helpers
def esc(s):
    return escape(str(s), {'"': '&quot;'})

def rpr(b=False, i=False, u=False, sz=None, color=None, va=None, font=None):
    x = ''
    if font: x += f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>'
    if b: x += '<w:b/><w:bCs/>'
    if i: x += '<w:i/><w:iCs/>'
    if color: x += f'<w:color w:val="{color}"/>'
    if sz: x += f'<w:sz w:val="{int(sz * 2)}"/><w:szCs w:val="{int(sz * 2)}"/>'
    if u: x += '<w:u w:val="single"/>'
    if va: x += f'<w:vertAlign w:val="{va}"/>'
    return f'<w:rPr>{x}</w:rPr>' if x else ''

def run(text, **fmt):
    out, parts = '', str(text).split('\n')
    for k, part in enumerate(parts):
        segs = part.split('\t')
        for j, seg in enumerate(segs):
            if seg: out += f'<w:r>{rpr(**fmt)}<w:t xml:space="preserve">{esc(seg)}</w:t></w:r>'
            if j < len(segs) - 1: out += f'<w:r>{rpr(**fmt)}<w:tab/></w:r>'
        if k < len(parts) - 1: out += f'<w:r>{rpr(**fmt)}<w:br/></w:r>'
    return out

INLINE = re.compile(r'(\*\*.+?\*\*|\*[^*\s][^*]*?\*|\^\{[^}]*\}|_\{[^}]*\})')

def rich(text, **base):
    """Inline markup: **bold**, *italic*, ^{superscript}, _{subscript}."""
    out = ''
    for tok in INLINE.split(str(text)):
        if not tok: continue
        f = dict(base)
        if tok.startswith('**') and tok.endswith('**') and len(tok) > 4: f['b'] = True; tok = tok[2:-2]
        elif tok.startswith('*') and tok.endswith('*') and len(tok) > 2: f['i'] = True; tok = tok[1:-1]
        elif tok.startswith('^{'): f['va'] = 'superscript'; tok = tok[2:-1]
        elif tok.startswith('_{'): f['va'] = 'subscript'; tok = tok[2:-1]
        out += run(tok, **f)
    return out

def para(content='', style=None, jc=None, before=None, after=None, line=None, keep_next=False,
         page_break=False, num=None, tabs=None, ind=None, mark_rpr='', sect=''):
    p = ''
    if style: p += f'<w:pStyle w:val="{style}"/>'
    if keep_next: p += '<w:keepNext/>'
    if page_break: p += '<w:pageBreakBefore/>'
    if num: p += f'<w:numPr><w:ilvl w:val="{num[1]}"/><w:numId w:val="{num[0]}"/></w:numPr>'
    if tabs: p += '<w:tabs>' + ''.join(f'<w:tab w:val="{v}" w:pos="{pos}"/>' for v, pos in tabs) + '</w:tabs>'
    if before is not None or after is not None or line is not None:
        a = ''
        if before is not None: a += f' w:before="{before}"'
        if after is not None: a += f' w:after="{after}"'
        if line is not None: a += f' w:line="{line}" w:lineRule="auto"'
        p += f'<w:spacing{a}/>'
    if ind: p += '<w:ind ' + ' '.join(f'w:{k}="{v}"' for k, v in ind.items()) + '/>'
    if jc: p += f'<w:jc w:val="{jc}"/>'
    if mark_rpr: p += mark_rpr
    p += sect
    return f'<w:p><w:pPr>{p}</w:pPr>{content}</w:p>'

def fld(instr, cached, **fmt):
    r = rpr(**fmt)
    return (f'<w:r>{r}<w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r>{r}<w:instrText xml:space="preserve"> {esc(instr)} </w:instrText></w:r>'
            f'<w:r>{r}<w:fldChar w:fldCharType="separate"/></w:r>'
            f'<w:r>{r}<w:t>{esc(cached)}</w:t></w:r>'
            f'<w:r>{r}<w:fldChar w:fldCharType="end"/></w:r>')

# ----------------------------------------------------------------- images
def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im: return im.size
    except Exception:
        pass
    with open(path, 'rb') as f: data = f.read(65536)
    if data[:8] == b'\x89PNG\r\n\x1a\n': return struct.unpack('>II', data[16:24])
    i = 2
    while i < len(data) - 9:  # JPEG SOF scan
        if data[i] != 0xFF: i += 1; continue
        marker, seg = data[i + 1], struct.unpack('>H', data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2): h, w = struct.unpack('>HH', data[i + 5:i + 9]); return w, h
        i += 2 + seg
    raise ValueError(f'cannot read image size: {path}')

def logos_from_docx(path, out_dir):
    """Pull the two cover logos out of an earlier report: the first two pictures, ordered left->right."""
    with zipfile.ZipFile(path) as z:
        doc = z.read('word/document.xml').decode('utf8')
        rels = dict(re.findall(r'Id="(\w+)"[^>]*?Target="(media/[^"]+)"',
                               z.read('word/_rels/document.xml.rels').decode('utf8')))
        rels.update({k: v for v, k in re.findall(r'Target="(media/[^"]+)"[^>]*?Id="(\w+)"',
                                                    z.read('word/_rels/document.xml.rels').decode('utf8'))})
        found = []
        for m in re.finditer(r'<wp:(anchor|inline)\b.*?</wp:\1>', doc, re.S):
            blk = m.group(0); rid = re.search(r'r:embed="(\w+)"', blk)
            if not rid or rid.group(1) not in rels: continue
            x = 0
            h = re.search(r'<wp:positionH relativeFrom="(\w+)"><wp:posOffset>(-?\d+)<', blk)
            if h: x = int(h.group(2)) + (0 if h.group(1) == 'page' else EMU)
            found.append((x, rels[rid.group(1)]))
            if len(found) == 2: break
        out = []
        for k, (x, target) in enumerate(sorted(found)):
            dst = os.path.join(out_dir, f'logo{k}{os.path.splitext(target)[1]}')
            with open(dst, 'wb') as f: f.write(z.read('word/' + target))
            out.append(dst)
        return out

# ----------------------------------------------------------------- equations
def latex_to_omml(latex_list):
    """Convert LaTeX strings to <m:oMath> XML via pandoc. Falls back to linear text."""
    linear = lambda s: f'<m:oMath><m:r><m:t xml:space="preserve">{esc(s)}</m:t></m:r></m:oMath>'
    if not latex_list: return []
    if not shutil.which('pandoc'):
        print('WARN: pandoc not found - equations inserted as linear text', file=sys.stderr)
        return [linear(s) for s in latex_list]
    tmp = tempfile.mkdtemp()
    try:
        md = '\n\n'.join(f'$${s}$$' for s in latex_list)
        open(os.path.join(tmp, 'e.md'), 'w').write(md)
        subprocess.run(['pandoc', os.path.join(tmp, 'e.md'), '-o', os.path.join(tmp, 'e.docx')],
                       check=True, capture_output=True)
        with zipfile.ZipFile(os.path.join(tmp, 'e.docx')) as z: d = z.read('word/document.xml').decode('utf8')
        maths = re.findall(r'<m:oMathPara>.*?(<m:oMath>.*?</m:oMath>).*?</m:oMathPara>', d, re.S)
        if len(maths) != len(latex_list): raise RuntimeError('equation count mismatch')
        order = ['begChr', 'sepChr', 'endChr', 'grow', 'shp', 'ctrlPr']
        def fix(m):
            parts = re.findall(r'(<m:(\w+)\b[^>]*?/>|<m:(\w+)\b[^>]*>.*?</m:\3>)', m.group(1))
            parts.sort(key=lambda t: order.index(t[1] or t[2]) if (t[1] or t[2]) in order else 99)
            return '<m:dPr>' + ''.join(t[0] for t in parts) + '</m:dPr>'
        return [re.sub(r'<m:dPr>(.*?)</m:dPr>', fix, x, flags=re.S) for x in maths]
    except Exception as e:
        print(f'WARN: equation conversion failed ({e}) - using linear text', file=sys.stderr)
        return [linear(s) for s in latex_list]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

# ----------------------------------------------------------------- builder
class Report:
    def __init__(self, spec, base_dir, omml, pages=None, tokens=False):
        self.s, self.base, self.omml, self.pages, self.tokens = spec, base_dir, omml, pages or {}, tokens
        self.media, self.rels, self.nums = [], [], []   # nums: (numId, abstractId)
        self.bm = 0; self.docpr = 100; self.eq_i = 0
        self.h = [0, 0, 0]; self.fig = 0; self.tab = 0; self.eqn = 0
        self.toc, self.lof, self.lot = [], [], []

    # -- relationships / numbering
    def add_media(self, path):
        ext = os.path.splitext(path)[1].lower().lstrip('.').replace('jpeg', 'jpg')
        name = f'image{len(self.media) + 1}.{ext}'
        rid = f'rIdImg{len(self.media) + 1}'
        self.media.append((path, name)); self.rels.append((rid, 'image', f'media/{name}'))
        return rid

    def new_num(self, abstract):
        nid = 10 + len(self.nums); self.nums.append((nid, abstract)); return nid

    def bookmark(self, inner):
        self.bm += 1; name = f'_Toc{100000 + self.bm}'
        tok = (f'<w:r><w:rPr><w:color w:val="FFFFFF"/><w:sz w:val="2"/></w:rPr><w:t>QQT{self.bm}QQ</w:t></w:r>'
               if self.tokens else '')
        return name, f'<w:bookmarkStart w:id="{self.bm}" w:name="{name}"/>{tok}{inner}<w:bookmarkEnd w:id="{self.bm}"/>'

    def page_of(self, name):
        return str(self.pages.get(name, '00'))

    # -- drawings
    def picture(self, rid, cx, cy, anchor=None):
        self.docpr += 1; i = self.docpr
        graphic = (f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                   f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{i}" name="Picture {i}"/><pic:cNvPicPr/></pic:nvPicPr>'
                   f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                   f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                   f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>')
        lock = '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        if anchor is None:
            return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                    f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{i}" name="Picture {i}"/>{lock}{graphic}'
                    f'</wp:inline></w:drawing></w:r>')
        x, y = anchor
        return (f'<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" '
                f'relativeHeight="{251660000 + i}" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
                f'<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>{x}</wp:posOffset></wp:positionH>'
                f'<wp:positionV relativeFrom="page"><wp:posOffset>{y}</wp:posOffset></wp:positionV>'
                f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapSquare wrapText="bothSides"/>'
                f'<wp:docPr id="{i}" name="Logo {i}"/>{lock}{graphic}</wp:anchor></w:drawing></w:r>')

    def fit(self, path, box_w, box_h):
        w, h = image_size(path); k = min(box_w / w, box_h / h)
        return int(w * k * EMU), int(h * k * EMU)

    def path(self, p):
        return p if os.path.isabs(p) else os.path.join(self.base, p)

    # -- cover page (section 1)
    def cover(self):
        c = dict(DEFAULT_COVER); c.update(self.s.get('cover', {}))
        logos = ''
        lp, rp = c.get('logo_left'), c.get('logo_right')
        if c.get('logos_from_docx') and not (lp and rp):
            got = logos_from_docx(self.path(c['logos_from_docx']), tempfile.mkdtemp())
            if len(got) == 2: lp, rp = got
        for side, p in (('L', lp), ('R', rp)):
            if not p: continue
            p = self.path(p)
            if not os.path.exists(p): print(f'WARN: logo not found: {p}', file=sys.stderr); continue
            if side == 'L':
                cx, cy = self.fit(p, 1.25, 1.25); pos = (int(0.497 * EMU), int(0.74 * EMU))
            else:
                cx, cy = self.fit(p, 1.30, 1.47); pos = (int(7.917 * EMU) - cx, int(0.785 * EMU))
            logos += self.picture(self.add_media(p), cx, cy, anchor=pos)
        if not logos: print('WARN: cover built without logos', file=sys.stderr)
        x = para(logos, jc='center', before=0, after=160, mark_rpr=rpr(sz=18))
        x += para(run(c['university'] + '\n' + c['department'].rstrip('.'), sz=18, u=True)
                  + (run('.', sz=18) if c['department'].endswith('.') else ''), jc='center', before=0)
        x += para('', jc='center', before=240, after=160)
        x += para(run(c['project_type'], sz=20, b=True, u=True), jc='center', before=240)
        course = '\n'.join(v for v in (c.get('course_name'), c.get('course_code')) if v)
        if course: x += para(run(course, sz=18, u=True), jc='center', before=240, line=360)
        x += para(run(c['category'], sz=16, b=True, u=True, color='404040'), jc='center', before=240, line=360)
        if c.get('title'): x += para(run(c['title'], sz=16, b=True), jc='center', before=120, line=360)
        x += para('', before=0, after=240, line=360, mark_rpr=rpr(sz=18))
        to = c.get('submitted_to', []); to = [to] if isinstance(to, str) else to
        by = [(' | '.join(s) if isinstance(s, list) else s) for s in c.get('submitted_by', [])]
        gap = 240 if len(by) + len(to) <= 4 else (160 if len(by) + len(to) <= 6 else 60)
        x += para(run('Submitted To', sz=16, b=True, u=True) + run(':', sz=16, b=True), jc='center', before=gap, after=gap)
        for t in to: x += para(run(t, sz=16), jc='center', before=gap, after=gap if t is to[-1] else 0)
        x += para(run('Submitted By', sz=16, b=True, u=True) + run(':', sz=16, b=True), jc='center', before=gap)
        for b in by: x += para(run(b, sz=16), jc='center', before=gap)
        if gap == 240: x += para('', before=240, mark_rpr=rpr(sz=18))
        sect = self.sect(first=True)
        if c.get('date'):
            x += para(run('Submission Date', sz=16, b=True, u=True) + run(':', sz=16, b=True), jc='center', before=gap)
            x += para(run(c['date'], sz=16), jc='center', before=gap, sect=sect)
        else:
            x += para('', sect=sect)
        return x

    def sect(self, first=False):
        # cover: thin line outside / thick inside; body pages: the mirror image (as in the source report)
        a, b = ('thinThickSmallGap', 'thickThinSmallGap') if first else ('thickThinSmallGap', 'thinThickSmallGap')
        bd = ''.join(f'<w:{s} w:val="{v}" w:sz="24" w:space="24" w:color="auto"/>'
                     for s, v in (('top', a), ('left', a), ('bottom', b), ('right', b)))
        refs = ('<w:footerReference w:type="default" r:id="rIdFtrDefault"/>'
                + ('<w:footerReference w:type="first" r:id="rIdFtrFirst"/>' if first else ''))
        return (f'<w:sectPr>{refs}<w:type w:val="nextPage"/><w:pgSz w:w="12240" w:h="15840"/>'
                f'<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
                f'<w:pgBorders w:offsetFrom="page">{bd}</w:pgBorders><w:cols w:space="720"/>'
                + ('<w:titlePg/>' if first else '') + '<w:docGrid w:linePitch="360"/></w:sectPr>')

    # -- front matter
    def front(self, title, paras, page_break=True):
        x = para(run(title), style='FrontHeading', page_break=page_break)
        for t in paras: x += para(rich(t))
        return x

    def toc_block(self, title, entries, kind, page_break=True, before=None):
        x = para(run(title), style='FrontHeading', page_break=page_break, before=before)
        instr = {'toc': 'TOC \\o "1-3" \\h \\z \\u', 'fig': 'TOC \\h \\z \\c "Figure"', 'tab': 'TOC \\h \\z \\c "Table"'}[kind]
        begin = (f'<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
                 f'<w:r><w:instrText xml:space="preserve"> {esc(instr)} </w:instrText></w:r>'
                 f'<w:r><w:fldChar w:fldCharType="separate"/></w:r>')
        end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        if not entries:
            return x + para(begin + run('Right-click and choose Update Field.') + end, style='TOC1')
        for k, (style, label, text, bm) in enumerate(entries):
            body = (run(label) + '<w:r><w:tab/></w:r>' if label else '') + rich(text)
            body += '<w:r><w:tab/></w:r>' + fld(f'PAGEREF {bm} \\h', self.page_of(bm))
            link = f'<w:hyperlink w:anchor="{bm}" w:history="1">{body}</w:hyperlink>'
            x += para((begin if k == 0 else '') + link + (end if k == len(entries) - 1 else ''), style=style)
        return x

    # -- body blocks
    def heading(self, lvl, text, numbered=True):
        if numbered:
            self.h[lvl - 1] += 1
            for j in range(lvl, 3): self.h[j] = 0
            label = f'{self.h[0]})' if lvl == 1 else '.'.join(str(n) for n in self.h[:lvl])
        else:
            label = ''
        name, inner = self.bookmark(rich(text))
        self.toc.append((f'TOC{lvl}', label, text, name))
        return para(inner, style=f'Heading{lvl}', num=None if numbered else (0, 0),
                    page_break=getattr(self, '_first_h1', False) and lvl == 1)

    def caption(self, kind, text, keep_next=False):
        if kind == 'Figure': self.fig += 1; n = self.fig
        else: self.tab += 1; n = self.tab
        inner = run(f'{kind} ', b=True) + fld(f'SEQ {kind} \\* ARABIC', n, b=True) + run(':', b=True) + run(' ') + rich(text)
        name, inner = self.bookmark(inner)
        (self.lof if kind == 'Figure' else self.lot).append(('TableofFigures', '', f'{kind} {n}: {text}', name))
        if kind == 'Table': return para(inner, style='Caption', keep_next=True, before=240, after=120)
        return para(inner, style='Caption')

    def list_block(self, items, abstract, num_id=None, lvl=0):
        nid = num_id or (self.new_num(abstract) if abstract != 1 else 2)
        x = ''
        for it in items:
            text, sub = (it, None) if isinstance(it, str) else (it.get('text', ''), it.get('sub'))
            x += para(rich(text), num=(nid, lvl))
            if sub: x += self.list_block(sub, abstract, nid, min(lvl + 1, 2))
        return x

    def equation(self, latex, numbered):
        m = self.omml[self.eq_i]; self.eq_i += 1
        if not numbered:
            return para(f'<m:oMathPara><m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr>{m}</m:oMathPara>')
        self.eqn += 1
        return para('<w:r><w:tab/></w:r>' + m + '<w:r><w:tab/></w:r>' + run(f'({self.eqn})'),
                    tabs=[('center', 4680), ('right', 9360)], jc='left')

    def figure(self, blk):
        p = self.path(blk['figure'])
        if not os.path.exists(p):
            print(f'WARN: figure not found: {p}', file=sys.stderr)
            pic = run(f'[Missing figure: {blk["figure"]}]', color='C00000')
        else:
            w = float(blk.get('width', 5.5)); iw, ih = image_size(p)
            h = w * ih / iw
            if h > 7.0: w, h = w * 7.0 / h, 7.0
            pic = self.picture(self.add_media(p), int(w * EMU), int(h * EMU))
        x = para(pic, jc='center', keep_next=True, before=240, after=0, line=240)
        return x + self.caption('Figure', blk.get('caption', ''))

    def table(self, blk):
        rows = blk['table']; ncol = max(len(r) for r in rows); header = blk.get('header', True)
        widths = blk.get('widths') or [6.5 / ncol] * ncol
        tw = [int(w * 1440) for w in widths]
        x = self.caption('Table', blk.get('caption', ''), keep_next=True) if blk.get('caption') else ''
        t = ('<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="%d" w:type="dxa"/><w:jc w:val="center"/>'
             '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
             '</w:tblPr><w:tblGrid>' % sum(tw)) + ''.join(f'<w:gridCol w:w="{w}"/>' for w in tw) + '</w:tblGrid>'
        num_re = re.compile(r'^[\s\-+±~≈<>]*[\d.,]+\s*[%\w/°³²⁻⁰¹²³⁴⁵⁶⁷⁸⁹]*\s*$')
        for ri, r in enumerate(rows):
            r = list(r) + [''] * (ncol - len(r)); hdr = header and ri == 0
            t += '<w:tr><w:trPr><w:cantSplit/>' + ('<w:tblHeader/>' if hdr else '') + '</w:trPr>'
            for ci, cell in enumerate(r):
                shd = '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>' if hdr else ''
                jc = 'center' if hdr or num_re.match(str(cell) or 'x') else 'left'
                t += (f'<w:tc><w:tcPr><w:tcW w:w="{tw[ci]}" w:type="dxa"/>{shd}<w:vAlign w:val="center"/></w:tcPr>'
                      + para(rich(cell, sz=11, b=hdr), jc=jc, before=40, after=40, line=240, keep_next=ri < len(rows) - 1 and len(rows) <= 15)
                      + '</w:tc>')
            t += '</w:tr>'
        return x + t + '</w:tbl>' + para('', before=0, after=0, line=240, mark_rpr=rpr(sz=6))

    def references(self, items):
        nid = self.new_num(3)
        return ''.join(para(rich(t), num=(nid, 0), jc='left', before=60, after=60) for t in items)

    def body(self):
        x = ''; first = True; eq_default = bool(self.s.get('equation_numbers', False))
        for blk in self.s.get('body', []):
            num = not blk.get('unnumbered', False)
            if 'h1' in blk:
                self._first_h1 = first; x += self.heading(1, blk['h1'], num); self._first_h1 = False; first = False
            elif 'h2' in blk: x += self.heading(2, blk['h2'], num)
            elif 'h3' in blk: x += self.heading(3, blk['h3'], num)
            elif 'equation' in blk: x += self.equation(blk['equation'], blk.get('number', eq_default))
            elif 'figure' in blk: x += self.figure(blk)
            elif 'table' in blk: x += self.table(blk)
            elif 'p' in blk: x += para(rich(blk['p']), jc=blk.get('align'))
            elif 'bullets' in blk: x += self.list_block(blk['bullets'], 1)
            elif 'numbered' in blk: x += self.list_block(blk['numbered'], 2)
            elif 'references' in blk: x += self.references(blk['references'])
            elif blk.get('page_break'): x += para('<w:r><w:br w:type="page"/></w:r>', before=0, after=0)
            else: print(f'WARN: unknown block skipped: {list(blk)}', file=sys.stderr)
        return x

    def document(self):
        cover = self.cover()
        body = self.body()                       # fills toc / lof / lot entries
        fm = ''
        if self.s.get('acknowledgement'): fm += self.front('Acknowledgement:', self.s['acknowledgement'])
        if self.s.get('abstract'): fm += self.front('Abstract:', self.s['abstract'])
        if self.s.get('toc', True): fm += self.toc_block('Table of Contents:', self.toc, 'toc')
        want = lambda k, lst: self.s.get(k, 'auto') is True or (self.s.get(k, 'auto') == 'auto' and lst)
        lof_on = want('list_of_figures', self.lof)
        if lof_on: fm += self.toc_block('List of Figures:', self.lof, 'fig')
        if want('list_of_tables', self.lot):
            fm += self.toc_block('List of Tables:', self.lot, 'tab', page_break=not lof_on, before=480 if lof_on else None)
        return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {NS}><w:body>'
                f'{cover}{fm}{body}{self.sect()}</w:body></w:document>')

    # -- package parts
    def numbering(self):
        def lvl(i, fmt, text, left, hang, style=None, font=None, sz=None, b=False):
            r = ''
            if font: r += f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:hint="default"/>'
            if b: r += '<w:b/><w:bCs/>'
            if sz: r += f'<w:sz w:val="{sz}"/>'
            return (f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
                    + (f'<w:pStyle w:val="{style}"/>' if style else '')
                    + f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/>'
                    f'<w:pPr><w:ind w:left="{left}" w:hanging="{hang}"/></w:pPr>' + (f'<w:rPr>{r}</w:rPr>' if r else '') + '</w:lvl>')
        heads = (lvl(0, 'decimal', '%1)', 432, 432, 'Heading1', b=True) + lvl(1, 'decimal', '%1.%2', 576, 576, 'Heading2')
                 + lvl(2, 'decimal', '%1.%2.%3', 720, 720, 'Heading3'))
        bullets = (lvl(0, 'bullet', '\uf0b7', 720, 360, font='Symbol', sz=20) + lvl(1, 'bullet', 'o', 1440, 360, font='Courier New', sz=20)
                   + lvl(2, 'bullet', '\uf0a7', 2160, 360, font='Wingdings', sz=20))
        decimal = lvl(0, 'decimal', '%1.', 720, 360) + lvl(1, 'lowerLetter', '%2)', 1440, 360) + lvl(2, 'lowerRoman', '%3.', 2160, 360)
        refs = lvl(0, 'decimal', '[%1]', 567, 567)
        absx = ''.join(f'<w:abstractNum w:abstractNumId="{i}"><w:multiLevelType w:val="{"multilevel" if i == 0 else "hybridMultilevel"}"/>{body}</w:abstractNum>'
                       for i, body in enumerate((heads, bullets, decimal, refs)))
        nums = '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>'
        nums += ''.join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="{a}"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>'
                        for n, a in self.nums)
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:numbering {NS}>{absx}{nums}</w:numbering>'

    def footers(self):
        first = self.s.get('first_page_footer', 'Department of Mining Engineering')
        text = self.s.get('footer_text', 'Department of Mining Engineering, UET.')
        f1 = para(run(first, sz=14), style='Footer', jc='right')
        num_par = ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="right"/></w:pPr>'
                   + fld('PAGE \\* MERGEFORMAT', '2', sz=14, color='FFFFFF') + '</w:p>')
        box = ('<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
               '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="251659264" behindDoc="0" '
               'locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
               '<wp:positionH relativeFrom="rightMargin"><wp:posOffset>0</wp:posOffset></wp:positionH>'
               '<wp:positionV relativeFrom="bottomMargin"><wp:posOffset>102896</wp:posOffset></wp:positionV>'
               '<wp:extent cx="457200" cy="320040"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
               '<wp:docPr id="40" name="Page Number Box"/><wp:cNvGraphicFramePr/><a:graphic>'
               '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:cNvSpPr/>'
               '<wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="457200" cy="320040"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
               '<a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:ln><a:noFill/></a:ln></wps:spPr>'
               f'<wps:txbx><w:txbxContent>{num_par}</w:txbxContent></wps:txbx>'
               '<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="91440" tIns="45720" rIns="91440" bIns="45720" anchor="b" anchorCtr="0">'
               '<a:noAutofit/></wps:bodyPr></wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice>'
               '<mc:Fallback><w:pict><v:rect style="position:absolute;margin-left:0;margin-top:8.1pt;width:36pt;height:25.2pt;'
               'z-index:251659264;mso-position-horizontal-relative:right-margin-area;mso-position-vertical-relative:bottom-margin-area;'
               'v-text-anchor:bottom" fillcolor="black" stroked="f">'
               f'<v:textbox><w:txbxContent>{num_par}</w:txbxContent></v:textbox></v:rect></w:pict></mc:Fallback>'
               '</mc:AlternateContent></w:r>')
        rule = ('<w:p><w:pPr><w:pStyle w:val="Footer"/><w:pBdr><w:bottom w:val="single" w:sz="12" w:space="1" w:color="000000"/></w:pBdr>'
                '<w:rPr><w:sz w:val="4"/></w:rPr></w:pPr></w:p>')
        f2 = rule + para(box + run(text), style='Footer', jc='right', ind={'right': 360}, before=40)
        wrap = lambda b: f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:ftr {NS}>{b}</w:ftr>'
        return wrap(f1), wrap(f2)


STYLES = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:eastAsia="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="en-GB" w:eastAsia="en-US" w:bidi="ar-SA"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="240" w:after="160" w:line="259" w:lineRule="auto"/><w:jc w:val="both"/></w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:numPr><w:numId w:val="1"/></w:numPr><w:spacing w:before="240" w:after="0"/><w:jc w:val="left"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:bCs/><w:color w:val="000000"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:numPr><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr><w:spacing w:before="240" w:after="0"/><w:jc w:val="left"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:bCs/><w:color w:val="000000"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:numPr><w:ilvl w:val="2"/><w:numId w:val="1"/></w:numPr><w:spacing w:before="240" w:after="0"/><w:jc w:val="left"/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:bCs/><w:color w:val="000000"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="FrontHeading"><w:name w:val="Front Matter Heading"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="160"/><w:jc w:val="left"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="caption"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="120" w:after="240" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr><w:rPr><w:color w:val="000000"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:pPr><w:tabs><w:tab w:val="left" w:pos="440"/><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs><w:spacing w:before="80" w:after="40"/><w:ind w:left="440" w:right="567" w:hanging="440"/><w:jc w:val="left"/></w:pPr><w:rPr><w:b/><w:bCs/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC2"><w:name w:val="toc 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:pPr><w:tabs><w:tab w:val="left" w:pos="840"/><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs><w:spacing w:before="40" w:after="40"/><w:ind w:left="840" w:right="567" w:hanging="600"/><w:jc w:val="left"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC3"><w:name w:val="toc 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="39"/><w:pPr><w:tabs><w:tab w:val="left" w:pos="1260"/><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs><w:spacing w:before="40" w:after="40"/><w:ind w:left="1260" w:right="567" w:hanging="780"/><w:jc w:val="left"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="TableofFigures"><w:name w:val="table of figures"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="99"/><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9350"/></w:tabs><w:spacing w:before="60" w:after="60"/><w:ind w:right="567"/><w:jc w:val="left"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/><w:pPr><w:tabs><w:tab w:val="center" w:pos="4680"/><w:tab w:val="right" w:pos="9360"/></w:tabs><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/><w:pPr><w:tabs><w:tab w:val="center" w:pos="4680"/><w:tab w:val="right" w:pos="9360"/></w:tabs><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:style>
<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/></w:style>
<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:basedOn w:val="DefaultParagraphFont"/><w:rPr><w:color w:val="0563C1"/><w:u w:val="single"/></w:rPr></w:style>
<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:semiHidden/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:basedOn w:val="TableNormal"/><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders></w:tblPr></w:style>
<w:style w:type="numbering" w:default="1" w:styleId="NoList"><w:name w:val="No List"/><w:semiHidden/></w:style>
</w:styles>'''

SETTINGS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><w:zoom w:percent="100"/><w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/>%s<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat><m:mathPr><m:mathFont m:val="Cambria Math"/><m:brkBin m:val="before"/><m:brkBinSub m:val="--"/><m:smallFrac m:val="0"/><m:dispDef/><m:lMargin m:val="0"/><m:rMargin m:val="0"/><m:defJc m:val="centerGroup"/><m:wrapIndent m:val="1440"/><m:intLim m:val="subSup"/><m:naryLim m:val="undOvr"/></m:mathPr><w:themeFontLang w:val="en-GB"/></w:settings>'''


def write_docx(spec, base_dir, out, omml, pages=None, tokens=False):
    rep = Report(spec, base_dir, omml, pages, tokens)
    doc = rep.document(); ftr_first, ftr_default = rep.footers()
    rels = [('rIdStyles', 'styles', 'styles.xml'), ('rIdNum', 'numbering', 'numbering.xml'),
            ('rIdSettings', 'settings', 'settings.xml'), ('rIdFtrFirst', 'footer', 'footer1.xml'),
            ('rIdFtrDefault', 'footer', 'footer2.xml')] + rep.rels
    R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + ''.join(f'<Relationship Id="{i}" Type="{R}{t}" Target="{g}"/>' for i, t, g in rels) + '</Relationships>')
    WT = 'application/vnd.openxmlformats-officedocument.wordprocessingml.'
    ctypes = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
              '<Default Extension="jpg" ContentType="image/jpeg"/><Default Extension="gif" ContentType="image/gif"/>'
              f'<Override PartName="/word/document.xml" ContentType="{WT}document.main+xml"/>'
              f'<Override PartName="/word/styles.xml" ContentType="{WT}styles+xml"/>'
              f'<Override PartName="/word/numbering.xml" ContentType="{WT}numbering+xml"/>'
              f'<Override PartName="/word/settings.xml" ContentType="{WT}settings+xml"/>'
              f'<Override PartName="/word/footer1.xml" ContentType="{WT}footer+xml"/>'
              f'<Override PartName="/word/footer2.xml" ContentType="{WT}footer+xml"/>'
              '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
              '</Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 f'<Relationship Id="rId1" Type="{R}officeDocument" Target="word/document.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
    c = spec.get('cover', {})
    title = c.get('title') or ' '.join(v for v in (c.get('course_code'), c.get('course_name'), 'Report') if v)
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + esc(title) + '</dc:title></cp:coreProperties>')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ctypes); z.writestr('_rels/.rels', root_rels)
        z.writestr('docProps/core.xml', core); z.writestr('word/document.xml', doc)
        z.writestr('word/_rels/document.xml.rels', doc_rels); z.writestr('word/styles.xml', STYLES)
        z.writestr('word/numbering.xml', rep.numbering())
        z.writestr('word/settings.xml', SETTINGS % ('' if pages is None and tokens else '<w:updateFields w:val="true"/>'))
        z.writestr('word/footer1.xml', ftr_first); z.writestr('word/footer2.xml', ftr_default)
        for src, name in rep.media: z.write(src, f'word/media/{name}')
    return rep


def paginate(spec, base_dir, omml):
    """Lay out a token-marked copy with LibreOffice and read back the page of every heading/caption."""
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    if not (soffice and shutil.which('pdftotext')): return None
    tmp = tempfile.mkdtemp()
    try:
        probe = os.path.join(tmp, 'probe.docx')
        rep = write_docx(spec, base_dir, probe, omml, pages=None, tokens=True)
        subprocess.run([soffice, '--headless', '--convert-to', 'pdf', '--outdir', tmp, probe],
                       check=True, capture_output=True, timeout=240)
        text = subprocess.run(['pdftotext', '-layout', os.path.join(tmp, 'probe.pdf'), '-'],
                              check=True, capture_output=True, text=True).stdout
        pages = {}
        for m in re.finditer(r'QQT(\d+)QQ', text):
            pages[f'_Toc{100000 + int(m.group(1))}'] = text[:m.start()].count('\f') + 1
        return pages if len(pages) == rep.bm else None
    except Exception as e:
        print(f'WARN: pagination pass failed ({e})', file=sys.stderr); return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec'); ap.add_argument('-o', '--out')
    ap.add_argument('--no-pagination', action='store_true')
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding='utf8'))
    base = os.path.dirname(os.path.abspath(a.spec))
    out = a.out or spec.get('output') or 'report.docx'
    eqs = [b['equation'] for b in spec.get('body', []) if 'equation' in b]
    omml = latex_to_omml(eqs)
    pages = None if a.no_pagination else paginate(spec, base, omml)
    if pages is None: print('NOTE: TOC page numbers left as placeholders; Word fills them when it updates fields.', file=sys.stderr)
    rep = write_docx(spec, base, out, omml, pages=pages or {}, tokens=False)
    print(f'OK {out}: {len(rep.toc)} headings, {rep.fig} figures, {rep.tab} tables, {len(eqs)} equations, '
          f'page numbers {"filled" if pages else "placeholder"}')


if __name__ == '__main__':
    main()
