'use strict';

const dimensionNames = {university:'University',group:'University group',topic:'Research topic',country:'Partner country',type:'Publication type',source:'Source presence'};
const metricNames = {works:'Distinct publications',citations:'Total recorded citations',median:'Median recorded citations',international:'International works',percent:'International share (%)'};
const showValue = v => v == null ? '—' : new Intl.NumberFormat('en',{maximumFractionDigits:2}).format(v);
let researchOptions;
const optionsFor = d => Object.entries(researchOptions.dimensions[d]).map(([k,v]) => [k,d === 'country' ? country(k) : v]);
const pick = (d, name, empty, value) => select(name, [...(empty === null ? [] : [['',empty]]), ...optionsFor(d)],value);

async function researchPage(params, ticket) {
  researchOptions ||= await api('research-options');
  if (ticket !== state.view) return;
  main.replaceChildren(heading('2025 research workspace','Research explorer','Compare institutions, follow shared research, and build reproducible analyses.'),
    switcher([['compare','University comparison'],['network','Collaboration network'],['topics','Topic explorer'],['builder','Analysis builder']],params.get('tab'),
      key => ({compare:comparisonView,network:networkView,topics:topicView,builder:builderView})[key]()));
}

function asyncOutput(target, work) {
  const token = String(Number(target.dataset.request || 0)+1);
  target.dataset.request = token;
  target.replaceChildren(message('Calculating from the saved release…'));
  return Promise.resolve().then(work).then(node => {
    if (target.dataset.request === token) target.replaceChildren(node);
  }).catch(error => { if (target.dataset.request === token) target.replaceChildren(message(error.message,true)); });
}

function recordsView(filters) {
  const target = el('div');
  const load = (page=1) => asyncOutput(target,async () => {
    const result = await api('research-records',{...filters,page});
    return el('div',{},el('div',{class:'toolbar'},el('span',{},fmt(result.total)+' distinct publications'),
      el('div',{class:'toolbar-actions'},button('Previous',()=>load(page-1),{disabled:page===1}),button('Next',()=>load(page+1),{disabled:page*20>=result.total}))),
      result.items.length ? table(['Publication','DOI','Citations'],result.items.map(w=>[
        button(w.title || w.work_id,()=>openPublication(w.work_id)),w.doi || 'Unavailable',showValue(w.citation_count)]),'Matching publications',true)
        : message('No publications match this selection.'));
  });
  void load();
  return target;
}

function comparisonView() {
  const defaults = state.overview.leaders.map(r=>r.university_id);
  const picks = Array.from({length:5},(_,i)=>pick('university','u',i<2 ? null : 'Optional',i<2 ? defaults[i] : ''));
  const target = el('div');
  const run = () => asyncOutput(target,async () => {
    const data = await api('compare',{ids:picks.map(p=>p.value).filter(Boolean).join(',')});
    const names = researchOptions.dimensions.university;
    const series = data.universities.map(u=>({label:u.name_en,value:u.works}));
    const shared = table(['University pair','Shared works'],data.shared.map(r=>[
      names[r.a]+' / '+names[r.b],button(fmt(r.count)+' publications',()=>dialogBody('Shared publications',recordsView({pair:r.a+','+r.b})))]),'Shared works');
    return el('div',{class:'stack'},panel('Publication volume','Volume and citations describe indexed activity. Research quality requires other evidence.',chart(series)),
      table(['University','Group',...Object.values(metricNames),'Citation coverage'],data.universities.map(u=>[
        button(u.name_en,()=>dialogBody(u.name_en,recordsView({university:u.university_id}))),u.university_group,
        ...Object.keys(metricNames).map(m=>showValue(u.metrics[m])),fmt(u.metrics.measured)+' / '+fmt(u.works)]),'University comparison',true),
      panel('Shared publications','Each pair counts a work once.',shared),
      el('div',{class:'two-up'},data.universities.map(u=>panel(u.name_en,'Source presence, publication types, keyword tags and university-wide terms.',
        Object.entries(u.breakdown).map(([k,v])=>section(dimensionNames[k],tags(v.map(([name,count])=>name+' · '+fmt(count)))))
        .concat(section('Top terms',tags(u.terms.map(t=>t.label+' · '+fmt(t.value)))))))));
  });
  const presets = n => {picks.forEach((p,i)=>{p.value=i<n ? defaults[i] : '';});void run();};
  void run();
  return el('div',{class:'stack'},el('div',{class:'filters'},picks.map((p,i)=>field('University '+(i+1),p)),
    button('Compare',run,{primary:true}),button('Top two',()=>presets(2)),button('Top three',()=>presets(3))),target);
}

