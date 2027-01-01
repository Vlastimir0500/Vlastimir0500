/** Live market panel: Kraken REST history, WebSocket v2 updates, polling fallback. Nothing is synthesised. */
export interface Instrument { symbol: string; rest: string; ws: string; name: string; token: boolean; digits: number }
const I = (symbol: string, rest: string, ws: string, name: string, token = true, digits = 2): Instrument => ({ symbol, rest, ws, name, token, digits });
export const INSTRUMENTS = [I('SPYx', 'SPYxUSD', 'SPYx/USD', 'S&P 500 tracker'), I('QQQx', 'QQQxUSD', 'QQQx/USD', 'Nasdaq-100 tracker'), I('BTC', 'XBTUSD', 'BTC/USD', 'Bitcoin', false, 1), I('ETH', 'ETHUSD', 'ETH/USD', 'Ether', false),
  I('NVDAx', 'NVDAxUSD', 'NVDAx/USD', 'NVIDIA tracker'), I('AMDx', 'AMDxUSD', 'AMDx/USD', 'AMD tracker'), I('TSMx', 'TSMxUSD', 'TSMx/USD', 'TSMC tracker'), I('GLDx', 'GLDxUSD', 'GLDx/USD', 'Gold tracker')];
const INTERVALS: [string, number][] = [['1M', 1], ['15M', 15], ['1H', 60], ['4H', 240], ['1D', 1440]];
type Bar = { t: number; o: number; h: number; l: number; c: number; v: number };
type Quote = { last: number; pct: number; change: number; high: number; low: number; volume: number };
const $ = (id: string) => document.getElementById(id)!;
const num = (v: number, d: number) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

