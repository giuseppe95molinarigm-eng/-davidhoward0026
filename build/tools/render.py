"""Render the parsed book to (1) print HTML for WeasyPrint and (2) an EPUB3 for Kindle."""
import json, os, re, sys, html, zipfile, uuid, datetime
sys.path.insert(0, os.path.dirname(__file__))
from parse import parse

SRC, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.abspath(os.path.join(HERE, '..', 'fonts'))
IMG = os.path.abspath(os.path.join(OUT, 'positano_bw.jpg'))
os.makedirs(OUT, exist_ok=True)

TITLE = 'Take What Rings True'
SUBTITLE = 'Finding Peace Through Metaphysics'
AUTHOR = 'David Howard, PhD'
CAPTION = 'The inspiration for the book cover: a view from a window in Positano, Italy, on the Amalfi Coast.'

front, sections, info = parse(SRC)
F = {x['i']: x for x in front}

# ---------------------------------------------------------------- photo
from PIL import Image
im = Image.open(os.path.join(HERE, '..', 'img', '1.webp')).convert('L')
im.save(IMG, 'JPEG', quality=92, dpi=(300, 300))


# ---------------------------------------------------------------- blocks -> html
def blocks_html(blocks):
    out = []
    for b in blocks:
        k = b[0]
        if k == 'p':
            c = b[2]
            if b[1].startswith('<strong>') and not any(x in c for x in ('gloss', 'source')):
                c = (c + ' leadp').strip()   # series of bold-lead paragraphs: flush left, no indent
            cls = f' class="{c}"' if c else ''
            out.append(f'<p{cls}>{b[1]}</p>')
        elif k == 'h2':
            out.append(f'<h2>{b[1]}</h2>')
        elif k == 'h4':
            out.append(f'<h4>{b[1]}</h4>')
        elif k == 'label':
            out.append(f'<p class="label">{b[1]}</p>')
        elif k == 'lesson':
            out.append(f'<div class="lesson"><p class="lesson-label">The Metaphysical Lesson</p><p class="lesson-text">{b[1]}</p></div>')
        elif k == 'definition':
            _, word, pron, etym, sense = b
            out.append(f'<div class="definition"><p class="headword">{word} <span class="pron">{pron}</span></p>'
                       f'<p class="etym">{etym}</p><p class="sense">{sense}</p></div>')
        elif k == 'box':
            items = ''.join(f'<p class="box-item">{x}</p>' for x in b[2])
            out.append(f'<div class="box"><p class="box-title">{b[1]}</p>{items}</div>')
        elif k == 'statement':
            lab = f'<p class="statement-label">{b[2]}</p>' if b[2] else ''
            lines = '<br/>'.join(b[1])
            out.append(f'<div class="statement">{lab}<p>{lines}</p></div>')
        elif k == 'quote':
            out.append(f'<blockquote><p>{b[1]}</p></blockquote>')
        elif k == 'pause':
            out.append('<p class="pause">…</p>')
        elif k == 'list':
            ordered, items, cls = b[1], b[2], b[3]
            tag = 'ol' if ordered else 'ul'
            c = f' class="{cls}"' if cls else ''
            out.append(f'<{tag}{c}>' + ''.join(f'<li>{x}</li>' for x in items) + f'</{tag}>')
    return '\n'.join(out)


def opener_html(s, h1_id=True):
    idattr = f' id="{s["id"]}"' if h1_id else ''
    lab = f'<p class="ch-label">{s["label"]}</p>' if s['label'] else ''
    sub = f'<p class="ch-sub">{s["subtitle"]}</p>' if s['subtitle'] else ''
    return f'<header class="opener"{idattr}>{lab}<h1>{s["title"]}</h1>{sub}<div class="rule"></div></header>'


def part_html(s):
    sub = f'<p class="part-sub">{s["subtitle"]}</p>' if s['subtitle'] else ''
    return (f'<section class="part-title" id="{s["id"]}"><p class="part-label">{s["label"]}</p>'
            f'<h1>{s["title"]}</h1>{sub}</section>')


