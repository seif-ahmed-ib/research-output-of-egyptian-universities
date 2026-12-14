'use strict';

const main = document.querySelector('#main');
const navigation = document.querySelector('#navigation');
const dialog = document.querySelector('#record-dialog');
const controls = document.querySelector('#presentation-controls');
const routes = {
  research: ['Research explorer','M4 19h16M6 16V9m6 7V4m6 12v-5'],
  journey: ['Data journey','M4 6h16M4 12h16M4 18h16'],
  lab: ['Wrangling lab','M9 4h6m-5 0v7l-5 8h14l-5-8V4'],
  overview: ['Overview', 'M3 10V4h7v6zm11 0V4h7v6zM3 20v-6h7v6zm11 0v-6h7v6z'],
  universities: ['Universities', 'M3 9l9-5 9 5H3zm2 11v-7m5 7v-7m4 7v-7m5 7v-7M3 20h18'],
  publications: ['Publications', 'M6 3h8l4 4v14H6zm8 0v5h4M9 12h6m-6 4h6'],
  analytics: ['Analytics & figures', 'M4 3v17h17M8 16v-4m5 4V7m5 9v-6'],
  compliance: ['Academic compliance', 'M5 4h14v16H5zm3 5 1 1 2-2m2 2h3m-8 4 1 1 2-2m2 2h3'],
  ingestion: ['Ingestion & provenance', 'M4 6h16v3H4zm2 3v11h12V9m-9 4h6'],
  pipeline: ['Wrangling pipeline', 'M5 4h5v5H5zm9 11h5v5h-5zM10 6h6v5m-9-2v8h7'],
  quality: ['Data quality', 'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zm-3 9l2 2 4-4'],
  trace: ['Record tracing', 'M8 16l-2 2a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m4 0l2-2a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0m-4 0l8-8'],
  team: ['Team & defense', 'M8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm-5 8v-2c0-4 10-4 10 0v2m3-14a3 3 0 0 1 0 6m1 3c3 0 4 2 4 4'],
};
const presentationSteps = [
  ['overview', '', 'Research question'], ['ingestion', 'manifest', 'Acquisition'],
  ['pipeline', 'cleaning', 'Cleaning'], ['lab', '', 'Transformation demonstrations'],
  ['pipeline', 'joins', 'Integration'], ['quality', 'checks', 'Validation'],
  ['analytics', 'figures', 'Results'], ['journey', '', 'Live tracing'],
];
const sourceColors = {openalex_only: '#9bcbaf', both: '#f0cc83', crossref_only: '#d1e3f1'};
const arrow = 'M4 12h15m-6-5l6 5-6 5';
const expand = 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5';
const integerFormat = new Intl.NumberFormat('en');
const percentFormat = new Intl.NumberFormat('en', {style: 'percent', maximumFractionDigits: 1});
const countryNames = new Intl.DisplayNames(['en'], {type: 'region', fallback: 'code'});
const state = {overview: null, universities: [], route: '', view: 0, presenting: false, modal: 0};

function el(tag, attributes = {}, ...children) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (value !== null && value !== undefined && value !== false) element.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child !== null && child !== undefined && child !== false) element.append(child);
  }
  return element;
}

function svg(tag, attributes, ...children) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

function icon(path) {
  return svg('svg', {class: 'icon', viewBox: '0 0 24 24', 'aria-hidden': 'true'}, svg('path', {d: path}));
}

const fmt = (value) => value === null || value === undefined ? 'Unavailable' : integerFormat.format(value);
const pct = (part, whole) => whole ? percentFormat.format(part / whole) : '—';
const language = (value) => el('bdi', {dir: 'auto'}, value);
const country = (code) => countryNames.of(code);
const titleCase = (text) => text ? text.charAt(0).toUpperCase() + text.slice(1) : '';
const source = (key) => state.overview.filters.sources[key] || key;
const sourceName = (key) => ({openalex: 'OpenAlex', crossref: 'Crossref'}[key] || key);
const period = () => state.overview.years.length ? state.overview.years.join(', ') : 'Unavailable';

function route(page, params = {}) {
  const query = new URLSearchParams(params).toString();
  return `#${page}${query ? `?${query}` : ''}`;
}

async function api(name, params = {}) {
  const url = new URL(`/api/${name}`, location.origin);
  url.search = new URLSearchParams(params);
  const response = await fetch(url, {cache: 'no-store'});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The release could not be read.');
  return data;
}

function button(label, handler, options = {}) {
  const node = el('button', {type: 'button', class: options.primary ? 'button primary' : 'button',
    disabled: options.disabled}, options.icon && icon(options.icon), label);
  node.addEventListener('click', handler);
  return node;
}

function link(label, to, params = {}, options = {}) {
  return el('a', {href: route(to, params), class: options.button ? 'button' : 'text-link'},
    label, options.arrow === false ? null : icon(arrow));
}

function message(text, error = false) {
  return el('p', {class: `message${error ? ' error' : ''}`, role: error ? 'alert' : 'status'}, text);
}

function heading(section, title, description, extra) {
  return el('section', {class: 'page-head'}, el('div', {},
    el('p', {class: 'eyebrow'}, section), el('h1', {}, title), description && el('p', {}, description)), extra);
}

function panel(title, description, body, {action, className = ''} = {}) {
  return el('section', {class: `panel ${className}`}, el('div', {class: 'panel-head'},
    el('div', {}, el('h2', {}, title), description && el('p', {}, description)), action), body);
}

function badge(text, style = '') { return el('span', {class: `tag ${style}`}, text); }

function tags(values, empty = 'Unavailable in the release.') {
  return values.length ? el('div', {class: 'tag-list'}, values.map((value) => badge(language(value))))
    : el('p', {class: 'secondary'}, empty);
}

function meta(pairs) {
  return el('dl', {class: 'meta-grid'}, pairs.map(([label, value]) =>
    el('div', {}, el('dt', {}, label), el('dd', {}, value ?? 'Unavailable'))));
}

