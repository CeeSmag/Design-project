'use strict';
const sideOf = turn => turn < 0 ? 'left' : 'right';
const turnText = turn => `${degrees(Math.abs(turn))} to the ${sideOf(turn)}`;

// What the page says at every step: a title, and one line of detail.
const STEPS = {
  off: () => ['The station is off', 'Press Start, then put in one item at a time.'],
  closing: () => ['Getting ready', 'The metal door closes and locks first.'],
  waiting: bin => ['Waiting for an item', `Put one in, closer than ${bin.distance} cm.`],
  remove: bin => ['Take the item away', `Something is still closer than ${bin.distance} cm. The station goes on when it is gone.`],
  settling: () => ['An item is here', 'The photo comes in a moment.'],
  photo: () => ['Looking at the item', 'Taking the photo and deciding what it is.'],
  unlock: bin => ['Unlocking the metal door', `Servo 3 turns to ${degrees(bin.lock_open)}.`],
  open: bin => ['Dropping the metal door', `Servo 2 turns to ${degrees(bin.door_open)}.`],
  close: bin => ['Closing the metal door', `Servo 2 turns to ${degrees(bin.door_closed)}.`],
  lock: bin => ['Locking the metal door', `Servo 3 turns to ${degrees(bin.lock_closed)}.`],
  motor: bin => [`Turning to ${bin.kind}`, `The disc turns ${turnText(bin[`${bin.kind}_turn`])}.`],
  back: bin => ['Turning back to metal', `The disc turns ${turnText(-bin[`${bin.kind}_turn`])}.`],
};
const LIST = [['Item', ['waiting', 'remove', 'settling']], ['Photo', ['photo']], ['Sort', ['unlock', 'open', 'motor']], ['Back to start', ['closing', 'close', 'lock', 'back']]];

// ---------- one card for each kind ----------
const SETTINGS = {metal: ['lock_closed', 'lock_open', 'door_closed', 'door_open'], paper: ['paper_turn'], plastic: ['plastic_turn']};
const cards = {};  // made once, so that a slider is never replaced while someone drags it
function kindCard(kind) {
  const name = NAMES[kind];
  let bin, saving = 0, shown = '';
  const send = async change => {
    bin = {...bin, ...change};
    show();
    saving++;
    await run('/api/station/settings', change);
    if (!--saving && problem) { shown = ''; draw(); }  // it was refused: show the saved values again
  };
  const angle = (title, key, servo) => {
    const input = named(slider(0, state.limits.angle, 1, 0), `${name}, ${title}`), value = make('output');
    const write = () => { value.textContent = degrees(input.value); input.setAttribute('aria-valuetext', value.textContent); };
    input.oninput = write;
    input.onchange = () => send({[key]: input.valueAsNumber});
    return {row: make('div', {className: 'slide'}, make('div', {}, make('span', {textContent: title}), value),
      make('div', {}, input, named(button('Move here', () => run('/api/servo', {servo, angle: bin[key]})), `${title}, move servo ${servo} here`))),
      show() { input.value = bin[key]; write(); }};
  };
  const turn = key => {
    const size = make('input', {type: 'number', min: 5, max: 360, step: 1, inputMode: 'numeric'}), time = make('p', {className: 'muted'});
    const sides = [-1, 1].map(side => named(button(side < 0 ? 'Left' : 'Right', () => send({[key]: side * Math.abs(bin[key])})), `${name}, turn to the ${sideOf(side)}`));
    size.onchange = () => size.valueAsNumber > 0 ? send({[key]: Math.sign(bin[key]) * Math.round(size.valueAsNumber)}) : show();
    return [
      {row: make('div', {className: 'choice'}, make('span', {textContent: 'The disc turns'}), make('div', {}, ...sides)),
        show() { sides.forEach((each, index) => pressed(each, sideOf(bin[key]) === ['left', 'right'][index])); }},
      {row: make('label', {className: 'number'}, 'How far ', make('span', {}, size, ' degrees')), show() { size.value = Math.abs(bin[key]); }},
      {row: time, show() {
        const {full_turn, full_turn_speed} = state.settings;
        time.textContent = full_turn ? `This takes ${inSeconds(Math.abs(bin[key]) / 360 * full_turn)} at ${full_turn_speed}% speed. Then the disc turns back to metal.`
          : 'First measure the motor on the main page.';
      }},
    ];
  };
  const parts = kind === 'metal' ? [
    angle('Lock (servo 3), locked', 'lock_closed', 3), angle('Lock (servo 3), unlocked', 'lock_open', 3),
    angle('Door (servo 2), closed', 'door_closed', 2), angle('Door (servo 2), dropped', 'door_open', 2),
    {row: make('p', {className: 'muted', textContent: 'Unlock the door before you drop it with Move here.'}), show() {}},
  ] : turn(`${kind}_turn`);
  const show = () => parts.forEach(each => each.show());
  const fields = make('fieldset', {}, ...parts.map(each => each.row), button(`Try ${kind}`, () => run('/api/station/try', {container: kind}), {className: 'try'}));
  const element = make('div', {className: 'bin'}, make('div', {className: 'lid'}), make('div', {className: 'body'}, make('h3', {textContent: name}), fields));
  element.style.setProperty('--c', `var(--${kind})`);
  return {element, draw(usable) {
    const newest = JSON.stringify([SETTINGS[kind].map(key => state.station[key]), state.settings.full_turn, state.settings.full_turn_speed]);
    if (newest !== shown && !saving && !element.querySelector('input:active')) { shown = newest; bin = {...state.station}; show(); }
    fields.disabled = !usable;
  }};
}

