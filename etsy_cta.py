"""Printable-version call-to-action boxes linking to the WorkshopCharts Etsy listings.

One box per page at most. `cta_for(url)` returns the box for a site path or ''.
Listing ids are Etsy listing ids; https://www.etsy.com/listing/<id> only works once the
listing is published.
"""
from html import escape

SHOP = 'https://www.etsy.com/shop/WorkshopCharts'
IMG_BASE = '/printables'

# key: (listing id, image file stem, title, one-line description)
PRODUCTS = {
    'poster': ('4632873576', 'pipe-schedule-poster', 'Pipe Schedule Chart Poster, 24×36',
               'OD, wall, ID and weight for Schedule 40, 80 and 160, NPS 1/8 to 24, in inches and millimetres.'),
    'booklet': ('4632867787', 'fitting-booklet', 'Buttweld Fitting Dimensions Booklet, 12 pages',
                'Elbows, return bends, tees, reducers and caps, NPS 1/2 to 24, with a cut length formula.'),
    'flange': ('4632874402', 'flange-card', 'Flange Bolt Pattern Card, 6×4',
               'Bolt circles and stud sizes for Class 150, 300 and 600 flanges, NPS 1/2 to 24, on one pocket card.'),
    'bundle': ('4632874712', 'bundle', 'Pipe Fitter Chart Bundle',
               'The pipe schedule poster, the fitting dimensions booklet and the flange card in one download, '
               'for less than buying them separately.'),
}
BUNDLE = 'bundle'
# (match, product key): match is an exact path ('/x/') or a prefix ending in '*'
RULES = [
    ('/', 'bundle'),
    ('/pipes/*', 'poster'),
    ('/reference/schedule-chart/', 'poster'), ('/reference/pipe-weight-chart/', 'poster'),
    ('/reference/stainless-pipe-schedules/', 'poster'), ('/reference/nps-dn-conversion/', 'poster'),
    ('/guides/pipe-wall-thickness-calculation/', 'poster'), ('/guides/pipe-schedule-explained/', 'poster'),
    ('/guides/nps-vs-dn-explained/', 'poster'),
    ('/compare/schedule-*', 'poster'), ('/compare/std-vs-xs/', 'poster'), ('/compare/xs-vs-xxs/', 'poster'),
    ('/fittings/*', 'booklet'),
    ('/compare/long-radius-vs-short-radius-elbow/', 'booklet'),
    ('/compare/concentric-vs-eccentric-reducer/', 'booklet'),
    ('/compare/90-degree-vs-45-degree-elbow/', 'booklet'),
    ('/flanges/*', 'flange'),
    ('/reference/flange-bolt-chart/', 'flange'), ('/reference/flange-face-types/', 'flange'),
    ('/guides/flange-bolt-torque/', 'flange'), ('/guides/flange-face-types/', 'flange'),
    ('/compare/raised-face-vs-ring-type-joint/', 'flange'),
    ('/compare/class-*', 'flange'), ('/compare/weld-neck-vs-*', 'flange'), ('/compare/lap-joint-*', 'flange'),
    ('/compare/slip-on-vs-threaded-flange/', 'flange'), ('/compare/socket-weld-vs-threaded-flange/', 'flange'),
]


def _href(listing_id):
    return f'https://www.etsy.com/listing/{listing_id}'


def render(key):
    lid, img, title, desc = PRODUCTS[key]
    if key == BUNDLE:
        second = f'<a class="wc-s" href="{SHOP}" target="_blank" rel="noopener">See every chart in the shop</a>'
    else:
        blid = PRODUCTS[BUNDLE][0]
        second = (f'<a class="wc-s" href="{_href(blid)}" target="_blank" rel="noopener">'
                  'Or get all three charts in the bundle</a>')
    return ('<aside class="wc-cta" aria-label="Printable version">'
            f'<img src="{IMG_BASE}/{img}.webp" alt="{escape(title)}" width="480" height="360" loading="lazy">'
            '<div><p class="wc-k">Printable version</p>'
            f'<p class="wc-t">{escape(title)}</p>'
            f'<p class="wc-d">{escape(desc)} Instant PDF download from our Etsy shop.</p>'
            f'<p class="wc-a"><a class="wc-b" href="{_href(lid)}" target="_blank" rel="noopener">Get it on Etsy</a>'
            f'{second}</p></div></aside>')


def product_for(path):
    for match, key in RULES:
        if match.endswith('*'):
            if path.startswith(match[:-1]):
                return key
        elif path == match:
            return key
    return None


def cta_for(path):
    key = product_for(path)
    return render(key) if key else ''
