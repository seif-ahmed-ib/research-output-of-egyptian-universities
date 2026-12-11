'use strict';

function evidenceStatus(value) {
  return badge(value, value === 'FAIL' ? 'fail' : ['PARTIAL', 'NOT VERIFIED', 'mismatch', 'unavailable'].includes(value) ? 'warn' : '');
}

function evidencePager(endpoint, parameters, columns, rowView, label, filters = [], initial = null) {
  const results = el('div');
  const search = input('q', `Search ${label.toLowerCase()}`);
  const form = el('form', {class: 'filters', role: 'search'}, field('Search', search, true),
    filters.map(([title, name, values, selected]) => field(title, select(name, values, selected))));
  let revision = 0;
  let pending;
  function display(data) {
    if (data.available === false) {
      results.replaceChildren(message('The saved evidence file is unavailable.'));
      return;
    }
    results.replaceChildren(el('div', {class: 'toolbar'}, el('span', {role: 'status'}, `${fmt(data.total)} ${label.toLowerCase()}`),
      el('div', {class: 'toolbar-actions'}, button('Previous', () => load(data.page - 1), {disabled: data.page <= 1}),
        el('span', {}, `Page ${data.page} / ${data.pages}`), button('Next', () => load(data.page + 1), {disabled: data.page >= data.pages}))),
      data.items.length ? table(columns, data.items.map(rowView), label, true) : message('No rows match these filters.'));
  }
  async function load(page = 1) {
    const request = ++revision;
    results.setAttribute('aria-busy', 'true');
    try {
      const response = await api(endpoint, {...parameters, ...Object.fromEntries(new FormData(form)), page, size: 20});
      if (request === revision) display(response);
    } catch (error) {
      if (request === revision) results.replaceChildren(message(error.message, true));
    } finally {
      if (request === revision) results.setAttribute('aria-busy', 'false');
    }
  }
  form.addEventListener('submit', (event) => { event.preventDefault(); clearTimeout(pending); void load(); });
  form.addEventListener('change', (event) => { if (event.target !== search) void load(); });
  search.addEventListener('input', () => { clearTimeout(pending); pending = setTimeout(() => load(), 210); });
  if (initial) display(initial);
  else void load();
  return el('div', {}, form, results);
}

function evidenceTable(kind, label, columns) {
  const filters = kind === 'matching' ? [['Decision', 'status', [['', 'All decisions'], ['accepted', 'Accepted'],
    ['unmatched', 'Unmatched'], ['rejected', 'Rejected'], ['needs_review', 'Needs review']]]] : [];
  return evidencePager('evidence-table', {kind}, columns.map(([name]) => name), (row) => columns.map(([, key]) =>
    key === 'review_notes' ? el('div', {}, row[key] || '—', row.review_decision && el('small', {class: 'secondary'}, row.review_decision))
      : key === 'status' ? evidenceStatus(titleCase(row[key].replaceAll('_', ' '))) : language(row[key] ?? '—')), label, filters);
}

