#!/usr/bin/env python3
"""Build all static pages from content/ using only Python's standard library."""
from pathlib import Path
from html import escape
from argparse import ArgumentParser
import copy,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
BASE_CONTENT=json.loads((ROOT/'content/portfolio.json').read_text())
ENGLISH=json.loads((ROOT/'content/en.json').read_text())
CONTENT=BASE_CONTENT
LANG='ru'
CLEAN_URLS = False
PUBLIC_SITE = 'https://emish.ru/'
UI={
 'ru': {'contacts':'Контакты','contact':'написать','channel':'телеграм-канал','email':'почта',
        'skip':'К содержимому','profile':'Профиль дизайнера','open':'Открыть проект',
        'new':'Новый проект','back':'Назад','home':'Вернуться на главную','home_short':'Вернуться',
        'next':'Следующий проект','video':'видео','sound':'Звук видео',
        'unmute':'Включить звук','open_video':'Открыть видео ↗','languages':'Язык'},
 'en': {'contacts':'Contacts','contact':'message','channel':'telegram channel','email':'email',
        'skip':'Skip to content','profile':'Designer profile','open':'View project',
        'new':'New project','back':'Back','home':'Back to home','home_short':'Back',
        'next':'Next project','video':'video','sound':'Video sound',
        'unmute':'Unmute','open_video':'Open video ↗','languages':'Language'},
}
def t(key):return UI[LANG][key]
def page_filename(slug, lang):
    return slug + ('-en' if lang == 'en' else '') + '.html'


def page_url(slug, lang=None):
    filename = page_filename(slug, lang or LANG)
    if filename == 'index.html':
        return './'
    return filename.removesuffix('.html') if CLEAN_URLS else filename


def language_switch(slug):
    target = 'en' if LANG == 'ru' else 'ru'
    name = 'English' if target == 'en' else 'Русский'
    return (
        f'<nav class="language-switch" aria-label="{t("languages")}">'
        f'<a href="{page_url(slug, target)}" lang="{target}" hreflang="{target}" '
        f'aria-label="{name}">{target.upper()}</a></nav>'
    )

def translated_content():
 content=copy.deepcopy(BASE_CONTENT)
 home=content['home'];translation=ENGLISH['home']
 for key in ('name','bio','title','description'):home[key]=translation[key]
 assert len(home['cards'])==len(translation['captions'])
 for card,caption in zip(home['cards'],translation['captions']):card['caption']=caption
 for slug in ORDER:
  content[slug]['title']=ENGLISH[slug]['title']
  sections=[i for i in content[slug]['items'] if i['type']=='about']
  assert len(sections)==len(ENGLISH[slug]['sections']),slug
  for section,translation in zip(sections,ENGLISH[slug]['sections']):
   assert len(section['paragraphs'])==len(translation['paragraphs']),slug
   section.update(translation)
 return content
IMAGES=json.loads((ROOT/'content/images.json').read_text())
ORDER=['scherdakov','adat','nebesnaya','other']
def e(value):return escape(str(value),quote=True)

# Bind Russian prepositions, pronouns and short words to the following word.
# This is applied to prose only; attributes, URLs and metadata stay plain text.
BOUND_WORDS = frozenset('''
а без безо благодаря близ в во вдоль взамен включая вместо вне внутри вокруг
вопреки вслед вследствие для до за и из из-за из-под исключая к ко касательно
кроме меж между на над надо напротив насчёт насчет невзирая несмотря о об обо
около от ото перед передо по под подо позади после посредством при про против
путём путем ради с со сверх сквозь согласно среди спустя у через
но да не ни бы же ли
я меня тебе тебя нами вами себя мной мною тобой тобою собой собою него нему нею ними
мой моя моё мои твой твоя твоё твои свой своя своё свои моего моей моему моим
твоего твоей твоему твоим своего своей своему своим своих нашего нашей наших
вашего вашей ваших этому этого этой этим этих
наша наше наши ваша ваше ваши этот эта это эти этого этому этой этим этих
такой такая такие который которая которое которые которого которой которым которых которую которыми
'''.split())


def is_bound_word(token):
    word = token.strip('«»„“"()[]{}.,!?;:…‘’').casefold()
    return word in BOUND_WORDS or re.fullmatch(r'[а-яёa-z]{2,3}', word) is not None


def prose(value):
    """Escape visible text and keep a function-word group on one line."""
    value = str(value)
    if LANG == 'en':return e(value)
    words = list(re.finditer(r'\S+', value))
    parts = []
    cursor = 0
    index = 0
    while index < len(words) - 1:
        if not is_bound_word(words[index].group()):
            index += 1
            continue
        start = words[index].start()
        while index < len(words) - 1:
            if not is_bound_word(words[index].group()):
                break
            index += 1
        end = words[index].end()
        group = re.sub(r'\s+', '\u00a0', value[start:end])
        parts.extend((e(value[cursor:start]), '<span class="text-keep">', e(group), '</span>'))
        cursor = end
        index += 1
    parts.append(e(value[cursor:]))
    return ''.join(parts)

