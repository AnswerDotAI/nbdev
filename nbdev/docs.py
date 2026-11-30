r"""Build nbdev documentation with Octavo.

Place `octavo.yml` in a project's configured notebooks directory to select Octavo for `nbdev-docs` and `nbdev-preview`; `nbdev-readme` and `nbdev-contributing` always render via Octavo. Run `nbdev-migrate-octavo` to convert an existing Quarto-based nbdev project in place; see `doc(octavo.migrate)` for the full migration checklist.
"""
# - order: 20

import os, re, subprocess, sys, yaml
from functools import partial
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from fastcore.script import call_parse
from fastcore.parallel import parallel
from fastcore.utils import L, defaults, listify, nested_idx, working_directory
from fastcore.xtras import frontmatter
from mdhtml import md2gfm
from octavo.cli import serve_preview
from octavo.core import md2doc, _prep_md
from octavo.migrate import migrate_quarto, quarto_config, quarto_sidebar, read_quarto_config, repl_frontmatter_keys, report_page_keys, migrate_md_file
from octavo.pages import CFG_FILE, Page, ipynb2md, source_files
from octavo.site import Site, read_cfg, resolve_output
from .config import get_config, nbpath2html
from .doclinks import NbdevLookup
from .process import NBProcessor
from .processors import FilterDefaults, add_links
from .quarto import _doc_mtime_not_older
from .showdoc import show_doc

__all__ = ['NBDEV_KEYS', 'OctavoProc', 'local_libraries', 'octavo_config', 'octavo_docs',
           'octavo_preview', 'doc_link', 'octavo_readme', 'repl_script_frontmatter_keys', 'write_octavo_yml', 'nbdev_migrate_octavo']

NBDEV_KEYS = {'skip_exec', 'skip_showdoc'}


class OctavoProc(FilterDefaults):
    "Prepare notebook content, frontmatter, and local symbol links for Octavo."
    def __init__(
        self,
        local_libs=None, # Package names whose symbol links emit root-relative `/...` URLs for Octavo's `Linker`
        strip_libs=None, # Package names stripped for bare symbol lookups (defaults to `local_libs`)
        extra=None, # Optional live `{mod: {sym: (doc_path, py_path)}}` map for hand-written `.py` modules
    ): self.nl = NbdevLookup(strip_libs=strip_libs or local_libs or None, local_libs=local_libs or (), extra=extra)
    def add_links(self, cell): return add_links(cell, nl=self.nl)
    def procs(self): return L(self.add_links if o is add_links else o for o in super().procs())
    def nb_proc(self, nb): return NBProcessor(nb=nb, procs=self.procs(), rm_directives=False)

    def __call__(self, nb):
        super().__call__(nb)
        if getattr(nb, 'frontmatter_', None) and nb.cells[0].cell_type == 'raw': nb.cells[0].cell_type = 'markdown'


def local_libraries(cfg) -> tuple[str, ...]:
    "Names of the project's declared `nbdev` symbol indexes in `pyproject.toml`."
    proj = Path(cfg.config_file).read_toml().get('project', {})
    return tuple(proj.get('entry-points', {}).get('nbdev', {}))


def octavo_config(root: str | Path) -> dict:
    "Read `octavo.yml` from `root`, raising `FileNotFoundError` if absent."
    if not (p := Path(root)/CFG_FILE).is_file(): raise FileNotFoundError(p)
    return read_cfg(root)


def _proc_nb(job):
    root, rel, libs = job
    return rel, ipynb2md(root/rel, nbproc=OctavoProc(local_libs=libs))


