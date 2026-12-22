#!/usr/bin/env python3
"""Generate crawlable localized pages using only the Python standard library."""
from pathlib import Path
import html
import hashlib
import json
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = json.loads((ROOT/'content/site.json').read_text())
ORIGIN = SITE['origin'].rstrip('/')
origin_parts = urlsplit(ORIGIN)
assert origin_parts.scheme == 'https' and origin_parts.hostname and not origin_parts.path and not origin_parts.query and not origin_parts.fragment and not origin_parts.username, 'Set a plain HTTPS origin in content/site.json.'
STORE_DATA = json.loads((ROOT/'content/app-store.json').read_text())
STORE = 'https://apps.apple.com/app/id6755106853'
def blog_campaign(lang, suffix):
    """App Store Connect campaign token (ct) of a blog page. Every guide gets its own from its slug, so a new
    guide is a separate campaign with nothing to set up: App Store Connect lists it by itself once the link has
    brought 5 first-time downloads. The lists of guides share 'blog'. Tokens are permanent: a changed token
    starts a new campaign. Apple allows 30 characters, so a long slug becomes its beginning plus a short hash.
    The same rule lives in blog/src/utils/campaign.mjs of the Expensa site; keep them identical."""
    slug = suffix.removeprefix('blog/').strip('/')
    if not slug: return 'blog'
    if lang != 'en': slug = f'{lang}-{slug}'  # one slug in every language here
    full = f'blog-{slug}'
    if len(full) <= 30: return full
    return f'blog-{slug[:18].rstrip("-")}-{hashlib.sha1(slug.encode()).hexdigest()[:6]}'

def tag_store_links(out, lang, suffix):
    """Puts the page's campaign on every link to our own store page; links to other apps stay as they are."""
    query = f'pt=127454389&ct={blog_campaign(lang, suffix)}&mt=8'
    out = out.replace(f'href="{STORE}"', f'href="{E(f"https://apps.apple.com/app/apple-store/id6755106853?{query}")}"')
    # The same page under another address, such as a regional one cited as a source.
    return re.sub(r'href="(https://apps\.apple\.com/[^"?]*/id6755106853)(?:\?(?!pt=)[^"]*)?"', lambda m: f'href="{m[1]}?{E(query)}"', out)
UPDATED = SITE['content_updated']
# Every locale gets the homepage, support and privacy. Blog guides and the press kit exist only in
# FULL_LANGS; other locales link to the English versions of those pages.
LOCALES = {
    'en': {'label':'English', 'og':'en_US', 'font':'latin'},
    'uk': {'label':'Українська', 'og':'uk_UA', 'font':'cyrillic'},
    'de': {'label':'Deutsch', 'og':'de_DE', 'font':'latin'},
    'fr': {'label':'Français', 'og':'fr_FR', 'font':'latin'},
    'es': {'label':'Español', 'og':'es_ES', 'font':'latin'},
    'pt': {'label':'Português (Brasil)', 'og':'pt_BR', 'font':'latin', 'tag':'pt-BR'},
    'pl': {'label':'Polski', 'og':'pl_PL', 'font':'latin'},
    'cs': {'label':'Čeština', 'og':'cs_CZ', 'font':'latin'},
    'tr': {'label':'Türkçe', 'og':'tr_TR', 'font':'latin'},
    'ja': {'label':'日本語', 'og':'ja_JP', 'font':'latin'},
    'zh': {'label':'简体中文', 'og':'zh_CN', 'font':'latin', 'tag':'zh-Hans'},
    'hi': {'label':'हिन्दी', 'og':'hi_IN', 'font':'latin'},
}
LANGS = tuple(LOCALES)
FULL_LANGS = ('en', 'uk')

def tag(lang):
    """BCP 47 tag for html lang, hreflang and inLanguage; the URL path keeps the short code."""
    return LOCALES[lang].get('tag', lang)
E = html.escape
# Each guide lives in content/articles/<slug>/{en,uk}.html; drafts stay out of the build.
ARTICLES = sorted((a for a in json.loads((ROOT/'content/articles/articles.json').read_text())['articles'] if a['status']=='published'),
                  key=lambda a: a['published'], reverse=True)
FEATURED = next(a for a in ARTICLES if a.get('featured'))
PRESS = json.loads((ROOT/'content/press.json').read_text())
MONTHS = {'en':('January','February','March','April','May','June','July','August','September','October','November','December'),
          'uk':('січня','лютого','березня','квітня','травня','червня','липня','серпня','вересня','жовтня','листопада','грудня')}

def human_date(lang, iso):
    year,month,day=(int(part) for part in iso.split('-'))
    name=MONTHS[lang][month-1]
    return f'{name} {day}, {year}' if lang=='en' else f'{day} {name} {year} року'

def rfc822(iso):
    import datetime
    return datetime.date.fromisoformat(iso).strftime('%a, %d %b %Y 07:00:00 GMT')

def asset(path):
    version=hashlib.sha256((ROOT/path.lstrip('/')).read_bytes()).hexdigest()[:10]
    return f'{path}?v={version}'

def brand_icon():
    return (f'<span class="brand-icon" aria-hidden="true">'
            f'<img class="brand-icon__background" src="{asset("/images/brand/background.png")}" width="256" height="256" alt="">'
            f'<img class="brand-icon__star" src="{asset("/images/brand/star.svg")}" width="256" height="256" alt="">'
            f'</span>')

def home(lang):
    return '/' if lang == 'en' else f'/{lang}/'

def page_langs(suffix):
    return FULL_LANGS if suffix.startswith(('blog/','press/')) else LANGS

def url(lang, suffix=''):
    return home(lang if lang in page_langs(suffix) else 'en') + suffix

def dump(value):
    return json.dumps(value, ensure_ascii=False).replace('<', '\\u003c')

def app_schema(c):
    return {'@type':'SoftwareApplication','@id':ORIGIN+'/#app','name':'Wonderfall',
            'alternateName':STORE_DATA['name'],'identifier':STORE_DATA['bundle_id'],
            'url':ORIGIN+'/', 'downloadUrl':STORE,'applicationCategory':'EntertainmentApplication',
            'sameAs':STORE,'image':ORIGIN+'/images/wonderfall-icon.png',
            'operatingSystem':f'macOS {STORE_DATA["minimum_os"]} or later',
            'description':c['released_description'],
            'featureList':c['released_features'],'author':{'@id':ORIGIN+'/#andrew'},
            'offers':{'@type':'Offer','url':STORE_DATA['offer']['url'],
                      'price':STORE_DATA['offer']['price'],'priceCurrency':STORE_DATA['offer']['currency']}}