def toc_entries():
    ents = []
    for s in sections:
        if s['kind'] == 'part':
            ents.append(('part', s['id'], s['label'], s['title']))
        elif s['kind'] in ('chapter', 'ponder'):
            num = re.sub(r'\D', '', s['label'])
            ents.append(('ch', s['id'], num, s['title']))
        else:
            ents.append(('misc', s['id'], s['label'], s['title']))
    return ents


# ---------------------------------------------------------------- print
def front_print():
    cr = []
    for i in (13, 15, 17, 18, 20, 22, 24):
        if i in F: cr.append(f'<p>{F[i]["h"]}</p>')
    disc = ''.join(f'<p>{F[i]["h"]}</p>' for i in (27, 29, 31, 33) if i in F)
    ded = '<br/>'.join(F[i]['h'].strip() for i in (61, 62, 63, 64))
    toc = []
    for kind, sid, a, t in toc_entries():
        if kind == 'part':
            toc.append(f'<li class="toc-part"><a href="#{sid}"><span class="toc-pl">{a}</span> <span class="toc-t">{t}</span></a></li>')
        elif kind == 'ch':
            toc.append(f'<li class="toc-ch"><a href="#{sid}"><span class="toc-n">{a}</span><span class="toc-t">{t}</span></a></li>')
        else:
            lab = f'{a}: ' if a else ''
            toc.append(f'<li class="toc-misc"><a href="#{sid}"><span class="toc-t">{lab}{t}</span></a></li>')
    return f'''
<section class="fm title-page">
  <p class="tp-title">Take What<br/>Rings True</p>
  <div class="tp-rule"></div>
  <p class="tp-sub">{SUBTITLE}</p>
  <p class="tp-author">{AUTHOR}</p>
  <p class="tp-pub">POCKETSTONE Publishing</p>
</section>
<section class="fm copyright">
  {''.join(cr)}
  <div class="cr-disc">{disc}</div>
  <p class="cr-pub">POCKETSTONE Publishing · Columbus, Ohio</p>
</section>
<section class="fm photo-page">
  <figure><img src="file://{IMG}" alt="A window in Positano overlooking the Amalfi Coast"/>
  <figcaption>{CAPTION}</figcaption></figure>
</section>
<section class="fm dedication"><p>{ded}</p></section>
<section class="fm toc"><h1 class="toc-h">Contents</h1><ul>{''.join(toc)}</ul></section>
'''


def body_print():
    out = []
    for s in sections:
        if s['kind'] == 'part':
            out.append(part_html(s))
            out.append(f'<section class="part-intro">{blocks_html(s["blocks"])}</section>')
        else:
            cls = 'chapter' + (' first-chapter' if s['id'] == 'welcome' else '') + f' k-{s["kind"]}'
            if s['id'] == 'sources-and-further-reading': cls += ' sources'
            out.append(f'<section class="{cls}">{opener_html(s)}<div class="ch-body">{blocks_html(s["blocks"])}</div></section>')
    return '\n'.join(out)


def font_faces(path_prefix):
    return f'''
@font-face{{font-family:"SS4";src:url("{path_prefix}SS4.ttf");font-style:normal}}
@font-face{{font-family:"SS4";src:url("{path_prefix}SS4-It.ttf");font-style:italic}}
@font-face{{font-family:"Jost";src:url("{path_prefix}Jost.ttf");font-style:normal}}
@font-face{{font-family:"Jost";src:url("{path_prefix}Jost-It.ttf");font-style:italic}}
'''


