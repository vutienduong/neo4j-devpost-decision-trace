'use strict';
const byId = id => document.getElementById(id);
const make = (type, text, cls) => {
  const node = document.createElement(type);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const names = {quantity:'250 → 260 units', routing:'Ops → AP lead', memo:'No material change', combined:'Two changed dependencies'};
let generation = 0, current = null;
async function get(url) {
  const result = await fetch(url);
  if (!result.ok) throw new Error('Could not load the graph. Restart the local app and try again.');
  return result.json();
}
function card(item) {
  const box = make('article', null, 'card');
  box.append(make('h4', item.title), make('p', item.detail));
  for (const path of item.paths || []) box.append(make('p', path.labels.join(' → '), 'path'));
  return box;
}
function fill(id, items, empty) {
  byId(id).replaceChildren(...(items.length ? items.map(card) : [make('p', empty, 'empty')]));
}
async function select(id) {
  const currentGen = ++generation;
  current = null;
  byId('copy').disabled = true;
  byId('status').textContent = 'Querying Relate…';
  for (const el of byId('scenarios').children) el.setAttribute('aria-pressed', String(el.dataset.id === id));
  try {
    const data = await get('/api/compare/' + encodeURIComponent(id));
    if (currentGen !== generation) return;
    current = data;
    byId('revision').textContent = data.revision;
    byId('changes').replaceChildren(...data.changes.map(c => {
      const row = make('article', null, 'change');
      row.append(make('h3', c.title), make('p', c.source, 'source'));
      const pair = make('div', null, 'pair');
      for (const [key, title] of [['before','APPROVED EVIDENCE'], ['after','PROPOSED EVIDENCE']]) {
        const tile = make('div', null, key);
        tile.append(make('div', title, 'eyebrow'), make('strong', String(c[key])));
        pair.append(tile);
      }
      row.append(pair);
      return row;
    }));
    byId('counts').replaceChildren(...[
      [data.impacted.length,'Recheck','needs'],[data.retained.length,'Keep','kept'],[data.retests.length,'Retest actions','']
    ].map(([value,label,cls]) => {
      const q = make('div', null, cls); q.append(make('strong',value),make('span',label)); return q;
    }));
    fill('impacted',data.impacted,'No decisions depend on this revision.');
    fill('retained',data.retained,'No decisions retained from this fixture.');
    fill('retests',data.retests,'No retests indicated by the modeled dependencies.');
    byId('status').textContent = `Relate queried · ${data.graph.nodes} nodes · ${data.graph.edges} dependencies · read-only`;
    byId('copy').disabled = false;
  } catch (e) {
    if (currentGen === generation) {
      byId('revision').textContent = 'Preview unavailable';
      byId('status').textContent = e.message;
      for (const key of ['changes','counts','impacted','retained','retests']) byId(key).replaceChildren();
    }
  }
}
byId('copy').addEventListener('click', async () => {
  if (!current) return;
  const blob = new Blob([JSON.stringify(current,null,2) + '\n'], {type:'application/json'});
  const href = URL.createObjectURL(blob);
  const a = make('a'); a.href = href; a.download = 'decision-trace-receipt.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
  byId('status').textContent = 'JSON receipt saved. No approvals or records were changed.';
});
byId('copy').textContent = 'Save JSON receipt';
get('/api/scenarios').then(items => {
  byId('scenarios').replaceChildren(...items.map(it => {
    const button = make('button', null, 'choice'); button.dataset.id = it.id;
    button.append(make('strong', it.label),make('small', names[it.id]));
    button.addEventListener('click', () => select(it.id)); return button;
  }));
  select('quantity');
}).catch(e => { byId('status').textContent = e.message; });
