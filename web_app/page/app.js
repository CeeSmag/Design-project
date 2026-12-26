'use strict';
const NAMES = {metal: 'Metal', paper: 'Paper', plastic: 'Plastic'};
const SERVOS = ['Chute (servo 1)', 'Trapdoor (servo 2)', 'Free servo (servo 3)'];
const $ = id => document.getElementById(id);
let state = null, reachable = false, chosen = null, problem = '';
const drawn = {};

// ---------- small helpers ----------
function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children.filter(child => child != null));
  return element;
}
const button = (text, onclick, properties = {}) => make('button', {type: 'button', textContent: text, onclick, ...properties});
const pressed = (element, on) => { element.setAttribute('aria-pressed', on); return element; };
const clock = time => new Date(time * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
const photoOf = item => make('img', {src: `/photos/${item.id}.png`, alt: ''});

// Draw a part again only when its data changed, so that buttons keep their focus.
function part(name, data, draw) {
  const text = JSON.stringify(data);
  if (drawn[name] !== text) { drawn[name] = text; draw(); }
}

async function ask(path, data = {}) {
  let answer;
  try {
    answer = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
  } catch { throw new Error('The web app does not answer. Is server.py still running?'); }
  const result = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(result.error || 'That did not work');
  return result;
}
async function run(path, data) {
  try { await ask(path, data); problem = ''; } catch (error) { problem = error.message; }
  draw();
}

// ---------- live view ----------
let live = false, frameTimes = [];
async function showLive() {
  let after = 0;
  while (live) {
    if (document.hidden) { await new Promise(done => document.addEventListener('visibilitychange', done, {once: true})); continue; }
    try {
      const answer = await fetch(`/api/live?after=${after}`);
      if (!answer.ok) throw new Error((await answer.json()).error);
      after = +answer.headers.get('X-Number');
      const old = $('view').src;
      $('view').src = URL.createObjectURL(await answer.blob());
      if (old) URL.revokeObjectURL(old);
      $('view').hidden = false; $('view-text').hidden = true;
      frameTimes = [...frameTimes, performance.now()].slice(-8);
      if (frameTimes.length > 2) $('speed').textContent = `${((frameTimes.length - 1) * 1000 / (frameTimes.at(-1) - frameTimes[0])).toFixed(1)} photos a second`;
    } catch (error) {
      after = 0; frameTimes = [];
      $('view').hidden = true; $('view-text').hidden = false; $('speed').textContent = '';
      $('view-text').textContent = error instanceof TypeError ? 'The web app does not answer' : error.message;
      await new Promise(done => setTimeout(done, 1500));
    }
  }
  $('view').hidden = true; $('view-text').hidden = false; $('speed').textContent = '';
  $('view-text').textContent = 'The live view is off';
}
$('live').onclick = () => {
  live = !live; frameTimes = [];
  pressed($('live'), live).textContent = live ? 'Stop live view' : 'Start live view';
  if (live) { $('view-text').textContent = 'Waiting for the first photo'; showLive(); }
};

// ---------- buttons ----------
$('stop').onclick = () => run('/api/stop');
$('check').onclick = async () => {
  $('check').disabled = true; $('check').textContent = 'Taking a photo'; chosen = null;
  await run('/api/check');
  $('check').textContent = 'Take a photo and check it';
  draw();
};
$('automatic').onchange = event => run('/api/settings', {automatic: event.target.checked});
$('item-distance').onchange = event => run('/api/settings', {item_distance: event.target.valueAsNumber || 0});
const label = (item, container) => run(`/api/items/${item.id}/label`, {container});

// ---------- drawing ----------
function drawNow(chip) {
  const quiet = (id, text, isQuiet) => { $(id).textContent = text; $(id).classList.toggle('quiet', isQuiet); };
  if (!chip.connected) { quiet('distance', '–', true); return; }
  if (!chip.distance) quiet('distance', 'No echo, check the sensor wires', true);
  else if (chip.distance > 400) quiet('distance', 'Nothing in range', true);
  else quiet('distance', `${chip.distance.toFixed(1)} cm`, false);
}
function drawMoves(chip) {
  const group = (title, buttons) => make('div', {}, make('h3', {textContent: title}), make('div', {}, ...buttons));
  const off = {disabled: !chip.connected};
  const named = (element, name) => { element.setAttribute('aria-label', name); return element; };
  $('moves').replaceChildren(
    ...SERVOS.map((name, index) => group(name, ['left', 'middle', 'right'].map(position => named(pressed(
      button(position[0].toUpperCase() + position.slice(1), () => run('/api/servo', {servo: index + 1, position}), off),
      chip.connected && chip.servos[index] === position), `${name}, ${position}`)))),
    group('Yellow motor, 3 seconds at most', ['forward', 'backward'].map(direction => named(pressed(
      button(direction[0].toUpperCase() + direction.slice(1), () => run('/api/motor', {direction}), off),
      chip.connected && chip.motor === direction), `Yellow motor, ${direction}`))));
}
function findItem() {
  const everywhere = [state.latest, ...Object.values(state.containers).flatMap(container => container.items)];
  const found = chosen !== null && everywhere.find(item => item && item.id === chosen);
  if (!found) chosen = null;
  return found || state.latest;
}
function drawItem(item) {
  $('shot').replaceChildren(...(item ? [photoOf(item)] : []));
  if (!item) {
    $('about').replaceChildren(make('h2', {textContent: 'No items yet'}), make('p', {className: 'muted', textContent: 'Put something in front of the camera and press “Take a photo and check it”.'}));
    return;
  }
  const answer = make('p', {className: 'answer'});
  let detail;
  if (item.state === 'checking') { answer.append('Checking'); detail = 'Deciding what it is'; }
  else if (item.state === 'failed') { answer.append('No answer'); detail = state.model.ready ? 'The model could not decide' : 'The model did not start'; }
  else if (item.state === 'dark') { answer.append('Too dark'); detail = 'The camera sees almost nothing. Check the lens and the light'; }
  else if (item.state === 'unsure') { answer.append('Not sure'); detail = `It looks most like ${item.container}, but only ${Math.round(item.confidence * 100)}%`; }
  else {
    const mark = make('i'); mark.style.setProperty('--c', `var(--${item.container})`);
    answer.append(mark, NAMES[item.container]);
    detail = item.confidence === null ? 'Found by the metal detector' : `${Math.round(item.confidence * 100)}% sure`;
  }
  $('about').replaceChildren(...[
    make('h2', {className: 'muted', textContent: chosen === null ? 'Latest item' : 'Chosen item'}), answer,
    make('p', {textContent: `${detail}, ${clock(item.time)}`}),
    item.source === 'button' ? make('p', {className: 'muted', textContent: 'Checked with the button, so not counted in the containers'}) : null,
    item.state === 'checking' ? null : make('div', {className: 'really'}, make('p', {textContent: 'What was it really?'}),
      make('div', {className: 'row'}, ...Object.keys(NAMES).map(name => pressed(button(NAMES[name], () => label(item, name)), item.label === name)))),
    chosen === null ? null : make('div', {className: 'row'}, button('Back to the latest', () => { chosen = null; draw(); })),
  ].filter(Boolean));
}
function drawContainers() {
  $('bins').replaceChildren(...Object.keys(NAMES).map(name => {
    const container = state.containers[name], bin = make('div', {className: 'bin'});
    bin.style.setProperty('--c', `var(--${name})`);
    const pile = container.items.slice().reverse().map(item => {
      const wrong = item.label && item.label !== name;
      const small = make('button', {type: 'button', className: chosen === item.id ? 'chosen' : '', onclick: () => {
        chosen = item.id; draw(); document.querySelector('.item').scrollIntoView({block: 'center'});
      }}, photoOf(item), wrong ? make('span', {textContent: NAMES[item.label]}) : null);
      small.setAttribute('aria-label', `${NAMES[name]}, ${clock(item.time)}${wrong ? `, really ${item.label}` : ''}`);
      return small;
    });
    bin.append(make('div', {className: 'lid'}), make('div', {className: 'body'},
      make('div', {className: 'top'}, make('h2', {textContent: NAMES[name]}), make('div', {className: 'count', textContent: container.count})),
      make('div', {className: 'pile'}, ...pile),
      make('div', {className: 'foot'}, make('span', {className: 'muted', textContent: container.emptied ? `Emptied ${clock(container.emptied)}` : 'Not emptied yet'}),
        button('Mark as emptied', () => run('/api/empty', {container: name}), {disabled: !container.count}))));
    return bin;
  }));
}
function drawConnection() {
  const on = reachable && state && state.chip.connected;
  const text = !reachable ? 'The web app does not answer. Is server.py still running?' : on ? 'Connected over USB' : `Not connected. ${state.chip.problem}`;
  if ($('connection').textContent !== text) $('connection').textContent = text;
  $('connection').classList.toggle('on', Boolean(on));
}
function draw() {
  drawConnection();
  if (!state) return;
  const chip = reachable ? state.chip : {connected: false}, item = findItem();
  drawNow(chip);
  part('moves', [chip.connected, chip.servos, chip.motor], () => drawMoves(chip));
  part('item', [item, chosen, state.model], () => drawItem(item));
  part('containers', [state.containers, chosen], drawContainers);
  $('stop').disabled = !chip.connected;
  if ($('check').textContent !== 'Taking a photo') $('check').disabled = !chip.connected;
  $('automatic').checked = state.settings.automatic;
  if (document.activeElement !== $('item-distance')) $('item-distance').value = state.settings.item_distance;
  const {total, right} = state.checked;
  $('score').textContent = total ? `You checked ${total} ${total === 1 ? 'answer' : 'answers'} of the model. ${right} ${right === 1 ? 'was' : 'were'} right.` : '';
  const text = problem || (state.automatic_problem ? `The last item could not be checked. ${state.automatic_problem}` : '')
    || (state.model.problem ? `The model stopped with an error. ${state.model.problem}` : '');
  $('notice').hidden = !text;
  if ($('notice').textContent !== text) $('notice').textContent = text;
}

// ---------- news from the server ----------
const news = new EventSource('/api/events');
news.onmessage = event => { state = JSON.parse(event.data); reachable = true; draw(); };
news.onerror = () => { reachable = false; draw(); if (news.readyState === EventSource.CLOSED) setTimeout(() => location.reload(), 4000); };