def octavo_docs(
    path: str = None, # Path to the project or its notebooks
    output: str = None, # Optional output directory override (defaults to `octavo.yml` or `cfg.doc_path`)
    n_workers: int = defaults.cpus, # Parallel notebook preprocessing workers (0 or 1: serial)
):
    "Build nbdev documentation with Octavo and run `post_docs`."
    cfg = get_config(path)
    settings = {'output': cfg.doc_path, **octavo_config(cfg.nbs_path)}
    if output: settings['output'] = Path(output).expanduser().resolve()
    libs, excl = local_libraries(cfg), settings.get('exclude')
    with working_directory(cfg.config_path):
        nbs = source_files(cfg.nbs_path, excl).filter(lambda o: o.endswith('.ipynb'))
        if n_workers > 1 and len(nbs) > 1:
            jobs = [(cfg.nbs_path, rel, libs) for rel in nbs]
            nb_pages = [Page(rel, md) for rel, md in parallel(_proc_nb, jobs, n_workers=min(n_workers, len(nbs)),
                method='spawn' if sys.platform == 'win32' else 'forkserver', progress=False)]
            site = Site.from_dir(cfg.nbs_path, doc_renderer=show_doc, **{**settings, 'exclude': [*L(excl), '*.ipynb']})
            if excl is None: site.settings.pop('exclude', None)
            else: site.settings['exclude'] = excl
            if any(p.dest == 'index.html' for p in nb_pages): site.pages = L(p for p in site.pages if p.dest != 'index.html')
            site.pages = L(nb_pages) + site.pages
        else: site = Site.from_dir(cfg.nbs_path, nbproc=OctavoProc(local_libs=libs), doc_renderer=show_doc, **settings)
        if (miss := site.build()): print(miss)
        out = resolve_output(cfg.nbs_path, site.settings.get('output'))
        for cmd in listify(cfg.post_docs): subprocess.run(cmd, cwd=out, shell=True, check=True)


def octavo_preview(
    path: str = None, # Path to the project or its notebooks
    port: int = None, # HTTP port (defaults to 8000)
    host: str = None, # Bind address (defaults to `localhost`)
    no_browser: bool = False, # Do not open a browser
):
    "Serve Octavo documentation locally and rebuild via `nbdev-docs` when project files change."
    cfg = get_config(path)
    root = cfg.config_path.resolve()
    out = resolve_output(cfg.nbs_path, octavo_config(cfg.nbs_path).get('output', cfg.doc_path))
    serve_preview(root, out, ['nbdev-docs', '--path', str(root)],
        port=8000 if port is None else port, host=host or 'localhost', no_browser=no_browser)


def doc_link(
    target: str, # Link target to rewrite
    base: str, # Hosted documentation base URL
    nbdir: str = '.', # Directory of the source notebook relative to `nbs_path`
) -> str:
    "Convert a relative documentation link to its hosted URL."
    u = urlsplit(target)
    p = Path(u.path)
    if u.scheme or u.netloc or p.suffix not in ('.ipynb', '.qmd', '.md', '.html', '.txt'): return target
    if p.suffix == '.ipynb': p = nbpath2html(p)
    elif p.suffix in ('.qmd', '.md'): p = p.with_suffix('.html')
    path = urljoin(nbdir.rstrip('/') + '/', p.as_posix()).lstrip('/')
    return urljoin(base.rstrip('/') + '/', urlunsplit(('', '', path, u.query, u.fragment)))


def octavo_readme(
    path: str = None, # Path to the project or its notebooks
    chk_time: bool = False, # Only build if the source notebook is newer
    contributing: bool = False, # Render `CONTRIBUTING.md` instead of `README.md`
):
    "Render `README.md` or `CONTRIBUTING.md` from a notebook's stored outputs without Quarto."
    cfg = get_config(path)
    nbname = cfg.get('contributing_nb', 'contributing.ipynb') if contributing else cfg.readme_nb
    root = Path(path).absolute() if path else cfg.nbs_path
    src = root/nbname
    if not src.exists(): src = cfg.nbs_path/nbname
    if not src.exists(): return
    dest = cfg.config_path/('CONTRIBUTING.md' if contributing else 'README.md')
    if chk_time and _doc_mtime_not_older(dest, src): return
    with working_directory(cfg.config_path):
        proc = OctavoProc(strip_libs=local_libraries(cfg))
        doc = md2doc(ipynb2md(src, nbproc=proc, html1st=False))
        head = f'# {doc.meta["title"]}\n\n' if doc.meta.get('title') else ''
        if desc := doc.meta.get('description'): head += f'{desc}\n\n'
        try: nbdir = src.parent.resolve().relative_to(cfg.nbs_path.resolve()).as_posix()
        except ValueError: nbdir = '.'
        link = partial(doc_link, base=cfg.doc_url, nbdir=nbdir) if not contributing and cfg.doc_host else None
        md2gfm(head + _prep_md(doc.body, 'md'), dest=dest, imgdir=cfg.config_path/f'{src.stem}_files', raw=('md', 'html'), link=link)


