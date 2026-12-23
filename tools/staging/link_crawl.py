#!/usr/bin/env python3
"""Crawl a published Webflow staging site from / and report, per page: HTTP status, link count,
'#' and empty hrefs, and leftover default text. Exits 1 if any page is not 200 or has a dead link.

Usage: python3 tools/staging/link_crawl.py https://<site>.webflow.io [--grep TEXT ...] [--expect pages.txt] [--min-text 400]
--grep adds extra strings to count on every page (for example a retired brand name).
--expect is the prototype's page list, one path per line (a pairs file works: the first column is used).
  Each expected page must answer 200, be linked from some other page, and not be empty. A page counts as
  empty when it has no section_ class or fewer than --min-text characters of text outside nav and footer.
  Elevation Health, Dec 2026: two pages were built empty and nothing reported it.
Never run it against a custom (live) domain without the user's go-ahead."""
import argparse, concurrent.futures as cf, html, re, sys, urllib.request

DEFAULTS = ['Example text', 'orem ipsum', 'Heading goes here', 'This is some text inside of a div block']

def fetch(base, path):
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, headers={'User-Agent': 'staging-check'}), timeout=30) as r:
            return path, r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return path, e.code, ''
    except Exception as e:  # network error
        return path, 0, str(e)

def main():
    a = argparse.ArgumentParser(); a.add_argument('base'); a.add_argument('--grep', nargs='*', default=[])
    a.add_argument('--expect'); a.add_argument('--min-text', type=int, default=400)
    o = a.parse_args(); base = o.base.rstrip('/')
    seen, todo = {}, ['/']
    expect = []
    if o.expect:
        for line in open(o.expect):
            line = line.split('#')[0].strip()
            if line:
                e = line.split()[0]
                expect.append(e if e == '/' else e.rstrip('/'))
    with cf.ThreadPoolExecutor(8) as ex:
        while todo:
            nxt = set()
            for p, code, body in ex.map(lambda x: fetch(base, x), todo):
                hrefs = [html.unescape(h) for h in re.findall(r'<a\b[^>]*\bhref="([^"]*)"', body)]
                seen[p] = (code, body, hrefs)
                for h in hrefs:
                    if h.startswith(base): h = h[len(base):] or '/'
                    if h.startswith('/') and not h.startswith('//'):
                        nxt.add(h.split('#')[0].split('?')[0] or '/')
            todo = [x for x in nxt if x not in seen]
    bad = 0
    for p, (code, body, hrefs) in sorted(seen.items()):
        flags = {'#': sum(h == '#' for h in hrefs), 'empty': sum(h == '' for h in hrefs)}
        for t in DEFAULTS + o.grep:
            n = body.count(t)
            if n: flags[t] = n
        if code != 200: bad += 1
        print(code, p, f'links={len(hrefs)}', ' '.join(f'{k}={v}' for k, v in flags.items() if v))
    print(f'{len(seen)} pages, {bad} not 200')
    if expect:
        linked = set(seen)
        missing = [e for e in expect if e not in seen]
        if missing:  # not reachable by links: fetch directly to tell "orphan" from "not there"
            with cf.ThreadPoolExecutor(8) as ex:
                for p, code, body in ex.map(lambda x: fetch(base, x), missing):
                    seen[p] = (code, body, [])
        for e in expect:
            code, body, _ = seen[e]
            main = re.sub(r'(?is)<(script|style|nav|footer|noscript)\b.*?</\1>', ' ', body)
            m = re.search(r'(?is)<main\b.*?</main>', main)
            text = len(re.sub(r'\s+', ' ', html.unescape(re.sub(r'(?s)<[^>]+>', ' ', m.group(0) if m else main))).strip())
            why = []
            if code != 200: why.append(f'status {code}')
            elif e not in linked: why.append('no page links to it')
            if code == 200 and 'section_' not in body: why.append('no section_ class')
            if code == 200 and text < o.min_text: why.append(f'only {text} characters of text')
            if why: bad += 1; print('EXPECTED', e, '-', '; '.join(why))
        print(f'{len(expect)} expected pages checked')
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