def revision(path):return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()[:10]
CSS=revision('site.css');JS=revision('site.js')
def image(key, alt='', eager=False, profile=False, extra='', case=False):
    data = IMAGES[key]
    files = data.get('case_files', data['files']) if case else data['files']
    fallback = files[-1 if profile else min(1, len(files) - 1)]
    sizes = ('(max-width:809px) 124px, 246px' if profile else
             '100vw' if case else '(max-width:809px) calc(100vw - 36px), 100vw')
    attributes = {
        'src': fallback['src'],
        'srcset': ', '.join(f'{entry["src"]} {entry["width"]}w' for entry in files),
        'sizes': sizes,
        'data-fallback': fallback['src'],
        'data-mobile-fallback': data.get('mobile_files', [fallback])[-1]['src'],
        'width': data['width'],
        'height': data['height'],
        'alt': alt,
        'loading': 'eager' if eager else 'lazy',
        'decoding': 'async',
    }
    if eager and not profile:
        attributes['fetchpriority'] = 'high'
    markup = ' '.join(f'{name}="{e(value)}"' for name, value in attributes.items())
    img = '<img ' + markup + (' ' + extra if extra else '') + '>'
    sources = []
    for field, mime in [('mobile_avif', 'avif'), ('mobile_files', 'webp')]:
        if data.get(field):
            srcset = ', '.join(f'{entry["src"]} {entry["width"]}w' for entry in data[field])
            sources.append(f'<source media="(max-width:809.98px)" type="image/{mime}" srcset="{e(srcset)}" sizes="{e(sizes)}">')
    avif = data.get('case_avif') if case else data.get('avif')
    if avif:
        srcset = ', '.join(f'{entry["src"]} {entry["width"]}w' for entry in avif)
        sources.append(f'<source type="image/avif" srcset="{e(srcset)}" sizes="{e(sizes)}">')
    return '<picture>' + ''.join(sources) + img + '</picture>' if sources else img

def contacts():
 return f'<nav class="contact-links" aria-label="{t("contacts")}"><a class="text-link" href="https://t.me/elnuremish" target="_blank" rel="noopener noreferrer">{t("contact")}</a><a class="text-link" href="https://t.me/em16sh" target="_blank" rel="noopener noreferrer">{t("channel")}</a><a class="text-link" href="mailto:elnuremish@gmail.com">{t("email")}</a></nav>'
def head(title,description,slug):
 canonical = ''
 if CLEAN_URLS:
  path = '' if slug == 'index' and LANG == 'ru' else page_url(slug)
  canonical = f'  <link rel="canonical" href="{PUBLIC_SITE}{path}">\n'
 return f'''<!doctype html>
<html lang="{LANG}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{e(description)}">
  <meta name="theme-color" content="#ffffff">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:type" content="website">
{canonical}  <link rel="alternate" hreflang="ru" href="{page_url(slug,"ru")}">
  <link rel="alternate" hreflang="en" href="{page_url(slug,"en")}">
  <link rel="icon" href="favicon.ico?v=18" sizes="16x16 32x32 48x48">
  <link rel="icon" href="assets/emish-circle.png" sizes="128x128" type="image/png">
  <link rel="apple-touch-icon" href="assets/emish-circle-touch.png" sizes="180x180">
  <link rel="preload" href="assets/geist-sans-1.9.2.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="site.css?v={CSS}">
  <title>{e(title)}</title>
  <script src="site.js?v={JS}" defer></script>
</head>
<body>
<a class="skip-link" href="#main">{prose(t('skip'))}</a>
{language_switch(slug)}'''
def render_home():
 home=CONTENT['home'];parts=[head(home['title'],home['description'],'index')]
 # Draw at 300 × 32, with the notches at the grid's 1/4 and 3/4 marks.
 parts.append('''<svg width="0" height="0" aria-hidden="true" style="position:absolute">
  <clipPath id="compact-profile-shape" clipPathUnits="objectBoundingBox">
    <path transform="scale(.003333333333333 .03125)"
      d="M16 0 H61 C68 0 70 5 75 5 S82 0 89 0
         H211 C218 0 220 5 225 5 S232 0 239 0 H284 A16 16 0 0 1 284 32
         H239 C232 32 230 27 225 27 S218 32 211 32
         H89 C82 32 80 27 75 27 S68 32 61 32 H16 A16 16 0 0 1 16 0 Z"/>
  </clipPath>
</svg>''')
 parts.append(f'<div class="profile-slot"><aside class="profile" aria-label="{t("profile")}"><div class="profile-expanded">')
 parts.append(image(home['portrait'],home['name'],True,True,'class="portrait"'))
 parts.append('<div class="profile-info"><h1>'+prose(home['name'])+'</h1><p class="profile-bio">'+'<br>'.join(prose(s) for s in home['bio'])+'</p></div>'+contacts()+'</div>')
 parts.append('<div class="profile-compact" hidden inert aria-hidden="true">'+contacts()+'</div></aside></div>')
 parts.append('<main id="main" class="portfolio"><div class="project-feed">')
 for number,card in enumerate(home['cards']):
  slug=card['slug'];title=CONTENT[slug]['title'];parts.append(f'<figure class="project-card"><a class="project-cover" href="{page_url(slug)}" aria-label="{t('open')} {e(title)}">'+image(card['image'],title,eager=number==0)+(f'<span class="project-badge">{t("new")}</span>' if number==0 else '')+'</a><figcaption>'+prose(card['caption'])+'</figcaption></figure>')
 parts.append('</div></main></body></html>')
 (ROOT/page_filename('index', LANG)).write_text('\n'.join(parts)+'\n')
