# Take What Rings True: interior build

Rebuilds the final files from the manuscript (for client revisions).

    pip install weasyprint python-docx pillow
    python3 build/tools/render.py build/manuscript.docx /tmp/out
    python3 -m weasyprint /tmp/out/book_print.html final/TakeWhatRingsTrue_Paperback_6x9.pdf
    cp /tmp/out/TakeWhatRingsTrue_Kindle.epub final/

Paragraph-specific decisions (subtitles, stand-alone statements, lists) are keyed on
paragraph numbers in `tools/parse.py`; check them again if a new manuscript version arrives.
Fonts: Source Serif 4 and Jost (SIL Open Font License).
