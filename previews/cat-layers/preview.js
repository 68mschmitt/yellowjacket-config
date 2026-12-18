/* Original bongo cat sprites with layer-specific Canvas 2D overlays. */
"use strict";
const canvas = document.querySelector("#large");
const ctx = canvas.getContext("2d");
const native = document.querySelector("#actual").getContext("2d");
const mode = document.querySelector("#mode");
const speed = document.querySelector("#speed");
const stateLabel = document.querySelector("#state");
const layerPicker = document.querySelector("#layer");
const record = document.querySelector("#record");
const serious = document.querySelector("#serious");
let time = 0, previous = 0, lastFrame = -1, paused = false, lastInput = 0;
let hits = [-100, -100];
const ink = "#172132", white = "#fffcff", cyan = "#55ddff";
const sprites = {};
let assetsReady = false;
const assetsLoaded = Promise.all(["base", "right-up", "right-down", "left-up", "left-down"].map(name =>
  new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => { sprites[name] = image; resolve(); };
    image.onerror = () => reject(new Error(`Could not load ${name}.png`));
    image.src = `../../src/display/assets/bongo_cat/${name}.png`;
  })
));

function catSprite(name) {
  // Same dimensions and alignment as the firmware's original sprite layers.
  ctx.drawImage(sprites[name], 24, 92, 192, 96);
}

