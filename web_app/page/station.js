'use strict';
const seconds = value => `${value.toFixed(1)} s`;
const capital = text => text[0].toUpperCase() + text.slice(1);
const runText = (script, direction) => `${capital(direction)} for ${seconds(script.seconds)} at ${script.speed}%`;
const other = direction => direction === 'forward' ? 'backward' : 'forward';

// What the page says at every step: a title, and one line of detail.
const STEPS = {
  off: () => ['The station is off', 'Press Start, then put in one item at a time.'],
  closing: () => ['Closing the gates', 'After that, the station waits for an item.'],
  waiting: () => ['Waiting for an item', `Put one in, closer than ${state.station.distance} cm.`],
  remove: () => ['Take the item away', `Something is still closer than ${state.station.distance} cm. The station goes on when it is gone.`],
  settling: () => ['An item is here', 'The photo comes in a moment.'],
  photo: () => ['Looking at the item', 'Taking the photo and deciding what it is.'],
  open: (kind, script) => [`Opening the ${kind} gate`, `Servo ${script.servo} turns to ${sideOf(script.open_angle).toLowerCase()}.`],
  motor: (kind, script) => ['Running the motor', `${runText(script, script.direction)}.`],
  close: (kind, script) => [`Closing the ${kind} gate`, `Servo ${script.servo} turns to ${sideOf(script.closed_angle).toLowerCase()}.`],
  back: (kind, script) => ['Going back', `${runText(script, other(script.direction))}.`],
};
const LIST = [['Item', ['waiting', 'remove', 'settling']], ['Photo', ['photo']], ['Open gate', ['open']], ['Motor', ['motor']], ['Close gate', ['close']], ['Go back', ['back']]];

// ---------- the scripts ----------
const cards = {};  // made once, so that a slider is never replaced while someone drags it
function scriptCard(kind) {
  const {angle, slowest, longest} = state.limits, name = NAMES[kind];
  let script, saving = 0, shown = '';
  const send = async change => {
    script = {...script, ...change};
    show();
    saving++;
    await run(`/api/station/scripts/${kind}`, script);
    if (!--saving && problem) { shown = ''; draw(); }  // it was refused: show the saved script again
  };
  const choices = (title, key, values, text) => {
    const buttons = values.map(value => named(button(text(value), () => send({[key]: value})), `${name}, ${title}: ${text(value)}`));
    return {row: make('div', {className: 'choice'}, make('span', {textContent: title}), make('div', {}, ...buttons)),
      show: () => buttons.forEach((each, index) => pressed(each, script[key] === values[index]))};
  };
  const slide = (title, key, input, text, ...more) => {
    const value = make('output'), write = () => { value.textContent = text(input.valueAsNumber); input.setAttribute('aria-valuetext', value.textContent); };
    input.oninput = write;
    input.onchange = () => send({[key]: input.valueAsNumber});
    named(input, `${name}, ${title}`);
    return {row: make('div', {className: 'slide'}, make('div', {}, make('span', {textContent: title}), value), make('div', {}, input, ...more)),
      show() { input.value = script[key]; write(); }};
  };
  const moveTo = (title, key) => named(button('Move here', () => run('/api/servo', {servo: script.servo, angle: script[key]})), `${name}, move the servo to its ${title} angle`);
  const time = make('input', {type: 'number', min: 0.1, max: longest, step: 0.1, inputMode: 'decimal'});
  time.onchange = () => send({seconds: time.valueAsNumber});
  const back = make('input', {type: 'checkbox'});
  back.onchange = () => send({go_back: back.checked});
  const parts = [
    choices('Servo', 'servo', [1, 2, 3], String),
    slide('Gate closed', 'closed_angle', slider(-angle, angle, 1, 0), sideOf, moveTo('closed', 'closed_angle')),
    slide('Gate open', 'open_angle', slider(-angle, angle, 1, 0), sideOf, moveTo('open', 'open_angle')),
    choices('Motor', 'direction', ['backward', 'forward'], capital),
    {row: make('label', {className: 'number'}, 'Motor time ', make('span', {}, time, ' seconds')), show() { time.value = script.seconds; }},
    slide('Motor speed', 'speed', slider(slowest, 100, 5, 100), value => `${value}%`),
    {row: make('label', {className: 'switch'}, back, ' Go back afterwards'), show() { back.checked = script.go_back; }},
  ];
  const show = () => parts.forEach(each => each.show());
  const fields = make('fieldset', {}, ...parts.map(each => each.row),
    named(button('Try this script', () => run('/api/station/try', {container: kind}), {className: 'try'}), `Try the ${kind} script`));
  const element = make('div', {className: 'bin'}, make('div', {className: 'lid'}), make('div', {className: 'body'}, make('h3', {textContent: name}), fields));
  element.style.setProperty('--c', `var(--${kind})`);
  return {element, draw(usable) {
    const newest = JSON.stringify(state.station.scripts[kind]);
    if (newest !== shown && !saving && !element.querySelector('input:active')) { shown = newest; script = JSON.parse(newest); show(); }
    fields.disabled = !usable;
  }};
}

// ---------- drawing ----------
function drawStation(chip) {
  const {running, trying, step, kind, scripts} = state.station, busy = running || trying;
  const [title, detail] = STEPS[step](kind, scripts[kind]);
  $('step').textContent = trying ? `Trying: ${title.toLowerCase()}` : title;
  $('detail').textContent = detail;
  $('steps').replaceChildren(...LIST.filter(([, steps]) => steps[0] !== 'back' || (kind ? scripts[kind].go_back : Object.values(scripts).some(script => script.go_back)))
    .map(([text, steps]) => { const row = make('li', {textContent: text}); if (steps.includes(step)) row.setAttribute('aria-current', 'step'); return row; }));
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
    if (!cards[kind]) $('scripts').append((cards[kind] = scriptCard(kind)).element);
    cards[kind].draw(chip.connected && !busy);
  }
  const servos = Object.values(station.scripts).map(script => script.servo);
  $('same-servo').textContent = new Set(servos).size < 3 ? 'Some scripts use the same servo, so they open the same gate.' : '';
  $('stop').disabled = !chip.connected;
  notice(problem || station.problem || (state.model.problem ? `The model stopped with an error. ${state.model.problem}` : ''));
}

// ---------- buttons ----------
$('stop').onclick = () => run('/api/stop');
$('start').onclick = () => run(state.station.running || state.station.trying ? '/api/stop' : '/api/station/start');
$('station-distance').onchange = event => run('/api/station/settings', {distance: event.target.valueAsNumber || 0});
$('station-wait').onchange = event => run('/api/station/settings', {wait: event.target.valueAsNumber});

listen(() => {});