function documentBlock(text, arabic = false) {
  if (!text) return message('The saved document is unavailable.');
  return el('article', {class: 'evidence-document', dir: arabic ? 'rtl' : 'ltr', lang: arabic ? 'ar' : 'en'},
    text.split('\n').filter((line) => line.trim()).map((line) => {
      const prefix = line.match(/^(#{1,6})\s+(.*)$/);
      const raw = prefix ? prefix[2] : line;
      const parts = raw.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).map((part) => part.startsWith('`') && part.endsWith('`')
        ? el('code', {dir: 'ltr'}, part.slice(1, -1)) : part.startsWith('**') && part.endsWith('**')
          ? el('strong', {}, part.slice(2, -2)) : part);
      return el(prefix ? `h${Math.min(Number(prefix[1].length) + 1, 6)}` : 'p', {dir: 'auto'}, parts);
    }));
}

async function compliancePage(params, ticket) {
  const data = await api('compliance');
  if (ticket !== state.view) return;
  const counts = (category) => data.summary[category] || {};
  const cover = table(['Official category', 'Evidence verified', 'Outstanding or partial'], data.categories.map((category) => [
    titleCase(category), fmt(counts(category)['VERIFIED PASS'] || 0),
    fmt((counts(category).PARTIAL || 0) + (counts(category)['NOT VERIFIED'] || 0) + (counts(category).FAIL || 0)),
  ]), 'Cover-sheet categories');
  const requirements = evidencePager('compliance', {}, ['Requirement', 'Official document', 'Assigned responsibility', 'Status', 'Evidence'],
    (row) => [el('div', {}, el('strong', {}, row['Requirement ID']), el('div', {}, row['Official requirement'])), row['Document page'],
      row['Responsible member'], evidenceStatus(row.Status), button('View evidence', () => dialogBody(row['Official requirement'],
        el('dl', {class: 'evidence-details'}, Object.entries(row).map(([key, value]) => el('div', {}, el('dt', {}, key), el('dd', {}, language(value || '—')))))))],
    'Requirements', [['Category', 'category', [['', 'All categories'], ...data.categories, 'Individual discussion', 'Cover sheet']],
      ['Status', 'status', [['', 'All statuses'], ...data.statuses]], ['Assigned member', 'member', [['', 'All members'], ...data.members]]], data);
  main.replaceChildren(heading('Course evidence', 'Academic compliance',
    'Follow each requirement to its implementation, saved output, verification result and outstanding evidence.'),
  el('div', {class: 'stack'}, panel('Cover-sheet categories', 'Evidence counts describe the work reviewed. Grading remains with the instructor.', cover),
    panel('Requirement register', 'Includes individual discussion, instructor decisions and cover-sheet approvals.', requirements)));
}

async function ingestionPage(params, ticket) {
  const data = await api('ingestion');
  if (ticket !== state.view) return;
  const names = {ror: 'ROR', wikipedia: 'Wikipedia', openalex: 'OpenAlex', crossref: 'Crossref', _runs: 'Run metadata'};
  const cards = el('div', {class: 'metrics source-metrics'}, Object.entries(data.snapshots).map(([name, row]) =>
    metric(names[name], fmt(row.files), `${fmt(row.records)} records · ${row.first ? row.first.slice(0, 10) : 'Unavailable'}`)));
  const manifest = evidencePager('ingestion', {}, ['Registered file', 'Source', 'Retrieved UTC', 'Rows', 'SHA-256'], (row) => [
    el('div', {}, el('strong', {}, row.file), el('div', {class: 'secondary'}, row.notes, row.source_url && ` · ${row.source_url}`)),
    names[row.source] || row.source, row.retrieved_at_utc, fmt(Number(row.rows)), button('Verify hash', async () => {
      dialogBody('Manifest integrity', message('Reading the selected raw file…'));
      try {
        const info = await api('hash', {file: row.file});
        if (dialog.open) dialogBody('Manifest integrity', el('div', {class: 'stack'}, evidenceStatus(info.status),
          el('p', {class: 'trace-ref'}, info.file), el('dl', {class: 'evidence-details'},
            [['Expected SHA-256', info.expected], ['Actual SHA-256', info.actual || 'Unavailable']].map(([key, value]) =>
              el('div', {}, el('dt', {}, key), el('dd', {}, el('code', {}, value)))))));
      } catch (error) { if (dialog.open) dialogBody('Manifest integrity', message(error.message, true)); }
    })], 'Manifest rows', [['Source', 'source', [['', 'All sources'], ...Object.entries(names)]]], data);
  main.replaceChildren(heading('Archive and repeatability', 'Ingestion & provenance',
    'Inspect the four source archives, their collection records and read-only file integrity checks.'), cards,
  switcher([['manifest', 'Manifest & hashes'], ['collection', 'Collection safeguards'], ['history', 'Historical acquisition']], params.get('tab'), (tab) => {
    if (tab === 'manifest') return manifest;
    if (tab === 'history') return panel('Historical acquisition', 'Separate evidence for historical snapshots and the controlled demonstration.', documentBlock(data.history));
    return el('div', {class: 'stack'}, panel('Collection safeguards', 'Settings from the local configuration.',
      [meta([['Timeout', `${data.http.timeout_seconds} s`], ['Maximum retries', data.http.max_retries],
        ['Backoff', `${data.http.backoff_seconds} s`], ['Minimum interval', `${data.http.min_delay_seconds} s`]]),
      el('p', {}, 'OpenAlex and Crossref use cursor pagination. The Wikipedia collector checks robots.txt, uses a descriptive user agent with contact and reuses saved snapshots.'),
      el('div', {class: 'toolbar-actions'}, excerptButton('pagination', 'Pagination code'), excerptButton('scraping', 'Scraper code'),
        excerptButton('http', 'Timeouts and retries code'), excerptButton('manifest', 'Hash validation code'))]),
    panel('Source evaluation', '', documentBlock(data.evaluations)));
  }));
}

function codeBlock(excerpt) {
  return el('div', {}, el('p', {class: 'secondary'}, `${excerpt.file}:${excerpt.start} · ${excerpt.function}${excerpt.truncated ? ' · first 85 lines' : ''}`),
    el('pre', {dir: 'ltr', tabindex: '0'}, excerpt.lines.map((line, index) => `${excerpt.start + index}  ${line}`).join('')));
}

function excerptButton(key, label = 'View source excerpt') {
  return button(label, async () => {
    dialogBody('Pipeline source', message('Reading the implementation…'));
    try { const data = await api('excerpt', {key}); if (dialog.open) dialogBody(data.function, codeBlock(data)); }
    catch (error) { if (dialog.open) dialogBody('Pipeline source', message(error.message, true)); }
  });
}

function demoPanel() {
  const container = el('div');
  void api('demo').then(({examples}) => {
    const picker = select('key', Object.entries(examples).map(([key, [title]]) => [key, title]));
    const value = el('textarea', {rows: 2, maxlength: 1100, dir: 'auto'});
    const edit = field('Example input', value, true);
    const result = el('div');
    const reset = () => { value.value = examples[picker.value][1]; edit.hidden = !value.value; };
    let generation = 0;
    async function run() {
      const ticket = ++generation;
      result.replaceChildren(message('Running the example…'));
      try {
        const demo = await api('demo', {key: picker.value, input: value.value.trim().replaceAll('\n', ' ')});
        if (ticket === generation) result.replaceChildren(el('div', {class: 'stack'}, el('p', {class: 'secondary'}, demo.label),
          el('pre', {dir: 'auto', tabindex: '0', 'aria-label': 'Demonstration result'}, JSON.stringify(demo.result, null, 2)), codeBlock(demo.excerpt)));
      } catch (error) { if (ticket === generation) result.replaceChildren(message(error.message, true)); }
    }
    picker.addEventListener('change', () => { reset(); void run(); });
    reset();
    container.replaceChildren(panel('Run a wrangling example', 'Educational inputs and saved-release examples are labelled in the result.',
      [el('div', {class: 'filters'}, field('Operation', picker), edit, button('Run demonstration', run, {primary: true})), result]));
    void run();
  }).catch((error) => container.replaceChildren(message(error.message, true)));
  return container;
}

function officialFigureView(supplementary = false) {
  const container = el('div', {class: 'figure-grid'});
  void api('figures').then((data) => {
    const figures = data.filter((row) => row.official !== supplementary);
    if (!figures.length) { container.append(message('The requested saved figures are unavailable.')); return; }
    container.replaceChildren(...figures.map((figure) => {
      const thumbnail = el('button', {type: 'button', 'aria-label': `Enlarge ${figure.title}`},
        el('img', {src: figure.url, alt: ''}), el('span', {class: 'caption'}, figure.requirement));
      thumbnail.addEventListener('click', () => dialogBody(figure.title, el('div', {},
        el('img', {class: 'figure-large', src: figure.url, alt: figure.title}),
        section('Finding', el('p', {}, figure.finding || 'See the saved quality report.')),
        section('Input and generation', el('p', {}, `${figure.inputs} · ${figure.file} · ${figure.function}`)),
        figure.limit && section('Interpretation', el('p', {}, figure.limit)))));
      return el('figure', {class: 'panel figure-card'}, thumbnail);
    }));
  }).catch((error) => container.replaceChildren(message(error.message, true)));
  return container;
}

async function teamPage(params, ticket) {
  const data = await api('team');
  if (ticket !== state.view) return;
  const boundary = '## إجابات الأسئلة الستة الرسمية';
  const guide = data.guide || '';
  const index = guide.indexOf(boundary);
  main.replaceChildren(heading('DSC 412 · Individual discussion', 'Team & defense',
    'Assigned responsibilities and implementation references come from the project guide. Personal contributions require authentic evidence.'),
  panel('دليل المناقشة بالمصري', 'Authoritative Arabic defense guide',
    switcher([['roles', 'Assigned roles'], ['questions', 'Official questions']], params.get('tab'), (tab) =>
      documentBlock(index === -1 ? guide : tab === 'roles' ? guide.slice(0, index) : guide.slice(index), true))));
}