function section(title, body) {
  return el('section', {class: 'subsection'}, el('h3', {}, title), body);
}

function chart(items, {rank = false, max, label, value, href, limit = 12} = {}) {
  const dataset = items.slice(0, limit);
  if (!dataset.length) return el('p', {class: 'secondary'}, 'No records in this selection.');
  const ceiling = max || Math.max(...dataset.map((row) => row.value), 1);
  return el('div', {class: 'chart'}, dataset.map((row, index) => {
    const to = href && href(row);
    return el(to ? 'a' : 'div', {class: 'chart-row', href: to || null},
      el('span', {class: 'chart-label'}, rank && el('span', {class: 'chart-rank', 'aria-hidden': 'true'},
        String(index + 1).padStart(2, '0')), language(label ? label(row.label) : row.label)),
      svg('svg', {class: 'bar', viewBox: '0 0 100 10', preserveAspectRatio: 'none', 'aria-hidden': 'true'},
        svg('rect', {width: 100, height: 10, class: 'bar-track'}),
        svg('rect', {width: row.value / ceiling * 100, height: 10, class: 'bar-fill'})),
      el('span', {class: 'chart-value'}, value ? value(row.value) : fmt(row.value)));
  }));
}

function table(headers, records, label, scroll = false) {
  const columns = headers.map((entry) => typeof entry === 'string' ? [entry, ''] : entry);
  return el('div', {class: `table-wrap${scroll ? ' scroll' : ''}`},
    el('table', {'aria-label': label}, el('thead', {}, el('tr', {}, columns.map(([name, cls]) =>
      el('th', {scope: 'col', class: cls}, name)))), el('tbody', {}, records.map((cells) =>
      el('tr', {}, cells.map((cell, index) => el('td', {class: columns[index][1]}, cell)))))));
}

function field(label, control, grow = false) {
  control.setAttribute('aria-label', label);
  return el('label', {class: grow ? 'field grow' : 'field'}, label, control);
}

function select(name, values, chosen) {
  const node = el('select', {name}, values.map((entry) => {
    const [key, label] = typeof entry === 'string' ? [entry, entry] : entry;
    return el('option', {value: key}, label);
  }));
  if (values.some((entry) => (Array.isArray(entry) ? entry[0] : entry) === chosen)) node.value = chosen;
  return node;
}

function input(name, placeholder, value = '') {
  const node = el('input', {name, type: 'search', dir: 'auto', placeholder, maxlength: 240, autocomplete: 'off'});
  node.value = value;
  return node;
}

function metric(name, value, caption) {
  return el('div', {class: 'metric'}, el('dt', {}, name), el('dd', {}, el('strong', {}, value), el('span', {}, caption)));
}

function sourceRail(sources, total) {
  let offset = 0;
  const segments = sources.map((row) => {
    const width = total ? row.value / total * 1000 : 0;
    const segment = svg('rect', {x: offset, width, height: 8, fill: sourceColors[row.key]});
    offset += width;
    return segment;
  });
  return [svg('svg', {class: 'source-rail', viewBox: '0 0 1000 8', preserveAspectRatio: 'none', 'aria-hidden': 'true'}, ...segments),
    el('div', {class: 'source-legend'}, sources.map((row) => el('a', {href: route('publications', {source: row.key})},
      el('span', {class: `legend-dot ${row.key}`, 'aria-hidden': 'true'}), `${row.label} `, el('strong', {}, fmt(row.value)))) )];
}

function overview() {
  const data = state.overview;
  const validation = data.validation;
  const leadRows = data.leaders.map((row) => ({label: row.name_en || row.name_ar, value: row.works, key: row.university_id}));
  main.replaceChildren(heading('University research · Egypt', 'Research output of Egyptian universities',
    'Explore the research corpus by institution, source and international partner.',
    el('div', {class: 'scope-note'}, el('span', {class: 'eyebrow'}, 'Study period'), el('strong', {}, period()))),
  el('dl', {class: 'metrics'}, metric('Unique publications', fmt(data.works), 'One record per research work'),
    metric('Universities', fmt(data.university_count), 'Egyptian institutions in scope'),
    metric('Work–university links', fmt(data.links), 'One link per work and affiliated university'),
    metric('Internationally linked works', fmt(data.international), `${pct(data.international, data.works)} of unique publications`)),
  el('div', {class: 'overview-grid'},
    panel('Leading universities', 'Distinct publications credited to each university',
      [chart(leadRows, {rank: true, limit: 6, href: (row) => route('universities', {id: row.key})}),
        el('p', {class: 'annotation'}, 'A publication can count once for each of its affiliated universities.')],
      {action: link('Explore universities', 'universities')}),
    panel('International collaboration', 'Partners from recorded author affiliations',
      [el('p', {class: 'partner-stat'}, el('strong', {}, fmt(data.partner_count)), 'partner countries and territories'),
        chart(data.charts.countries, {label: country, limit: 4}),
        el('p', {class: 'annotation'}, 'A publication can have more than one partner.')],
      {className: 'partner', action: link('All partners', 'analytics', {tab: 'countries'})}),
    panel('Source integration', 'OpenAlex and Crossref joined on normalized DOI',
      sourceRail(data.charts.sources, data.works), {className: 'panel-highlight', action: link('Inspect records', 'publications')}),
    panel('Release validation', 'Saved pipeline checks', [
      validation ? el('p', {class: 'quality-line'}, el('strong', {}, `${fmt(validation.passed)} / ${fmt(validation.total)}`),
        `checks passed · ${fmt(validation.critical_failures)} critical failures`) : el('p', {}, 'Validation results unavailable.'),
      data.matching_review !== null && el('a', {class: 'text-link review-link', href: route('quality', {tab: 'matching'})},
        `${fmt(data.matching_review)} university matches need review`, icon(arrow))],
      {action: link('View checks', 'quality')})),
  el('footer', {class: 'overview-foot'}, el('span', {}, 'Research inputs · ROR, OpenAlex, Crossref, Wikipedia'),
    el('span', {}, `${fmt(data.raw_files)} registered raw files · ${fmt(data.datasets)} final tables · ${fmt(data.figures.length)} original figures`)));
}

