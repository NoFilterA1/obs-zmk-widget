// Keyboard drawing and bridge connection shared by obs-widget.html and theme-editor.html.
// Everything about the keyboard comes from the bridge; this file knows no keys or layers.
'use strict';

// A page the bridge serves connects back to it. A page opened from disk has no host, in OBS it is "absolute".
const SERVED = ['127.0.0.1', 'localhost'].includes(location.hostname);
const BRIDGE_URL = `ws://${SERVED ? location.host : '127.0.0.1:8765'}`;
const KEYMAP_CACHE = 'zmk-widget-keymap';
const ANIMATION_SECONDS = { 'glow-pulse': 1.5, rainbow: 3, breathe: 2 };

/** Color of a layer; a theme with fewer colors than layers repeats them. */
function layerColor(theme, layer) {
  return theme.layers[layer] ?? theme.layers[layer % theme.layers.length];
}

class KeyboardView {
  /**
   * @param {HTMLElement} root
   * @param {number} unit        size of a 1u key with its gap, px
   * @param {() => void} changed called after the keymap or the shown layer changes
   */
  constructor(root, unit, changed) {
    this.root = root;
    this.unit = unit;
    this.changed = changed;
    this.keymap = null;
    this.layer = 0;
    this.osLayout = 'qwerty';
    this.theme = null;
    this.elements = [];
    this.pressed = new Set();
    this.fading = new Map();   // position → timeout id
    root.classList.add('kbd');
  }

  get layers() { return this.keymap?.layers ?? []; }

  setKeymap(keymap) {
    this.keymap = keymap;
    this.layer = keymap.base;
    this.pressed.clear();
    for (const timer of this.fading.values()) clearTimeout(timer);
    this.fading.clear();
    this._build();
    this._refresh();
  }

  setTheme(theme) {
    this.theme = theme;
    const style = this.root.style;
    style.setProperty('--key-bg', theme.keyBg);
    style.setProperty('--key-border', theme.keyBorder);
    style.setProperty('--key-label', theme.keyLabel);
    this.root.dataset.animation = theme.animation;
    const seconds = (ANIMATION_SECONDS[theme.animation] ?? 2) / (theme.animationSpeed || 1);
    style.setProperty('--anim-dur', `${seconds.toFixed(2)}s`);
    this._light();
  }

  setOsLayout(name) {
    this.osLayout = name;
    this._refresh();
  }

  setLayer(layer) {
    if (layer === this.layer) return;
    this.layer = layer;
    this._refresh();
  }

  press(positions, layer) {
    for (const pos of positions) {
      clearTimeout(this.fading.get(pos));
      this.fading.delete(pos);
      this.pressed.add(pos);
    }
    this.setLayer(layer);
    this._light();
  }

  release(positions) {
    for (const pos of positions) {
      if (!this.pressed.has(pos)) continue;
      clearTimeout(this.fading.get(pos));
      this.fading.set(pos, setTimeout(() => {
        this.fading.delete(pos);
        this.pressed.delete(pos);
        this._light();
      }, this.theme.trailMs));
    }
  }

  reset() {
    this.release([...this.pressed]);
    if (this.keymap) this.setLayer(this.keymap.base);
  }

  _build() {
    const { keys } = this.keymap;
    const u = this.unit, gap = u / 15;
    const corners = keys.flatMap(k => {
      const angle = k.r * Math.PI / 180, cos = Math.cos(angle), sin = Math.sin(angle);
      return [[k.x, k.y], [k.x + k.w, k.y], [k.x, k.y + k.h], [k.x + k.w, k.y + k.h]].map(([x, y]) => [
        k.rx + (x - k.rx) * cos - (y - k.ry) * sin,
        k.ry + (x - k.rx) * sin + (y - k.ry) * cos,
      ]);
    });
    const xs = corners.map(c => c[0]), ys = corners.map(c => c[1]);
    const left = Math.min(...xs), top = Math.min(...ys);
    this.root.style.width = `${(Math.max(...xs) - left) * u}px`;
    this.root.style.height = `${(Math.max(...ys) - top) * u}px`;

    this.elements = keys.map(k => {
      const el = document.createElement('div');
      const x = (k.x - left) * u + gap / 2, y = (k.y - top) * u + gap / 2;
      Object.assign(el.style, {
        left: `${x}px`, top: `${y}px`,
        width: `${k.w * u - gap}px`, height: `${k.h * u - gap}px`,
        transformOrigin: `${(k.rx - left) * u - x}px ${(k.ry - top) * u - y}px`,
        transform: k.r ? `rotate(${k.r}deg)` : '',
      });
      el.append(document.createElement('span'), document.createElement('span'));
      el.lastChild.className = 'sub';
      return el;
    });
    this.root.replaceChildren(...this.elements);
  }