PRINT_CSS = font_faces(f'file://{FONTS}/') + '''
@page{size:6in 9in;margin:0.78in 0.62in 0.85in 0.8in;
  @bottom-center{content:counter(page);font:8.5pt Jost;letter-spacing:.08em;color:#333;vertical-align:top;padding-top:.2in}}
@page :left{margin-left:0.62in;margin-right:0.8in;
  @top-center{content:"TAKE WHAT RINGS TRUE";font:6.8pt Jost;letter-spacing:.24em;color:#555;vertical-align:bottom;padding-bottom:.24in}}
@page :right{@top-center{content:string(chap, first);text-transform:uppercase;font:6.8pt Jost;letter-spacing:.24em;color:#555;vertical-align:bottom;padding-bottom:.24in}}
@page fm{@top-center{content:none}@bottom-center{content:none}}
@page opener{@top-center{content:none}}
@page partpage{@top-center{content:none}@bottom-center{content:none}}
@page :blank{@top-center{content:none}@bottom-center{content:none}}
html{font-family:"SS4",serif;font-size:10.4pt;line-height:15.6pt;color:#151515;hyphens:auto;
  font-variant-ligatures:common-ligatures;font-kerning:normal}
body{margin:0}
p{margin:0;text-align:justify;text-indent:1.4em;orphans:2;widows:2}
p.first,h2+p,h4+p,.label+p,ul+p,ol+p,.statement+p,.box+p,blockquote+p,.lesson+p,.definition+p,.pause+p,.pause+p.script{text-indent:0}
a{color:inherit;text-decoration:none}
strong{font-weight:600}
em{font-style:italic}
/* ---------- front matter */
.fm{page:fm;break-before:right}
.title-page{text-align:center;padding-top:1.55in;height:7.1in;position:relative}
.tp-title{font-family:Jost;font-weight:300;font-size:30pt;line-height:34pt;letter-spacing:.12em;text-transform:uppercase;text-align:center;text-indent:0;margin:0}
.tp-rule{width:1.1in;border-top:.6pt solid #444;margin:.28in auto .22in}
.tp-sub{font-family:Jost;font-size:8.6pt;letter-spacing:.3em;text-transform:uppercase;text-align:center;text-indent:0}
.tp-author{font-family:Jost;font-size:11pt;letter-spacing:.26em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:1.5in}
.tp-pub{font-family:Jost;font-size:7pt;letter-spacing:.3em;text-transform:uppercase;text-align:center;text-indent:0;position:absolute;bottom:0;width:100%;color:#555}
.copyright{break-before:left;font-size:7.6pt;line-height:11pt;padding-top:2.6in}
.copyright p{text-indent:0;text-align:left;margin-bottom:3.5pt}
.cr-disc{margin-top:10pt}
.cr-disc p{text-align:justify}
.cr-pub{margin-top:10pt;font-family:Jost;letter-spacing:.12em;text-transform:uppercase;font-size:6.8pt}
.photo-page{padding-top:.45in;text-align:center}
.photo-page figure{margin:0}
.photo-page img{width:3.68in;height:auto;display:block;margin:0 auto}
.photo-page figcaption{font-style:italic;font-size:8.8pt;line-height:13pt;margin:.2in .25in 0;text-align:center}
.dedication{padding-top:2.4in;text-align:center}
.dedication p{text-align:center;text-indent:0;font-style:italic;font-size:11.5pt;line-height:19pt}
.toc{}
h1.toc-h{font-family:Jost;font-weight:300;font-size:20pt;letter-spacing:.14em;text-transform:uppercase;text-align:center;margin:.35in 0 .3in}
.toc ul{list-style:none;margin:0;padding:0}
.toc li{font-size:9.4pt;line-height:13.2pt;margin:0}
.toc li a::after{content:leader(" ") target-counter(attr(href), page);font-family:Jost;font-size:8.4pt}
.toc a{display:block}
.toc-part{margin-top:9pt!important;margin-bottom:2pt!important;break-after:avoid}
.toc-part .toc-pl{font-family:Jost;font-weight:500;font-size:7.4pt;letter-spacing:.22em;text-transform:uppercase}
.toc-part .toc-t{font-family:Jost;font-weight:500;font-size:9pt}
.toc-ch .toc-n{display:inline-block;width:.27in;font-family:Jost;font-size:8.2pt;color:#555}
.toc-misc{margin-top:5pt!important}
.toc-misc .toc-t{font-family:Jost;font-size:9pt}
/* ---------- chapter openers */
.chapter{break-before:page}
.first-chapter{break-before:right}
.k-front .opener,.chapter .opener{page:opener}
.opener{padding-top:1.05in;margin-bottom:.34in;text-align:center;string-set:chap content(text)}
.opener{string-set:chap attr(data-x)}
.ch-label{font-family:Jost;font-weight:400;font-size:8pt;letter-spacing:.34em;text-transform:uppercase;color:#555;text-align:center;text-indent:0;margin-bottom:10pt}
h1{font-family:Jost;font-weight:300;font-size:22pt;line-height:27pt;margin:0;text-align:center;letter-spacing:.01em;string-set:chap content(text)}
.ch-sub{font-family:Jost;font-size:7.6pt;letter-spacing:.22em;text-transform:uppercase;color:#444;text-align:center;text-indent:0;margin-top:9pt}
.rule{width:.55in;border-top:.6pt solid #555;margin:.2in auto 0}
/* ---------- part pages */
.part-title{page:partpage;break-before:right;break-after:right;text-align:center;padding-top:2.2in}
.part-label{font-family:Jost;font-size:9pt;letter-spacing:.42em;text-transform:uppercase;text-align:center;text-indent:0;color:#444}
.part-title h1{font-size:25pt;line-height:31pt;margin:16pt .2in 0;string-set:none}
.part-sub{font-family:Jost;font-size:7.8pt;letter-spacing:.22em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:14pt;color:#444}
.part-title::after{content:"";display:block;width:.55in;border-top:.6pt solid #555;margin:.3in auto 0}
.part-intro{page:fm;padding-top:.55in}
.part-intro p:first-child{text-indent:0}
/* ---------- headings & body elements */
h2{font-family:Jost;font-weight:500;font-size:11.6pt;line-height:15pt;letter-spacing:.01em;margin:19pt 0 7pt;break-after:avoid;text-align:left;hyphens:manual}
h4,.label{font-family:Jost;font-weight:500;font-size:7.4pt;letter-spacing:.2em;text-transform:uppercase;margin:11pt 0 4pt;break-after:avoid;text-indent:0;text-align:left;color:#333}
ul,ol{margin:7pt 0 8pt 0;padding:0 0 0 .24in;list-style:none}
li{margin:0 0 4pt;text-align:left;hyphens:manual}
ol{counter-reset:n}
ol>li{counter-increment:n;position:relative}
ol>li::before{content:counter(n);position:absolute;left:-.2in;font-family:Jost;font-weight:500;font-size:8.6pt;color:#333}
ul.journal li{font-style:italic}
ul.journal li strong{font-style:normal}
.lesson{margin:2pt .15in 16pt;padding:10pt 0 11pt;border-top:.5pt solid #777;border-bottom:.5pt solid #777;text-align:center;break-inside:avoid}
.lesson-label{font-family:Jost;font-size:6.8pt;letter-spacing:.3em;text-transform:uppercase;color:#555;text-align:center;text-indent:0;margin-bottom:5pt}
.lesson-text{font-style:italic;font-size:11pt;line-height:16.2pt;text-align:center;text-indent:0;hyphens:manual}
.statement{margin:15pt .25in;text-align:center;break-inside:avoid;break-before:avoid}
.statement p{font-family:Jost;font-weight:300;font-size:12.2pt;line-height:17pt;text-align:center;text-indent:0;hyphens:manual}
.statement p strong{font-weight:500}
.statement p em{font-style:normal}
.statement::before{content:"";display:block;width:.3in;border-top:.6pt solid #555;margin:0 auto 9pt}
.statement-label{font-family:Jost!important;font-size:6.8pt!important;font-weight:400!important;letter-spacing:.3em;text-transform:uppercase;color:#555;margin-bottom:4pt}
blockquote{margin:9pt .3in 10pt;font-style:italic}
blockquote p{text-indent:0;text-align:left}
.box{margin:14pt 0 8pt;padding:10pt 13pt 8pt;background:#efefef;break-inside:avoid}
.box-title{font-family:Jost;font-size:6.8pt;letter-spacing:.3em;text-transform:uppercase;text-align:center;text-indent:0;margin-bottom:6pt;color:#333}
.box-item{text-indent:0;text-align:left;hyphens:manual;font-size:9.6pt;line-height:13.8pt;margin-bottom:3pt}
.definition{margin:0 .3in .3in;text-align:center}
.definition p{text-align:center;text-indent:0}
.headword{font-size:12pt;font-weight:600} .pron{font-family:"DejaVu Serif";font-weight:400;font-size:8.8pt;color:#444}
.etym{font-size:9.6pt;margin-top:3pt}
.sense{font-style:italic;margin-top:3pt}
.pause{text-align:center;text-indent:0;color:#666;margin:4pt 0}
p.script{margin-left:.2in;margin-right:.2in}
p.note{font-size:9.6pt}
p.gloss{text-indent:0;margin-bottom:6pt;text-align:left}
p.leadp{text-indent:0;margin-top:5pt}
p.leadp+p:not(.leadp){margin-top:5pt}
p.source{text-indent:-.22in;margin-left:.22in;font-size:9pt;line-height:12.6pt;margin-bottom:4pt;text-align:left;hyphens:manual}
'''