function universities(params, ticket) {
  const groups = state.overview.filters.groups;
  const query = input('q', 'University name, Arabic name, or ROR', params.get('q') || '');
  const group = select('group', [['', 'All groups'], ...groups], params.get('group'));
  const sort = select('sort', [['output', 'Most publications'], ['fewest', 'Fewest publications'], ['name', 'English name']]);
  const form = el('form', {class: 'filters', role: 'search'}, field('Search universities', query, true),
    field('Group', group), field('Sort', sort));
  const results = el('div');
  const profile = el('section', {class: 'panel profile', 'aria-label': 'University profile'});
  let selected = params.get('id') || '';
  let generation = 0;
  let detailGeneration = 0;
  let timer;
  main.replaceChildren(heading('Institutional output', 'University explorer',
    'Search in Arabic or English and inspect each institution’s publications, terms, topics and partners.'),
  form, el('div', {class: 'uni-layout'}, results, profile));

  async function openProfile(key) {
    const request = ++detailGeneration;
    profile.replaceChildren(message('Reading the university profile…'));
    try {
      const row = await api('university', {id: key});
      if (request !== detailGeneration || ticket !== state.view) return;
      profile.replaceChildren(el('div', {class: 'panel-head'}, el('div', {},
        el('h2', {}, language(row.name_en || row.name_ar)), row.name_ar && el('p', {lang: 'ar'}, language(row.name_ar))),
      badge(row.university_group)), meta([['Publications', fmt(row.works)], ['Founding year', row.founding_year || null],
        ['Internationally linked', fmt(row.international)], ['ROR identifier', el('span', {class: 'ror-id', dir: 'ltr'}, row.ror_id)]]),
      link('Browse this university’s publications', 'publications', {university: row.university_id}, {button: true}),
      section('Top research terms', tags(row.terms.map((term) => `${term.label} · ${fmt(term.value)}`))),
      section('Keyword topics', chart(row.topics, {limit: 5, href: (item) => route('publications',
        {university: row.university_id, topic: item.label})})),
      section('International partners', chart(row.countries, {label: country, limit: 5})));
    } catch (error) {
      if (request === detailGeneration && ticket === state.view) profile.replaceChildren(message(error.message, true));
    }
  }

  async function load() {
    clearTimeout(timer);
    const request = ++generation;
    results.setAttribute('aria-busy', 'true');
    try {
      const items = await api('universities', {q: query.value.trim(), group: group.value, sort: sort.value});
      if (request !== generation || ticket !== state.view) return;
      const key = items.some((row) => row.university_id === selected) ? selected : items[0]?.university_id;
      selected = key;
      results.replaceChildren(el('p', {class: 'toolbar', role: 'status'},
        `${fmt(items.length)} ${items.length === 1 ? 'university' : 'universities'}`),
        items.length ? table(['University', 'Group', ['Works', 'number']], items.map((row) => {
          const open = el('a', {class: 'table-title', href: route('universities', {id: row.university_id}),
            'aria-current': row.university_id === selected ? 'true' : null}, language(row.name_en || row.name_ar));
          open.addEventListener('click', (event) => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            results.querySelector('[aria-current]')?.removeAttribute('aria-current');
            open.setAttribute('aria-current', 'true');
            selected = row.university_id;
            history.replaceState(null, '', route('universities', {id: selected, q: query.value, group: group.value}));
            void openProfile(selected);
          });
          return [el('div', {}, open, row.name_ar && el('span', {class: 'secondary table-sub', lang: 'ar'}, language(row.name_ar))),
            badge(row.university_group), fmt(row.works)];
        }), 'University search results', true) : message('No universities match these filters.'));
      if (key) void openProfile(key);
      else {
        detailGeneration += 1;
        profile.replaceChildren(message('A matching university will appear here.'));
      }
    } catch (error) {
      if (request === generation && ticket === state.view) results.replaceChildren(message(error.message, true));
    } finally {
      if (request === generation) results.removeAttribute('aria-busy');
    }
  }
  query.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(load, 190); });
  group.addEventListener('change', load);
  sort.addEventListener('change', load);
  form.addEventListener('submit', (event) => { event.preventDefault(); void load(); });
  return load();
}

function publicationMetadata(row) {
  return meta([['Work ID', row.work_id], ['DOI', row.doi || null],
    ['Published', row.publication_date ? `${row.publication_date} · ${row.date_precision} precision` : null],
    ['Type', titleCase(row.work_type)], ['Citations', fmt(row.citation_count)], ['Source presence', source(row.source_presence)]]);
}

function dialogBody(title, body) {
  const close = button('Close', () => dialog.close());
  document.querySelector('#dialog-content').replaceChildren(el('div', {class: 'dialog-head'},
    el('h2', {id: 'dialog-title', dir: 'auto'}, title), close),
  el('div', {class: 'dialog-body'}, body));
  if (!dialog.open) dialog.showModal();
  close.focus();
}

async function openPublication(key) {
  const request = ++state.modal;
  dialogBody('Publication record', message('Reading the publication…'));
  try {
    const row = await api('publication', {id: key});
    if (request !== state.modal || !dialog.open) return;
    dialogBody(row.title || 'Untitled work', [publicationMetadata(row),
      link('Trace this record', 'trace', {id: key}, {button: true}),
      section('Abstract', el('p', {class: 'detail-text', dir: 'auto'}, row.abstract || 'No abstract in the final dataset.')),
      section('Associated universities', row.universities.length ? el('ul', {}, row.universities.map((university) =>
        el('li', {}, link(language(university.name_en || university.name_ar), 'universities', {id: university.university_id},
          {arrow: false})))) : el('p', {class: 'secondary'}, 'No university link in the final dataset.')),
      section('Collaborating countries', tags(row.countries.map(country), 'No foreign-country link in the final dataset.')),
      section('Keyword topics', tags(row.keyword_topics)), section('OpenAlex source topics', tags(row.topics)),
      section('Source provenance', row.source_refs.length ? el('ul', {}, row.source_refs.map((ref) =>
        el('li', {class: 'trace-ref'}, `${sourceName(ref.source)} · ${ref.raw_ref}`))) : tags([]))]);
  } catch (error) {
    if (request === state.modal && dialog.open) dialogBody('Publication record', message(error.message, true));
  }
}

