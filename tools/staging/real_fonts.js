/* Load the site's real fonts in a sandboxed browser.
   Webflow serves uploaded fonts from webflow-files-prod.global.ssl.fastly.net, which many sandboxes
   block. The page then renders in a fallback font: line breaks, heights and anything cut to a fixed
   height look different from what a visitor sees. The same files sit under the same path on
   cdn.prod.website-files.com, so ask for them there. Call before page.goto(). fontsLoaded() reports
   any family that still failed: treat text sizes and line breaks as unchecked when it lists one. */
const cache = new Map();
exports.realFonts = async target => target.route(/global\.ssl\.fastly\.net\/.*\.(woff2?|ttf|otf)/, async route => {
  const url = route.request().url().replace(/^https:\/\/[^/]+/, 'https://cdn.prod.website-files.com');
  try {
    if (!cache.has(url)) cache.set(url, route.fetch({ url }).then(r => { if (!r.ok()) throw new Error(r.status()); return r.body(); }));
    await route.fulfill({ body: await cache.get(url), contentType: 'font/woff2', headers: { 'access-control-allow-origin': '*' } });
  } catch (e) { cache.delete(url); await route.abort().catch(() => {}); }
});
exports.fontsLoaded = page => page.evaluate(async () => {
  await document.fonts.ready;
  return [...new Set([...document.fonts].filter(f => f.status === 'error').map(f => f.family))];
});