function networkView() {
  const focus = pick('university','focus','All displayed universities');
  const group = pick('group','group','All groups');
  const limit = select('limit',[['10','Top 10'],['20','Top 20']]);
  const minimum = select('minimum',['1','5','10','25','50','100']);
  const target=el('div');
  const run=()=>asyncOutput(target,async()=>{
    const selected = focus.value;
    const query = {group:group.value,limit:limit.value,minimum:minimum.value};
    const [overview, focused] = await Promise.all([api('network',query), selected && api('network',{...query,focus:selected})]);
    if (selected && !focused.nodes.length) return message('The selected university is outside this group. Choose another university or group.');
    const nodes = [...new Map([...(focused?.nodes || []), ...overview.nodes].map(row=>[row.university_id,row])).values()].slice(0,Number(query.limit));
    if (!nodes.length) return message('No universities match these filters.');
    const names=researchOptions.dimensions.university;
    const locate = new Map(nodes.map((row,i)=>{
      const side = i % 2;
      const count = Math.ceil((nodes.length-side)/2);
      return [row.university_id,[side ? 770 : 230, 30 + 400 * (Math.floor(i/2)+.5)/count]];
    }));
    const connected = row => row.a === selected || row.b === selected;
    const edges = [...new Map([...overview.edges,...(focused?.edges || [])].map(row=>[row.a+'|'+row.b,row])).values()]
      .filter(row=>locate.has(row.a) && locate.has(row.b))
      .sort((a,b)=>Number(connected(a))-Number(connected(b)) || a.count-b.count);
    const neighbors = new Set(edges.filter(connected).flatMap(row=>[row.a,row.b]));
    const graph=svg('svg',{viewBox:'0 0 1000 460',class:'atlas-network',role:'group','aria-label':'Collaboration graph'});
    const activateOnKey = (node, action) => {
      node.addEventListener('click',action);
      node.addEventListener('keydown',event=>{
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        action();
      });
    };
    const max=Math.max(1,...edges.map(r=>r.count));
    for(const row of edges){
      const [x1,y1]=locate.get(row.a),[x2,y2]=locate.get(row.b);
      const tip=names[row.a]+' / '+names[row.b]+' · '+fmt(row.count)+' shared publications';
      const bend = x1 === x2 ? Math.min(180, 25 + Math.abs(y1-y2)/2) : 0;
      const path = `M ${x1} ${y1} Q ${(x1+x2)/2 + (x1<500 ? bend : -bend)} ${(y1+y2)/2} ${x2} ${y2}`;
      const line=svg('path',{d:path,class:'network-edge'+(selected ? (connected(row) ? ' is-connected' : ' is-muted') : ''),
        'stroke-width':1.5+6*row.count/max,tabindex:0,role:'button','aria-label':tip},svg('title',{},tip));
      const open=()=>dialogBody(tip,recordsView({pair:row.a+','+row.b}));
      activateOnKey(line,open);
      graph.append(line);
    }
    const shortNames = nodes.map(row=>row.name_en.replace(/\bUniversity\b/gi,'Univ.').replace(/\bInternational\b/g,'Intl.'));
    for(const [i,row] of nodes.entries()){
      const [cx,cy]=locate.get(row.university_id),tip=row.name_en+' · '+fmt(row.works)+' publications';
      const radius = 6+Math.sqrt(row.works)/10;
      const isSelected = selected === row.university_id;
      const label = shortNames[i].length > 24 ? shortNames[i].slice(0,23).trimEnd()+'…' : shortNames[i];
      const node=svg('g',{class:'network-node'+(isSelected ? ' is-selected' : selected && !neighbors.has(row.university_id) ? ' is-muted' : ''),
        tabindex:0,role:'button','aria-label':tip,'aria-pressed':String(isSelected)},svg('title',{},tip),
        svg('circle',{cx,cy,r:radius}),
        svg('text',{x:cx+(cx<500 ? -1 : 1)*(radius+7),y:cy,'dominant-baseline':'middle','text-anchor':cx<500 ? 'end' : 'start'},label));
      const activate=()=>{focus.value=isSelected ? '' : row.university_id;void run();};
      activateOnKey(node,activate);
      graph.append(node);
    }
    return el('div',{class:'stack'},panel('University relationships',
      selected ? 'Focused on '+names[selected]+'. Its connections are emphasized and visible context links are dimmed.' : 'Node size follows publication volume. Edge width follows distinct shared works. Select a university to focus it.',
      el('div',{class:'atlas-network-scroll'},graph)),
      table(['University pair','Distinct shared works'],edges.sort((a,b)=>Number(connected(b))-Number(connected(a)) || b.count-a.count).map(r=>[
        names[r.a]+' / '+names[r.b],button(fmt(r.count),()=>dialogBody('Shared publications',recordsView({pair:r.a+','+r.b})))]),'Collaboration edges',true));
  });
  for(const control of [focus,group,limit,minimum]) control.addEventListener('change',run);
  void run();
  return el('div',{class:'stack'},el('div',{class:'filters'},field('Focus university',focus),field('Group',group),field('Preset',limit),field('Minimum shared works',minimum)),
    el('p',{},'For each work, the pipeline index supplies a set of universities. The graph emits each unordered pair once per work, equivalent to a self-join on work ID with left university < right university followed by distinct work counts.'),target);
}

