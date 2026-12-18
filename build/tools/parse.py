"""Parse the manuscript .docx into a structured list of sections and blocks.

Output: list of sections. Each section is a dict:
  kind: front|part|chapter|ponder|wrap|closing|back
  id, label, title, subtitle, blocks
Blocks are tuples: (type, payload...)
"""
import docx, html, re, json, sys
from docx.oxml.ns import qn
from docx.text.run import Run

# ---------- manual decisions keyed on paragraph index of this manuscript ----------
SUBTITLE_IDX = {408, 1871, 1916}            # non-centred subtitles right after a title
H4_IDX = {471, 474, 479, 482, 485, 489}      # small group labels (Ch 6 journal prompts)
LABEL_IDX = {963}                            # "Gentle things to try:"
H2_IDX = {630, 1889}                         # body paragraphs that are really subheads
STATEMENT_IDX = {106, 932, 1109, 1430, 1437, 1945, 2471}
STATEMENT_GROUPS = [(613, 617)]              # "My Metaphysical Goal" lines
QUOTE_IDX = {441, 2432}
SCRIPT_RANGE = (546, 569)                    # guided meditation script
LISTITEM_IDX = set(range(1787, 1793))        # Ponder 6 'Try This' typed as headings
BOLD_LEAD_IDX = set(range(455, 461)) | {1693, 1696, 1145} | set(range(1787, 1793)) | \
    set(range(1930, 1934)) | set(range(1948, 1952)) | set(range(1954, 1959)) | set(range(2438, 2443))
BOLD_LEAD_TEXT = {492: 'Bonus: weekly check-in.'}
TEXT_FIX = {1693: ('Spot a shimmer. • Spot a shimmer.', 'Spot a shimmer.'),
            24: ('979–8–14048–874–1', '979-8-14048-874-1'),  # ISBN: standard hyphens
            # author's revision (Dec 2026): "My Metaphysical Goal"
            615: ('Free of political control.', 'Free of the pressure to fit in.'),
            616: ('Free of programming.', 'Free of old programming.'),
            617: ('And the knowledge that life is an experience, not a test.', 'And the peace of knowing that life is an\u00a0experience,\u00a0not\u00a0a\u00a0test.')}
DROP_IDX = {41, 42}                          # photo + caption handled in front matter
ORDERED_NUMIDS = {str(n) for n in range(2, 12)} | {'18', '28'}

LINKS = {  # Welcome > Where to Start: chapter names -> section ids (ebook links)
    'Just Being': 'p2-ch1', 'The Mystery Mood': 'p2-ch8', 'Gut Feelings and Intuition': 'ponder-10',
    'Meditation for People Who Can’t Sit Still': 'p1-ch7', 'Beyond Goodbye': 'p2-ch5',
    'Near-Death Experiences': 'ponder-16', 'Let’s Talk About Hell': 'p2-ch6',
    'Let’s Talk About Evil Spirits': 'p2-ch7', 'Beliefs Have Power': 'p2-ch3',
    'The World Is Not What It Seems': 'p2-ch4', 'Rabbit Holes': 'ponder-2',
    'Psychics and Mediums': 'ponder-14', 'Past Lives': 'ponder-15', 'Astrology': 'ponder-17',
    'Midlife': 'ponder-13', 'What Is the Purpose of Human Life': 'p2-ch11',
    'Where Does Self-Esteem Come From?': 'ponder-6', 'Part I': 'part-1', 'Part III': 'part-3',
}
LINK_RANGE = range(88, 96)


