// Shampu on the web: a small version of the real app's behaviour, using its own frames.
(() => {
  const F = "assets/frames/";
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const images = {};
  const load = (name) => images[name] || (images[name] = Object.assign(new Image(), { src: F + name + ".png" }));
  const range = (n) => [...Array(n).keys()];
  const SPEED = 0.7; // the app's ANIM_SPEED

  // (sheet row, frames, fps, loops) and which way each row faces: 1 right, -1 left, 0 the viewer
  const ANIMS = {
    idle: ["idle", [...Array(14).fill(0), 1, 2, 3, 4, 5, 6, 7], 6, true],
    walk: ["walk", range(8), 10, true],
    run: ["run", range(8), 16, true],
    sneak: ["sneak", range(7), 8, true],
    swipe: ["paw", [2, 3, 4, 5, 4, 3], 12, true],
    sleep: ["sleep", range(8), 2.5, true],
    pet_in: ["pet", [3, 4], 4, false],
    pet: ["pet", [5, 6, 7, 6], 3, true],
    reach: ["reach", range(6), 8, true],
    crouch: ["jump", [0, 1, 1], 12, false],
    rise: ["jump", [2], 1, true],
    apex: ["jump", [3], 1, true],
    fall: ["jump", [4], 1, true],
    land: ["jump", [5, 6, 7], 12, false],
  };
  const FACES = { walk: 1, run: 1, sneak: 1, paw: 1, jump: 1, reach: 1, pet: 1, sleep: -1 };
  Object.values(ANIMS).forEach(([row, order]) => order.forEach((i) => load(`${row}_${i}`)));

  // ---------------------------------------------------------------- the top bar frosts up as you scroll
  const frostBar = () => document.documentElement.style.setProperty("--bar-a", Math.min(1, scrollY / 240).toFixed(3));
  addEventListener("scroll", frostBar, { passive: true });
  frostBar();

  // ---------------------------------------------------------------- the taskbar clock
  const clock = document.getElementById("clock");
  const date = document.getElementById("date");
  const tickClock = () => {
    const now = new Date();
    clock.textContent = now.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    date.textContent = now.toLocaleDateString();
  };
  tickClock();
  setInterval(tickClock, 15000);

  // ---------------------------------------------------------------- taskbar icons, drawn in pixels
  const ICONS = {
    start: ["..##.##..", "..##.##..", "##.....##", "##.###.##", "..#####..", ".#######.", ".#######.", "..#####.."],
    folder: ["####......", "##########", "##########", "##########", "##########", "##########", "##########"],
    terminal: ["#########", "#.......#", "#.#.....#", "#..#....#", "#.#..##.#", "#.......#", "#########"],
    music: ["...####", "...#..#", "...#..#", "...#..#", ".###.##", "####.##", ".##...."],
    search: [".###...", "#...#..", "#...#..", "#...#..", ".###...", "....##.", ".....##"],
    globe: ["..###..", ".#.#.#.", "#######", "#..#..#", "#######", ".#.#.#.", "..###.."],
    night: ["..####", ".##...", "##....", "##....", ".##...", "..####"],
    chevron: ["...#...", "..#.#..", ".#...#.", "#.....#"],
    wifi: ["..#####..", ".##...##.", "##.###.##", "..##.##..", "....#....", "...###...", "....#...."],
    volume: ["...#....", "..##.#..", "####..#.", "####..#.", "####..#.", "..##.#..", "...#...."],
    battery: ["########.", "#......##", "#.####.##", "#.####.##", "#......##", "########."],
  };
  // pixel rows -> an SVG; with an outline colour, each lit pixel also gets a dark edge (like the app's Zs)
  function pixelSvg(rows, outline) {
    const on = new Set(), edge = new Set();
    rows.forEach((row, y) => [...row].forEach((c, x) => c === "#" && on.add(`${x + 1},${y + 1}`)));
    if (outline) on.forEach((k) => { const [x, y] = k.split(",").map(Number);
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([dx, dy]) => !on.has(`${x + dx},${y + dy}`) && edge.add(`${x + dx},${y + dy}`)); });
    const rect = (k, fill) => { const [x, y] = k.split(","); return `<rect x="${x}" y="${y}" width="1" height="1"${fill ? ` fill="${fill}"` : ""}/>`; };
    return `<svg viewBox="0 0 ${rows[0].length + 2} ${rows.length + 2}" shape-rendering="crispEdges">` +
      [...edge].map((k) => rect(k, outline)).join("") + [...on].map((k) => rect(k)).join("") + "</svg>";
  }
  document.querySelectorAll(".taskbar [data-icon]").forEach((el) => (el.innerHTML = pixelSvg(ICONS[el.dataset.icon])));
  const Z_GLYPH = ["#####", "...#.", "..#..", ".#...", "#####"]; // the app's own Z

  // ---------------------------------------------------------------- the roaming cat in the hero
  const stage = document.getElementById("stage");
  const catEl = document.getElementById("cat");
  const shadow = document.getElementById("catShadow");
  const S = () => (innerWidth < 760 ? 1.5 : 3); // drawn size
  const GRAVITY = 3200;
  const cat = { x: innerWidth * 0.62, y: 0, vx: 0, vy: 0, facing: -1, state: "idle", t: 0, at: 0, dur: 3, anim: "idle" };
  const pointer = { x: -1e4, y: -1e4, movedAt: performance.now(), inHero: false };
  let lastFrame = "";

  const go = (state, anim = state, dur = 2 + Math.random() * 3) => Object.assign(cat, { state, anim, t: 0, at: 0, dur });
  const animDone = () => { const [, o, fps, loop] = ANIMS[cat.anim]; return !loop && cat.at * fps * SPEED >= o.length; };
  const width = () => stage.clientWidth;

  function frameName() {
    const [row, order, fps, loop] = ANIMS[cat.anim];
    let i = Math.floor(cat.at * fps * SPEED);
    i = loop ? i % order.length : Math.min(i, order.length - 1);
    return [`${row}_${order[i]}`, FACES[row] && FACES[row] !== cat.facing];
  }

  // Frames are painted onto a canvas, and only once they're loaded: swapping an <img>'s src can show
  // nothing for a moment while the browser decodes the next picture, which made Shampu blink out.
  function paint(canvas, name, scale) {
    const img = load(name);
    if (!img.complete || !img.naturalWidth) return false; // not ready yet: keep showing the last frame
    const w = Math.round(img.naturalWidth * scale), h = Math.round(img.naturalHeight * scale);
    if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    return true;
  }

  let lastScale = 0;
  function draw() {
    const [name, flip] = frameName();
    if ((name !== lastFrame || S() !== lastScale) && paint(catEl, name, S())) {
      lastFrame = name;
      lastScale = S();
    }
    // move first, then mirror in place: mirroring before moving would mirror the position too and send
    // Shampu off the left edge whenever it turned around
    const w = catEl.offsetWidth;
    catEl.style.transform = `translate(${cat.x - w / 2}px, ${-cat.y}px)` + (flip ? " scaleX(-1)" : "");
    // a soft shadow on the taskbar: smaller and fainter the higher Shampu jumps
    const lift = Math.max(0.35, 1 - cat.y / 450);
    shadow.style.width = w * 0.7 + "px";
    shadow.style.transform = `translate(${cat.x - w * 0.35}px, 0) scale(${lift})`;
    shadow.style.opacity = lift;
  }

  function jump(vx, power) {
    go("crouch");
    cat.jumpV = [vx, power];
    if (vx) cat.facing = vx > 0 ? 1 : -1;
  }

  function spawn(cls, text, x, y, dx) {
    const el = Object.assign(document.createElement("span"), { className: cls, textContent: text });
    el.style.left = x + "px";
    el.style.bottom = y + "px";
    el.style.setProperty("--dx", dx + "px");
    stage.appendChild(el);
    setTimeout(() => el.remove(), 2500);
    return el;
  }

  const clicks = [];
  function step(dt, now) {
    cat.t += dt;
    cat.at += dt;
    const W = width();
    const h = catEl.offsetHeight || 150;
    const idleFor = (now - pointer.movedAt) / 1000;
    const dx = pointer.x - cat.x;
    const near = pointer.inHero && Math.abs(dx) < 600;
    const above = pointer.inHero && pointer.y < -h * 0.9 && pointer.y > -420;
    const chasing = near && idleFor < 0.25 && !reduce;

    switch (cat.state) {
      case "idle":
        if (idleFor > 25 && !reduce) go("sleep", "sleep", 1e9);
        else if (chasing) go("chase", "run", 8);
        else if (cat.t > cat.dur && !reduce) {
          const r = Math.random();
          if (r < 0.55) { cat.target = 80 + Math.random() * (W - 160); go("walk", "walk", 20); }
          else if (r < 0.7) { cat.target = 80 + Math.random() * (W - 160); go("run", "run", 20); }
          else go("idle");
        }
        break;
      case "walk":
      case "run": {
        cat.facing = cat.target > cat.x ? 1 : -1;
        cat.x += cat.facing * (cat.state === "walk" ? 90 : 300) * SPEED * dt;
        if (chasing) go("chase", "run", 8);
        else if (idleFor > 25 && !cat.fleeing) go("sleep", "sleep", 1e9); // nobody around: lies down where it is
        else if ((cat.target - cat.x) * cat.facing <= 0 || cat.t > cat.dur) { cat.fleeing = false; go("idle"); }
        break;
      }
      case "chase": {
        // like the app: runs, sneaks the last bit, one quick lunge that lands with its paw on the cursor, then
        // plays where it is (swats, or up on its hind legs when the cursor's over its head) until it goes well away
        const f = S() / 1.5, hc = 115 * S(), aim = dx - cat.facing * 0.28 * hc;
        if (Math.abs(dx) > 6) cat.facing = dx > 0 ? 1 : -1;
        const over = (low, within) => pointer.inHero && pointer.y < -hc * low && pointer.y > -420 && Math.abs(dx) < within;
        const playing = cat.anim === "swipe" || cat.anim === "idle";
        if (over(0.7, 260 * f) && Math.abs(dx) > 60 * f && cat.t > 0.5 && !playing) {
          const rise = Math.min(380, -pointer.y);
          const vy = Math.sqrt(2 * GRAVITY * rise);
          jump(Math.max(-900, Math.min(900, dx / (vy / GRAVITY))), vy);
          cat.pounced = true;
        } else if (Math.abs(dx) > 160 * f) {
          cat.anim = "run";
          cat.x += cat.facing * 330 * SPEED * dt;
        } else if (playing) {
          if (cat.t > 0.5 && over(0.5, 160 * f)) go("reach", "reach", 1e9);
          else cat.anim = pointer.y > -hc * 1.2 ? "swipe" : "idle";
        } else if (over(0.7, 60 * f)) {
          if (cat.t > 0.5) go("reach", "reach", 1e9);
          else cat.anim = "idle";
        } else if (cat.anim === "sneak" && Math.abs(dx) <= 100 * f && now - (cat.lungedAt || -1e9) > 3000) {
          const vy = 300 * Math.sqrt(f);
          Object.assign(cat, { vx: aim / ((2 * vy) / GRAVITY), vy, lungedAt: now, lunged: true });
          go("air", "rise");
        } else if (pointer.y < -hc * 1.2) cat.anim = "idle";
        else if (Math.abs(aim) > 20 * f) {
          cat.anim = "sneak";
          cat.x += Math.sign(aim) * 84 * SPEED * f * dt;
        } else cat.anim = "swipe";
        if (!near || idleFor > 6) go("idle");
        break;
      }
      case "crouch":
        if (animDone()) { [cat.vx, cat.vy] = cat.jumpV; go("air", "rise"); }
        break;
      case "air":
        cat.vy -= GRAVITY * dt;
        cat.y += cat.vy * dt;
        cat.x += cat.vx * dt;
        cat.anim = cat.vy > 150 ? "rise" : cat.vy > -250 ? "apex" : "fall";
        if (cat.y <= 0) { cat.y = 0; go("land"); }
        break;
      case "land":
        if (animDone()) {
          if (cat.lunged) go("chase", "run", 8); // landed on it: plays with it
          else if (cat.pounced && above && Math.abs(dx) < 160) go("reach", "reach", 1e9);
          else if (cat.fleeAfter) runOff();
          else go("idle");
          cat.pounced = cat.lunged = false;
        }
        break;
      case "reach":
        if (Math.abs(dx) > 6) cat.facing = dx > 0 ? 1 : -1;
        if (cat.dur < 1e9) { if (cat.t > cat.dur) go("idle"); } // a quick one, after a click
        else if (!(pointer.inHero && pointer.y < -57 * S() && pointer.y > -420 && Math.abs(dx) < 106 * S())) {
          if (near && Math.abs(dx) < 106 * S()) go("chase", "swipe", 8); // still close: plays on
          else go("idle");
        }
        break;
      case "pet_in":
        if (animDone()) go("pet", "pet", 1e9);
        break;
      case "sleep":
        if (idleFor < 0.5) jump(0, 700); // you're back: hops awake
        else if (now - (cat.lastZ || 0) > 1300) {
          cat.lastZ = now;
          // from the head end (the sleeping frames face left unless mirrored), sized like the app's Zs
          const w = catEl.offsetWidth;
          const z = spawn("z", "", cat.x + cat.facing * w * 0.3, catEl.offsetHeight * 0.75, cat.facing * w * 0.15);
          z.innerHTML = pixelSvg(Z_GLYPH, "#3a2a1f");
          z.style.width = 10 * S() + "px";
        }
        break;
    }
    cat.x = Math.max(60, Math.min(W - 60, cat.x));
  }

  function runOff() {
    cat.fleeAfter = false;
    cat.fleeing = true;
    cat.target = cat.x < width() / 2 ? width() - 80 : 80;
    go("run", "run", 20);
  }

  // clicks, holds and the pointer
  let holdTimer = 0, held = false;
  catEl.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    held = false;
    holdTimer = setTimeout(() => {
      held = true;
      if (!["air", "crouch", "sleep"].includes(cat.state) && !cat.fleeing) go("pet_in", "pet_in", 1e9);
    }, 350);
  });
  addEventListener("pointerup", () => {
    clearTimeout(holdTimer);
    if (held) { if (cat.state.startsWith("pet")) go("idle"); held = false; return; }
  });
  catEl.addEventListener("click", () => {
    if (held) return;
    const now = performance.now();
    clicks.push(now);
    while (clicks.length && now - clicks[0] > 2000) clicks.shift();
    if (cat.fleeing && cat.state === "run") return;
    if (["air", "crouch", "land"].includes(cat.state)) { if (clicks.length >= 4) cat.fleeAfter = true; return; }
    if (cat.state === "sleep") return jump(0, 700);
    if (clicks.length >= 4) { clicks.length = 0; return runOff(); }
    Math.random() < 0.6 ? jump(0, 650 + Math.random() * 250) : go("reach", "reach", 1);
    spawn("heart", "♥", cat.x, catEl.offsetHeight * 0.8, (Math.random() - 0.5) * 40);
  });
  // Browsers also send pointermove when the page animates under a cursor that's standing still, so a "move"
  // only counts when the cursor's position on screen actually changed.
  let lastPointer = [NaN, NaN];
  addEventListener("pointermove", (e) => {
    const r = stage.getBoundingClientRect();
    pointer.x = e.clientX - r.left;
    pointer.y = e.clientY - r.top;
    pointer.inHero = e.clientY < r.top + 60 && e.clientY > r.top - document.querySelector(".hero").offsetHeight;
    if (e.clientX !== lastPointer[0] || e.clientY !== lastPointer[1]) pointer.movedAt = performance.now();
    lastPointer = [e.clientX, e.clientY];
  });

  // ---------------------------------------------------------------- desk mode demo
  const deskCat = document.getElementById("deskCat");
  const scene = document.getElementById("deskScene");
  const keylight = document.getElementById("keylight");
  const COLOURS = ["#ff6b6b", "#ffa94d", "#ffe066", "#69db7c", "#38d9a9", "#4dabf7", "#9775fa", "#f783ac"];
  const ROWS = ["`1234567890-=", "qwertyuiop[]\\", "asdfghjkl;'", "zxcvbnm,./"];
  const INDENT = [0, 1.5, 1.75, 2.25];
  const meowSound = new Audio("assets/sound.wav");
  let kb = [17, 71, 72, 81];
  fetch(F + "desk.json").then((r) => r.json()).then((d) => (kb = d.keyboard)).catch(() => {});
  ["desk_0_0", "desk_0_3", "desk_0_4", "desk_0_5", ...["1", "2"].flatMap((p) => range(4).map((i) => `desk_${p}_${i + 1}`))]
    .forEach(load);
  range(3).forEach((r) => range(3).forEach((c) => load(`desk_look_${r}_${c}`)));

  let deskVisible = false, tapUntil = 0, tapPair = null, tapAt = 0, typed = "", colour = 0, lastKey = 0, blinkAt = 0;
  new IntersectionObserver(([e]) => (deskVisible = e.isIntersecting), { threshold: 0.3 }).observe(scene);

  function keyPos(key) {
    if (key === " ") return [0.5, 4];
    for (let r = 0; r < ROWS.length; r++) {
      const i = ROWS[r].indexOf(key.toLowerCase());
      if (i >= 0) return [(INDENT[r] + i + 0.5) / 15, r];
    }
    return [0.92, 4];
  }

  function floatText(text, x, y, cls, dx) {
    const el = Object.assign(document.createElement("span"), { className: cls, textContent: text });
    el.style.left = x + "px";
    el.style.top = y + "px";
    el.style.color = COLOURS[colour = (colour + 1) % COLOURS.length];
    el.style.setProperty("--dx", dx + "px");
    scene.appendChild(el);
    setTimeout(() => el.remove(), 2000);
    return el.style.color;
  }

  // typed words that play a clip (frames cut out by tools/make_gifs.py), once, in Shampu's place
  const CLIPS = ["scuba", "clap", "boom", "hello"];
  const clipCanvas = document.getElementById("deskClip");
  let clipRun = 0;
  async function playClip(word) {
    const run = ++clipRun, base = `assets/gifs/${word}/`;
    try {
      const play = await fetch(base + "play.json").then((r) => r.json());
      const frames = {};
      await Promise.all([...new Set(play.map(([i]) => i))].map((i) => {
        frames[i] = new Image();
        frames[i].src = base + i + ".png";
        return frames[i].decode();
      }));
      if (run !== clipRun) return; // another word came in while this one loaded
      const { naturalWidth: w, naturalHeight: h } = frames[play[0][0]];
      const s = deskCat.clientWidth / 103 / 2; // half Shampu's pixel scale: the clips are photos, not pixel art
      Object.assign(clipCanvas, { width: w, height: h });
      Object.assign(clipCanvas.style, { width: w * s + "px", height: h * s + "px" });
      const ctx = clipCanvas.getContext("2d");
      scene.classList.add("clip-on");
      for (const [i, ms] of play) {
        if (run !== clipRun) return;
        ctx.clearRect(0, 0, w, h);
        ctx.drawImage(frames[i], 0, 0);
        await new Promise((ok) => setTimeout(ok, ms));
      }
    } catch { /* a frame failed to load: just stay Shampu */ }
    if (run === clipRun) scene.classList.remove("clip-on");
  }

  addEventListener("keydown", (e) => {
    if (!deskVisible || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (e.key.length !== 1) return;
    if (e.key === " ") e.preventDefault(); // don't scroll the page
    const [xf, row] = keyPos(e.key);
    const s = deskCat.clientWidth / 103;
    const top = scene.clientHeight - deskCat.clientHeight;
    const kx = (kb[0] + xf * (kb[2] - kb[0])) * s;
    const rh = ((kb[3] - kb[1]) / 5) * s;
    tapPair = xf < 0.5 ? (xf < 0.25 ? ["1_1", "1_2"] : ["1_3", "1_4"]) : xf > 0.75 ? ["2_1", "2_2"] : ["2_3", "2_4"];
    tapAt = lastKey = performance.now();
    const c = floatText(e.key.toUpperCase(), kx, top + kb[1] * s - 40, "letter", (xf - 0.5) * 120);
    const kw = (((kb[2] - kb[0]) / 15) * (e.key === " " ? 5 : 1)) * s;
    Object.assign(keylight.style, {
      display: "block", background: c, left: kx - kw / 2 + "px", top: top + kb[1] * s + row * rh + "px",
      width: kw + "px", height: rh + "px",
    });
    clearTimeout(keylight.t);
    keylight.t = setTimeout(() => (keylight.style.display = "none"), 150);
    typed = /[a-z]/i.test(e.key) ? (typed + e.key.toLowerCase()).slice(-5) : "";
    const word = CLIPS.find((w) => typed.endsWith(w));
    if (word) {
      typed = "";
      playClip(word);
    } else if (typed.endsWith("meow")) {
      typed = "";
      meowSound.currentTime = 0;
      meowSound.play().catch(() => {});
      floatText("MEOW", scene.clientWidth / 2, top - 30, "letter word", 0);
      blinkAt = performance.now();
    }
  });

  // the visitor's mouse, as the desk cat sees it: where it is, when it last moved, how fast, buttons held
  let deskMouse = [0, 0], deskMovedAt = -1e9, deskV = [0, 0], deskHeld = false, lastMove = performance.now();
  addEventListener("pointermove", (e) => {
    if (e.clientX === deskMouse[0] && e.clientY === deskMouse[1]) return; // not a real move (see above)
    const now = performance.now(), dt = Math.max(1, now - lastMove);
    deskV = [deskV[0] * 0.6 + ((e.clientX - deskMouse[0]) / dt) * 0.4, deskV[1] * 0.6 + ((e.clientY - deskMouse[1]) / dt) * 0.4];
    deskMouse = [e.clientX, e.clientY];
    deskMovedAt = lastMove = now;
  });
  addEventListener("pointerdown", () => (deskHeld = true));
  addEventListener("pointerup", () => (deskHeld = false));
  [0, 1, 2].forEach((r) => [0, 1, 2].forEach((c) =>
    ["mouse", "click"].forEach((k) => ["", "_m", "_p"].forEach((part) => load(`desk_${k}_look_${r}_${c}${part}`)))));

  // ---------------------------------------------------------------- depth: mouse and scroll
  // JS only measures; CSS turns the numbers into 3D (style.css, "depth"). Nothing moves with reduced motion.
  const root = document.documentElement;
  const hero = document.querySelector(".hero");
  const deskSection = document.getElementById("desk");
  const depthEls = [...document.querySelectorAll("[data-depth]")];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  function stars(el, count, size, colour) { // pixel stars as one box-shadow list, tall enough for its scroll speed
    const d = parseFloat(el.style.getPropertyValue("--d"));
    const w = innerWidth * 1.3, h = innerHeight * 1.1 + (document.documentElement.scrollHeight - innerHeight) * 0.18 * d;
    count = Math.round(count * h / innerHeight);
    el.style.boxShadow = range(count).map(() =>
      `${Math.round(Math.random() * w - w * 0.15)}px ${Math.round(Math.random() * h - h * 0.1)}px 0 ${colour}`).join(",");
    el.style.width = el.style.height = size + "px";
  }
  stars(document.getElementById("starsFar"), 90, 2, "rgba(246,234,216,0.3)");
  stars(document.getElementById("starsMid"), 45, 3, "rgba(246,234,216,0.45)");
  stars(document.getElementById("starsNear"), 16, 4, "rgba(255,224,102,0.6)");
  const moon = document.getElementById("moon"); // a pixel moon, drawn like the icons
  const moonRows = range(15).map((y) => range(15).map((x) => ((x - 7) ** 2 + (y - 7) ** 2 <= 49 && (x - 10) ** 2 + (y - 5) ** 2 > 30 ? "#" : ".")).join(""));
  moon.innerHTML = pixelSvg(moonRows);

  let queued = false;
  function measure() {
    queued = false;
    root.style.setProperty("--hs", clamp(scrollY / hero.offsetHeight, 0, 1).toFixed(3)); // how far past the hero
    root.style.setProperty("--sy", Math.round(scrollY)); // the star layers slide at their own speeds
    for (const el of depthEls) {
      const r = el.getBoundingClientRect();
      const p = clamp((r.top + r.height / 2 - innerHeight / 2) / innerHeight, -1.2, 1.2); // -1 above .. 0 centre .. 1 below
      el.style.setProperty("--p", p.toFixed(3));
      el.style.setProperty("--ap", Math.abs(p).toFixed(3));
      el.style.setProperty("--enter", clamp(p * 1.6, 0, 1).toFixed(3)); // 1 just arriving from below, 0 settled
    }
  }
  const queue = () => { if (!queued) { queued = true; requestAnimationFrame(measure); } };
  if (!reduce) {
    addEventListener("scroll", queue, { passive: true });
    addEventListener("resize", queue);
    measure();
    addEventListener("pointermove", (e) => {
      root.style.setProperty("--mx", (e.clientX / innerWidth - 0.5).toFixed(3));
      root.style.setProperty("--my", (e.clientY / innerHeight - 0.5).toFixed(3));
      const r = deskSection.getBoundingClientRect();
      if (e.clientY > r.top && e.clientY < r.bottom) { // the desk turns toward the cursor
        const sr = scene.getBoundingClientRect();
        scene.style.setProperty("--tilt-x", ((e.clientX - (sr.left + sr.width / 2)) / innerWidth * 14).toFixed(2) + "deg");
        scene.style.setProperty("--tilt-y", (-(e.clientY - (sr.top + sr.height / 2)) / innerHeight * 10).toFixed(2) + "deg");
      }
    });
    deskSection.addEventListener("pointerleave", () => {
      scene.style.setProperty("--tilt-x", "0deg");
      scene.style.setProperty("--tilt-y", "0deg");
    });
  }

  function deskFrame(now) {
    if (now - tapAt < 160 && tapPair) return "desk_" + tapPair[now - tapAt < 60 ? 0 : 1];
    const b = now - blinkAt;
    if (b < 450) return ["desk_0_3", "desk_0_4", "desk_0_5"][Math.floor(b / 150)];
    if (Math.random() < 0.004) blinkAt = now;
    const r = deskCat.getBoundingClientRect();
    const dx = deskMouse[0] - (r.left + r.width / 2);
    const dy = deskMouse[1] - (r.top + r.height * 0.3);
    const col = dx < -80 ? 0 : dx > 80 ? 2 : 1;
    const row = dy < -80 ? 0 : dy > 80 ? 2 : 1;
    if (deskHeld && deskVisible) return `desk_click_look_${row}_${col}`; // paw presses the mouse, head follows
    if (now - deskMovedAt < 600 && deskVisible) return `desk_mouse_look_${row}_${col}`; // paw on the mouse
    if (now - lastKey < 800) return "desk_0_0";
    return `desk_look_${row}_${col}`;
  }

  // the desk cat's frame, plus (for paw-on-mouse frames) its mouse and paw, slid the way your mouse moves
  function paintDesk(name, now) {
    const body = load(name), piece = images[name + "_m"], paw = images[name + "_p"];
    if (!body.complete || !body.naturalWidth || (piece && !piece.complete) || (paw && !paw.complete)) return false;
    const moving = now - deskMovedAt < 150;
    const nudge = (v) => (moving ? Math.round(Math.max(-1, Math.min(1, v / 1.5)) * 3) : 0);
    const ox = piece ? nudge(deskV[0]) : 0, oy = piece ? nudge(deskV[1]) : 0;
    const key = `${name}:${ox}:${oy}`;
    if (key === deskShown) return true;
    const ctx = deskCat.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, deskCat.width, deskCat.height);
    ctx.drawImage(body, 0, 0);
    if (piece) { // the paw alone at the in-between positions (joins it to the arm), then the paw and mouse once
      const steps = ox > 0 || oy > 0 ? Math.max(Math.abs(ox), Math.abs(oy)) : 0; // a gap only opens sliding right/down
      for (let k = 0; k < steps && paw; k++) ctx.drawImage(paw, Math.round((ox * k) / steps), Math.round((oy * k) / steps));
      ctx.drawImage(piece, ox, oy);
    }
    deskShown = key;
    return true;
  }

  // ---------------------------------------------------------------- one loop for both
  let last = performance.now(), deskShown = "";
  function loop(now) {
    const dt = Math.max(0, Math.min(0.1, (now - last) / 1000)); // the first frame can come out slightly negative
    last = now;
    step(dt, now);
    draw();
    const d = deskFrame(now);
    paintDesk(d, now); // drawn at its own size; CSS scales it up, pixel-sharp
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
})();