function publications(params, ticket) {
  const {filters} = state.overview;
  const query = input('q', 'Title, DOI, or Work ID', params.get('q') || '');
  const university = select('university', [['', 'All universities'], ...state.universities.map((row) =>
    [row.university_id, row.name_en || row.name_ar])], params.get('university'));
  const presence = select('source', [['', 'All sources'], ...Object.entries(filters.sources)], params.get('source'));
  const kind = select('type', [['', 'All types'], ...filters.types.map((key) => [key, titleCase(key)])], params.get('type'));
  const topic = select('topic', [['', 'All topics'], ...filters.topics], params.get('topic'));
  const sort = select('sort', [['recent', 'Newest first'], ['oldest', 'Oldest first'], ['cited', 'Most cited'], ['title', 'Title A–Z']],
    params.get('sort'));
  const results = el('div');
  let generation = 0;
  let timer;
  const form = el('form', {class: 'filters publication-filters', role: 'search'}, field('Search publications', query, true), field('University', university),
    field('Source presence', presence), field('Research type', kind), field('Keyword topic', topic), field('Sort', sort),
    button('Clear', () => { form.reset(); query.value = ''; [university, presence, kind, topic, sort].forEach((node) => { node.selectedIndex = 0; });
      void load(1); }));
  main.replaceChildren(heading('Publication corpus', 'Publication explorer',
    'Search the final research corpus by title, DOI or Work ID. Open a publication to inspect its affiliations and sources.'), form, results);

  async function load(page) {
    clearTimeout(timer);
    const request = ++generation;
    results.setAttribute('aria-busy', 'true');
    try {
      const data = await api('publications', {...Object.fromEntries(new FormData(form)), page, size: 20});
      if (request !== generation || ticket !== state.view) return;
      const from = (data.page - 1) * data.size + 1;
      const pageReadout = `${fmt(from)}–${fmt(from + data.items.length - 1)} of ${fmt(data.total)} publications`;
      const pager = (top = false) => el('div', {class: top ? 'toolbar-actions' : 'pagination'},
        button('Previous', () => load(data.page - 1), {disabled: data.page <= 1}),
        el('span', {}, `Page ${fmt(data.page)} / ${fmt(data.pages)}`),
        button('Next', () => load(data.page + 1), {disabled: data.page >= data.pages}));
      results.replaceChildren(...[el('div', {class: 'toolbar'}, el('span', {role: 'status'}, data.total ? pageReadout : '0 publications'),
        data.total > data.size && pager(true)), data.total ? table(['Publication', ['Date', 'nowrap'], 'Type', 'Sources',
        ['Citations', 'number'], ['Univ.', 'number']], data.items.map((row) => {
        const open = el('button', {type: 'button', class: 'table-title text-button'}, language(row.title || 'Untitled work'));
        open.addEventListener('click', () => openPublication(row.work_id));
        return [el('div', {}, open, el('span', {class: 'secondary table-sub', dir: 'ltr'}, row.doi || row.work_id)),
          row.publication_date || '—', titleCase(row.work_type), badge(source(row.source_presence)),
          row.citation_count === null ? '—' : fmt(row.citation_count), fmt(row.university_count)];
      }), 'Publication search results') : message('No publications match these filters.'), data.total > data.size && pager()].filter(Boolean));
    } catch (error) {
      if (request === generation && ticket === state.view) results.replaceChildren(message(error.message, true));
    } finally {
      if (request === generation) results.removeAttribute('aria-busy');
    }
  }
  query.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => load(1), 190); });
  form.addEventListener('change', (event) => { if (event.target !== query) void load(1); });
  form.addEventListener('submit', (event) => { event.preventDefault(); void load(1); });
  return load(1);
}

function switcher(options, chosen, render) {
  const selected = options.some(([key]) => key === chosen) ? chosen : options[0][0];
  const body = el('div');
  const buttons = options.map(([key, label]) => {
    const tab = el('button', {type: 'button', class: 'tab', 'aria-pressed': String(key === selected)}, label);
    tab.addEventListener('click', () => {
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === tab));
      body.replaceChildren(render(key));
    });
    return tab;
  });
  body.append(render(selected));
  return el('div', {}, el('div', {class: 'tabs', role: 'group', 'aria-label': 'Choose section'}, buttons), body);
}

function analytics(params) {
  const data = state.overview;
  const options = [['summary', 'Supplementary research charts'], ['countries', 'All partners'], ['figures', 'Official figures'], ['profile', 'Supplementary figure']];
  const leaders = data.leaders.map((row) => ({label: row.name_en || row.name_ar, key: row.university_id, value: row.works}));
  const countPanel = (name, desc, key, options = {}) => panel(name, desc, chart(data.charts[key], options));
  main.replaceChildren(heading('Research evidence', 'Analytics & figures',
    `Explore the ${period()} corpus and inspect the original charts saved by the pipeline.`), switcher(options, params.get('tab'), (tab) => {
    if (tab === 'figures' || tab === 'profile') return officialFigureView(tab === 'profile');
    if (tab === 'countries') {
      return panel('Foreign partners', `${fmt(data.partner_count)} countries and territories · Distinct publications per partner`,
        table(['Country or territory', 'Source code', ['Works', 'number'], ['Share of corpus', 'number']], data.charts.countries.map((row) =>
          [country(row.label), row.label, fmt(row.value), pct(row.value, data.works)]), 'All international partners', true));
    }
    return el('div', {class: 'two-up'},
      panel('Leading universities', 'Distinct publications per institution', chart(leaders, {rank: true,
        href: (row) => route('universities', {id: row.key})})),
      el('div', {class: 'stack'}, countPanel('University groups', 'Distinct works within each group. Works can appear in multiple groups.', 'groups'),
        countPanel('DOI integration', 'Counts by merged source presence', 'sources', {href: (row) => route('publications', {source: row.key})})),
      countPanel('Keyword topics', 'Pipeline keyword tags. A work can have several tags.', 'topics',
        {href: (row) => route('publications', {topic: row.label})}),
      countPanel('International partners', 'Most frequent foreign work–country links', 'countries', {label: country, limit: 10}),
      countPanel('Citation distribution', 'Citations as recorded at retrieval, grouped by count', 'citations'),
      countPanel('Missing values', 'Final works · Empty fields, lists or objects', 'missing', {max: data.works || 1,
        value: (count) => `${fmt(count)} · ${pct(count, data.works)}`, limit: 13}));
  }));
}