def runs_html(p):
    """Paragraph runs (including runs inside hyperlinks) -> inline HTML."""
    parts = []
    for r_el in p._p.iter(qn('w:r')):
        r = Run(r_el, p)
        t = r.text
        if not t:
            continue
        t = html.escape(t, quote=False).replace('\n', ' ').replace('\t', ' ')
        b, i = bool(r.bold), bool(r.italic)
        parts.append([t, b and t.strip() != '', i and t.strip() != ''])
    # merge adjacent runs with equal formatting
    merged = []
    for t, b, i in parts:
        if merged and merged[-1][1] == b and merged[-1][2] == i:
            merged[-1][0] += t
        elif merged and not t.strip():
            merged[-1][0] += t
        else:
            merged.append([t, b, i])
    out = []
    for t, b, i in merged:
        lead = t[:len(t) - len(t.lstrip())]
        trail = t[len(t.rstrip()):]
        core = t.strip()
        if i: core = f'<em>{core}</em>'
        if b: core = f'<strong>{core}</strong>'
        out.append(lead + core + trail)
    s = ''.join(out).strip()
    s = re.sub(r'\s{2,}', ' ', s)
    return smart(s)


def smart(s):
    def fix(m):
        t = m.group(0)
        t = re.sub(r"(?<=\w)'|'(?=\d0s)", '’', t)
        t = re.sub(r"'", '‘', t)
        t = re.sub(r'(^|(?<=[\s(\[—]))"', '“', t)
        t = t.replace('"', '”')
        return t
    return re.sub(r'(?<=>)[^<]+|^[^<]+', fix, s)


def plain(s):
    return re.sub(r'<[^>]+>', '', s)


def bold_lead(h):
    """Bold the lead phrase of an item that lacks it: up to first ': ', '. ' or '? '."""
    if h.startswith('<strong>'):
        return h
    m = re.match(r'^(.{3,80}?[.:?])(\s)', h)
    if not m:
        return h
    return f'<strong>{m.group(1)}</strong>{h[len(m.group(1)):]}'


def numid(p):
    n = p._p.find('.//' + qn('w:numPr'))
    if n is None:
        return ''
    e = n.find(qn('w:numId'))
    return e.get(qn('w:val')) if e is not None else ''


def parse(path):
    d = docx.Document(path)
    P = d.paragraphs
    info = []
    for i, p in enumerate(P):
        t = p.text.strip()
        h = runs_html(p)
        if i in TEXT_FIX:
            a, b = TEXT_FIX[i]
            h = h.replace(a, b)
        if i in LINK_RANGE:
            for name, target in sorted(LINKS.items(), key=lambda kv: -len(kv[0])):
                h = re.sub(r'(?<![\w>])' + re.escape(name) + r'(?![\w<])',
                           f'<a href="#{target}">{name}</a>', h, count=1)
        if i == 1145:
            h = re.sub(r'^Myth:', '<strong>Myth:</strong>', h).replace(' Truth:', ' <strong>Truth:</strong>')
        if i == 920:
            h = re.sub(r'^(<em>)?Collective:', r'<strong>Collective:</strong>', h)
        info.append(dict(i=i, t=t, h=h, st=p.style.name, al=str(p.alignment), num=numid(p),
                         img=bool(p._p.findall('.//' + qn('w:drawing')))))

    h1 = [x['i'] for x in info if x['st'] == 'Heading 1']
    front = [x for x in info if x['i'] < h1[0]]
    sections = []
    part_no = 0
    ch_no = 0
    for k, start in enumerate(h1):
        end = h1[k + 1] if k + 1 < len(h1) else len(info)
        raw = P[start].text
        lines = [l.strip() for l in raw.split('\n') if l.strip()]
        sec = dict(kind='chapter', id='', label='', title='', subtitle='', blocks=[], start=start)
        head = lines[0]
        rest = ' '.join(lines[1:])
        m_part = re.match(r'Part (I+):?$', head)
        m_ch = re.match(r'Chapter (\d+):?\s*(.*)$', head)
        m_pd = re.match(r'Ponder #(\d+):?\s*(.*)$', head)
        m_wr = re.match(r'Wrapping Up Part (I+):?\s*(.*)$', head)
        if m_part:
            part_no += 1; ch_no = 0
            sec.update(kind='part', id=f'part-{part_no}', label=f'Part {m_part.group(1)}')
            t = rest
            ms = re.match(r'(.*?)\s*(\(.*\))$', t)
            if ms:
                t, sec['subtitle'] = ms.group(1), ms.group(2).strip('()')
            sec['title'] = t.strip()
        elif m_ch:
            ch_no += 1
            sec.update(kind='chapter', id=f'p{part_no}-ch{m_ch.group(1)}', label=f'Chapter {m_ch.group(1)}',
                       title=(m_ch.group(2) + ' ' + rest).strip())
        elif m_pd:
            sec.update(kind='ponder', id=f'ponder-{m_pd.group(1)}', label=f'Ponder {m_pd.group(1)}',
                       title=(m_pd.group(2) + ' ' + rest).strip())
            ms = re.match(r'(.*?)\s*\((.*)\)$', sec['title'])
            if ms:  # "AI and the Big Questions (Will the Robots Meditate?)"
                sec['title'], sec['subtitle'] = ms.group(1), ms.group(2)
        elif m_wr:
            sec.update(kind='wrap', id=f'wrap-{len(m_wr.group(1))}', label=f'Wrapping Up Part {m_wr.group(1)}',
                       title=(m_wr.group(2) + ' ' + rest).strip())
        else:
            name = ' '.join(lines)
            kind = 'front' if name == 'Welcome' else ('closing' if name == 'Closing Words' else 'back')
            sec.update(kind=kind, id=re.sub(r'[^a-z]+', '-', name.lower()).strip('-'), title=name)
        sec['title'] = re.sub(r'\s+', ' ', sec['title']).strip().rstrip(':').strip()
        body = [x for x in info[start + 1:end] if (x['t'] or x['img']) and x['i'] not in DROP_IDX]
        # subtitle right after the title
        if body and not sec['subtitle']:
            b0 = body[0]
            if (b0['al'].startswith('CENTER') and len(b0['t']) < 60) or b0['i'] in SUBTITLE_IDX or \
               (b0['st'] == 'Heading 3' and b0['t'].isupper()):
                sec['subtitle'] = b0['t'].strip().strip('()').strip()
                body = body[1:]
        sec['blocks'] = build_blocks(body, sec)
        sections.append(sec)
    return front, sections, info


