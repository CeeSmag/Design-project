'use strict';
// Shared by both pages. Each page has its own function draw(), which shows the newest state.
const NAMES = {metal: 'Metal', paper: 'Paper', plastic: 'Plastic'};
// How the chip gets along with the hotspot, shown while the USB cable is in
const HOTSPOT = {off: '', joining: '. The chip is joining the hotspot', not_found: '. The chip cannot find the hotspot', wrong_password: '. The hotspot did not accept the password'};
const $ = id => document.getElementById(id);
let state = null, reachable = false, problem = '';
const drawn = {};

// ---------- small helpers ----------
function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children.filter(child => child != null));
  return element;
}
const button = (text, onclick, properties = {}) => make('button', {type: 'button', textContent: text, onclick, ...properties});
const pressed = (element, on) => { element.setAttribute('aria-pressed', on); return element; };
const named = (element, name) => { element.setAttribute('aria-label', name); return element; };
const slider = (min, max, step, value) => make('input', {type: 'range', min, max, step, value});  // value last, it must fit the others
const sideOf = angle => angle === 0 ? 'Middle' : `${Math.abs(angle)}° ${angle < 0 ? 'left' : 'right'}`;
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

// ---------- one item, with its answer ----------
const label = (item, container) => run(`/api/items/${item.id}/label`, {container});
function aboutItem(item, title, whenEmpty) {
  if (!item) return [make('h2', {textContent: 'No items yet'}), make('p', {className: 'muted', textContent: whenEmpty})];
  const answer = make('p', {className: 'answer'});
  let detail;
  if (item.state === 'checking') { answer.append('Checking'); detail = 'Deciding what it is'; }
  else if (item.state === 'failed') { answer.append('No answer'); detail = state.model.ready ? 'The model could not decide' : 'The model did not start'; }
  else if (item.state === 'dark') { answer.append('Too dark'); detail = 'The camera sees almost nothing. Check the lens and the light'; }
  else if (item.state === 'unsure') { answer.append('Not sure'); detail = `It looks most like ${item.container}, but only ${Math.round(item.confidence * 100)}%`; }
  else {
    const mark = make('i'); mark.style.setProperty('--c', `var(--${item.container})`);
    answer.append(mark, NAMES[item.container]);
    detail = `${Math.round(item.confidence * 100)}% sure`;
  }
  return [
    make('h2', {className: 'muted', textContent: title}), answer,
    make('p', {textContent: `${detail}, ${clock(item.time)}`}),
    item.source === 'button' ? make('p', {className: 'muted', textContent: 'Checked with the button, so not counted in the containers'}) : null,
    item.state === 'checking' ? null : make('div', {className: 'really'}, make('p', {textContent: 'What was it really?'}),
      make('div', {className: 'row'}, ...Object.keys(NAMES).map(name => pressed(button(NAMES[name], () => label(item, name)), item.label === name)))),
  ].filter(Boolean);
}

// ---------- the top of the page, and news from the server ----------
function drawConnection() {
  const on = reachable && state && state.chip.connected;
  const text = !reachable ? 'The web app does not answer. Is server.py still running?' : on ? `Connected over ${state.chip.link}${state.chip.link === 'USB' ? HOTSPOT[state.chip.wifi] ?? '. The chip is also on the hotspot' : ''}` : `Not connected. ${state.chip.problem}`;
  if ($('connection').textContent !== text) $('connection').textContent = text;
  $('connection').classList.toggle('on', Boolean(on));
}
function notice(text) {
  $('notice').hidden = !text;
  if ($('notice').textContent !== text) $('notice').textContent = text;
}
function listen(beforeDrawing) {
  const news = new EventSource('/api/events');
  news.onmessage = event => { state = JSON.parse(event.data); reachable = true; beforeDrawing(); draw(); };
  news.onerror = () => { reachable = false; draw(); if (news.readyState === EventSource.CLOSED) setTimeout(() => location.reload(), 4000); };
}