const pipelineStages = [
  ['Verify the source archive', 'src/pipeline.py · verify_raw → src/files.py · verify_manifest',
    'Raw files and MANIFEST.csv', 'Check that each recorded file exists and matches its saved SHA-256; detect unregistered raw files.',
    'Verified local snapshots', [], 'raw'],
  ['Parse registry and university list', 'src/files.py · parse_ror / src/scraping.py · parse_wikipedia',
    'ROR data dump and Wikipedia HTML', 'Select active Egyptian ROR institutions classified and named as universities; read founding dates and group headings from the saved HTML.',
    'ROR university scope and Wikipedia rows', [['universities', 'final', 'records', 'universities in final scope']]],
  ['Extract works', 'src/collect.py · extract_works', 'OpenAlex and Crossref snapshots',
    'Flatten nested work, date and author affiliation data and attach file-and-record locators.', 'Extracted source tables',
    [['openalex', 'extract', 'records', 'OpenAlex records'], ['crossref', 'extract', 'records', 'Crossref records']]],
  ['Clean and match', 'src/cleaning.py · run_cleaning / match_universities / deduplicate', 'Source rows and institution lists',
    'Normalize DOI, type, titles and citation values. Keep the most complete duplicate with its contributors. Match universities using names, aliases, acronyms and guarded fuzzy scoring.',
    'Cleaned source rows, matching decisions and rejects', [['openalex', 'clean', 'accepted', 'OpenAlex accepted'],
      ['crossref', 'clean', 'accepted', 'Crossref accepted'], ['crossref', 'clean', 'rejected', 'Crossref rejected'],
      ['wikipedia', 'match', 'needs_review', 'university matches to review']]],
  ['Rebuild text and tag topics', 'src/text_processing.py · build_text_features / src/abstract_rebuilder.py · rebuild_abstract',
    'Clean titles and source abstracts', 'Reconstruct inverted-index abstracts and apply configured keyword patterns. Retain source-native OpenAlex topics separately.',
    'Reconstructed abstracts and keyword tags', []],
  ['Integrate on DOI', 'src/integration.py · integrate / doi_merge', 'Clean OpenAlex and Crossref rows',
    'Use a one-to-one outer merge on normalized DOI. Keep DOI-less works separate and retain source references and field priorities.',
    'Integrated works and source mapping', [['works', 'integrate', 'works', 'integrated works'],
      ['works', 'integrate', 'merged_pairs', 'DOI pairs']], 'affiliations'],
  ['Transform and link', 'src/transformation.py · prepare_works / select_abstract', 'Integrated works, university IDs and text features',
    'Validate the date window and keep original precision. Prefer complete abstracts and create separate university, country and topic link tables.',
    'Candidate works and relationship tables', [['works', 'final', 'works', 'final works'], ['works', 'dates', 'rejected', 'date rejects']], 'links'],
  ['Summarize and profile', 'src/text_processing.py · build_top_terms / src/transformation.py · build_statistics / src/visualization.py · build_figures / src/profiling.py · build_reports',
    'Candidate works and link tables', 'Count distinct works within each university, group or country. Summarize title terms, missingness, citations and source integration.',
    'Statistics, figures and quality reports', [], 'figures'],
  ['Validate and publish', 'src/publishing.py · publish / src/validation.py · run_checks / src/provenance.py · build_lineage',
    'Candidate release, audit logs and raw references', 'Check keys, eligibility, reconciliation, statistics and resolvable lineage before publishing.',
    'Final CSVs, data dictionary and lineage', [], 'datasets'],
];

