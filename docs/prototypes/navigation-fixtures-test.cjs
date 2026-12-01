const engineName = process.env.NAV_TEST_ENGINE || 'chromium';
const { [engineName]: engine } = require('playwright');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');

// Covers navigation-usability.md tasks 5-6, which the prototype previously
// had no functional support for at all ("Prototype currently lacks
// functional search, Nearby and real index"). Region + "open now" stands in
// for "nearby" (no real geolocation in this synthetic research prototype);
// curator/title search covers task 6 directly.
(async () => {
  const browser = await engine.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const file = pathToFileURL(path.resolve(__dirname, 'navigation.html')).href;
    await page.goto(file);

    // #tools (search entry point) is only shown for the new candidate nav
    // designs, not the current one -- switch to a candidate first.
    await page.locator('#choices button').nth(2).click();

    const allCount = await page.locator('#content article').count();
    assert.equal(allCount, 12, 'all 12 synthetic exhibitions shown with no filter');

    await page.evaluate(() => setRegion('台北'));
    assert.equal(await page.locator('#content article').count(), 3, 'region filter narrows the list (task 5 proxy)');

    await page.evaluate(() => { setRegion('全部'); toggleOpenOnly(); });
    assert.equal(await page.locator('#content article').count(), 8, 'open-now filter narrows the list (task 5 proxy)');
    await page.evaluate(() => toggleOpenOnly());

    await page.locator('.tools button').first().click();
    assert.equal(await page.locator('#searchPanel').isHidden(), false, 'search panel opens from the tools button');
    await page.locator('#searchInput').fill('策展人 乙');
    assert.equal(await page.locator('#searchResults article').count(), 4, 'curator search finds matching exhibitions (task 6)');
    await page.locator('#searchInput').fill('不存在的人');
    assert.ok((await page.locator('#searchResults').innerText()).includes('找不到'), 'no-match state is shown, not an empty blank');

    await page.close();
    console.log('Navigation fixture checks passed (region, open-now, curator search).');
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exitCode = 1; });