def write_print():
    doc = f'''<!DOCTYPE html><html lang="en-US"><head><meta charset="utf-8"/><title>{TITLE}: {SUBTITLE}</title><meta name="author" content="David Howard"/>
<style>{PRINT_CSS}</style></head><body>
{front_print()}
{body_print()}
</body></html>'''
    open(os.path.join(OUT, 'book_print.html'), 'w').write(doc)


# ---------------------------------------------------------------- epub
EPUB_CSS = '''
body{margin:0;font-family:serif;line-height:1.5}
p{margin:0;text-indent:1.3em;text-align:justify}
p.first,h2+p,h4+p,.label+p,ul+p,ol+p,.statement+p,.box+p,blockquote+p,.lesson+p,.definition+p,.pause+p{text-indent:0}
a{color:inherit;text-decoration:none}
.opener{margin:3em 0 2em;text-align:center}
.ch-label{font-family:sans-serif;font-size:.75em;letter-spacing:.3em;text-transform:uppercase;text-indent:0;text-align:center;color:#555;margin-bottom:.6em}
h1{font-family:sans-serif;font-weight:normal;font-size:1.7em;line-height:1.25;text-align:center;margin:0}
.ch-sub{font-family:sans-serif;font-size:.7em;letter-spacing:.2em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:.8em;color:#444}
.rule{width:3em;border-top:1px solid #777;margin:1.2em auto 0}
.part-title{text-align:center;margin-top:30%}
.part-label{font-family:sans-serif;font-size:.8em;letter-spacing:.4em;text-transform:uppercase;text-align:center;text-indent:0}
.part-title h1{font-size:2em;margin:.5em 0 0}
.part-sub{font-family:sans-serif;font-size:.72em;letter-spacing:.2em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:1em}
.part-intro{margin-top:2em}
h2{font-family:sans-serif;font-weight:bold;font-size:1.1em;margin:1.6em 0 .5em;text-align:left;page-break-after:avoid}
h4,.label{font-family:sans-serif;font-size:.72em;letter-spacing:.18em;text-transform:uppercase;margin:1.2em 0 .3em;text-indent:0;page-break-after:avoid}
ul,ol{margin:.6em 0 .7em 1.4em;padding:0}
ul{list-style-type:none}
li{margin-bottom:.35em}
ul.journal li{font-style:italic}
ul.journal li strong{font-style:normal}
.lesson{margin:0 1em 1.4em;padding:.7em 0;border-top:1px solid #888;border-bottom:1px solid #888;text-align:center}
.lesson-label{font-family:sans-serif;font-size:.65em;letter-spacing:.3em;text-transform:uppercase;text-align:center;text-indent:0;color:#555;margin-bottom:.4em}
.lesson-text{font-style:italic;font-size:1.08em;text-align:center;text-indent:0}
.statement{margin:1.4em 1em;text-align:center}
.statement p{font-family:sans-serif;font-size:1.12em;line-height:1.45;text-align:center;text-indent:0}
.statement p em{font-style:normal}
.statement-label{font-size:.65em!important;letter-spacing:.3em;text-transform:uppercase;color:#555;margin-bottom:.3em}
blockquote{margin:.8em 1.5em;font-style:italic}
blockquote p{text-indent:0;text-align:left}
.box{margin:1.2em 0;padding:.7em .9em;border-top:2px solid #444;border-bottom:2px solid #444}
.box-title{font-family:sans-serif;font-size:.68em;letter-spacing:.3em;text-transform:uppercase;text-align:center;text-indent:0;margin-bottom:.5em}
.box-item{text-indent:0;text-align:left;hyphens:manual;margin-bottom:.3em}
.definition{margin:0 1em 1.5em;text-align:center}
.definition p{text-align:center;text-indent:0}
.headword{font-weight:bold}.pron{font-size:.85em}.sense{font-style:italic}
.pause{text-align:center;text-indent:0;color:#666}
p.script{margin-left:1em;margin-right:1em}
p.gloss{text-indent:0;margin-bottom:.5em;text-align:left}
p.leadp{text-indent:0;margin-top:.5em}
.opener h1,.part-title h1{text-align:center}
p.source{text-indent:-1.2em;margin-left:1.2em;font-size:.9em;margin-bottom:.4em;text-align:left}
.fm-center{text-align:center;text-indent:0}
.title-page{text-align:center;margin-top:25%}
.tp-title{font-family:sans-serif;font-size:2em;letter-spacing:.1em;text-transform:uppercase;text-align:center;text-indent:0;line-height:1.25}
.tp-sub{font-family:sans-serif;font-size:.8em;letter-spacing:.25em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:1em}
.tp-author{font-family:sans-serif;letter-spacing:.2em;text-transform:uppercase;text-align:center;text-indent:0;margin-top:3em}
.copyright p{text-indent:0;text-align:left;font-size:.8em;margin-bottom:.5em}
.photo{text-align:center;margin:1em 0}
.photo img{max-width:100%}
.caption{font-style:italic;font-size:.9em;text-align:center;text-indent:0;margin-top:.6em}
.dedication{margin-top:35%}
.dedication p{text-align:center;text-indent:0;font-style:italic}
.toc-h{margin:1.5em 0 1em}
.toc ul{list-style-type:none;margin:0;padding:0}
.toc li{margin:.3em 0}
.toc .toc-part{margin-top:1.1em;font-family:sans-serif;font-weight:bold}
.toc .toc-ch{margin-left:1.2em}
.toc .toc-misc{margin-top:.7em}
'''