async function pipeline(params, ticket) {
  const header = heading('From snapshots to release', 'Data wrangling pipeline',
    'Follow the saved processing sequence from source verification to final validation and lineage.');
  main.replaceChildren(header, message('Reading the pipeline reports…'));
  const data = await api('pipeline');
  if (ticket !== state.view) return;
  const supplemental = {
    raw: [state.overview.raw_files, 'registered files'], links: [state.overview.links, 'work–university links'],
    figures: [state.overview.figures.length, 'saved figures'], datasets: [state.overview.datasets, 'final tables'],
    affiliations: [data.affiliations, 'affiliation rows without a university link'],
  };
  const options = [['workflow', 'Workflow'], ['demos', 'Demonstrations'], ['joins', 'Join evidence'],
    ['counts', 'Row reconciliation'], ['cleaning', 'Cleaning log summary'], ['dictionary', 'Data dictionary']];
  main.replaceChildren(header, switcher(options, params.get('tab'), (tab) => {
    if (tab === 'demos') return demoPanel();
    if (tab === 'joins') return el('div', {class: 'stack'}, panel('Analytical joins', '', evidenceTable('analytical', 'Analytical joins',
      [['Operation', 'operation'], ['Keys', 'key'], ['Join', 'join'], ['Input', 'input'], ['Output', 'output'],
      ['Matched', 'matched'], ['Unmatched', 'unmatched']])), panel('Auxiliary keyed lookups', '', evidenceTable('joins', 'Auxiliary joins', [['Operation', 'operation'], ['Left input', 'left_input'],
      ['Right input', 'right_input'], ['Keys', 'key'], ['Type', 'join_type'], ['Expected', 'expected_cardinality'], ['Max right', 'actual_max_rhs'],
      ['Left rows', 'left_rows'], ['Right rows', 'right_rows'], ['Output rows', 'output_rows'], ['Matched left', 'matched_left'],
      ['Unmatched left', 'unmatched_left'], ['Matched right', 'matched_right'], ['Unmatched right', 'unmatched_right'],
      ['Duplicates', 'duplicate_prevention'], ['Missing key', 'missing_key_behavior']])));
    if (tab === 'counts') return evidenceTable('balances', 'Row balances', [['Dataset', 'dataset'], ['Stage', 'stage'], ['Metric', 'metric'], ['Count', 'count'], ['Notes', 'notes']]);
    if (tab === 'cleaning') return evidenceTable('changes', 'Cleaning changes', [['Step', 'step'], ['Field', 'column'], ['Rule', 'rule'],
      ['Affected', 'rows_affected'], ['Before', 'before_example'], ['After', 'after_example']]);
    if (tab === 'dictionary') return data.dictionary ? table(['Table', 'Column', 'Description', 'Type', 'Nullable', 'Source', 'Rule'],
      data.dictionary.map((row) => [row.table_name, row.column_name, row.description, row.data_type, row.nullable, row.source,
        row.transformation_rule || '—']), 'Published data dictionary', true) : message('The published data dictionary is unavailable.');
    return el('div', {}, pipelineStages.map(([title, ref, from, operation, output, keys, extra], index) => {
      const counts = keys.flatMap(([dataset, stage, metric, label]) => {
        const row = data.reconciliation?.find((entry) => entry.dataset === dataset && entry.stage === stage && entry.metric === metric);
        return row ? [[Number(row.count), label]] : [];
      });
      if (extra && supplemental[extra][0] !== null) counts.push(supplemental[extra]);
      return el('article', {class: 'stage'}, el('span', {class: 'stage-index'}, index + 1), el('div', {class: 'panel'},
        el('h2', {}, title), el('code', {}, ref), el('dl', {class: 'stage-io'},
          [['Input', from], ['Operations', operation], ['Output', output]].map(([label, value]) =>
            el('div', {}, el('dt', {}, label), el('dd', {}, value)))),
        counts.length > 0 && el('div', {class: 'stage-metrics'}, counts.map(([count, label]) => badge(`${fmt(count)} ${label}`)))));
    }));
  }));
}

async function quality(params, ticket) {
  const header = heading('Release audit', 'Data quality & validation',
    'Inspect the saved validation report, missing values, rejected rows and outstanding university decisions.');
  main.replaceChildren(header, message('Reading the saved quality reports…'));
  const data = await api('quality');
  if (ticket !== state.view) return;
  const options = [['checks', 'Validation checks'], ['matching', 'University matching'], ['profile', 'Before/after profiling'],
    ['missing', 'Missing values & policy'], ['changes', 'Cleaning changes'], ['rejects', 'Rejected records'],
    ['balances', 'Row balances'], ['arabic', 'Arabic name evidence']];
  const totals = data.summary && el('dl', {class: 'metrics'}, metric('Checks run', fmt(data.summary.total), 'Saved validation report'),
    metric('Checks passed', fmt(data.summary.passed), 'All severities'),
    metric('Critical failures', fmt(data.summary.critical_failures), 'Critical checks that failed'),
    metric('Matches requiring review', fmt(data.matching?.needs_review ?? (data.matching ? 0 : null)), 'Wikipedia → ROR matching'));
  main.replaceChildren(...[header, totals, switcher(options, params.get('tab'), (tab) => {
    if (tab === 'matching') {
      if (!data.matching) return message('The university matching table is unavailable.');
      return el('div', {class: 'stack'}, el('div', {class: 'tag-list'}, ['accepted', 'unmatched', 'rejected', 'needs_review'].map((key) =>
        badge(`${titleCase(key.replaceAll('_', ' '))} · ${fmt(data.matching[key] || 0)}`))),
      evidenceTable('matching', 'University decisions', [['Wikipedia name', 'name'], ['Status', 'status'], ['Method', 'match_method'],
        ['Score', 'score'], ['ROR', 'ror_id'], ['Decision evidence', 'review_notes']]));
    }
    if (tab === 'profile') return evidenceTable('profile', 'Profiling rows', [['Dataset / stage', 'dataset'], ['Field', 'field'],
      ['Missing', 'missing'], ['Missing %', 'missing %'], ['Distinct', 'distinct']]);
    if (tab === 'balances') return evidenceTable('balances', 'Row balances', [['Dataset', 'dataset'], ['Stage', 'stage'], ['Metric', 'metric'], ['Count', 'count'], ['Notes', 'notes']]);
    if (tab === 'arabic') return evidenceTable('arabic-names', 'Name evidence', [['ROR', 'ror_id'], ['Official Arabic name', 'name_ar'],
      ['Source', 'source_url'], ['Retrieved', 'retrieved_date'], ['Evidence', 'evidence']]);
    if (tab === 'changes') return evidenceTable('row-changes', 'Row cleaning changes', [['Change', 'change_id'], ['Source', 'source'],
      ['Field', 'column'], ['Before', 'before_value'], ['After', 'after_value'], ['Reason', 'reason']]);
    if (tab === 'missing') {
      const policy = el('div');
      void api('policy').then((info) => policy.replaceChildren(documentBlock(info.policy))).catch((error) => policy.replaceChildren(message(error.message, true)));
      return el('div', {class: 'stack'}, panel('Missing fields in final works', 'Empty cells, empty lists and empty objects count as missing.',
        table(['Field', ['Missing', 'number'], ['Share of works', 'number']], data.missing.map((row) =>
          [row.label, fmt(row.value), pct(row.value, state.overview.works)]), 'Missing work fields')), panel('Missing-value policy', '', policy));
    }
    if (tab === 'rejects') {
      if (!data.rejected) return message('The rejected-record directory is unavailable.');
      return el('div', {class: 'stack'}, panel('Saved rejection counts', 'Duplicate handling keeps the most complete source record and retains contributor references.',
        table(['File', ['Rows', 'number'], 'Reasons'], data.rejected.map((row) =>
          [row.file, fmt(row.total), row.reasons.map((reason) => `${reason.label} (${fmt(reason.value)})`).join(' · ') || '—']), 'Rejected record counts')),
      switcher([['rejected-works', 'Works'], ['rejected-ror', 'ROR'], ['rejected-universities', 'Wikipedia'], ['rejected-dates', 'Dates']], '',
        (key) => evidenceTable(key, 'Rejected rows', [['Source', 'source'], ['Record', 'record_id'], ['Stage', 'step'], ['Reason', 'reject_reason'], ['Raw reference', 'raw_ref']])));
    }
    if (!data.checks) return message('The saved validation report did not provide readable checks.');
    return table(['Check', 'Severity', 'Status', ['Failing rows', 'number'], 'Rule'], data.checks.map((row) =>
      [row.name, badge(titleCase(row.severity), row.severity === 'warning' ? 'warn' : ''),
        badge(row.passed ? 'Pass' : 'Fail', row.passed ? '' : 'fail'), fmt(row.failing_rows), row.rule]), 'Saved validation checks');
  })].filter(Boolean));
}