export class Market {
  private current = INSTRUMENTS[0]; private interval = 60; private bars: Bar[] = []; private quotes = new Map<string, Quote>(); private ws?: WebSocket; private retry = 0; private timer = 0; private poll = 0; private active = false; private load = 0; private view = 90; private cursor: [number, number] | null = null; private lastMessage = 0;
  private canvas = $('chart') as HTMLCanvasElement; private daily = '';
  constructor() {
    for (const i of INSTRUMENTS) { const b = document.createElement('button'); b.textContent = i.symbol; b.title = i.name; b.role = 'tab'; b.onclick = () => this.select(i.symbol); $('symbols').append(b); }
    for (const [n, m] of INTERVALS) { const b = document.createElement('button'); b.textContent = n; b.onclick = () => { this.interval = m; void this.history(); }; $('ivs').append(b); }
    this.canvas.addEventListener('pointermove', e => { const r = this.canvas.getBoundingClientRect(); this.cursor = [e.clientX - r.left, e.clientY - r.top]; this.draw(); }); this.canvas.addEventListener('pointerleave', () => { this.cursor = null; this.draw(); });
    this.canvas.addEventListener('wheel', e => { e.preventDefault(); this.view = Math.round(Math.max(24, Math.min(360, this.view * (e.deltaY > 0 ? 1.12 : .89)))); this.draw(); }, { passive: false });
    new ResizeObserver(() => this.draw()).observe(this.canvas); void this.official();
    setInterval(() => { if (this.active && this.ws?.readyState === 1 && Date.now() - this.lastMessage > 20000) this.ws.close(); }, 5000);
  }
  select(symbol: string) { const i = INSTRUMENTS.find(k => k.symbol.toLowerCase() === symbol.toLowerCase() || k.symbol.toLowerCase() === symbol.toLowerCase() + 'x'); if (!i) return false; this.current = i; void this.history(); return true; }
  show(on: boolean) { if (on === this.active) return; this.active = on; if (on) { void this.history(); this.connect(); } else { clearTimeout(this.timer); clearInterval(this.poll); this.poll = 0; const w = this.ws; this.ws = undefined; w?.close(); } }
  private feed(text: string, cls: string) { $('feed').textContent = '● ' + text; $('feed').className = cls; }
  private async history() {
    const id = ++this.load, i = this.current; [...$('symbols').children].forEach((b, k) => b.setAttribute('aria-selected', String(INSTRUMENTS[k] === i))); [...$('ivs').children].forEach((b, k) => b.setAttribute('aria-pressed', String(INTERVALS[k][1] === this.interval)));
    try {
      const r = await fetch(`https://api.kraken.com/0/public/OHLC?pair=${i.rest}&interval=${this.interval}${i.token ? '&asset_class=tokenized_asset' : ''}`), d = await r.json(); if (id !== this.load) return; if (d.error?.length) throw new Error(d.error[0]);
      const rows = Object.entries(d.result).find(([k]) => k !== 'last')![1] as [number, string, string, string, string, string, string, number][];
      this.bars = rows.filter(x => x[7] > 0).map(x => ({ t: x[0], o: +x[1], h: +x[2], l: +x[3], c: +x[4], v: +x[6] })); this.subscribeBars(); this.draw(); this.quote();
    } catch { if (id === this.load) { this.bars = []; this.draw('No data received from the exchange. Retrying.'); setTimeout(() => this.active && id === this.load && this.history(), 8000); } }
  }
  private subscribed = '';
  private subscribeBars() {
    if (this.ws?.readyState !== 1) return; const key = `${this.current.ws}|${this.interval}`; if (key === this.subscribed) return; const send = (method: string, k: string) => { const [s, n] = k.split('|'); this.ws!.send(JSON.stringify({ method, params: { channel: 'ohlc', symbol: [s], interval: +n, snapshot: false } })); };
    if (this.subscribed) send('unsubscribe', this.subscribed); send('subscribe', key); this.subscribed = key;
  }
  private connect() {
    this.feed('CONNECTING', 'poll'); const w = new WebSocket('wss://ws.kraken.com/v2'); this.ws = w; this.subscribed = '';
    w.onopen = () => { this.retry = 0; this.lastMessage = Date.now(); clearInterval(this.poll); this.poll = 0; w.send(JSON.stringify({ method: 'subscribe', params: { channel: 'ticker', symbol: INSTRUMENTS.map(i => i.ws) } })); this.subscribeBars(); this.feed('LIVE', ''); };
    w.onmessage = e => {
      this.lastMessage = Date.now(); const m = JSON.parse(e.data);
      if (m.channel === 'ticker') for (const d of m.data) { const old = this.quotes.get(d.symbol); this.quotes.set(d.symbol, { last: d.last, pct: d.change_pct, change: d.change, high: d.high, low: d.low, volume: d.volume }); if (d.symbol === this.current.ws) this.quote(old?.last); this.tape(); }
      if (m.channel === 'ohlc') for (const d of m.data) { if (d.symbol !== this.current.ws || d.interval !== this.interval) continue; const b = { t: Date.parse(d.interval_begin) / 1000, o: +d.open, h: +d.high, l: +d.low, c: +d.close, v: +d.volume }, z = this.bars.at(-1); if (z && z.t === b.t) this.bars[this.bars.length - 1] = b; else if (!z || b.t > z.t) this.bars.push(b); this.draw(); }
    };
    w.onclose = () => { if (this.ws !== w || !this.active) return; this.feed('RECONNECTING · POLLING', 'poll'); if (!this.poll) this.poll = window.setInterval(() => void this.history(), 30000); this.timer = window.setTimeout(() => this.connect(), Math.min(60000, 1500 * 2 ** this.retry++)); };
  }
  private quote(old?: number) {
    const q = this.quotes.get(this.current.ws), i = this.current, last = q?.last ?? this.bars.at(-1)?.c; if (last === undefined) return; const p = $('px'); p.textContent = '$' + num(last, i.digits);
    if (old !== undefined && old !== last) { p.classList.remove('fu', 'fd'); void p.offsetWidth; p.classList.add(last > old ? 'fu' : 'fd'); }
    $('chg').textContent = q ? `${q.change >= 0 ? '▲ +' : '▼ '}${num(q.change, i.digits)}  ${q.pct >= 0 ? '+' : ''}${q.pct.toFixed(2)}% 24H` : ''; $('chg').className = q && q.change < 0 ? 'dn' : 'up'; $('stats').textContent = `${i.name.toUpperCase()}${q ? `   H ${num(q.high, i.digits)}   L ${num(q.low, i.digits)}   VOL ${num(q.volume, 1)}` : ''}`;
  }
  /** Daily official series come from the same snapshot that draws the README. */
  private async official() {
    try { const r = await fetch('https://raw.githubusercontent.com/Vlastimir0500/Vlastimir0500/terminal-live/market_snapshot.json'); if (!r.ok) return; const d = await r.json(); const esc = (s: string) => s.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
      this.daily = ['US10Y', 'US2Y', 'US30Y', 'WTI', 'BRENT', 'HHGAS', 'EURUSD', 'GBPUSD', 'USDJPY', 'USDINR'].filter(k => d.instruments[k]).map(k => { const v = d.instruments[k], c = v.price - v.previous; return `<span>${k}<b>${v.unit === '$' ? '$' : ''}${num(+v.price, +v.digits)}${v.unit === '%' ? '%' : ''}</b><span class="${c < 0 ? 'dn' : 'up'}">${c >= 0 ? '+' : ''}${num(c, +v.digits)}</span><i>${esc(String(v.observed))}</i></span>`; }).join(''); this.tape(); } catch { /* the live feed still works */ }
  }
  private tape() { $('tape').innerHTML = INSTRUMENTS.map(i => { const q = this.quotes.get(i.ws); return q ? `<span>${i.symbol}<b>${num(q.last, i.digits)}</b><span class="${q.pct < 0 ? 'dn' : 'up'}">${q.pct >= 0 ? '+' : ''}${q.pct.toFixed(2)}%</span></span>` : ''; }).join('') + this.daily; }
  private draw(message = '') {
    const c = this.canvas, r = c.getBoundingClientRect(), k = devicePixelRatio; if (!r.width || !r.height) return; c.width = r.width * k; c.height = r.height * k; const x = c.getContext('2d')!; x.scale(k, k); const W = r.width - 66, H = r.height - 20, vh = H * .17, ph = H - vh - 10; x.font = '12px T, monospace';
    if (!this.bars.length) { x.fillStyle = '#c98f34'; x.fillText(message || 'LOADING HISTORY', 14, 24); return; }
    const n = Math.min(this.view, this.bars.length), s = this.bars.length - n, b = this.bars.slice(s), sma = (m: number) => b.map((_, j) => { const e = s + j + 1; if (e < m) return NaN; let t = 0; for (let q = e - m; q < e; q++) t += this.bars[q].c; return t / m; }), a = sma(20), z = sma(50);
    const all = [...b.flatMap(q => [q.h, q.l]), ...a, ...z].filter(Number.isFinite); let lo = Math.min(...all), hi = Math.max(...all); const pad = (hi - lo || 1) * .05; lo -= pad; hi += pad; const Y = (v: number) => ph * (1 - (v - lo) / (hi - lo)), st = W / n, X = (j: number) => st * (j + .5), vm = Math.max(...b.map(q => q.v)) || 1;
    x.strokeStyle = '#7a5216'; x.setLineDash([2.5, 3]); x.lineWidth = .8; x.globalAlpha = .75; x.beginPath(); const raw = (hi - lo) / 6, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(q => q * mag).find(q => q >= raw)!; x.fillStyle = '#c98f34'; const labels: [number, number][] = []; for (let v = Math.ceil(lo / step) * step; v < hi; v += step) { x.moveTo(0, Y(v)); x.lineTo(W, Y(v)); labels.push([v, Y(v)]); }
    const every = Math.ceil(n / Math.max(3, W / 110)); const times: [string, number][] = []; for (let j = Math.floor(every / 2); j < n; j += every) { x.moveTo(X(j), 0); x.lineTo(X(j), H); const d = new Date(b[j].t * 1000); times.push([this.interval >= 240 ? d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', timeZone: 'UTC' }).toUpperCase() : d.toISOString().slice(11, 16), X(j)]); } x.rect(0, 0, W, H); x.stroke(); x.setLineDash([]); x.globalAlpha = 1;
    const dg = step < .1 ? 3 : step < 1 ? 2 : 0; for (const [v, y] of labels) x.fillText(num(v, dg), W + 7, y + 4); x.textAlign = 'center'; for (const [t, q] of times) x.fillText(t, q, H + 15); x.textAlign = 'left';
    b.forEach((q, j) => { const up = q.c >= q.o, w = Math.max(1, st * .62); x.fillStyle = x.strokeStyle = up ? '#2fd25a' : '#f0344e'; x.lineWidth = 1; x.beginPath(); x.moveTo(X(j), Y(q.h)); x.lineTo(X(j), Y(q.l)); x.stroke(); x.fillRect(X(j) - w / 2, Y(Math.max(q.o, q.c)), w, Math.max(1, Math.abs(Y(q.o) - Y(q.c)))); x.globalAlpha = .7; x.fillRect(X(j) - w / 2, H - vh * q.v / vm, w, vh * q.v / vm); x.globalAlpha = 1; });
    for (const [l, col, w] of [[z, '#8a6bff', 1.3], [a, '#ffb43c', 1.8]] as [number[], string, number][]) { x.strokeStyle = col; x.lineWidth = w; x.beginPath(); let pen = false; l.forEach((v, j) => { if (!Number.isFinite(v)) return; if (pen) x.lineTo(X(j), Y(v)); else { x.moveTo(X(j), Y(v)); pen = true; } }); x.stroke(); }
    const e = b.at(-1)!, col = e.c >= e.o ? '#2fd25a' : '#f0344e'; x.strokeStyle = col; x.setLineDash([5, 4]); x.lineWidth = .9; x.beginPath(); x.moveTo(0, Y(e.c)); x.lineTo(W, Y(e.c)); x.stroke(); x.setLineDash([]); x.fillStyle = col; x.fillRect(W + 2, Y(e.c) - 9, 64, 18); x.fillStyle = '#000'; x.fillText(num(e.c, e.c > 1000 ? 0 : 2), W + 7, Y(e.c) + 4);
    if (this.cursor && this.cursor[0] < W && this.cursor[1] < H) { const j = Math.min(n - 1, Math.floor(this.cursor[0] / st)), q = b[j], t = new Date(q.t * 1000).toISOString().slice(0, 16).replace('T', ' '); x.strokeStyle = '#9a9aa2'; x.lineWidth = .7; x.beginPath(); x.moveTo(X(j), 0); x.lineTo(X(j), H); x.moveTo(0, this.cursor[1]); x.lineTo(W, this.cursor[1]); x.stroke(); const d = this.current.digits, s2 = `${t} UTC  O ${num(q.o, d)}  H ${num(q.h, d)}  L ${num(q.l, d)}  C ${num(q.c, d)}  V ${num(q.v, 2)}`; x.fillStyle = '#000d'; x.fillRect(6, 5, x.measureText(s2).width + 12, 20); x.fillStyle = '#f4f4f6'; x.fillText(s2, 12, 19); }
  }
}
