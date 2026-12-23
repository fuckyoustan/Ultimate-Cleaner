import asyncio
from playwright.async_api import async_playwright

async def capture():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1280, 'height': 900})
        
        # Light theme
        await page.goto('http://localhost:8080/')
        await page.wait_for_load_state('networkidle')
        await page.wait_for_timeout(500)
        await page.screenshot(path='miuix-webui-preview.png', full_page=True)
        print('Light theme captured')
        
        # Dark theme
        await page.evaluate('document.documentElement.setAttribute("data-theme", "dark")')
        await page.wait_for_timeout(500)
        await page.screenshot(path='miuix-webui-dark.png', full_page=True)
        print('Dark theme captured')
        
        # Picker view
        await page.click('#edit-script-btn')
        await page.wait_for_timeout(1000)
        await page.screenshot(path='miuix-webui-picker.png', full_page=True)
        print('Picker captured')
        
        await browser.close()

asyncio.run(capture())