function trace(params, ticket) {
  const work = input('id', 'W-… or 10.…', params.get('id') || '');
  const seed = el('input', {type: 'number', value: params.get('seed') || 23, min: -2147483648, max: 2147483647, step: 1, required: true});
  const results = el('div', {class: 'stack'});
  let generation = 0;
  const form = el('form', {class: 'filters'}, field('Work ID or DOI', work, true),
    el('button', {type: 'submit', class: 'button primary'}, 'Trace work'), field('Random seed', seed),
    button('Trace merged example', () => { work.value = 'W-c0938466442b6d49'; return load(work.value); }),
    button('Trace seeded random work', async () => {
      if (!seed.reportValidity()) return;
      const request = ++generation;
      results.replaceChildren(message('Selecting a work from the release…'));
      try {
        const sample = await api('sample', {seed: seed.value});
        if (request !== generation || ticket !== state.view) return;
        if (!sample.id) { results.replaceChildren(message('There are no works to sample.')); return; }
        work.value = sample.id;
        await load(sample.id, sample.seed);
      } catch (error) {
        if (request === generation && ticket === state.view) results.replaceChildren(message(error.message, true));
      }
    }));
  main.replaceChildren(heading('Record provenance', 'Trace a research work',
    'Follow a final publication to the original source records, recorded cleaning changes and field decisions.'), form, results);

  function rawControl(key, index) {
    const output = el('div');
    let loaded = false;
    const toggle = button('Load raw JSON', async () => {
      if (loaded) {
        output.hidden = !output.hidden;
        toggle.textContent = output.hidden ? 'Show raw JSON' : 'Hide raw JSON';
        toggle.setAttribute('aria-expanded', String(!output.hidden));
        return;
      }
      toggle.disabled = true;
      output.replaceChildren(message('Reading the original record…'));
      try {
        const response = await api('raw', {id: key, record: index});
        output.replaceChildren(el('pre', {tabindex: 0, 'aria-label': 'Original raw JSON'}, JSON.stringify(response.record, null, 2)));
        loaded = true;
        toggle.textContent = 'Hide raw JSON';
        toggle.setAttribute('aria-expanded', 'true');
      } catch (error) {
        output.replaceChildren(message(error.message, true));
      } finally { toggle.disabled = false; }
    });
    toggle.setAttribute('aria-expanded', 'false');
    return [toggle, output];
  }

  async function load(key, sampled) {
    const request = ++generation;
    results.replaceChildren(message('Reading final values and lineage…'));
    try {
      const data = await api('trace', {id: key});
      if (request !== generation || ticket !== state.view) return;
      history.replaceState(null, '', route('trace', sampled === undefined ? {id: key} : {id: key, seed: sampled}));
      const row = data.publication;
      const fields = Object.entries(row.field_sources);
      results.replaceChildren(...[sampled !== undefined && el('p', {class: 'secondary', role: 'status'}, `Reproducible sample · seed ${sampled}`),
        panel(language(row.title || 'Untitled work'), 'Final publication', [publicationMetadata(row),
          button('Open publication details', () => openPublication(row.work_id)),
          section('Recorded field-level source decisions', fields.length ? tags(fields.map(([field, value]) =>
            `${field} · ${value}`)) : tags([])),
          data.field_precedence && el('details', {}, el('summary', {}, 'Pipeline field precedence'),
            el('p', {class: 'annotation'}, 'The final abstract is selected separately by completeness and source rank.'),
            table(['Integrated field', 'Source order'], Object.entries(data.field_precedence).map(([field, priorities]) =>
              [field, priorities.map(sourceName).join(' → ')]), 'Pipeline field precedence')),
          data.status && el('p', {class: 'annotation'}, data.status),
          data.change_log_available === false && el('p', {class: 'annotation'}, 'The saved row-change log is unavailable.')]),
        ...data.records.map((item, index) => panel(`${sourceName(item.source)} · ${item.source_id || 'raw record'}`, item.integration_rule,
          [el('p', {class: 'trace-ref', dir: 'ltr'}, item.raw_ref),
            tags(item.field_names, 'No final field was attributed to this source.'),
            section('Recorded cleaning changes', item.changes.length ? table(['Field', 'Before', 'After', 'Reason'],
              item.changes.map((change) => [change.column, language(change.before_value), language(change.after_value), change.reason]),
              'Changes on this source record') : el('p', {class: 'secondary'}, 'No recorded field change was resolved for this raw record.')),
            item.unavailable_changes.length > 0 && el('p', {class: 'annotation'}, `Unresolved change IDs: ${item.unavailable_changes.join(', ')}`),
            el('div', {class: 'subsection'}, rawControl(key, index))]))].filter(Boolean));
    } catch (error) {
      if (request === generation && ticket === state.view) results.replaceChildren(message(error.message, true));
    }
  }
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const request = ++generation;
    try {
      const match = await api('locate', {q: work.value.trim()});
      if (request === generation) await load(match.id);
    } catch (error) { if (request === generation) results.replaceChildren(message(error.message, true)); }
  });
  if (work.value) return load(work.value, params.has('seed') ? seed.value : undefined);
  results.append(message('Enter a Work ID, choose a seeded random work, or trace a record from Publication Explorer.'));
}

