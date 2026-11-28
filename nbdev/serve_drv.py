import os
from fastcore.nbio import read_nb,write_nb
from nbdev.doclinks import NbdevLookup
from fastcore.xtras import frontmatter
from io import StringIO
from contextlib import redirect_stdout

def link_qmd(text):
    "Expand `{{< doc ... >}}` shortcodes and linkify a Markdown or Quarto document without changing its YAML frontmatter."
    if '{{<' in text:
        from pyskills.docs import expand_docs
        from nbdev.showdoc import show_doc
        text = expand_docs(text, renderer=show_doc)
    _, body = frontmatter(text)
    start = len(text) - len(body)
    return text[:start] + NbdevLookup().linkify(body)

def exec_scr(src, dst, md):
    f = StringIO()
    g = {}
    with redirect_stdout(f): exec(compile(src.read_text(), src, 'exec'), g)
    res = ""
    if md: res += "---\n" + md + "\n---\n\n"
    text = res + f.getvalue()
    dst.write_text(link_qmd(text) if dst.suffix in ('.qmd','.md') else text)

def exec_nb(src, dst, cb):
    nb = read_nb(src)
    cb()(nb)
    write_nb(nb, dst)

def main(o):
    src,dst,x = o
    os.environ["IN_TEST"] = "1"
    if src.suffix=='.ipynb': exec_nb(src, dst, x)
    elif src.suffix=='.py': exec_scr(src, dst, x)
    elif src.suffix in ('.qmd','.md'): dst.write_text(link_qmd(src.read_text()))
    else: raise Exception(src)
    del os.environ["IN_TEST"]