def is_real_heading(x):
    t = x['t']
    if len(t) > 90:
        return False
    if t.endswith('.') and len(t) > 35:
        return False
    if t.startswith('('):
        return False
    return True


def build_blocks(body, sec):
    blocks = []
    i = 0
    after_heading = True
    mode = None  # 'journal' after Journal It
    while i < len(body):
        x = body[i]
        idx, t, h = x['i'], x['t'], x['h']
        if idx in BOLD_LEAD_TEXT and h.startswith(BOLD_LEAD_TEXT[idx]):
            h = f'<strong>{BOLD_LEAD_TEXT[idx]}</strong>' + h[len(BOLD_LEAD_TEXT[idx]):]
        if idx in BOLD_LEAD_IDX:
            h = bold_lead(h)
        is_item = (x['st'] == 'List Paragraph') or (x['num'] != '') or idx in LISTITEM_IDX
        heading = x['st'] == 'Heading 3' and idx not in LISTITEM_IDX
        # ---- metaphysical lesson callout
        if heading and t == 'The Metaphysical Lesson' and i + 1 < len(body):
            blocks.append(('lesson', body[i + 1]['h']))
            i += 2; after_heading = True; continue
        if heading and is_real_heading(x) or idx in H2_IDX:
            txt = plain(h).strip()
            blocks.append(('h2', html.escape(txt, quote=False) if '<' not in txt else txt))
            mode = 'journal' if txt.startswith('Journal') or txt.endswith('Check-In') else None
            i += 1; after_heading = True; continue
        if idx in H4_IDX:
            blocks.append(('h4', plain(h))); i += 1; after_heading = True; continue
        if idx in LABEL_IDX:
            blocks.append(('label', plain(h).rstrip(':'))); i += 1; after_heading = True; continue
        # ---- Ch1 definition
        if t.startswith('met·a·phys·ic'):
            word, pron = t.split(' ', 1)
            blocks.append(('definition', word, pron, body[i + 1]['h'], body[i + 2]['h']))
            i += 3; after_heading = False; continue
        # ---- "Three words to know" / "One word to know" boxes
        if re.match(r'(Three words|One word) to know', t):
            title = t.rstrip(':')
            items = []
            j = i + 1
            while j < len(body) and (body[j]['st'] == 'List Paragraph' or j == i + 1):
                hh = body[j]['h']
                hh = re.sub(r'</?em>', '', hh)
                hh = hh.replace('</em><strong><em>', '').replace('</em></strong><em>', '')
                items.append(hh)
                j += 1
                if not body[j - 1]['st'] == 'List Paragraph' and j == i + 2 and body[j - 1]['st'] != 'List Paragraph':
                    break
            blocks.append(('box', title, items))
            i = j; after_heading = True; continue
        # ---- centred statements (group consecutive centred lines)
        if x['al'].startswith('CENTER') and x['st'] != 'Heading 3':
            lines = []
            j = i
            while j < len(body) and body[j]['al'].startswith('CENTER') and body[j]['st'] != 'Heading 3':
                if body[j]['t'] not in ('—', '-'):
                    lines.append(body[j]['h'])
                j += 1
            if lines:
                label = None
                if plain(lines[0]).strip().endswith(':') and len(lines) > 1:
                    label = plain(lines[0]).strip().rstrip(':')
                    lines = lines[1:]
                blocks.append(('statement', lines, label))
            i = j; after_heading = True; continue
        for a, b in STATEMENT_GROUPS:
            if idx == a:
                lines = [y['h'] for y in body if a <= y['i'] <= b]
                blocks.append(('statement', lines, None))
                i += len(lines); after_heading = True
                break
        else:
            if idx in STATEMENT_IDX:
                blocks.append(('statement', [re.sub(r'^<strong>(.*)</strong>$', r'\1', h)], None))
                i += 1; after_heading = True; continue
            if idx in QUOTE_IDX:
                blocks.append(('quote', h)); i += 1; after_heading = True; continue
            if t == '…':
                blocks.append(('pause',)); i += 1; after_heading = True; continue
            if is_item:
                items = []
                ordered = x['num'] in ORDERED_NUMIDS
                j = i
                while j < len(body):
                    y = body[j]
                    y_item = (y['st'] == 'List Paragraph') or (y['num'] != '') or y['i'] in LISTITEM_IDX
                    if not y_item:
                        break
                    hh = y['h']
                    if y['i'] in BOLD_LEAD_IDX:
                        hh = bold_lead(hh)
                    items.append(hh)
                    j += 1
                cls = 'journal' if mode == 'journal' else ''
                blocks.append(('list', ordered, items, cls))
                i = j; after_heading = True; continue
            cls = []
            if after_heading:
                cls.append('first')
            if SCRIPT_RANGE[0] <= idx <= SCRIPT_RANGE[1]:
                cls.append('script')
            if sec['id'] == 'glossary' and idx > sec['start'] + 1 and '. ' in t:
                h = bold_lead(h); cls.append('gloss')
            if sec['id'] == 'sources-and-further-reading' and x['st'] != 'Heading 3' and not t.startswith('Here are'):
                cls.append('source')
            if re.match(r'^<em>[^<]*</em>$', h) and len(t) > 60:
                cls.append('note')
            blocks.append(('p', h, ' '.join(cls)))
            after_heading = False
            i += 1
    return blocks


if __name__ == '__main__':
    front, sections, info = parse(sys.argv[1])
    out = dict(front=[(x['i'], x['t'], x['h'], x['al']) for x in front],
               sections=[{k: v for k, v in s.items()} for s in sections])
    json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
    for s in sections:
        kinds = {}
        for b in s['blocks']:
            kinds[b[0]] = kinds.get(b[0], 0) + 1
        print(f"{s['kind']:8} {s['id']:28} {s['label']:20} | {s['title'][:45]:45} | {s['subtitle'][:30]:30} | {kinds}")