def render_project(slug):
 project=CONTENT[slug];title=project['title'];first_about=next(i for i in project['items'] if i['type']=='about');description=' '.join(first_about['paragraphs'])
 parts=[head(title+' — '+CONTENT['home']['name'],description,slug),f'<header class="project-header"><a class="text-link" href="{page_url("index")}">{t("back")}</a>'+contacts()+'</header>','<main id="main" class="project-gallery">']
 about_count=0
 first_image=next((i for i,item in enumerate(project['items']) if item['type']=='image'),None)
 for index,item in enumerate(project['items']):
  kind=item['type'];ratio=item.get('ratio',16/9)
  preview = IMAGES[item['image']].get('preview', '') if kind == 'image' else item.get('preview', '')
  media_style = f"--ratio:{ratio};--preview:url('{preview}')"
  if kind=='about':
   heading='h1' if about_count==0 else 'h2';about_count+=1
   parts.append('<section class="project-about"><'+heading+'>'+prose(item['title'])+'</'+heading+'><div class="project-description">'+''.join('<p>'+prose(p)+'</p>' for p in item['paragraphs'])+'</div></section>')
  elif kind=='image':
   parts.append(f'<figure class="media gallery-image" style="{e(media_style)}">'+image(item['image'],f'{title} — {index+1}',index==first_image,case=True)+'</figure>')
  elif kind in ('embed', 'video'):
   video_title = f'{title} — {t("video")} {index+1}'
   poster = item.get('poster', 'assets/nebesnaya-motion-poster.webp')

   sound_button = f'''<button class="video-sound" type="button" aria-label="{t('sound')}" aria-pressed="false" title="{t('unmute')}">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M11 5 6 9H3v6h3l5 4Z"/>
      <path class="sound-off" d="m16 9 5 6m0-6-5 6"/>
      <path class="sound-on" d="M15 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>
    </svg>
  </button>''' if item.get('hasAudio', False) else ''
   parts.append(f'''<div class="media local-video" style="{e(media_style)}">
  <video data-src="{e(item['src'])}" data-mobile-src="{e(item['mobileSrc'])}" loop muted playsinline disablepictureinpicture preload="none" aria-label="{e(video_title)}"></video>
  <img class="video-poster" src="{e(poster)}" alt="" loading="{"eager" if index == 0 else "lazy"}" decoding="async">
{sound_button}
  <span class="video-status" role="status"></span>
  <noscript><a class="video-link" href="{e(item['mobileSrc'])}">{prose(t('open_video'))}</a></noscript>
</div>''')
 parts.append('</main>')
 next_slug=ORDER[(ORDER.index(slug)+1)%len(ORDER)]
 parts.append('<footer class="project-footer"><a href="'+page_url('index')+'"><svg class="footer-arrow" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 4-5 5 5 5M4 9h10a6 6 0 0 1 0 12"/></svg><span class="home-label-full">'+prose(t('home'))+'</span><span class="home-label-short">'+prose(t('home_short'))+'</span></a><a class="next-project" href="'+page_url(next_slug)+'"><span>'+prose(t('next'))+'</span><svg class="footer-arrow" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 4 5 5-5 5m5-5H10a6 6 0 0 0 0 12"/></svg></a></footer></body></html>')
 (ROOT/page_filename(slug, LANG)).write_text('\n'.join(parts)+'\n')
if __name__=='__main__':
 parser = ArgumentParser(description=__doc__)
 parser.add_argument('--clean-urls', action='store_true', help='Use extensionless URLs supported by GitHub Pages.')
 CLEAN_URLS = parser.parse_args().clean_urls
 for LANG in ('ru','en'):
  CONTENT=BASE_CONTENT if LANG=='ru' else translated_content()
  render_home()
  for slug in ORDER:render_project(slug)
 print('Built 10 pages in Russian and English. No runtime translation dependencies.')