def navigation(c, suffix='', preview=False):
    lang=c['lang']; ui=c['navigation_ui']
    links=''.join(f'<a href="{url(lang)}#{anchor}">{E(label)}</a>' for anchor,label in zip(('effects','features','faq'),c['nav'][:3]))
    current=' aria-current="page"' if suffix=='blog/' else ''
    links+=f'<a href="{url(lang,"blog/")}"{current}>{E(c["nav"][3])}</a>'
    mobile_items=[(f'{url(lang)}#{anchor}',label,'') for anchor,label in zip(('effects','features','faq'),c['nav'][:3])]
    mobile_items.extend([(url(lang,'blog/'),c['nav'][3],current),(STORE,c['short_cta'],'')])
    mobile_links=''.join(f'<li class="pill-col"><a class="pill-link" href="{href}"{state}><span class="pill-label">{E(label)}</span></a></li>' for href,label,state in mobile_items)
    languages=''.join(f'<a href="{url(locale,suffix)}" lang="{tag(locale)}" hreflang="{tag(locale)}"'+(' aria-current="page"' if locale==lang else '')+f'>{LOCALES[locale]["label"]}</a>' for locale in page_langs(suffix))
    return f'''<header class="site-navigation{' has-hero' if preview else ''}" data-site-navigation data-nav-motion="{asset('/js/mobile-menu.js')}">
<nav class="site-navigation__capsule" aria-label="{E(ui['main'])}">
<a class="site-navigation__brand" href="{url(lang)}" aria-label="Wonderfall, {E(ui['home'])}" data-brand-link>{brand_icon()}<span class="site-navigation__wordmark">Wonderfall</span></a>
<div class="site-navigation__links">{links}</div>
<button class="site-navigation__toggle" type="button" data-nav-toggle hidden aria-label="{E(ui['menu'])}" aria-expanded="false" aria-controls="site-mobile-menu"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path class="nav-menu-lines" d="M3 5h14M3 10h14M3 15h14"/><path class="nav-menu-close" d="m5 5 10 10M15 5 5 15"/></svg></button>
<a class="site-navigation__download" href="{STORE}"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.05 12.536c.027 3.143 2.757 4.188 2.787 4.2-.023.074-.436 1.49-1.438 2.952-.866 1.264-1.765 2.523-3.18 2.55-1.39.026-1.838-.824-3.428-.824-1.589 0-2.086.798-3.402.85-1.366.052-2.406-1.366-3.28-2.625-1.785-2.576-3.149-7.28-1.317-10.455.91-1.576 2.536-2.574 4.3-2.6 1.344-.026 2.612.902 3.429.902.816 0 2.349-1.115 3.956-.951.672.028 2.56.271 3.773 2.047-.098.061-2.253 1.31-2.2 3.954ZM14.453 4.93c.726-.879 1.214-2.102 1.08-3.32-1.047.042-2.313.698-3.064 1.577-.673.777-1.263 2.022-1.104 3.216 1.167.09 2.36-.593 3.088-1.473Z"/></svg>{E(c['short_cta'])}</a>
</nav>
<details class="site-navigation__language" data-nav-language><summary class="site-navigation__round" aria-label="{E(ui['language'])}: {lang.upper()}" aria-expanded="false">{lang.upper()}</summary><div class="site-navigation__languages">{languages}</div></details>
<div class="site-navigation__mobile bubble-menu-items" id="site-mobile-menu" data-nav-menu hidden><nav aria-label="{E(ui['sections'])}"><ul class="pill-list">{mobile_links}</ul></nav></div>
<noscript><nav class="site-navigation__fallback" aria-label="{E(ui['sections'])}">{links}</nav></noscript>
</header>'''

def page(c, suffix, *args, **kwargs):
    out=_page(c, suffix, *args, **kwargs)
    if suffix.startswith('blog/'):
        out=tag_store_links(out, c['lang'], suffix)
    return out

