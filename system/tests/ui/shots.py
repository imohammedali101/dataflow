"""Photographs the preview in the situations that matter and reports any error the page raised.
usage: python shots.py OUTPUT_FOLDER   (needs preview.py running)"""
import pathlib, sys
from playwright.sync_api import sync_playwright

out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
base = 'http://127.0.0.1:8899/'
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel='chrome')
    def shot(name, hash='home', data='', w=1366, h=768, dark=False, side='', do=None):
        page = browser.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        page.on('console', lambda m: m.type in ('error', 'warning') and errors.append(f'{name}: {m.text}'))
        page.on('pageerror', lambda e: errors.append(f'{name}: {e}'))
        query = '&'.join(x for x in (data and f'data={data}', side and f'side={side}') if x)
        page.goto(base + (f'?{query}' if query else '') + '#' + hash)
        page.wait_for_selector('#main > *')
        page.evaluate('document.fonts.ready')
        if do:
            do(page)
        page.wait_for_timeout(350)
        wide = page.evaluate('document.documentElement.scrollWidth - innerWidth')
        if wide > 1:
            errors.append(f'{name}: page is {wide}px wider than the window')
        page.screenshot(path=out / f'{name}.png')
        page.close()

    doc = lambda g: g.get_by_role('button', name='সরবরাহ চুক্তি ২০২৬.pdf').click()
    for v, side in (('A', ''), ('B', 'dark')):
        shot(f'{v}-home', side=side)
        shot(f'{v}-people', 'people', side=side)
        shot(f'{v}-document', 'documents', side=side, do=doc)
    shot('documents', 'documents')
    shot('person', 'people', do=lambda g: g.get_by_role('button', name='Amina', exact=True).click())
    shot('menu', 'people', do=lambda g: g.get_by_role('button', name='Rahim can read Contracts').click(button='right'))
    shot('hover', 'people', do=lambda g: g.get_by_role('button', name='Karim cannot read HR policies.').hover())
    shot('search', do=lambda g: (g.keyboard.press('Control+k'), g.get_by_role('searchbox', name='Search').fill('price')))
    shot('care', 'care')
    shot('settings', 'settings')
    shot('activity', 'activity')
    shot('connect', 'people', do=lambda g: g.locator('[data-key="ai:Rahim"]').click())
    shot('home-empty', data='empty')
    shot('people-empty', 'people', data='empty')
    shot('documents-empty', 'documents', data='empty')
    shot('people-big', 'people', data='big')
    shot('dark-home', dark=True)
    shot('dark-people', 'people', dark=True)
    shot('phone-home', w=390, h=844)
    shot('phone-people', 'people', w=390, h=844)
    shot('phone-documents', 'documents', w=390, h=844)
    shot('stopped', 'people', data='stopped', w=900, h=700)
    browser.close()
print('\n'.join(errors) if errors else 'no errors')