function path(points, fill, stroke = ink, width = 2) {
  ctx.beginPath();
  points(ctx);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.stroke(); }
}
function ellipse(x, y, rx, ry, fill, stroke = null) {
  path(c => c.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2), fill, stroke);
}
function text(value, x, y, color, size = 14) {
  ctx.fillStyle = color; ctx.font = `${size}px sans-serif`; ctx.textAlign = "center";
  ctx.fillText(value, x, y);
}
function paw(side, progress, sleeping) {
  // Upstream names are anatomical: right is screen-left.
  const name = side ? "left" : "right";
  const down = sleeping || (progress >= 0.2 && progress < 0.8);
  catSprite(`${name}-${down ? "down" : "up"}`);
}
function drawMouse(x, y, direction, sleeping) {
  ctx.save(); ctx.translate(x, y); ctx.scale(direction, 1);
  path(c => { c.moveTo(-10, 1); c.bezierCurveTo(-23, 6, -27, -8, -32, -2); }, null, "#e9a6b6", 1.5);
  ellipse(0, 0, 11, 6, "#aab8d0", ink);
  path(c => { c.moveTo(5, -5); c.lineTo(17, 2); c.lineTo(5, 5); }, "#aab8d0");
  ellipse(4, -6, 4, 5, "#d1d9e8", ink);
  ellipse(4, -6, 2, 3, "#e9a6b6");
  ellipse(11, -1, 1, 1, ink);
  ellipse(17, 2, 1.5, 1.5, "#edb0c0");
  if (!sleeping) {
    path(c => { c.moveTo(-5, 5); c.lineTo(-7 + Math.sin(time * 24) * 2, 8);
      c.moveTo(5, 5); c.lineTo(7 - Math.sin(time * 24) * 2, 8); }, null, "#d1d9e8", 1.5);
  }
  ctx.restore();
}
let currentLayer, mouseX, heading, lastMouse, autoBeat, action;
function resetScene(layer) {
  currentLayer = layer;
  hits = [-100, -100];
  mouseX = 120; heading = 1; lastMouse = time; autoBeat = -1;
  const selector = layer === "recsel" || layer === "playsel";
  action = { start: selector ? time : -100, win: selector, streak: 0,
    x: layer === "playsel" ? 168 : 68, open: "" };
}
function strike(side, bracket) {
  hits[side] = time;
  const age = time - action.start;
  if (action.win && age < 1.1) return;
  const x = side ? 168 : 68;
  const continuing = age < 0.9 && !action.win;
  const alternate = currentLayer !== "base" || action.x !== x;
  const streak = continuing && alternate ? action.streak + 1 : 1;
  const open = continuing ? action.open : "";
  action = { start: time, x, streak, win: streak >= activities[currentLayer].goal, open: "" };
  if (currentLayer === "mouse") {
    action.win = side ? mouseX >= 144 : mouseX <= 88;
    if (action.win) {
      action.x = mouseX;
      heading = side ? -1 : 1;
    }
  } else if (currentLayer === "brackets") {
    const key = bracket || (side ? "}" : "{");
    action.win = ["{}", "()", "[]"].includes(open + key);
    action.open = "({[".includes(key) ? key : "";
  }
}
function drawAccents(layer, win, tick) {
  const count = win ? 3 : Number(tick < 6 && layer !== "mouse");
  for (let i = 0; i < count; i++) {
    const lane = win ? i - 1 : 0;
    let x = action.x + lane * (13 + 2 * tick);
    let y = 151 - 5 * tick + (lane ? 9 : 0);
    let icon = activities[layer].icons[Number(serious.checked)];
    if (layer === "number" || layer === "brackets") {
      x = 120 + lane * (16 + 5 * tick);
      y = 110 + 2 * (tick - 5) ** 2 + (lane ? 8 : 0);
    } else if (layer === "arrows") {
      x = 132 + 6 * tick - 11 * i; y = 160 - 6 * tick + 9 * i;
      if (i) icon = "star";
    } else if (layer === "functions" && !serious.checked) {
      x = 183 + lane * (10 + tick);
    }
    accent(icon, x, y);
  }
}
function render() {
  if (!assetsReady) return;
  const layer = layerPicker.value === "tour" ? Object.keys(layers)[Math.floor(time / 18) % Object.keys(layers).length] : layerPicker.value;
  if (layer !== currentLayer) resetScene(layer);
  const [name, idleCaption, activeCaption] = layers[layer];
  const cycle = time % 18;
  let scene = mode.value;
  if (scene === "demo") scene = cycle < 6 ? "hunt" : cycle < 12 ? "swat" : "sleep";
  if (scene === "interactive") scene = time - lastInput >= 15 ? "sleep" : "hunt";
  const sleeping = scene === "sleep";
  const beat = Math.floor(time / 0.35);
  if (scene === "swat" && autoBeat !== beat) {
    autoBeat = beat;
    strike(layer === "mouse" ? Number(mouseX >= 120) : beat % 2);
  }
  const tick = Math.floor((time - action.start) * 10);
  const win = action.win && tick < 11;
  const active = !sleeping && (scene === "swat" || tick < 6);
  let mouseY = 179;
  if (sleeping) {
    mouseX = 168; heading = -1;
  } else if (layer === "mouse" && win) {
    mouseX = action.x + (120 - action.x) * tick / 10;
    mouseY -= [0, 0, 12, 21, 26, 28, 26, 21, 12, 4, 0][tick];
  } else {
    mouseX = Math.max(72, Math.min(168, mouseX + heading * (time - lastMouse) * 40));
    if (mouseX === 72 || mouseX === 168) heading = mouseX === 72 ? 1 : -1;
  }
  lastMouse = time;
  const pawStates = hits.map(t => time - t < 0.24 ? (time - t + 0.1) / 0.32 : 0);
  ctx.fillStyle = "#07101c"; ctx.fillRect(0, 0, 240, 240);
  for (let i = 0; i < 16; i++) {
    const angle = i * Math.PI / 8;
    const radius = 35 + (i * 17 + time * 2) % 77;
    const x = 120 + Math.cos(angle) * radius, y = 120 + Math.sin(angle) * radius;
    if (layer === "base" && active) line(x, y, x + Math.cos(angle) * 9, y + Math.sin(angle) * 9, "#63bace", 1);
    else ellipse(x, y, 1, 1, "#264354");
  }
  text(name, 120, 26, cyan);
  text(active ? "92 WPM" : "0 WPM", 120, 50, white, 20);
  text("1200 DPI", 120, 70, cyan);
  text("USB ready", 80, 87, white, 12); text("2/2 linked", 175, 87, white, 12);
  ellipse(120, 177, 73, 6, "#030a13");
  ctx.save();
  ctx.translate(sleeping ? 0 : Math.sin(time * 1.8) * 2, Math.sin(time * (sleeping ? 2 : 4)) * (sleeping ? 1 : 0.6));
  catSprite("base");
  const desk = serious.checked && (layer === "base" || layer === "functions");
  if (serious.checked) seriousFace(Number(!sleeping && tick < 3));
  if (!desk) accessories(layer, sleeping, active);
  // Resting paws sit behind props; moving paws are composited above them below.
  for (let side = 0; side < 2; side++) {
    if (pawStates[side] === 0) paw(side, 0, sleeping);
  }
  ctx.restore();
  if (desk) paperwork(Number(!sleeping && tick < 3), layer === "functions");
  else props(layer, sleeping, active, pawStates);
  if (layer === "mouse") drawMouse(mouseX, mouseY, heading, sleeping);
  if (!sleeping) drawAccents(layer, win, tick);
  if (record.checked || layer === "recording") recordingBadge(sleeping);
  ctx.save();
  ctx.translate(sleeping ? 0 : Math.sin(time * 1.8) * 2, Math.sin(time * (sleeping ? 2 : 4)) * (sleeping ? 1 : 0.6));
  for (let side = 0; side < 2; side++) {
    if (pawStates[side] > 0) paw(side, pawStates[side], sleeping);
  }
  ctx.restore();
  if (sleeping) text(serious.checked ? "OOO" : "z Z", 185, 113 - (time % 2) * 4, cyan, 12);
  if (pawStates.some(p => p > 0.35 && p < 0.75)) {
    const x = pawStates[0] > 0 ? 63 : 177;
    path(c => { c.moveTo(x - 8, 176); c.lineTo(x - 12, 172);
      c.moveTo(x + 8, 176); c.lineTo(x + 12, 172); }, null, "#ffd879", 1.5);
  }
  const captions = serious.checked ? activities[layer].work : [idleCaption, activeCaption, activities[layer].success];
  let caption = captions[win ? 2 : tick < 6 ? 1 : 0];
  if (layer === "base" && scene === "swat") caption = serious.checked ? "BILLABLE HOURS" : "HYPERSPACE: MEOW";
  if (sleeping) caption = serious.checked ? "Billable nap" : layer === "mouse" ? "truce until further notice" : "catnap on the job";
  text(caption, 120, 203, "#ffd879", 12);
  text("L 85%     R 92%", 120, 224, white, 12);
  native.clearRect(0, 0, 240, 240); native.drawImage(canvas, 0, 0);
  const label = `${paused ? "Paused · " : ""}${name} · ${caption}${layerPicker.value === "tour" ? " · next layer in " + Math.ceil(18 - cycle) + "s" : ""}`;
  if (stateLabel.textContent !== label) stateLabel.textContent = label;
}
function hit(side, bracket) {
  if (!assetsReady) return;
  if (layerPicker.value === "tour") layerPicker.value = Object.keys(layers)[Math.floor(time / 18) % Object.keys(layers).length];
  if (mode.value !== "interactive") mode.value = "interactive";
  lastInput = time;
  strike(side, bracket);
  render();
}
document.querySelector("#left").onclick = () => hit(0);
document.querySelector("#right").onclick = () => hit(1);
document.querySelector("#pause").onclick = event => {
  paused = !paused; event.target.textContent = paused ? "Play" : "Pause"; render();
};
mode.onchange = () => { time = 0; lastInput = 0; currentLayer = null; render(); };
layerPicker.onchange = mode.onchange;
serious.onchange = () => { lastInput = time; currentLayer = null; render(); };
record.onchange = render;
document.addEventListener("keydown", event => {
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key.toLowerCase() === "s") {
    serious.checked = !serious.checked;
    serious.onchange();
  }
  if (currentLayer === "brackets" && "()[]{}".includes(event.key)) hit(0, event.key);
  if (event.key.toLowerCase() === "a") hit(0);
  if (event.key.toLowerCase() === "l") hit(1);
});
function tick(now) {
  const delta = previous ? Math.min((now - previous) / 1000, 0.1) : 0;
  previous = now;
  if (!paused) time += delta * Number(speed.value);
  const frame = Math.floor(time * 10);
  if (frame !== lastFrame) { lastFrame = frame; render(); }
  requestAnimationFrame(tick);
}
stateLabel.textContent = "Loading original cat artwork…";
assetsLoaded.then(() => {
  assetsReady = true;
  if (new URLSearchParams(location.search).has("export")) {
    const frames = {};
    for (const layer of Object.keys(layers)) {
      frames[layer] = [];
      for (let phase = 0; phase < 2; phase++) {
        time = phase ? 0.35 : 0;
        ctx.clearRect(0, 0, 240, 240);
        accessories(layer, false, !!phase);
        props(layer, false, !!phase, [0, 0]);
        frames[layer].push(canvas.toDataURL());
      }
    }
    for (const name of ["mouse_sprite", "record_badge"]) {
      frames[name] = [];
      for (let phase = 0; phase < 2; phase++) {
        time = phase * 0.5;
        ctx.clearRect(0, 0, 240, 240);
        if (name === "mouse_sprite") drawMouse(120, 179, phase ? -1 : 1, false);
        else recordingBadge(false);
        frames[name].push(canvas.toDataURL());
      }
    }
    for (const name of ["serious_face", "desk", "permits"]) {
      frames[name] = [0, 1].map(phase => {
        ctx.clearRect(0, 0, 240, 240);
        if (name === "serious_face") seriousFace(phase);
        else paperwork(phase, name === "permits");
        return canvas.toDataURL();
      });
    }
    for (const icon of new Set(Object.values(activities).flatMap(a => a.icons))) {
      ctx.clearRect(0, 0, 240, 240);
      accent(icon, 108, 132);
      frames[icon] = [canvas.toDataURL()];
    }
    const output = document.createElement("pre");
    output.id = "exported-frames";
    output.textContent = JSON.stringify({ frames, layers, activities });
    document.body.append(output);
    return;
  }
  render();
  requestAnimationFrame(tick);
}).catch(error => { stateLabel.textContent = `${error.message}. Keep the preview inside the repository so its asset paths resolve.`; });