// ---------- drawing ----------
function drawStation(chip) {
  const {running, trying, step} = state.station, busy = running || trying;
  const [title, detail] = STEPS[step](state.station);
  $('step').textContent = trying ? `Trying: ${title.toLowerCase()}` : title;
  $('detail').textContent = detail;
  $('steps').replaceChildren(...LIST.map(([text, steps]) => { const row = make('li', {textContent: text}); if (steps.includes(step)) row.setAttribute('aria-current', 'step'); return row; }));
  $('start').textContent = busy ? 'Stop' : 'Start';
  $('start').classList.toggle('stops', busy);
  $('start').disabled = !chip.connected;
}
function drawDistance(chip) {
  const far = chip.connected && chip.distance > 400;
  $('distance').textContent = !chip.connected ? '–' : !chip.distance ? 'No echo, check the sensor wires' : far ? 'Nothing in range' : `${chip.distance.toFixed(1)} cm`;
  $('distance').classList.toggle('quiet', !chip.connected || !chip.distance || far);
}
function draw() {
  drawConnection();
  if (!state) return;
  const chip = reachable ? state.chip : {connected: false}, station = state.station, busy = station.running || station.trying;
  part('station', [station, chip.connected], () => drawStation(chip));
  drawDistance(chip);
  for (const [id, value] of [['station-distance', station.distance], ['station-wait', station.wait]]) if (document.activeElement !== $(id)) $(id).value = value;
  part('item', [state.latest, state.model], () => {
    $('shot').replaceChildren(...(state.latest ? [photoOf(state.latest)] : []));
    $('about').replaceChildren(...aboutItem(state.latest, 'Latest item', 'The photo and the answer will show up here.'));
  });
  for (const kind of Object.keys(NAMES)) {
    if (!cards[kind]) $('scripts').append((cards[kind] = kindCard(kind)).element);
    cards[kind].draw(chip.connected && !busy);
  }
  $('stop').disabled = !chip.connected;
  notice(problem || station.problem || (state.model.problem ? `The model stopped with an error. ${state.model.problem}` : ''));
}

// ---------- buttons ----------
$('stop').onclick = () => run('/api/stop');
$('start').onclick = () => run(state.station.running || state.station.trying ? '/api/stop' : '/api/station/start');
$('station-distance').onchange = event => run('/api/station/settings', {distance: event.target.valueAsNumber || 0});
$('station-wait').onchange = event => run('/api/station/settings', {wait: event.target.valueAsNumber});

listen(() => {});