  /** Redraws legends of the shown layer. */
  _refresh() {
    if (this.keymap) {
      const stack = this.keymap.stacks[this.layer];
      this.elements.forEach((el, pos) => {
        const source = stack.find(l => this.layers[l].keys[pos].k !== 'trans') ?? stack[0];
        const key = this.layers[source].keys[pos];
        el.className = `key ${key.k}${source === this.layer ? '' : ' through'}`;
        const [main, sub] = el.children;
        this._write(main, key.alt?.[this.osLayout] ?? key.t, 0.23);
        this._write(sub, key.s ?? '', 0.15);
      });
      this._light();
    }
    this.changed();
  }

  /** Text no larger than `size` units, reduced until the longest word fits into the key. */
  _write(el, text, size) {
    el.textContent = text;
    const longest = Math.max(1, ...text.split(' ').map(word => word.length));
    const lines = text.split(' ').length;
    const fitted = this.unit * Math.min(size, 1.35 / longest, 0.75 / lines);
    el.style.fontSize = `${Math.max(11, fitted)}px`;
  }

  _light() {
    if (!this.keymap || !this.theme) return;
    const lit = new Set([...this.pressed, ...this.keymap.holds[this.layer]]);
    const color = layerColor(this.theme, this.layer);
    this.elements.forEach((el, pos) => {
      const on = lit.has(pos);
      el.classList.toggle('lit', on);
      if (on) el.style.setProperty('--glow', color);
    });
  }
}

/** Fills `root` with a button for every layer, the shown one is highlighted. */
function drawLayerChips(root, names, view, theme, select) {
  root.replaceChildren(...names.map((name, i) => {
    const chip = document.createElement('button');
    chip.className = 'chip' + (i === view.layer ? ' active' : '');
    chip.textContent = name;
    chip.style.color = layerColor(theme, i);
    chip.onclick = () => select(i);
    return chip;
  }));
}

/** Keeps a connection to the bridge and applies its messages to the view. */
class BridgeClient {
  /**
   * @param {KeyboardView} view
   * @param {{status(connected), error(text), theme?(theme), osLayout?(name)}} on
   */
  constructor(view, on) {
    this.view = view;
    this.on = on;
    // the last layout is drawn even while the bridge is not running
    try {
      const cached = JSON.parse(localStorage.getItem(KEYMAP_CACHE));
      if (cached) view.setKeymap(cached);
    } catch { localStorage.removeItem(KEYMAP_CACHE); }
    this._connect();
  }

  send(message) {
    if (this.socket.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(message));
    return true;
  }

  /** The keyboard does not report its base layer, so it is chosen by a click. */
  selectLayer(layer) {
    if (!this.send({ type: 'set_base', layer })) this.view.setLayer(layer);
  }

  _connect() {
    this.socket = new WebSocket(BRIDGE_URL);
    this.socket.onopen = () => this.on.status(true);
    this.socket.onclose = () => {
      this.on.status(false);
      this.view.reset();
      // Browsers hide the origin of a page opened from disk, so the bridge refuses it. OBS does not.
      if (location.protocol === 'file:' && !window.obsstudio) {
        const page = location.pathname.endsWith('theme-editor.html') ? 'editor' : '';
        this.on.error(`In a browser open http://127.0.0.1:8765/${page} instead of the file`);
      }
      setTimeout(() => this._connect(), 2000);
    };
    this.socket.onmessage = ({ data }) => this._receive(JSON.parse(data));
  }

  _receive(message) {
    const { view, on } = this;
    switch (message.type) {
      case 'keydown': view.press(message.pos, message.layer); break;
      case 'keyup':   view.release(message.pos); break;
      case 'reset':   view.reset(); break;
      case 'error':   on.error(message.message); break;
      case 'layout':
        view.setOsLayout(message.layout);
        on.osLayout?.(message.layout);
        break;
      case 'keymap':
        localStorage.setItem(KEYMAP_CACHE, JSON.stringify(message));
        view.setKeymap(message);
        break;
      case 'UPDATE_THEME': on.theme?.(message.theme); break;
    }
  }
}
