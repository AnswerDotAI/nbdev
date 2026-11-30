from fastcore.foundation import L, star
from nbdev import qmd

def img(fname, classes=None, **kwargs): return qmd.img(f"images/{fname}", classes=classes, **kwargs)

industries = L(('netflix.svg', dict(height=26, relative=('top', 1))),
    ('transform.svg', dict(height=26, relative=('bottom', 1))),
    ('outerbounds.svg', dict(height=26, relative=('bottom', 1))),
    ('novetta.svg', dict(height=30, relative=('top', 1))),
    ('amd.svg', dict(height=22)),
    ('overstory.png', dict(height=26)),
    ('bom.png', dict(height=46)),
    ('lyft.svg', dict(height=34)))

features = L(('docs', 'Beautiful technical documentation and scientific articles with Octavo'),
    ('testing', 'Out-of-the-box continuous integration with GitHub Actions'),
    ('packaging', 'Publish code to PyPI and conda, and prose to GitHub Pages'),
    ('vscode', 'Two-way sync with your favourite IDEs'),
    ('jupyter', 'Write prose, code, and tests in notebooks — no context-switching'),
    ('git', 'Git-friendly notebooks: human-readable merge conflicts; no unwanted metadata'))

testms = L(
    ('chris-lattner.png', 'Chris Lattner', 'Inventor of Swift and LLVM', 'I really do think [nbdev] is a huge step forward for programming environments.'),
    ('fernando-pérez.jpeg', 'Fernando Pérez', 'Creator of Jupyter', '[nbdev] should be celebrated and used a lot more — I have kept a tab with your original nbdev blog post open for months in Chrome because of how often I refer to it and point others to this work.'),
    ('david-berg.jpeg', 'David Berg', 'Software Engineer, Netflix', 'Prior to using nbdev, documentation was the most cumbersome aspect of our software development process… Using nbdev allows us to spend more time creating rich prose around the many code snippets guaranteeing the whole experience is robust.<br><br>nbdev has turned what was once a chore into a natural extension of the notebook-based testing we were already doing.'),
    ('erik-gaasedelen.jpeg', 'Erik Gaasedelen', 'Software Engineer, Lyft', 'I use this in production at my company. It’s an awesome tool… nbdev streamlines everything so I can write docs, tests, and code all in one place… The packaging is also really well thought out.<br><br>From my point of view it is close to a Pareto improvement over traditional Python library development.'),
    ('roxanna-pourzand.jpeg', 'Roxanna Pourzand', 'Product Manager, Transform', 'We’re so excited about using nbdev. Our product is technical so our resulting documentation includes a lot of code-based examples. Before nbdev, we had no way of maintaining our code examples and ensuring that it was up-to-date for both command inputs and outputs. It was all manual. With nbdev, we now have this under control in a sustainable way. Since we’ve deployed these docs, we also had a situation where we were able to identify a bug in one of our interfaces, which we found by seeing the error that was output in the documentation.'),
    ('hugo-bowne-anderson.jpeg', 'Hugo Bowne-Anderson', 'Head of Developer Relations, Outerbounds', 'Nbdev has transformed the way we write documentation. Gone are the days of worrying about broken code examples when our API changes or due to human errors associated with copying & pasting code into markdown files. The authoring experience of nbdev is also powerful, allowing us to write prose and live code in a unified interface, which allows more experimentation with technical content. On top of this,  nbdev allows us to include unit tests in our documentation which mitigates the burden of maintaining the docs over time.'))

def feature(im, desc): return qmd.div(f"{img(im+'.svg')}\n\n{desc}\n", 'feature')

def testm(im, nm, detl, txt):
    return qmd.div(f'{img(im, link=True)}\n\n<p class="testimonial-name">{nm}</p>\n<p class="testimonial-role">{detl}</p>\n<p class="testimonial-quote">{txt}</p>', 'testimonial')

def industry_grid(): return qmd.div('\n\n'.join(img(im, **kw) for im, kw in industries), 'industry-grid')
def feature_grid(): return qmd.div('\n'.join(features.map(star(feature))), 'feature-grid')
def testimonial_grid(): return qmd.div('\n'.join(testms.map(star(testm))), ['content-block', 'testimonial-grid'])