def xhtml(title, body, cls=''):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en-US" xml:lang="en-US">
<head><meta charset="utf-8"/><title>{html.escape(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body{f' class="{cls}"' if cls else ''}>
{body}
</body></html>'''


def write_epub():
    files = []  # (filename, title, xhtml, landmark)
    idmap = {}
    for n, s in enumerate(sections):
        fn = f'{n + 1:02d}_{s["id"]}.xhtml'
        idmap[s['id']] = fn
    # front matter
    cr = ''.join(f'<p>{F[i]["h"]}</p>' for i in (13, 15, 17, 18, 20, 22, 27, 29, 31, 33, 36) if i in F)  # no paperback ISBN in the eBook
    ded = '<br/>'.join(F[i]['h'].strip() for i in (61, 62, 63, 64))
    files.append(('title.xhtml', 'Title Page', xhtml('Title Page', f'''<section class="title-page" epub:type="titlepage">
<p class="tp-title">Take What<br/>Rings True</p><p class="tp-sub">{SUBTITLE}</p><p class="tp-author">{AUTHOR}</p></section>'''), None))
    files.append(('copyright.xhtml', 'Copyright', xhtml('Copyright', f'<section class="copyright" epub:type="copyright-page">{cr}</section>'), None))
    files.append(('photo.xhtml', 'The Inspiration for the Cover', xhtml('The Inspiration for the Cover',
        f'<section class="photo"><img src="images/positano_bw.jpg" alt="A window in Positano overlooking the Amalfi Coast"/><p class="caption">{CAPTION}</p></section>'), None))
    files.append(('dedication.xhtml', 'Dedication', xhtml('Dedication', f'<section class="dedication" epub:type="dedication"><p>{ded}</p></section>'), None))
    # inline toc
    toc_items = []
    for kind, sid, a, t in toc_entries():
        href = f'{idmap[sid]}#{sid}'
        if kind == 'part':
            toc_items.append(f'<li class="toc-part"><a href="{href}">{a}: {t}</a></li>')
        elif kind == 'ch':
            toc_items.append(f'<li class="toc-ch"><a href="{href}">{a}. {t}</a></li>')
        else:
            lab = f'{a}: ' if a else ''
            toc_items.append(f'<li class="toc-misc"><a href="{href}">{lab}{t}</a></li>')
    files.append(('contents.xhtml', 'Contents', xhtml('Contents',
        f'<section class="toc" epub:type="toc"><h1 class="toc-h">Contents</h1><ul>{"".join(toc_items)}</ul></section>'), 'toc'))
    # body
    for s in sections:
        fn = idmap[s['id']]
        if s['kind'] == 'part':
            body = part_html(s) + f'<section class="part-intro">{blocks_html(s["blocks"])}</section>'
        else:
            body = f'<section epub:type="chapter">{opener_html(s)}{blocks_html(s["blocks"])}</section>'
        # fix internal links to other files
        body = re.sub(r'href="#([\w-]+)"', lambda m: f'href="{idmap.get(m.group(1), "")}#{m.group(1)}"', body)
        title = (s['label'] + ': ' if s['label'] else '') + s['title']
        files.append((fn, title, xhtml(title, body), 'bodymatter' if s['id'] == 'welcome' else None))

    # nav (nested by part)
    nav = []
    nav.append('<li><a href="contents.xhtml">Contents</a></li>')
    cur_part = None
    for s in sections:
        href = f'{idmap[s["id"]]}#{s["id"]}'
        lab = (s['label'] + ': ' if s['label'] else '') + s['title']
        if s['kind'] == 'part':
            if cur_part: nav.append('</ol></li>')
            nav.append(f'<li><a href="{href}">{html.escape(lab, quote=False)}</a><ol>')
            cur_part = s
        elif s['kind'] in ('chapter', 'ponder', 'wrap') and cur_part:
            nav.append(f'<li><a href="{href}">{html.escape(lab, quote=False)}</a></li>')
        else:
            if cur_part: nav.append('</ol></li>'); cur_part = None
            nav.append(f'<li><a href="{href}">{html.escape(lab, quote=False)}</a></li>')
    if cur_part: nav.append('</ol></li>')
    nav_x = xhtml('Contents', f'''<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>{"".join(nav)}</ol></nav>
<nav epub:type="landmarks" hidden=""><h2>Guide</h2><ol><li><a epub:type="toc" href="contents.xhtml">Contents</a></li>
<li><a epub:type="bodymatter" href="{idmap['welcome']}">Begin Reading</a></li></ol></nav>''')

    # ncx (flat with nesting)
    uid = 'urn:uuid:' + str(uuid.uuid5(uuid.NAMESPACE_DNS, 'take-what-rings-true-david-howard'))
    navpoints = []; order = 1
    def np_(label, src, children=''):
        nonlocal order
        o = order; order += 1
        return f'<navPoint id="np{o}" playOrder="{o}"><navLabel><text>{html.escape(label, quote=False)}</text></navLabel><content src="{src}"/>{{CH}}</navPoint>'
    out = [np_('Contents', 'contents.xhtml').replace('{CH}', '')]
    i = 0
    while i < len(sections):
        s = sections[i]
        lab = (s['label'] + ': ' if s['label'] else '') + s['title']
        src = f'{idmap[s["id"]]}#{s["id"]}'
        if s['kind'] == 'part':
            head = np_(lab, src)
            kids = []
            j = i + 1
            while j < len(sections) and sections[j]['kind'] in ('chapter', 'ponder', 'wrap'):
                t = sections[j]
                kids.append(np_((t['label'] + ': ' if t['label'] else '') + t['title'], f'{idmap[t["id"]]}#{t["id"]}').replace('{CH}', ''))
                j += 1
            out.append(head.replace('{CH}', ''.join(kids)))
            i = j
        else:
            out.append(np_(lab, src).replace('{CH}', '')); i += 1
    ncx = f'''<?xml version="1.0" encoding="UTF-8"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head><meta name="dtb:uid" content="{uid}"/><meta name="dtb:depth" content="2"/></head>
<docTitle><text>{TITLE}</text></docTitle><navMap>{"".join(out)}</navMap></ncx>'''

    now = datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="css" href="style.css" media-type="text/css"/>',
                '<item id="photo" href="images/positano_bw.jpg" media-type="image/jpeg"/>']
    spine = []
    for k, (fn, t, x, lm) in enumerate(files):
        manifest.append(f'<item id="f{k}" href="{fn}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="f{k}"/>')
    opf = f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en-US">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{uid}</dc:identifier><dc:title>{TITLE}</dc:title>
<meta refines="#t2" property="title-type">subtitle</meta>
<dc:creator id="au">David Howard, PhD</dc:creator><dc:language>en-US</dc:language>
<dc:publisher>POCKETSTONE Publishing</dc:publisher><dc:date>2026</dc:date>
<dc:rights>Copyright © 2026 David Howard. All rights reserved.</dc:rights>
<meta property="dcterms:modified">{now}</meta></metadata>
<manifest>{"".join(manifest)}</manifest>
<spine toc="ncx">{"".join(spine)}</spine>
<guide><reference type="toc" title="Contents" href="contents.xhtml"/><reference type="text" title="Begin Reading" href="{idmap['welcome']}"/></guide>
</package>'''
    opf = opf.replace('<meta refines="#t2" property="title-type">subtitle</meta>\n', '')
    container = '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    path = os.path.join(OUT, 'TakeWhatRingsTrue_Kindle.epub')
    import xml.dom.minidom as md
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', container, compress_type=zipfile.ZIP_DEFLATED)
        for name, data in [('OEBPS/content.opf', opf), ('OEBPS/nav.xhtml', nav_x), ('OEBPS/toc.ncx', ncx), ('OEBPS/style.css', EPUB_CSS)]:
            if name.endswith(('opf', 'xhtml', 'ncx')): md.parseString(data.encode())
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
        for fn, t, x, lm in files:
            md.parseString(x.encode())
            z.writestr('OEBPS/' + fn, x, compress_type=zipfile.ZIP_DEFLATED)
        z.write(IMG, 'OEBPS/images/positano_bw.jpg', compress_type=zipfile.ZIP_STORED)
    print('epub ok', path, len(files), 'files')


write_print()
write_epub()
