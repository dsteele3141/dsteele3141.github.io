/* Ask Claude: adds "Ask Claude" buttons to an Explainer page.
   The reader's question and the page text (at the reading level on show) are
   copied and Claude opens in a new tab, where the reader pastes them.
   No API key, no cookies, and nothing is sent anywhere by this script.
   Use: <script src="https://dsteele3141.github.io/assets/ask-claude.js" defer></script> before </body> */
(() => {
  'use strict';
  if (window.__askClaude) return;
  window.__askClaude = true;

  const CLAUDE = 'https://claude.ai/new';
  const LEVELS = { ev: 'Everyday', ph: 'Physics', ln: 'Code' };
  const LEVEL_NOTE = {
    ev: 'I am reading at the Everyday level: use plain language and avoid equations where you can.',
    ph: 'I am reading at the Physics level: you can assume undergraduate physics.',
    ln: 'I am reading at the Code level: relate your answer to the Lean and SageMath checks that the page names.'
  };

  // ---- page to plain text, keeping superscripts, subscripts and tables ----
  const SKIP = 'script,style,button,nav,dialog,.sw,a.r,.rpop,.up,.ask-claude,[aria-hidden="true"]';
  const BLOCK = /^(P|DIV|SECTION|ARTICLE|HEADER|UL|OL|LI|TABLE|TR|DL|DT|DD|H[1-6]|DETAILS|SUMMARY|FIGURE|FIGCAPTION|BLOCKQUOTE|PRE)$/;

  function text(node) {
    if (node.nodeType === 3) return node.nodeValue.replace(/\s+/g, ' ');
    if (node.nodeType !== 1 || node.matches(SKIP)) return '';
    const style = getComputedStyle(node);
    if (style.display === 'none') return '';
    const tag = node.tagName;
    if (tag === 'svg' || tag === 'IMG') {
      const label = node.getAttribute('aria-label') || node.getAttribute('alt');
      return label ? `\n[Figure: ${label}]\n` : '';
    }
    if (tag === 'BR') return '\n';
    const inner = [...node.childNodes].map(text).join('') + (node.matches('.num') ? '. ' : '');
    if (tag === 'SUP' || tag === 'SUB') {
      const t = inner.trim();
      return t ? (tag === 'SUP' ? '^' : '_') + (t.length > 1 ? `{${t}}` : t) : '';
    }
    if (tag === 'TD' || tag === 'TH') return inner.trim().replace(/\s*\n\s*/g, ' ') + ' | ';
    if (/^H[1-6]$/.test(tag)) return `\n\n${'#'.repeat(+tag[1])} ${inner.trim()}\n`;
    if (tag === 'LI') return `\n- ${inner.trim()}`;
    if (tag === 'A' && node.matches('a.c')) return `${inner} (${node.href})`;
    return BLOCK.test(tag) || style.display === 'block' ? `\n${inner}\n` : inner;
  }
  const tidy = s => s.replace(/[ \t]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n').trim();

  // ---- what gets copied ----
  const level = () => document.body.dataset.lv || '';
  const pageTitle = () => tidy(text(document.querySelector('h1'))).replace(/^#+\s*/, '');
  const pageUrl = () => location.origin + location.pathname;

  function compose(question, section) {
    let parts = section ? [section] : [...document.querySelectorAll('header.hero, section')];
    if (!parts.length) parts = [document.body];
    const body = tidy(parts.map(text).join('\n\n'));
    const url = pageUrl() + (section && section.id ? '#' + section.id : '');
    return [
      question ? `My question: ${question}` : 'I have a question about the web page below. Please ask me what I would like to know.',
      '',
      `The text below is ${section ? 'one section of' : ''} an explainer, "${pageTitle()}" (${url}). It accompanies a preprint on Dynamic Theory by Douglas Steele that has not been peer reviewed. ${LEVEL_NOTE[level()] || ''}`.replace(/ {2,}/g, ' '),
      '',
      'When you answer:',
      '- Start from the page and use its notation.',
      '- Make clear which points the page states, which are established physics, and which are your own reasoning.',
      '- If the page does not settle the question, say so. If you think that something on it is wrong or doubtful, say that and explain why.',
      '',
      '--- PAGE TEXT ---',
      body,
      '--- END OF PAGE TEXT ---'
    ].join('\n');
  }

  // ---- appearance: uses the page's own colours ----
  const css = document.createElement('style');
  css.textContent = `
.ask-claude{font:600 14px/1.3 Inter,system-ui,sans-serif;min-height:44px;padding:0 16px;margin:.2em 0 1.2em;border:1px solid var(--ac,light-dark(#0b5d63,#5fc1c8));border-radius:4px;background:var(--bg,#fff);color:var(--ac,light-dark(#0b5d63,#5fc1c8));cursor:pointer}
.ask-claude.fill{background:var(--ac,light-dark(#0b5d63,#5fc1c8));color:var(--bg,#fff)}
.ask-claude:focus-visible,.askd a:focus-visible,.askd textarea:focus-visible{outline:3px solid var(--ac,light-dark(#0b5d63,#5fc1c8));outline-offset:2px}
.askd{width:min(560px,calc(100vw - 24px));max-height:calc(100dvh - 24px);overflow:auto;padding:22px;border:1px solid var(--rule,#ccc);border-radius:8px;background:var(--bg,#fff);color:var(--ink,#14161a);font:16px/1.5 Inter,system-ui,sans-serif}
.askd::backdrop{background:rgba(0,0,0,.45)}
.askd h2{font-size:24px;margin:0 0 .6em}.askd p{margin:.7em 0}
.askd label{display:block;margin:.35em 0}.askd label.q{font-weight:600}
.askd textarea{display:block;width:100%;margin-top:.3em;padding:10px;font:inherit;font-weight:400;color:inherit;background:var(--field,light-dark(#f3f6f6,#171b23));border:1px solid var(--rule,#ccc);border-radius:4px;resize:vertical}
.askd fieldset{border:0;padding:0;margin:.9em 0}.askd legend{font-weight:600;padding:0}
.askd .askd-small{font-size:14px;color:var(--mut,light-dark(#4a5258,#a3aab8))}
.askd .askd-row{display:flex;flex-wrap:wrap;gap:8px;margin-top:1em}.askd .askd-row .ask-claude{margin:0}
.askd .askd-lead{font-size:20px;font-weight:600;line-height:1.4}.askd ol{margin:.7em 0;padding-left:1.4em;font-size:18px}.askd li{margin:.45em 0}
.askd kbd{font:600 .9em Consolas,monospace;padding:.1em .45em;border:1px solid currentColor;border-radius:4px;white-space:nowrap}
.askd a.ask-claude{display:inline-flex;align-items:center;text-decoration:none}
.askd [hidden]{display:none}`;
  document.head.append(css);

  // ---- dialog ----
  const touch = matchMedia('(pointer: coarse)').matches;
  const keys = /Mac/.test(navigator.platform) ? '⌘ V' : 'Ctrl + V';
  const d = document.createElement('dialog');
  d.className = 'askd';
  d.setAttribute('aria-labelledby', 'askd-h');
  d.innerHTML = `
<h2 id="askd-h">Ask Claude</h2>
<form>
<div class="ask">
<label class="q">Your question<textarea name="q" rows="3"></textarea></label>
<fieldset><legend>Give Claude</legend>
<label class="sec"><input type="radio" name="scope" value="section"> This section: <span class="sn"></span></label>
<label><input type="radio" name="scope" value="page"> The whole page (long, so it uses more of your Claude allowance)</label></fieldset>
<p class="askd-small">Your question and the <span class="lv"></span> text are copied and Claude opens in a new tab. <b>Paste</b> them into its message box and send. You need a Claude account; a free one will do.</p>
<p class="askd-small">Claude is an AI and can make mistakes. Its answers are not the author’s.</p>
<div class="askd-row"><button type="submit" class="ask-claude fill">Copy, open Claude, ${touch ? 'paste' : keys}</button><button type="button" class="ask-claude close">Close</button></div>
</div>
<div class="done" role="status"></div>
<textarea class="manual" rows="6" readonly hidden aria-label="Text to copy"></textarea>
</form>`;
  document.body.append(d);
  const $ = s => d.querySelector(s);
  const form = $('form');
  let current = null;

  function open(section) {
    current = section;
    $('.sec').hidden = !section;
    if (section) $('.sn').textContent = tidy(text(section.querySelector('h2'))).replace(/^#+\s*/, '');
    form.elements.scope.value = section ? 'section' : 'page';
    $('.lv').textContent = LEVELS[level()] ? LEVELS[level()] + '-level' : 'page';
    $('.done').textContent = '';
    $('.ask').hidden = false;
    $('.manual').hidden = true;
    d.showModal();
    form.elements.q.focus();
  }

  form.addEventListener('submit', async e => {
    e.preventDefault();
    const out = compose(form.elements.q.value.trim(), form.elements.scope.value === 'section' ? current : null);
    const asked = form.elements.q.value.trim() !== '';
    const paste = touch ? 'press and hold in the message box, then tap <b>Paste</b>'
      : `click in the message box and press <kbd>${keys}</kbd>`;
    let copied = true;
    try {
      await navigator.clipboard.writeText(out);
    } catch (err) {
      copied = false;
    }
    $('.ask').hidden = true;
    $('.done').innerHTML = `
<p class="askd-lead">${copied ? 'Copied. Now paste it into Claude.' : 'Your browser blocked copying. Copy the selected text below, then paste it into Claude.'}</p>
<p>Claude’s message box will be <b>empty</b> until you paste.</p>
<ol><li>${copied ? 'Go to the Claude tab. If none opened, use the button below.' : 'Open Claude with the button below.'}</li><li>There, ${paste}.</li><li>${asked ? 'Send it. Your question is included.' : 'Add your question, then send.'}</li></ol>
<div class="askd-row"><a class="ask-claude fill" href="${CLAUDE}" target="_blank" rel="noopener">Open Claude</a><button type="button" class="ask-claude back">Back</button></div>`;
    $('.back').addEventListener('click', () => { $('.done').textContent = ''; $('.manual').hidden = true; $('.ask').hidden = false; form.elements.q.focus(); });
    if (copied) {
      $('.done a').focus();
      const w = window.open(CLAUDE, '_blank');
      if (w) w.opener = null;
      return;
    }
    const m = $('.manual');
    m.value = out; m.hidden = false; m.focus(); m.select();
  });
  $('.close').addEventListener('click', () => d.close());
  d.addEventListener('click', e => { if (e.target === d) d.close(); });

  // ---- buttons ----
  function button(label, section, fill) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ask-claude' + (fill ? ' fill' : '');
    b.textContent = label;
    b.addEventListener('click', () => open(section));
    return b;
  }
  const levels = [...document.querySelectorAll('.sw')].find(s => s.querySelector('[data-v]'));
  const top = levels || document.querySelector('h1');
  if (top) {
    const b = button('Ask Claude about this page', null, true);
    b.style.marginTop = '14px';
    top.after(b);
  }
  for (const s of document.querySelectorAll('section')) {
    const h = s.querySelector('h2');
    if (!h) continue;
    let at = h;
    while (at.nextElementSibling && at.nextElementSibling.matches('.ref,.up')) at = at.nextElementSibling;
    const b = button('Ask Claude about this section', s);
    b.style.display = 'block';
    b.style.marginTop = '.8em';
    at.after(b);
  }
})();
