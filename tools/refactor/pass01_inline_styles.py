"""Pass 1: move inline style attributes into classes. Idempotent. Usage: python3 -I pass01_inline_styles.py <site-dir>"""
import sys, re, glob, os
site = sys.argv[1]
SUBS = [
 (r'(<h3 class="margin-bottom margin-0") style="margin:0"', r'\1'),
 (r'(<figure class="testimonial_card is-quote-trial") style="margin:0"', r'\1'),
 (r'(<p class="tagline)" style="color:var\(--sage-300\)"', r'\1 text-color-accent"'),
 (r'(<p class="text-size-(?:small|regular))"((?: data-r="body")?) style="color:var\(--sage-200\)"', r'\1 text-color-secondary"\2'),
 (r'class="blog-post_cta-card"', 'class="blog-post_cta-card color-mode-forest"'),
 (r'(class="assessment_error text-size-small") style="color:var\(--error-600\);margin-top:.75rem"', r'\1'),
 (r'(class="checkout-steps_action") style="display:grid;gap:.5rem;justify-items:end"', r'\1'),
 (r'(<span class="button is-link) " style="padding:0"', r'\1 is-flush"'), (r'(<span class="button is-link)" style="padding:0"', r'\1 is-flush"'),
 (r'(class="button is-no-arrow)" style="margin-left:auto"', r'\1 is-push-right"'),
]
CSS = """
/* pass01: inline styles moved to classes */
.margin-0{margin:0}
.testimonial_card{margin:0}
.text-color-accent{color:var(--text-accent)}
.assessment_error{color:var(--error-600);margin-top:.75rem}
.checkout-steps_action{display:grid;gap:.5rem;justify-items:end}
.button.is-flush{padding:0}
.button.is-push-right{margin-left:auto}
/* end pass01 */
"""
n = 0
for p in glob.glob(site + '/**/*.html', recursive=True):
    t = open(p, encoding='utf-8').read(); o = t
    for a, b in SUBS: t = re.sub(a, b, t)
    if t != o: open(p, 'w', encoding='utf-8').write(t); n += 1
c = os.path.join(site, 'css/site.css'); t = open(c, encoding='utf-8').read()
if '/* pass01:' not in t: open(c, 'w', encoding='utf-8').write(t + CSS)
print('pages changed', n)