const renderers = {research:researchPage, journey:journeyPage, lab:labPage, overview, universities, publications, analytics, pipeline, quality, trace,
  ingestion: ingestionPage, compliance: compliancePage, team: teamPage};

function activeRoute() {
  const [page, query] = location.hash.slice(1).split('?');
  return [Object.hasOwn(routes, page) ? page : 'overview', new URLSearchParams(query || '')];
}

function presentationNavigation() {
  controls.hidden = !state.presenting;
  if (!state.presenting) return;
  const [page, params] = activeRoute();
  const index = presentationSteps.findIndex(([key, tab]) => key === page && (!tab || tab === (params.get('tab') || 'checks')));
  controls.replaceChildren(button('Previous', () => stepPresentation(-1), {disabled: index <= 0}),
    el('span', {}, `${Math.max(0, index + 1)} / ${presentationSteps.length} · ${presentationSteps[index]?.[2] || 'Presentation'}`),
    button('Next', () => stepPresentation(1), {disabled: index === presentationSteps.length - 1}),
    link('Validation', 'quality', {}, {button: true, arrow: false}), link('Live trace', 'trace', {}, {button: true, arrow: false}),
    button('Restart', () => { location.hash = route('overview'); }),
    button(document.fullscreenElement ? 'Leave fullscreen' : 'Fullscreen', toggleFullscreen, {icon: expand}),
    button('Exit presentation', exitPresentation));
}

function stepPresentation(direction) {
  const [page, params] = activeRoute();
  const index = presentationSteps.findIndex(([key, tab]) => key === page && (!tab || tab === (params.get('tab') || 'checks')));
  const next = presentationSteps[index + direction];
  if (next) location.hash = route(next[0], next[1] ? {tab: next[1]} : {});
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) await document.documentElement.requestFullscreen();
    else throw new Error('Fullscreen unavailable');
  } catch {
    controls.append(el('span', {role: 'status'}, 'Browser fullscreen is unavailable. Presentation layout is active.'));
  }
}

function exitPresentation() {
  state.presenting = false;
  document.body.classList.remove('presenting');
  presentationNavigation();
  if (document.fullscreenElement) void document.exitFullscreen().catch(() => {});
  document.querySelector('#present').focus();
}

async function render() {
  const [page, params] = activeRoute();
  const ticket = ++state.view;
  state.route = page;
  if (dialog.open) dialog.close();
  document.querySelector('#breadcrumb').textContent = routes[page][0];
  document.title = `${routes[page][0]} · Egyptian Research Atlas`;
  navigation.querySelectorAll('a').forEach((item) => {
    if (item.dataset.page === page) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  presentationNavigation();
  main.setAttribute('aria-busy', 'true');
  try { await renderers[page](params, ticket); }
  catch (error) { if (ticket === state.view) main.append(message(error.message, true)); }
  finally { if (ticket === state.view) main.setAttribute('aria-busy', 'false'); }
}

async function start() {
  for (const [label, pages] of [['Research', ['overview', 'research', 'universities', 'publications', 'analytics']],
    ['Project evidence', ['compliance', 'ingestion', 'pipeline', 'lab', 'quality', 'journey', 'trace', 'team']]]) {
    navigation.append(el('p', {class: 'nav-label'}, label), ...pages.map((page) => {
      const [title, symbol] = routes[page];
      return el('a', {class: 'nav-link', href: route(page), 'data-page': page}, icon(symbol), title);
    }));
  }
  const present = document.querySelector('#present');
  const toggle = button('Toggle navigation', () => { toggle.setAttribute('aria-expanded',String(!document.body.classList.toggle('nav-collapsed'))); }); toggle.setAttribute('aria-expanded','true'); present.before(toggle);
  present.prepend(icon(expand));
  present.addEventListener('click', () => {
    state.presenting = true;
    document.body.classList.add('presenting');
    if (state.route !== 'overview') location.hash = route('overview');
    presentationNavigation();
    controls.querySelector('.button:not(:disabled)')?.focus();
  });
  document.addEventListener('fullscreenchange', presentationNavigation);
  document.addEventListener('keydown', (event) => {
    if (!state.presenting || dialog.open || event.altKey || event.ctrlKey || event.metaKey ||
        event.target.closest('input, select, textarea, [contenteditable]')) return;
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      stepPresentation(event.key === 'ArrowLeft' ? -1 : 1);
    }
    if (event.key === 'Escape' && !document.fullscreenElement) exitPresentation();
  });
  dialog.addEventListener('close', () => { state.modal += 1; });
  dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  try {
    [state.overview, state.universities] = await Promise.all([api('overview'), api('universities', {sort: 'name'})]);
    window.addEventListener('hashchange', () => {
      window.scrollTo(0, 0);
      if (state.presenting) document.querySelector('.shell').scrollTop = 0;
      void render();
      main.focus({preventScroll: true});
    });
    await render();
  } catch (error) {
    main.setAttribute('aria-busy', 'false');
    const failure = message(`Atlas could not load the release. ${error.message}`, true);
    failure.append(el('br'), button('Retry', () => location.reload()));
    main.replaceChildren(failure);
  }
}

void start();