function topicView() {
  const topic=pick('topic','topic',null), target=el('div');
  const run=()=>asyncOutput(target,async()=>{
    const [universities,partners,distribution]=await Promise.all(['university','country','topic'].map(dimension=>
      api('analyze',{dimension,...(dimension==='topic'?{}:{topic:topic.value}),limit:15})));
    return el('div',{class:'stack'},el('div',{class:'two-up'},panel('University ranking','Distinct tagged publications.',chart(universities.map(r=>({...r,value:r.works})))),
      panel('International partners','A publication may contribute to multiple partners.',chart(partners.map(r=>({...r,label:country(r.key),value:r.works}))))),
      panel('Corpus topic distribution','Topics are keyword-based tags. Publications can carry several tags.',chart(distribution.map(r=>({...r,value:r.works})))),
      panel('Tagged publications','Published research terms are university-wide. The release has no topic-specific term table.',recordsView({topic:topic.value})));
  });
  topic.addEventListener('change',run);void run();
  return el('div',{class:'stack'},el('div',{class:'filters'},field('Keyword topic',topic)),target);
}

function builderView() {
  const dimension=select('dimension',Object.entries(dimensionNames)),metric=select('metric',Object.entries(metricNames));
  const limit=select('limit',['5','10','15','20','50'],'15'),direction=select('direction',[['desc','Highest first'],['asc','Lowest first']]);
  const target=el('div');
  const form=el('form',{class:'filters'},field('Group by',dimension),field('Metric',metric),field('Sort',direction),field('Top N',limit),
    Object.keys(dimensionNames).map(d=>field(dimensionNames[d]+' filter',pick(d,d,'All'))));
  const countryFilter = form.elements.namedItem('country');
  const valid=()=>{for(const option of metric.options) option.disabled=(dimension.value==='country' || Boolean(countryFilter.value)) && ['international','percent'].includes(option.value);
    if(metric.selectedOptions[0].disabled) metric.value='works';};
  const run=()=>asyncOutput(target,async()=>{
    const q=Object.fromEntries(new FormData(form));
    const rows=await api('analyze',q);
    const filters=Object.fromEntries(Object.keys(dimensionNames).filter(k=>q[k]).map(k=>[k,q[k]]));
    const exportRows=()=> {
      const quote=v=>'"'+String(v??'').replace(/"/g,'""').replace(/^[=+\-@]/,"'$&")+'"';
      const csv=[['Group',metricNames[q.metric]],...rows.map(r=>[r.label,r[q.metric]])].map(r=>r.map(quote).join(',')).join('\r\n');
      const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
      el('a',{href:url,download:'atlas-analysis.csv'}).click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    return el('div',{class:'stack'},panel(metricNames[q.metric],'Each group counts distinct works after intersecting filters. Groups can overlap. Missing citation values are excluded from citation statistics.',chart(
      rows.filter(r=>r[q.metric]!=null).map(r=>({label:r.label,value:r[q.metric]})),{limit:20,value:showValue})),
      button('CSV export',exportRows),table(['Group',metricNames[q.metric],'Citation coverage'],rows.map(r=>[
        button(r.label,()=>dialogBody(r.label,recordsView({...filters,group_dimension:q.dimension,group_value:r.key}))),showValue(r[q.metric]),fmt(r.measured)+' / '+fmt(r.works)]),'Generated analysis',true),
      panel('Reproduce the calculation','Join the chosen dimension to works using work_id. Apply each filter as a work-ID intersection before grouping.',
      el('pre',{},'pairs = filtered_links[["group", "work_id"]].drop_duplicates()\njoined = pairs.merge(works, on="work_id", validate="many_to_one")\nby_group = joined.groupby("group")\nvolume = by_group.work_id.nunique()\ncitations = by_group.citation_count.sum(min_count=1)\nmedian = by_group.citation_count.median()\n# is_international denotes membership in work_country\nshare = 100 * by_group.is_international.mean()'))); 
  });
  dimension.addEventListener('change',valid);countryFilter.addEventListener('change',valid);form.addEventListener('submit',e=>{e.preventDefault();void run();});
  form.append(el('button',{type:'submit',class:'button primary'},'Generate analysis'),button('Reset',()=>{
    form.reset();
    valid();
    target.dataset.request = String(Number(target.dataset.request || 0) + 1);
    target.replaceChildren(message('Choose a dimension and generate an analysis.'));
  }));
  return el('div',{class:'stack'},form,target);
}

const journeyStages = ['Raw source','Extraction','Cleaning','Text and dates','Integration','Transformation','Validation','Publishing'];

function journeyEvidence(evidence) {
  const label = key => titleCase(key.replaceAll('_',' '));
  const readable = value => {
    if (value === '' || value == null) return 'Unavailable';
    const text = Array.isArray(value) ? value.join(' · ') : String(value);
    return text.length > 240 ? text.slice(0,239)+'…' : text;
  };
  const priority = ['title','display_name','work_id','id','DOI','doi','source','source_id','source_presence','published_date',
    'publication_date','publication_year','date_precision','precision','publication_type','work_type','citation_count',
    'name_en','university_id','university_group','check','status','passed','field','old_value','new_value','abstract','raw_ref'];
  const preview = (value,prefix,depth=0) => {
    if (depth>4) return [];
    if (Array.isArray(value)) {
      if (!value.length) return [[prefix,'No saved rows']];
      if (value.every(item=>item==null || typeof item!=='object')) return [[prefix,readable(value)]];
      return value.slice(0,4).flatMap((item,index)=>preview(item,prefix+' '+(index+1),depth+1));
    }
    if (value && typeof value==='object') {
      const keys = Object.keys(value);
      const scalars = keys.filter(key=>value[key]==null || typeof value[key]!=='object');
      const ordered = [...new Set([...priority.filter(key=>scalars.includes(key)),...scalars])];
      const fields = ordered.slice(0,depth===0 ? 12 : 5).map(key=>[prefix ? prefix+' · '+label(key) : label(key),readable(value[key])]);
      const nested = keys.filter(key=>value[key] && typeof value[key]==='object');
      return fields.concat(...nested.slice(0,depth===0 ? 9 : 2).map(key=>preview(value[key],prefix ? prefix+' · '+label(key) : label(key),depth+1)));
    }
    return [[prefix,readable(value)]];
  };
  const rows = preview(evidence,'').slice(0,32);
  return el('div',{class:'stack journey-evidence'},
    rows.length ? table(['Field','Saved value'],rows,'Saved evidence summary',true) : message('No saved fields are available for this stage.'),
    el('details',{class:'journey-json'},el('summary',{},'Complete JSON evidence'),
      el('pre',{tabindex:0},JSON.stringify(evidence,null,2))));
}

async function journeyPage(params,ticket) {
  researchOptions ||= await api('research-options');
  if(ticket!==state.view)return;
  const example=select('example',Object.entries(researchOptions.examples).filter(([,k])=>k).map(([name,k])=>[k,name]));
  const target=el('div'); let step=0;
  const progress=el('ol',{class:'journey-progress','aria-label':'Data journey progress'});
  const run=()=>{
    const current=step;
    const id=example.value;
    progress.replaceChildren(...journeyStages.map((title,index)=>el('li',{
      class:index<current ? 'is-complete' : '', 'aria-current':index===current ? 'step' : null,
    },el('strong',{},String(index+1)),title)));
    return asyncOutput(target,async()=>{
      const result=await api('journey',{id,step:current});
      return panel((current+1)+' / 8 · '+result.title,result.explanation,
        [el('div',{class:'toolbar-actions'},button('Previous',()=>{step--;return run();},{disabled:current===0}),
          button('Next',()=>{step++;return run();},{disabled:current===7}),button('Restart',()=>{step=0;return run();}),
          link('Full record trace','trace',{id})),
        section('Saved evidence',journeyEvidence(result.evidence)),section('Implementation',codeBlock(result.excerpt))]);
    });
  };
  example.addEventListener('change',()=>{step=0;void run();});
  main.replaceChildren(heading('Record provenance','Interactive data journey','Follow real, saved evidence through eight stages. Empty outputs indicate unavailable evidence.'),
    el('div',{class:'filters'},field('Prepared record',example)),progress,target);
  void run();
}
function labPage() {
  main.replaceChildren(heading('Interactive methods','Wrangling lab','Choose a prepared experiment, run the production operation or an explicitly labelled teaching example, and inspect its implementation.'),demoPanel());
}