_script_fm = re.compile(r'\A(?P<q>"{3}|\'{3})---\n(?P<fm>.*?)\n---(?P=q)', re.DOTALL)

def _script_md(m): return f"---\n{m.group('fm')}\n---\n"


def repl_script_frontmatter_keys(s: str) -> str:
    "Normalize a render script's leading YAML docstring (`subtitle`/`summary` -> `description`) for Octavo."
    if not (m := _script_fm.match(s)): return s
    old = _script_md(m)
    new = repl_frontmatter_keys(old)
    return s if new == old else m.group('q') + new.rstrip('\n') + m.group('q') + s[m.end():]


def _octavo_output(nbs_path: Path, qy: dict, ny: dict) -> str | None:
    out_dir = (ny.get('project', {}) or {}).get('output-dir') or (qy.get('project', {}) or {}).get('output-dir')
    if not out_dir: return None
    cfg = get_config(nbs_path)
    out_dir = (cfg.config_path/Path(out_dir).expanduser()).resolve()
    return None if out_dir == cfg.doc_path.resolve() else os.path.relpath(out_dir, nbs_path.resolve()).replace(os.sep, '/')


def _octavo_sidebar(nbs_path: Path) -> dict:
    p = nbs_path/'sidebar.yml'
    if not get_config(nbs_path).custom_sidebar or not p.exists(): return {}
    return quarto_sidebar(nested_idx(yaml.safe_load(p.read_text()) or {}, 'website', 'sidebar') or {}, p)


def _create_octavo_cfg(nbs_path: str | Path) -> dict:
    nbs_path = Path(nbs_path).resolve()
    qy, ny = read_quarto_config(nbs_path/'_quarto.yml'), read_quarto_config(nbs_path/'nbdev.yml')
    cfg = quarto_config(qy, nbs_path, overrides=ny) | _octavo_sidebar(nbs_path)
    if (out := _octavo_output(nbs_path, qy, ny)) is not None: cfg['output'] = out
    return cfg


def _default_octavo_cfg(cfg) -> dict:
    d = {'math': 'dollars', 'title': cfg.get('title') or cfg.lib_name}
    if host := cfg.get('doc_host'): d['site-url'] = f'{host.rstrip("/")}{cfg.get("doc_baseurl", "")}'.rstrip('/')
    if desc := cfg.get('description'): d['description'] = desc
    d.update({'open-graph': True, 'twitter-card': True, 'toc': True})
    if url := cfg.get('git_url'): d['tools'] = [dict(icon='github', href=url, label='GitHub')]
    return d


def write_octavo_yml(
    path: str | Path = None, # Project or notebooks path (defaults to current project)
) -> Path:
    "Write `octavo.yml` in `nbs_path` from `pyproject.toml` if it does not already exist."
    cfg = get_config(path)
    p = cfg.nbs_path/CFG_FILE
    if not p.exists(): p.write_text(yaml.safe_dump(_default_octavo_cfg(cfg), sort_keys=False))
    return p


@call_parse
def nbdev_migrate_octavo(
    path: str = None, # Documentation directory (defaults to configured `nbs_path`)
):
    "Migrate a Quarto-era nbdev project to Octavo in place."
    root = Path(get_config().nbs_path if path is None else path).expanduser()
    if not (root/CFG_FILE).exists() and not (root/'_quarto.yml').is_file() and (root/'nbdev.yml').is_file():
        if cfg := _create_octavo_cfg(root): (root/CFG_FILE).write_text(yaml.safe_dump(cfg, sort_keys=False))
    scripts = source_files(root).map(lambda o: root/o).filter(lambda p: p.name.endswith('.qmd.py'))
    script_moves = {p: p.with_name(p.name.removesuffix('.qmd.py') + '.md.py') for p in scripts}
    moves = migrate_quarto(root, config=_create_octavo_cfg, extra_keys=NBDEV_KEYS, extra_moves=script_moves)
    for p in script_moves.values():
        migrate_md_file(p, [repl_script_frontmatter_keys])
        if m := _script_fm.match(p.read_text()): report_page_keys(p, extra_keys=NBDEV_KEYS, metadata=frontmatter(_script_md(m))[0])
    for old, new in moves.items(): print(f'{old} -> {new}')
