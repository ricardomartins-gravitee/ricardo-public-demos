/* The composer has two modes, a question for Ace and a payment by the person, chosen with a switch in its own toolbar. A payment is a turn of
   the conversation like a question is: the mode only says what the next thing sent is. */
import { $, $$ } from './dom.js';
import { state } from './store.js';

const MODES = new Set(['ask', 'pay']);

function setMode(mode, { focus = true } = {}) {
  if (!MODES.has(mode) || state.mode === mode) return;
  state.mode = mode;
  const paying = mode === 'pay';
  $('#composer').hidden = paying;
  $('#money-form').hidden = !paying;
  $('#send').hidden = paying;
  $('#money-send').hidden = !paying;
  for (const option of $$('#modes input')) option.checked = option.value === mode;
  if (focus) (paying ? $('#money-from') : $('#message')).focus({ preventScroll: true });
}

export function initComposer() {
  for (const option of $$('#modes input')) {
    option.addEventListener('change', () => {
      if (option.checked) setMode(option.value, { focus: false });
    });
    option.addEventListener('click', (event) => {
      if (event.detail > 0) setMode(option.value);
    });
  }
  /* Escape in the form of a payment goes back to the question. */
  $('#money-form').addEventListener('keydown', (event) => { if (event.key === 'Escape') { event.preventDefault(); setMode('ask'); } });
}
