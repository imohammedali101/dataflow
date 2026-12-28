"""A short run through the preview: does what the person clicks do what it says?"""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome'); g = b.new_page(viewport={'width': 1366, 'height': 768}); bad = []
    g.on('pageerror', lambda e: bad.append(str(e))); g.on('console', lambda m: m.type == 'error' and bad.append(m.text))
    g.goto('http://127.0.0.1:8899/#people')
    btn = lambda n: g.get_by_role('button', name=n, exact=True)
    def step(what, f):
        try: f(); print('ok   ', what)
        except Exception as e: print('FAIL ', what, str(e).splitlines()[0])
    def give():
        btn('Rahim cannot read HR policies.').click(); expect(btn('Rahim can read HR policies.')).to_be_visible(); expect(g.locator('.toast')).to_contain_text('Rahim can read HR policies')
    def undo():
        g.locator('.toast button').click(); expect(btn('Rahim cannot read HR policies.')).to_be_visible()
    def block():
        btn('Rahim cannot read HR policies.').click(button='right'); btn('Block Rahim from HR policies').click(); expect(btn('Rahim is blocked from HR policies. A block wins over every right.')).to_be_visible()
    def keys():
        btn('Amina can read HR policies.').focus(); g.keyboard.press('ArrowRight'); assert 'চুক্তিপত্র' in g.evaluate('document.activeElement.getAttribute("aria-label")')
        g.keyboard.press('Shift+F10'); expect(g.locator('.menu')).to_be_visible(); g.keyboard.press('Escape'); expect(g.locator('.menu')).to_have_count(0)
    def dated():
        btn('Rahim cannot read চুক্তিপত্র.').click(button='right'); g.locator('.menu input[type=date]').fill('2027-03-01'); btn('Allow until').click(); expect(btn('Rahim can read চুক্তিপত্র, until 1 Mar 2027.')).to_be_visible()
    def person():
        btn('Add person').click(); g.get_by_label('Name', exact=True).fill('amina'); g.locator('.modal form button').click(); expect(g.locator('.modal .error')).to_contain_text('taken')
        g.get_by_label('Name', exact=True).fill('Sara'); g.locator('.modal form button').click(); expect(g.locator('.panel')).to_contain_text('Nothing yet'); g.keyboard.press('Escape')
    def ai():
        g.locator('[data-key="ai:Sara"]').click(); g.get_by_role('button', name='Claude Code').first.click(); expect(g.locator('.modal pre')).to_contain_text('kg_preview'); expect(g.locator('.wait.done')).to_contain_text('Connected', timeout=12000); g.keyboard.press('Escape')
    for n, f in [('give a right', give), ('undo', undo), ('block', block), ('keyboard', keys), ('end date', dated), ('add a person, refuse a taken name', person), ('connect an AI', ai)]: step(n, f)
    g.goto('http://127.0.0.1:8899/#documents')
    def files():
        g.locator('.pane input[type=file]').set_input_files([{'name': 'new <b>x</b>.txt', 'mimeType': 'text/plain', 'buffer': b'hi'}]); expect(g.get_by_role('button', name='new <b>x</b>.txt')).to_be_visible()
    def remove():
        btn('Vendor onboarding checklist.html').click(); btn('Remove').click(); expect(g.locator('.toast')).to_contain_text('Removed'); g.locator('.toast button').click(); expect(g.locator('tr', has_text='Vendor onboarding')).to_contain_text('Ready')
    def erase():
        btn('Superseded price list.xlsx').click(); btn('Erase for good').click(); go = g.locator('.modal .btn.bad'); expect(go).to_be_disabled(); g.get_by_label('Type the file name to confirm').fill('Superseded price list.xlsx'); go.click(); expect(btn('Superseded price list.xlsx')).to_have_count(0)
    def find():
        g.get_by_label('Find a file in Contracts').press_sequentially('lease', delay=60); expect(g.locator('.files tbody tr')).to_have_count(1)
    def own_and_team():
        g.goto('http://127.0.0.1:8899/#people'); g.reload()
        btn('Amina cannot read Research.').wait_for()
        btn('Amina can read Contracts through Finance team.').click(); btn('Give Amina a right of their own').click()
        expect(g.locator('.toast')).to_contain_text('Amina can read Contracts, also through Finance team')
        btn('Amina can read Contracts, also through Finance team.').click(); g.locator('.menu button', has_text='Take away their own right').click()
        expect(g.locator('.toast')).to_contain_text('through Finance team'); expect(g.locator('.toast')).not_to_contain_text('no longer')
    def some_files():
        btn('Karim can read some files in Research, not all.').click(); btn('Take the right away').click(); expect(btn('Karim cannot read Research.')).to_be_visible()
    def team_block():
        btn('Nadia Chowdhury is blocked from Finance 2026 by the team People and culture.').click(); expect(btn('Change the team People and culture, which blocks this')).to_be_visible(); expect(btn('Lift the block')).to_have_count(0); g.keyboard.press('Escape')
    def switched_off():
        expect(btn('Tanvir is switched off and can read nothing, Contracts included.')).to_have_text('Paused')
    def three_dots():
        btn('Karim cannot read HR policies.').hover(); btn('More choices for Karim and HR policies').click(); expect(g.locator('.menu input[type=date]')).to_be_visible(); g.keyboard.press('Escape')
    for n, f in [('own right beside a team right', own_and_team), ('take away a right on some files', some_files), ('a block from a team', team_block), ('a switched-off person reads nothing', switched_off), ('the three dots open the menu', three_dots)]: step(n, f)
    g.goto('http://127.0.0.1:8899/#documents'); g.reload(); g.locator('.files').wait_for()
    def failed_upload():
        g.locator('.pane input[type=file]').set_input_files([{'name': 'a.fail', 'mimeType': 'text/plain', 'buffer': b'x'}]); expect(g.locator('.toast')).to_contain_text('nothing was added'); g.wait_for_timeout(600); expect(g.locator('.toast')).not_to_contain_text('Added')
    def stray_drop():
        assert g.evaluate("() => { const d = new DataTransfer(); d.items.add(new File(['x'], 'x.txt')); return !document.querySelector('.rail').dispatchEvent(new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: d})) }")
    def readers():
        g.locator('.rail').get_by_role('button', name='Research').click(); expect(g.locator('.pane .head')).to_contain_text('Read in part by'); expect(g.locator('.pane .head')).not_to_contain_text('Nobody'); g.locator('.rail').get_by_role('button', name='Contracts').click()
    for n, f in [('a failed upload says so', failed_upload), ('a file dropped beside the list stays on the page', stray_drop), ('partial readers are named', readers)]: step(n, f)
    for n, f in [('add a file with markup in its name', files), ('remove and undo', remove), ('erase needs the name', erase), ('find a file while typing', find)]: step(n, f)
    g.goto('http://127.0.0.1:8899/#home'); g.reload(); g.locator('.facts').wait_for()
    def home_needs():
        g.get_by_role('button', name='Show files').click(); expect(g.locator('h1')).to_have_text('Documents'); expect(g.locator('.pane h2').first).to_have_text('Contracts')
    def keyboard_search():
        g.keyboard.press('Control+k'); box = g.get_by_role('searchbox', name='Search'); box.press_sequentially('lease', delay=50); expect(g.locator('.hits button')).to_have_count(1); g.keyboard.press('Enter'); expect(g.locator('.panel')).to_contain_text('Protected with a password'); g.keyboard.press('Escape')
    def stop_resume():
        btn('Stop answers').click(); g.locator('.modal .btn.bad').click(); expect(g.locator('.banner')).to_be_visible(); btn('Resume answers').click(); expect(g.locator('.banner')).to_have_count(0)
    def every_screen():
        for name in ['Home', 'Documents', 'People', 'Activity', 'Care', 'Settings']:
            g.locator('#nav').get_by_role('link', name=name).click(); expect(g.locator('h1')).to_have_text(name)
    for n, f in [('home takes you to what needs you', home_needs), ('search with Ctrl+K', keyboard_search), ('stop and resume answers', stop_resume), ('all six places open', every_screen)]: step(n, f)
    print('page errors:', bad or 'none'); b.close()