def _page(c, suffix, title, description, body, schemas=(), article=None, preview=False):
    lang=c['lang']; canonical=ORIGIN+url(lang,suffix)
    webpage={'@type':'WebPage','@id':canonical+'#page','url':canonical,'name':title,
             'description':description,'inLanguage':tag(lang),'isPartOf':{'@id':ORIGIN+'/#website'},
             'dateModified':UPDATED,'about':{'@id':ORIGIN+'/#app'}}
    if preview:webpage['mainEntity']={'@id':ORIGIN+'/#app'}
    graph=[{'@type':'WebSite','@id':ORIGIN+'/#website','name':'Wonderfall','alternateName':'SnowMyScreen',
            'url':ORIGIN+'/','inLanguage':[tag(locale) for locale in LANGS],'publisher':{'@id':ORIGIN+'/#andrew'}},
           {'@type':'Person','@id':ORIGIN+'/#andrew','name':'Andrew Sereda',
            'alternateName':'Andrii Sereda','url':'https://github.com/saintsereda',
            'sameAs':['https://x.com/andrew_sereda','https://www.threads.com/@saintsereda']},
           webpage, *schemas]
    alternates=''.join(f'<link rel="alternate" hreflang="{tag(locale)}" href="{ORIGIN+url(locale,suffix)}">' for locale in page_langs(suffix))
    other_locales=''.join(f'<meta property="og:locale:alternate" content="{LOCALES[locale]["og"]}">' for locale in page_langs(suffix) if locale!=lang)
    feed=url(lang,'blog/feed.xml')
    closing='data-closing-screen' in body
    feature_styles=''.join(f'<link rel="stylesheet" href="{asset(path)}">\n' for path in ('/css/features.css','/css/desktop-preview.css','/css/weather-switch.css')) if preview else f'<link rel="stylesheet" href="{asset("/css/desktop-preview.css")}">\n' if closing else ''
    hero_atmosphere='<div class="hero-atmosphere" aria-hidden="true"></div>\n' if preview else ''
    shooting_stars='<div class="shooting-stars" data-shooting-stars aria-hidden="true"></div>' if preview else ''
    preview_script=''.join(f'<script src="{asset(path)}" defer></script>' for path in ('/js/preview.js','/js/weather-switch.js','/js/preview-perspective.js','/js/features.js','/js/shooting-star.js','/js/reviews.js','/js/faq.js')) if preview else ''
    article_script=f'<script src="{asset("/js/article-media.js")}" defer></script>' if article else ''
    closing_script=f'<script src="{asset("/js/closing-screen.js")}" defer></script>' if closing else ''
    article_meta=f'<meta property="article:published_time" content="{article["published"]}T09:00:00+02:00"><meta property="article:modified_time" content="{article["updated"]}T09:00:00+02:00">' if article else ''
    return f'''<!doctype html>
<html lang="{tag(lang)}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(description)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
<link rel="canonical" href="{canonical}">{alternates}
<link rel="alternate" hreflang="x-default" href="{ORIGIN+url('en',suffix)}">
<meta property="og:type" content="{'article' if article else 'website'}"><meta property="og:site_name" content="Wonderfall">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(description)}">
<meta property="og:url" content="{canonical}"><meta property="og:locale" content="{c['locale']}">
{other_locales}
<meta property="og:image" content="{ORIGIN}/images/wonderfall-icon.png"><meta property="og:image:width" content="1024"><meta property="og:image:height" content="1024"><meta property="og:image:alt" content="{E(c['icon_alt'])}">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{E(title)}">
<meta name="twitter:description" content="{E(description)}"><meta name="twitter:image" content="{ORIGIN}/images/wonderfall-icon.png">
<meta name="twitter:image:alt" content="{E(c['icon_alt'])}">
{article_meta}
<link rel="icon" href="{asset('/images/favicon/favicon.ico')}"><link rel="apple-touch-icon" href="{asset('/images/favicon/apple-touch-icon.png')}">
<link rel="manifest" href="{asset('/images/favicon/site.webmanifest')}"><meta name="theme-color" content="{'#3983dc' if preview else '#f8f7f3'}">
<link rel="alternate" type="application/rss+xml" title="Wonderfall Blog ({lang})" href="{feed}">
<link rel="preload" href="/fonts/nunito-{LOCALES[lang]['font']}.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset('/css/site.css')}">
<link rel="stylesheet" href="{asset('/css/navigation.css')}">
<link rel="stylesheet" href="{asset('/css/brand-icon.css')}">
{feature_styles}<link rel="stylesheet" href="/css/cookies.css">
<script src="/js/analytics.js" defer></script>
<script src="/js/site-analytics.js" defer></script>
<script src="/js/cookie-banner.js" defer></script>
<script src="{asset('/js/navigation.js')}" defer></script>
<script src="{asset('/js/app-store-link.js')}" defer></script>
<script src="{asset('/js/brand-icon.js')}" defer></script>
<script src="{asset('/js/deal-popup.js')}" defer></script>
<script type="application/ld+json">{dump({'@context':'https://schema.org','@graph':graph})}</script>
{preview_script}{article_script}{closing_script}
</head>
<body class="{'home-page' if preview else 'inner-page'}">
<a class="skip-link" href="#main">{E(c['skip'])}</a>
{hero_atmosphere}{navigation(c,suffix,preview)}
<main id="main">{shooting_stars}{body}</main>
<footer class="footer wrap"><div><a class="brand" href="{url(lang)}" data-brand-link>{brand_icon()}Wonderfall</a><p>{E(c['footer_line'])}</p></div>
<nav aria-label="{E(c['footer_nav_label'])}">{footer_groups(c,lang)}</nav></footer>
</body></html>'''

def closing_screen(c, effect='closing'):
    """The closing call to action, on a MacBook display that rises from behind the footer."""
    media=json.loads((ROOT/'content/preview-videos.json').read_text())[effect]
    return (f'<section class="closing-screen" data-closing-screen aria-labelledby="closing-title"><div class="closing-screen__stage"><div class="closing-screen__device"><div class="closing-screen__display desktop-screen desktop-screen--video">'
        f'{desktop_menu_bar()}<video class="closing-screen__video" data-closing-video src="{E(media["src"])}" poster="{E(media["poster"])}" muted loop playsinline preload="none" aria-hidden="true"></video></div></div>'
        f'<div class="closing-screen__content"><h2 id="closing-title">{E(c["cta_title"]).replace(". ",".<br>")}</h2><p>{E(c["cta_text"])}</p><a class="button" href="{STORE}">{E(c["download"])}</a><p class="compat">{E(c["compat"])}</p></div></div></section>')

def media_figure(m, label, caption='', cover=False):
    classes='article-cover' if cover else 'article-media'
    text=f'<figcaption>{E(caption)}</figcaption>' if caption else ''
    return (f'<figure class="{classes}"><video data-article-video src="{asset(m["video"])}" poster="{asset(m["poster"])}" '
            f'muted loop playsinline preload="none" aria-label="{E(label)}"></video>{text}</figure>')

def with_media(article, a, lang):
    # Each inline video goes after the first paragraph of the section it illustrates.
    for m in a.get('inline',[]):
        start=article.index(f'<h2 id="{m["after"]}"')
        end=article.index('</p>',start)+len('</p>')
        if 'pair' in m:
            # Two square clips sit side by side, each with its own caption.
            figures=''.join(media_figure(p,p['caption'][lang],p['caption'][lang]) for p in m['pair'])
            html=f'<div class="article-media-pair">{figures}</div>'
        else:
            caption=m['caption'][lang]
            html=media_figure(m,caption,caption)
        article=article[:end]+html+article[end:]
    return article

def post_row(c, a):
    lang=c['lang']; href=url(lang,"blog/"+a["slug"]+"/"); text=a[lang]
    return f'<li class="post-row"><h2><a href="{href}">{E(text["title"])}</a></h2><p class="post-meta"><time datetime="{a["published"]}">{E(human_date(lang,a["published"]))}</time> · {read_minutes(a,lang)}</p><p>{E(text["description"])}</p></li>'

def read_minutes(a, lang):
    # Derive read time from actual content rather than a fixed estimate.
    article=(ROOT/'content/articles'/a['slug']/f'{lang}.html').read_text()
    words=len(re.sub('<[^>]+>',' ',article).split()); minutes=max(1,(words+179)//180)
    return f'{minutes} minute read' if lang=='en' else f'{minutes} хв читання'

def other_language(lang, suffix):
    other='uk' if lang=='en' else 'en'
    label='Читати українською' if lang=='en' else 'Read in English'
    return f'<a class="language-switch" href="{url(other,suffix)}" lang="{other}" hreflang="{other}">{label}</a>'

def macbase_badge(c, on_dark):
    """MacBase listing badge; the blue home footer needs the white-text variant."""
    src='https://macbase.app/badge/featured-on-macbase'+('-dark' if on_dark else '')+'.svg'
    return (f'<a class="footer-badge" href="https://macbase.app/apps/wonderfall?ref=badge" target="_blank" rel="noopener">'
            f'<img src="{src}" alt="{E(c["macbase_badge_alt"])}" width="225" height="72" loading="lazy" decoding="async"></a>')

def featured_on(c, on_dark):
    """Listing badges in their own band right above the footer."""
    return (f'<section class="featured-on wrap" aria-labelledby="featured-on-title"><h2 class="featured-on__title" id="featured-on-title">{E(c["featured_on"])}</h2>'
            f'<div class="footer-badges">{macbase_badge(c,on_dark)}{macpip_badge()}{foundrlist_badge()}{findly_badge()}</div></section>')

def macpip_badge():
    """MacPip listing badge."""
    return ('<a class="footer-badge" href="https://macpip.com/apps/wonderfall?ref=badge" target="_blank" rel="noopener">'
            '<img src="https://macpip.com/badge/wonderfall.svg" alt="Listed on MacPip" width="204" height="58" loading="lazy" decoding="async"></a>')

def foundrlist_badge():
    """FoundrList listing badge."""
    return ('<a class="footer-badge" href="https://foundrlist.com/product/wonderfall?utm_source=badge&amp;utm_medium=embed" target="_blank" rel="noopener">'
            '<img src="https://foundrlist.com/api/badge/wonderfall" alt="Featured on FoundrList" width="150" height="48" loading="lazy" decoding="async"></a>')

def findly_badge():
    """Findly.tools listing badge."""
    return ('<a class="footer-badge" href="https://findly.tools/wonderfall-desktop-effects?utm_source=wonderfall-desktop-effects" target="_blank" rel="noopener noreferrer">'
            '<img src="https://findly.tools/badges/findly-tools-badge-light.svg" alt="Featured on Findly.tools" width="175" height="55" loading="lazy" decoding="async"></a>')

def footer_group(key, title, *links):
    items=''.join(f'<li>{link}</li>' for link in links)
    return f'<div class="footer-group"><p class="footer-group__title" id="footer-{key}">{E(title)}</p><ul aria-labelledby="footer-{key}">{items}</ul></div>'

def footer_groups(c, lang):
    guides,product,legal,connect=c['footer_groups']
    anchors=[f'<a href="{url(lang)}#{anchor}">{E(label)}</a>' for anchor,label in zip(('effects','features','faq'),c['nav'][:3])]
    guide_group=footer_group('guides',guides,*(f'<a href="{url(lang,"blog/"+a["slug"]+"/")}">{E(a[lang]["footer_label"])}</a>' for a in ARTICLES)) if lang in FULL_LANGS else ''
    press=PRESS[lang]['footer_label'] if lang in PRESS else c['press_label']
    return (guide_group
        +footer_group('product',product,*anchors,f'<a href="{url(lang,"blog/")}">{E(c["nav"][3])}</a>',f'<a href="{url(lang,"support/")}">{E(c["support"])}</a>',f'<a href="{STORE}">App Store</a>')
        +footer_group('legal',legal,f'<a href="{url(lang,"privacy.html")}">{E(c["privacy"])}</a>',f'<button type="button" data-cookie-settings>{E(c["cookie_settings"])}</button>')
        +footer_group('connect',connect,f'<a href="mailto:hello@andrewsereda.com">{E(c["contact"])}</a>',f'<a href="{url(lang,"press/")}">{E(press)}</a>','<a href="https://x.com/andrew_sereda">X</a>','<a href="https://www.threads.com/@saintsereda">Threads</a>'))

MENU_EFFECT_SYMBOLS = {'snow':'snowflake', 'rain':'cloud.rain', 'leaves':'leaf',
                       'petals':'camera.macro', 'fireflies':'sparkles'}

def menu_symbol_asset(symbol):
    return asset('/images/menu-bar/'+symbol+'.png')

def desktop_menu_bar(app_symbol='snowflake'):
    """Native SF Symbols exported by export_menu_bar_symbols.swift, with AppDelegate's effect icons."""
    def icon(symbol, role, app=False):
        data=(ROOT/'images/menu-bar'/f'{symbol}.png').read_bytes()
        width=int.from_bytes(data[16:20], 'big'); height=int.from_bytes(data[20:24], 'big')
        classes='desktop-menu__apple' if role=='apple' else 'desktop-menu__icon desktop-menu__icon--'+role
        extra=' data-desktop-app-icon' if app else ''
        return f'<img class="{classes}" src="{menu_symbol_asset(symbol)}" width="{width}" height="{height}" alt=""{extra}>'
    status=''.join(icon(symbol,role) for symbol,role in (
        ('wifi','wifi'),('speaker.wave.2.fill','volume'),('battery.100percent','battery'),
        ('magnifyingglass','spotlight'),('switch.2','control-center')))
    return f'<div class="desktop-menu" aria-hidden="true">{icon("apple.logo","apple")}<div class="desktop-menu__status"><span class="desktop-menu__app">{icon(app_symbol,"effect",True)}</span>{status}</div></div>'

def feature_showcase(c):
    f=c['showcase']
    media=json.loads((ROOT/'content/feature-media.json').read_text())
    primary=(('cleaning','cleaning'),('garlands','garland'),('images','images'),('placement','placement'))
    assert set(media)=={key for key,_ in primary}, 'Configure the four feature media slots.'

    def symbol(name, classes):
        return f'<img class="{classes}" src="{asset("/images/features/symbols/"+name+".png")}" width="32" height="32" alt="" decoding="async">'

    variants={
        'cleaning':(('snow','cleaning_snow'),('leaves','cleaning_leaves'),('rain','cleaning_rain')),
        'placement':(('over','placement_over'),('desktop','placement_desktop'),('strip','placement_strip')),
    }
    for key, choices in variants.items():
        assert set(media[key])=={name for name,_ in choices}, f'{key}: configure every choice.'
        for name,_ in choices:
            entry=media[key][name]
            assert set(entry)=={'src','poster'}, f'{key}.{name}: use src and poster.'
            for field,path in entry.items():
                assert isinstance(path,str), f'{key}.{name}.{field}: use a local path or empty string.'
                if path:
                    assert path.startswith('/') and (ROOT/path.lstrip('/')).is_file(), f'Missing {key}.{name} media: {path}'
    for key in ('garlands',):
        assert set(media[key])=={'src','poster'}, f'{key}: use src and poster.'
        for field,path in media[key].items():
            assert isinstance(path,str) and path.startswith('/') and (ROOT/path.lstrip('/')).is_file(), f'Missing {key} media: {path}'
    assert media['images']=={'type':'interactive'}

    def switcher(key, choices, label, selected):
        buttons=[]
        for name,text_key in choices:
            entry=media[key][name]
            paths=''.join(f' data-{field}="{E(asset(path) if path else "")}"' for field,path in entry.items())
            alt_key=f'cleaning_{name}_alt' if key=='cleaning' else f'placement_{name}_description'
            alt=f' data-alt="{E(f[alt_key])}"'
            if key=='cleaning':
                tool={'snow':'shovel','leaves':'broom','rain':'squeegee'}[name]
                icon=f'<img class="feature-tool-icon" src="{asset("/images/features/tools/"+tool+".png")}" alt="" width="64" height="64" loading="lazy" decoding="async">'
            else:
                image={'over':'over-windows','desktop':'desktop-only','strip':'top-strip'}[name]
                icon=f'<span class="feature-placement-icon" aria-hidden="true"><img src="{asset("/images/features/placement/"+image+".png")}" alt="" width="40" height="40" loading="lazy" decoding="async"></span>'
            buttons.append(f'<button type="button" data-feature-choice="{name}"{paths}{alt} aria-pressed="{str(name==selected).lower()}">{icon}<span>{E(f[text_key])}</span></button>')
        classes='feature-switcher feature-switcher--tools' if key=='cleaning' else 'feature-switcher feature-switcher--placement'
        return f'<div class="{classes}" role="group" aria-label="{E(f[label])}">{"".join(buttons)}</div>'

    def video_content(key):
        entry=media[key][variants[key][0][0]] if key in variants else media[key]
        poster=entry['poster']
        src=entry['src']
        alt=f['cleaning_snow_alt'] if key=='cleaning' else f['garland_media_alt'] if key=='garlands' else f['placement_over_description']
        preview=''
        if key=='garlands':
            bulbs=''.join(f'<span style="--bulb:{index}" aria-hidden="true"></span>' for index in range(16))
            preview=f'<div class="garland-preview" data-garland-preview aria-hidden="true"{" hidden" if src else ""}><div class="garland-preview__wallpaper"></div><div class="garland-preview__lights">{bulbs}</div></div>'
        image=f'<img class="feature-media__image" data-feature-image src="{asset(poster)}" alt="{E(alt)}" loading="lazy" decoding="async"' + ('' if poster and not src else ' hidden') + '>' if key in ('cleaning','placement') else ''
        video=f'<video class="feature-media__video" data-feature-video{f" src={chr(34)}{asset(src)}{chr(34)}" if src else ""}{f" poster={chr(34)}{asset(poster)}{chr(34)}" if poster else ""} muted loop playsinline preload="none" aria-label="{E(alt)}"' + ('' if src else ' hidden') + '></video>'
        return preview+image+video

    def custom_content():
        upload=f'<label class="feature-upload"><input type="file" accept="image/png,image/jpeg,image/webp" data-custom-file><span>{E(f["image_choose"])}</span></label>'
        status=f'<span class="visually-hidden" data-custom-status data-error="{E(f["image_file_error"])}" data-ready="{E(f["image_ready"])}" role="status"></span>'
        return f'<div class="custom-preview" data-custom-preview><div class="custom-preview__wallpaper" aria-hidden="true"></div><canvas data-custom-canvas aria-label="{E(f["images_media_alt"])}"></canvas>{upload}{status}</div>'

    def media_slot(key):
        content=custom_content() if key=='images' else video_content(key)
        app_symbol={'images':'sparkles','placement':'switch.2'}.get(key)
        desktop=' desktop-screen desktop-screen--compact' if app_symbol else ''
        menu=desktop_menu_bar(app_symbol) if app_symbol else ''
        has_video=media[key][variants[key][0][0]]['src'] if key in variants else media[key]['src'] if key!='images' else ''
        return f'<div class="feature-media feature-media--{key}{desktop}" data-feature-media="{key}" data-feature-media-state="{"video" if has_video else "interactive" if key=="images" else "preview"}">{menu}<div class="feature-media__viewport">{content}</div></div>'

    def controls(key):
        if key=='cleaning': return switcher(key,variants[key],'cleaning_label','snow')
        if key=='garlands': return ''
        if key=='placement': return switcher(key,variants[key],'placement_label','over')

    stories=''.join(f'<article class="feature-story" data-feature="{key}" data-feature-presentation="media"><div class="feature-story__visual">{media_slot(key)}</div><div class="feature-story__copy"><h3>{E(f[prefix+"_title"])}</h3><p>{E(f[prefix+"_text"])}</p>{controls(key) if key in ("cleaning","placement") else ""}</div></article>' for key,prefix in primary)
    points=''.join(f'<li class="feature-point" data-feature="{key}" data-feature-presentation="point"><span class="feature-point__tile" aria-hidden="true">{symbol(icon,"feature-point__icon")}</span><div><h3>{E(f[key+"_title"])}</h3><p>{E(f[key+"_text"])}</p></div></li>' for key,icon in (('weather','cloud.sun'),('displays','desktopcomputer.and.macbook'),('motion','gear')))
    return f"""<section class="feature-showcase" id="features" aria-labelledby="features-title"><div class="wrap">
<div class="feature-showcase__heading"><h2 id="features-title">{E(f['title'])}</h2></div>
<ul class="feature-points">{points}</ul>
<div class="feature-stories">{stories}</div>
</div></section>"""

def product_overview(c):
    facts=''.join(f'<div><dt>{E(label)}</dt><dd>{E(value)}</dd></div>' for label,value in c['product_facts'])
    return f'''<section class="product-overview section wrap" aria-labelledby="product-title">
<div class="product-overview__copy"><h2 id="product-title">{E(c['product_title'])}</h2><p>{E(c['product_summary'])}</p><a class="text-link" href="{url(c['lang'],'blog/'+FEATURED['slug']+'/')}">{E(c['setup_link'])} <span aria-hidden="true">↗</span></a></div>
<div class="product-overview__details"><dl class="product-facts">{facts}</dl></div></section>'''

def reviews_section(c):
    ui=c['reviews_ui']; cards=[]
    for review in STORE_DATA['reviews']:
        stars=''.join('<svg viewBox="0 0 20 20" width="14" height="14" fill="currentColor"><path d="m10 1.5 2.5 5.3 5.8.8-4.2 4.1 1 5.8L10 14.8l-5.1 2.7 1-5.8L1.7 7.6l5.8-.8Z"/></svg>' for _ in range(review['rating']))
        rating=ui['rating'].format(rating=review['rating'])
        ellipsis='…' if review['is_excerpt'] else ''
        title=re.sub(r'(?<!\d)\.|\.(?!\d)|…','',review['title'])
        cards.append(f'''<figure class="review-card" data-review-id="{review['id']}"><h3 lang="{review['language']}">{E(title)}</h3><blockquote lang="{review['language']}" cite="{E(review['source'])}">{E(review['excerpt'])}{ellipsis}</blockquote><figcaption><div class="review-card__byline"><span>{E(review['author'])}</span><span class="review-card__stars" role="img" aria-label="{E(rating)}">{stars}</span></div><span class="review-card__source">App Store · {E(ui['country'])}</span></figcaption></figure>''')
    rating=STORE_DATA['ratings']
    value=f'{rating["value"]:.1f}'
    summary=ui['summary'].format(value=value.replace('.',c.get('decimal','.')),count=rating['count'])
    return f'''<section class="reviews-section section" id="reviews" aria-labelledby="reviews-title" data-reviews>
<div class="reviews-heading wrap"><div><h2 id="reviews-title">{E(ui['title'])}</h2><a class="reviews-summary" href="{E(rating['source'])}" title="{E(ui['checked'].format(date=STORE_DATA['checked_at']))}"><span aria-hidden="true">★</span> {E(summary)} <span aria-hidden="true">↗</span></a></div></div>
<div class="reviews-marquee" data-reviews-marquee role="group" aria-labelledby="reviews-title" tabindex="0"><div class="reviews-track" data-reviews-track>{''.join(cards)}</div></div></section>'''

def release_note(c):
    return f'<a class="hero-update" href="{url(c["lang"],"blog/wonderfall-1-6-3-cursor-effects/")}">{E(c["updates_released"])} →</a>'

def homepage(c):
    videos=json.loads((ROOT/'content/preview-videos.json').read_text())
    faq=''.join(f'<details><summary><span>{E(question)}</span><svg class="faq-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></summary><div class="faq-answer"><p>{E(answer)}</p></div></details>' for question,answer in c['faq'])
    def media_attrs(key):
        values=videos[key]
        for path in values.values():
            if path:
                assert path.startswith('/') and (ROOT/path.lstrip('/')).is_file(), f'Missing preview media: {path}'
        return ''.join(f' data-{attribute}="{E(path)}"' for attribute,path in [('video',values['src']),('poster',values['poster'])] if path)+f' data-menu-icon="{menu_symbol_asset(MENU_EFFECT_SYMBOLS[key])}"'
    buttons=''.join(f'<button class="theme-option theme-{key}" type="button" data-theme="{key}" data-description="{E(desc)}"{media_attrs(key)} aria-label="{E(name)}" aria-pressed="{"true" if key=="snow" else "false"}"><span class="theme-symbol" aria-hidden="true">{glyph}</span><span class="theme-name">{E(name)}</span></button>' for key,name,desc,glyph in c['themes'][:5])
    hero=f'<h1 class="hero__title">{E(c["hero_headline"])}</h1>'
    body=f'''<section class="hero hero-with-preview"><div class="wrap hero__inner">{release_note(c)}{hero}<p class="hero-copy">{E(c['intro'])}</p><div class="hero-actions"><a class="button" href="{STORE}">{E(c['download'])}</a></div><p class="compat">{E(c['compat'])}</p></div></section>
<section class="seasons-preview wrap" id="effects" aria-label="{E(c['screen_label'])}"><div class="preview video-preview" data-preview data-effect="snow"><div class="preview-media desktop-screen desktop-screen--video" role="group" aria-label="{E(c['screen_label'])}">{desktop_menu_bar()}<video class="effect-video desktop-screen__recording" data-effect-video src="{E(videos['snow']['src'] or '')}" poster="{E(videos['snow']['poster'] or '')}" muted loop playsinline preload="none" aria-label="{E(c['screen_label'])}"></video><div class="video-placeholder" data-video-placeholder hidden><span class="video-placeholder-mark" aria-hidden="true">▶</span><p class="video-placeholder-caption" data-video-caption>{E(c['themes'][0][1])}</p></div></div><div class="control-panel" hidden><div class="theme-picker" data-weather-switch role="group" aria-label="{E(c['preview_label'])}" hidden>{buttons}</div><p class="visually-hidden" data-theme-description aria-live="polite">{E(c['themes'][0][2])}</p></div></div></section>
{feature_showcase(c)}
{reviews_section(c)}
<div class="faq-region"><section class="section faq-section wrap" id="faq"><div><h2>{E(c['faq_title'])}</h2><a class="text-link" href="{url(c['lang'],'support/')}">{E(c['support'])} ↗</a></div><div class="faq-list">{faq}</div></section></div>
{product_overview(c)}
{featured_on(c,True)}{closing_screen(c)}'''
    faq_schema={'@type':'FAQPage','@id':ORIGIN+url(c['lang'])+'#faq','inLanguage':tag(c['lang']),
                'mainEntity':[{'@type':'Question','name':q,'acceptedAnswer':{'@type':'Answer','text':a}} for q,a in c['faq']]}
    return page(c,'',c['title'],c['description'],body,[app_schema(c),faq_schema],preview=True)

def press_page(c):
    lang=c['lang']; p=PRESS[lang]
    facts=''.join(f'<div><dt>{E(k)}</dt><dd>{E(v)}</dd></div>' for k,v in p['facts'])
    paragraphs=lambda items:''.join(f'<p>{E(x)}</p>' for x in items)
    new=''.join(f'<li>{E(x)}</li>' for x in p['new'])
    icon=PRESS['icon']
    shots=''.join(f'<li><a href="{s["src"]}" download><img src="{asset(s["thumb"])}" alt="{E(s["label"][lang])}" loading="lazy" decoding="async"></a><span>{E(s["label"][lang])}</span></li>' for s in PRESS['screenshots'])
    shots_block=f'<h3>{E(p["screenshots_title"])}</h3><ul class="press-grid">{shots}</ul>' if shots else ''
    videos=''.join(f'<li><video data-article-video src="{asset(v["src"])}" poster="{asset(v["poster"])}" muted loop playsinline preload="none" aria-label="{E(v["label"][lang])}"></video><span>{E(v["label"][lang])} · <a href="{v["src"]}" download>{E(p["download"])}</a></span></li>' for v in PRESS['videos'])
    body=f'''<div class="press-page wrap"><section class="page-heading"><h1>{E(p["title"])}</h1><p>{E(p["intro"])}</p></section>
<section class="press-section"><h2>{E(p["facts_title"])}</h2><dl class="product-facts">{facts}</dl></section>
<section class="press-section prose"><h2>{E(p["about_title"])}</h2>{paragraphs(p["about"])}<h2>{E(p["story_title"])}</h2>{paragraphs(p["story"])}<h2>{E(p["new_title"])}</h2><ul>{new}</ul><h2>{E(p["quote_title"])}</h2><blockquote class="press-quote"><p>{E(p["quote"])}</p><footer>{E(p["quote_by"])}</footer></blockquote></section>
<section class="press-section"><h2>{E(p["assets_title"])}</h2><div class="press-icon"><img src="{asset(icon["src"])}" alt="{E(icon["label"][lang])}" width="160" height="160"><a class="button" href="{icon["src"]}" download>{E(p["download"])} · {E(icon["label"][lang])}</a></div>{shots_block}<h3>{E(p["videos_title"])}</h3><ul class="press-grid">{videos}</ul></section>
<section class="press-section"><h2>{E(p["contact_title"])}</h2><p>{E(p["contact_text"])} <a href="mailto:hello@andrewsereda.com">hello@andrewsereda.com</a>.</p></section></div><script src="{asset('/js/article-media.js')}" defer></script>'''
    return page(c,'press/',p['meta_title'],p['description'],body)

def write(path,content):
    target=ROOT/path.lstrip('/')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(content,encoding='utf-8')

def write_blog(c):
    lang=c['lang']
    collection={'@type':'CollectionPage','@id':ORIGIN+url(lang,'blog/')+'#collection','name':c['blog_meta_title'],'hasPart':[{'@id':ORIGIN+url(lang,'blog/'+a['slug']+'/')+'#article'} for a in ARTICLES]}
    rows=''.join(post_row(c,a) for a in ARTICLES)
    body=f'<section class="blog-heading wrap"><div><h1>{E(c["blog_title"])}</h1><p>{E(c["blog_intro"])}</p></div>{other_language(lang,"blog/")}</section><section class="wrap blog-list"><ol class="post-list">{rows}</ol><p><a class="text-link" href="{url(lang,"blog/feed.xml")}">RSS ↗</a></p></section>'+closing_screen(c,'rain')
    write(url(lang,'blog/index.html'),page(c,'blog/',c['blog_meta_title'],c['blog_description'],body,[collection]))
    for a in ARTICLES:
        text=a[lang]; suffix='blog/'+a['slug']+'/'
        article_url=ORIGIN+url(lang,suffix)
        article_schema={'@type':'BlogPosting','@id':article_url+'#article','headline':text['title'],
            'description':text['description'],'datePublished':a['published']+'T09:00:00+02:00','dateModified':a['updated']+'T09:00:00+02:00',
            'inLanguage':lang,'author':{'@id':ORIGIN+'/#andrew'},'publisher':{'@type':'Organization','name':'Wonderfall','url':ORIGIN+'/'},
            'mainEntityOfPage':{'@id':article_url+'#page'},'image':ORIGIN+'/images/wonderfall-icon.png'}
        breadcrumb={'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','position':1,'name':'Wonderfall','item':ORIGIN+url(lang)},
            {'@type':'ListItem','position':2,'name':c['nav'][3],'item':ORIGIN+url(lang,'blog/')},
            {'@type':'ListItem','position':3,'name':text['title'],'item':article_url}]}
        article=with_media((ROOT/'content/articles'/a['slug']/f'{lang}.html').read_text().replace('__HOME__',url(lang)),a,lang)
        updated=f' · {E(c["updated_label"])} <time datetime="{a["updated"]}">{E(human_date(lang,a["updated"]))}</time>' if a['updated']!=a['published'] else ''
        cover=media_figure(a['cover'],a['cover']['alt'][lang],cover=True) if a.get('cover') else ''
        header=(f'<header class="article-header"><p class="post-meta"><time datetime="{a["published"]}">{E(human_date(lang,a["published"]))}</time> · {read_minutes(a,lang)}{updated}</p>'
                f'<h1>{E(text["title"])}</h1><p class="article-summary">{E(text["description"])}</p>'
                f'<a class="button" href="{STORE}">{E(c["download"])}</a></header>')
        crumbs=f'<nav class="breadcrumbs" aria-label="{E(c["breadcrumb_label"])}"><a href="{url(lang,"blog/")}">{c["nav"][3]}</a> / <span>{E(text["title"])}</span></nav>'
        body=f'<article class="article-page"><div class="article-top wrap">{crumbs}{other_language(lang,suffix)}</div>{header}{cover}<div class="prose article-body wrap">{article}<p><a class="text-link" href="{url(lang,"blog/")}">← {E(c["all_posts"])}</a></p></div></article>'+closing_screen(c,'rain')
        write(url(lang,suffix+'index.html'),page(c,suffix,text['meta_title'],text['description'],body,[article_schema,breadcrumb],article=a))
    rss=ET.Element('rss',version='2.0'); channel=ET.SubElement(rss,'channel')
    for name,text in [('title','Wonderfall Blog'),('link',ORIGIN+url(lang,'blog/')),('description',c['blog_description']),('language',lang)]:
        ET.SubElement(channel,name).text=text
    for a in ARTICLES:
        item=ET.SubElement(channel,'item'); link=ORIGIN+url(lang,'blog/'+a['slug']+'/')
        for name,text in [('title',a[lang]['title']),('link',link),('guid',link),('description',a[lang]['description']),('pubDate',rfc822(a['published']))]:
            ET.SubElement(item,name).text=text
    write(url(lang,'blog/feed.xml'),'<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(rss,encoding='unicode'))

def write_privacy(c):
    lang=c['lang']
    # Generate both policies from the same template and localized privacy source.
    privacy=json.loads((ROOT/'content/privacy.json').read_text())[lang]
    def get(key):
        value=privacy
        for part in key.split('.')[1:]:
            value=value[int(part)] if isinstance(value,list) else value[part]
        return value
    policy=(ROOT/'content/privacy-template.html').read_text()
    policy=re.sub(r'<(h1|h2|p|li|strong)([^>]*data-i18n="(privacy\.[^"]+)"[^>]*)>.*?</\1>',lambda m:f'<{m[1]}>{E(get(m[3]))}</{m[1]}>',policy,flags=re.S)
    policy=re.sub(r'<a([^>]*?) data-i18n="(privacy\.[^"]+)"([^>]*)>.*?</a>',lambda m:f'<a{m[1]}{m[3]}>{E(get(m[2]))}</a>',policy,flags=re.S)
    privacy_description=c['privacy_description']
    write(url(lang,'privacy.html'),page(c,'privacy.html',privacy['pageTitle'],privacy_description,'<div class="prose wrap">'+policy+'</div>'))

ET.register_namespace('', 'http://www.sitemaps.org/schemas/sitemap/0.9')
ET.register_namespace('xhtml', 'http://www.w3.org/1999/xhtml')
ns='{http://www.sitemaps.org/schemas/sitemap/0.9}'
sitemap=ET.Element(ns+'urlset')
other_languages=[]
for lang in LANGS:
    c=json.loads((ROOT/'content'/f'{lang}.json').read_text())
    substitutions={'store_name':STORE_DATA['name'],'version':STORE_DATA['version'],
                   'minimum_os':STORE_DATA['minimum_os'],'us_price':f'US${STORE_DATA["offer"]["price"]:.2f}'}
    for key in ('released_description','compat'):
        c[key]=c[key].format(**substitutions)
    c['product_facts']=[[label,value.format(**substitutions)] for label,value in c['product_facts']]
    c['faq']=[[question,answer.format(**substitutions)] for question,answer in c['faq']]
    c['support_intro']=c['support_intro'].format(**substitutions)
    c['support_sections']=[[title,text.format(**substitutions)] for title,text in c['support_sections']]
    write(url(lang,'index.html'),homepage(c))
    if lang in FULL_LANGS: write_blog(c)
    sections=''.join(f'<section><h2>{E(title)}</h2><p>{E(text)}</p></section>' for title,text in c['support_sections'])
    body=f'<div class="prose wrap"><h1>{E(c["support_title"])}</h1><p class="answer">{E(c["support_intro"])}</p>{sections}<p><a class="button" href="mailto:hello@andrewsereda.com">{E(c["contact"])}</a></p></div>'
    write(url(lang,'support/index.html'),page(c,'support/',c['support_title'],c['support_description'],body))
    if lang in FULL_LANGS: write(url(lang,'press/index.html'),press_page(c))
    write_privacy(c)
    if lang not in FULL_LANGS:
        privacy_title=json.loads((ROOT/'content/privacy.json').read_text())[lang]['title']
        other_languages.append(f'## {LOCALES[lang]["label"]}\n- [{c["title"]}]({ORIGIN}{url(lang)})\n- [{c["support_title"]}]({ORIGIN}{url(lang,"support/")})\n- [{privacy_title}]({ORIGIN}{url(lang,"privacy.html")})')
    for suffix in ('','blog/',*('blog/'+a['slug']+'/' for a in ARTICLES),'support/','press/','privacy.html'):
        if lang not in page_langs(suffix): continue
        entry=ET.SubElement(sitemap,ns+'url'); ET.SubElement(entry,ns+'loc').text=ORIGIN+url(lang,suffix); ET.SubElement(entry,ns+'lastmod').text=UPDATED
        for alternate in (*page_langs(suffix),'x-default'):
            ET.SubElement(entry,'{http://www.w3.org/1999/xhtml}link',rel='alternate',hreflang=tag(alternate) if alternate in LOCALES else alternate,href=ORIGIN+url('en' if alternate=='x-default' else alternate,suffix))
write('/sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(sitemap,encoding='unicode')+'\n')
write('/robots.txt','User-agent: *\nAllow: /\nDisallow: /content/\nDisallow: /scripts/\n\nSitemap: '+ORIGIN+'/sitemap.xml\n')
guides={lang:'\n'.join(f'- [{a[lang]["title"]}]({ORIGIN}{url(lang,"blog/"+a["slug"]+"/")}): {a[lang]["description"]}' for a in ARTICLES) for lang in FULL_LANGS}
write('/llms.txt',(ROOT/'content/llms-template.txt').read_text().format(origin=ORIGIN,**substitutions,checked_at=STORE_DATA['checked_at'],guides_en=guides['en'],other_languages='\n\n'.join(other_languages),guides_uk=guides['uk']))
write('/download.html',(ROOT/'content/download-template.html').read_text().replace('__ORIGIN__',ORIGIN))
print(f'Generated {3*len(LANGS)+len(FULL_LANGS)*(2+len(ARTICLES))+1} static pages ({", ".join(LANGS)}; {len(ARTICLES)} guides in {"/".join(FULL_LANGS)}), {len(FULL_LANGS)} RSS feeds, sitemap.xml, robots.txt and llms.txt.')
