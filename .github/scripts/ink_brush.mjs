// Build a standalone SVG with no scripts or external resources. The brush,
// its shadow, cell hits, and the ink reveal all use one 240 Hz timebase.
import { readFileSync } from "node:fs";

const GRID_X0 = 24.8,
  GRID_Y0 = 24,
  PITCH = 15.2;

function planChoreography(cells) {
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const round2 = (v) => +v.toFixed(2);
  const cx = (col) => round2(GRID_X0 + col * PITCH);
  const cy = (row) => round2(GRID_Y0 + row * PITCH);

  const byCol = new Map();
  for (const [col, row, level] of cells) {
    if (!byCol.has(col)) byCol.set(col, new Map());
    byCol.get(col).set(row, level);
  }
  const cols = [...byCol.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([col, rowMap]) => {
      const items = [...rowMap.entries()]
        .sort((a, b) => a[0] - b[0])
        .map(([row, level]) => ({ row, level, y: cy(row) }));
      return { col, x: cx(col), items };
    });

  if (cols.length === 0) {
    return {
      nodes: [
        [0, 320, 74, -0.9],
        [0.4, 342, 92, -0.3],
        [0.65, 355, 102, 0],
        [1.4, 415, 96, 0.52],
        [2.3, 475, 86, 0.36],
        [3.1, 520, 90, 0],
        [3.55, 528, 86, -0.8],
        [4.1, 532, 84, -1],
        [5.6, 532, 84, -1],
      ],
      pushes: [[1.4, 0.72, 0.22]],
      holds: [],
      strips: [[0.65, 3.1]],
      D: 5.6,
      start: 1.4,
      entryIn: 0.36,
      exitStart: 3.35,
      exitEnd: 4.05,
      fadeStart: 4.85,
      tempo: 1,
    };
  }

  // Group columns into calligraphic strokes: sparse columns flow together across
  // open white space, while dense vertical columns lift cleanly between weeks.
  const strokes = [];
  let cur = [];
  for (let i = 0; i < cols.length; i++) {
    const c = cols[i];
    if (!cur.length) {
      cur.push(c);
      continue;
    }
    const prev = cur[cur.length - 1];
    const gap = c.col - prev.col;
    const strokeSpan = c.x - cur[0].x;
    const prevMulti = prev.items.length >= 2;
    const curMulti = c.items.length >= 2;
    const prevExitRow = prev.items[0].row;
    const curEntryRow = c.items[c.items.length - 1].row;

    const canFlow =
      !prevMulti &&
      strokeSpan <= 240 &&
      cur.length < 4 &&
      ((gap >= 3 && gap <= 14) ||
        (gap <= 2 && !curMulti && Math.abs(prevExitRow - curEntryRow) <= 1));

    if (canFlow) {
      cur.push(c);
    } else {
      strokes.push(cur);
      cur = [c];
    }
  }
  if (cur.length) strokes.push(cur);

  const nodes = [];
  const pushes = [];
  const holds = [];
  const strips = [];
  let t = 0;

  const pushNode = (dt, x, y, p) => {
    t += Math.max(0.03, dt);
    nodes.push([t, round2(x), round2(y), +p.toFixed(3)]);
    return t;
  };

  for (let sIdx = 0; sIdx < strokes.length; sIdx++) {
    const stroke = strokes[sIdx];
    const firstCol = stroke[0];
    const firstEntry = firstCol.items[firstCol.items.length - 1];
    const ex = firstCol.x;
    const ey = firstEntry.y;
    let tTouch = 0;

    if (sIdx === 0) {
      if (firstCol.items.length === 1 && ex >= 54) {
        const yUp = ey < 56 ? 22 : -36;
        const yMid = ey < 56 ? 10 : -15;
        nodes.push([0, round2(clamp(ex - 50, 8, 826)), round2(clamp(ey + yUp, 16, 118)), -0.9]);
        pushNode(0.37, clamp(ex - 31, 10, 826), clamp(ey + yMid, 16, 120), -0.28);
        tTouch = pushNode(0.21, clamp(ex - 22, 12, 826), clamp(ey + (ey < 56 ? 2 : -2), 16, 121), 0);
        pushNode(0.25, clamp(ex - 13, 14, 826), clamp(ey + 1.8, 16, 121), 0.64);
        pushNode(0.22, ex, ey, 0.85);
      } else if (firstCol.items.length >= 2) {
        const tx = clamp(ex - 2.5, 10, 828);
        const ty = Math.min(121, ey + 4);
        nodes.push([0, round2(clamp(ex - 18, 6, 826)), round2(clamp(ey - 18, 16, 118)), -0.9]);
        pushNode(0.36, clamp(ex - 8, 8, 826), clamp(ey - 2, 16, 120), -0.3);
        tTouch = pushNode(0.2, tx, ty, 0);
        pushNode(0.24, ex, ey, 0.88);
      } else {
        const dySign = ey < 56 ? 1 : -1;
        nodes.push([0, round2(Math.max(6, ex - 16)), round2(clamp(ey + dySign * 22, 16, 118)), -0.9]);
        pushNode(0.36, Math.max(8, ex - 9), clamp(ey + dySign * 10, 16, 120), -0.28);
        tTouch = pushNode(0.21, Math.max(10, ex - 4.5), clamp(ey + dySign * 4, 16, 121), 0);
        pushNode(0.24, ex, ey, 0.86);
      }
    } else {
      const [, xPrev, yPrev] = nodes[nodes.length - 1];
      const prevStrokeLastCol = strokes[sIdx - 1][strokes[sIdx - 1].length - 1];
      const dxAir = ex - xPrev;

      if (dxAir >= 55 && firstCol.items.length === 1) {
        const openLeft = ex - prevStrokeLastCol.x;
        const leadX = Math.min(55, Math.max(14, openLeft * 0.3));
        const yOff = ey < 56 ? 16 : -Math.min(28, leadX * 0.55);
        pushNode(
          0.32,
          xPrev + dxAir * 0.35,
          clamp((yPrev + ey) * 0.5 - 6, 18, 112),
          -0.86,
        );
        tTouch = pushNode(0.29, ex - leadX, clamp(ey + yOff, 18, 118), 0);
        pushNode(0.31, ex - leadX * 0.55, clamp(ey + yOff * 0.45, 18, 120), 0.65);
        pushNode(0.42, ex, ey, 0.9);
      } else {
        let tx, ty;
        if (firstCol.items.length >= 2) {
          tx = clamp(ex + 2.5, 10, 828);
          ty = Math.min(121, ey + 4);
        } else {
          tx = clamp(ex - 3.8, 10, 826);
          ty = clamp(ey + (ey < 95 ? 4.2 : -4.2), 16, 121);
        }
        const hopDist = Math.hypot(tx - xPrev, ty - yPrev);
        const hopDt = clamp(0.48 + hopDist * 0.0024, 0.54, 0.86);
        const midX = clamp((xPrev + tx) * 0.5 + Math.min(8, Math.max(3, (ex - xPrev) * 0.22)), 8, 830);
        const midY1 = clamp(yPrev + (ty - yPrev) * 0.34, 16, 118);
        const midY2 = clamp(yPrev + (ty - yPrev) * 0.74, 16, 120);
        pushNode(hopDt * 0.42, midX, midY1, -0.82);
        pushNode(hopDt * 0.3, clamp(tx + 1.5, 8, 830), midY2, -1);
        tTouch = pushNode(hopDt * 0.28, tx, ty, 0);
        pushNode(0.23, ex, ey, 0.88);
      }
    }

    for (let k = 0; k < stroke.length; k++) {
      const c = stroke[k];
      const entryItem = c.items[c.items.length - 1];
      const tEntry = t;
      pushes.push([
        tEntry,
        +(0.96 + 0.02 * entryItem.level).toFixed(3),
        c.items.length >= 2 ? 0.115 : 0.175,
      ]);

      if (c.items.length >= 2) {
        const maxRow = c.items[c.items.length - 1].row;
        const minRow = c.items[0].row;
        const spanRows = maxRow - minRow;
        const canHook =
          k > 0 &&
          c.items.length === 2 &&
          spanRows <= 2 &&
          !byCol.has(c.col + 1) &&
          c.x + 7 <= 828;

        if (canHook) {
          pushNode(0.21, c.x + 6.5, cy(maxRow) - 1.2, 0.66);
          pushNode(0.18, c.x + 6.5, (cy(maxRow) + cy(minRow)) * 0.5 + 1.5, 0.36);
          pushNode(0.24, c.x, cy(minRow), 0.68);
          pushes.push([t, +(0.96 + 0.015 * c.items[0].level).toFixed(3), 0.12]);
        } else {
          const tHoldStart = tEntry;
          for (let r = maxRow - 1; r >= minRow; r--) {
            const frac = (maxRow - r) / spanRows;
            const dtRow = r === maxRow - 1 ? 0.25 : r === minRow ? 0.24 : 0.205;
            const pRow = Math.max(0.22, 0.86 - 0.62 * frac);
            pushNode(dtRow, c.x, cy(r), pRow);
          }
          if (spanRows >= 2) {
            holds.push([tHoldStart, t]);
          } else {
            pushes.push([t, +(0.95 + 0.015 * c.items[0].level).toFixed(3), 0.115]);
          }
        }
      }

      if (k < stroke.length - 1) {
        const nextCol = stroke[k + 1];
        const nextEntry = nextCol.items[nextCol.items.length - 1];
        const xA = c.x;
        const yA = c.items[0].y;
        const xB = nextCol.x;
        const yB = nextEntry.y;
        const gap = nextCol.col - c.col;
        const dx = xB - xA;

        if (gap <= 2) {
          pushNode(0.24 + 0.07 * gap, xB, yB, 0.82);
        } else if (gap <= 8) {
          const dip = (yA + yB) * 0.5 > 70 ? -9 : 9;
          pushNode(0.38, xA + dx * 0.39, clamp(yA + (yB - yA) * 0.35 + dip * 0.45, 22, 118), 0.36);
          pushNode(0.35, xA + dx * 0.72, clamp(yA + (yB - yA) * 0.72 + dip, 22, 118), 0.24);
          pushNode(0.44, xB, yB, nextCol.items.length >= 2 ? 0.72 : 0.86);
        } else {
          const archDir = (yA + yB) * 0.5 > 72 ? -1 : 1;
          const archH = Math.min(46, Math.max(24, dx * 0.24));
          const mY = (u) => clamp(yA + (yB - yA) * u + archDir * archH * Math.sin(Math.PI * u), 22, 116);
          const segDt = clamp(dx / 75, 1.8, 2.75) / 5;
          pushNode(segDt * 0.9, xA + dx * 0.21, mY(0.21), 0.75);
          pushNode(segDt * 1.15, xA + dx * 0.44, mY(0.44), 0.4);
          pushNode(segDt * 0.98, xA + dx * 0.63, mY(0.63), 0.44);
          pushNode(segDt * 0.98, xA + dx * 0.81, mY(0.81), 0.57);
          pushNode(segDt * 0.99, xB, yB, 0.82);
        }
      }
    }

    const lastCol = stroke[stroke.length - 1];
    const topItem = lastCol.items[0];
    const lx = lastCol.x;
    const ly = topItem.y;
    const nextStrokeFirstCol = strokes[sIdx + 1]?.[0];
    const gapToNext = nextStrokeFirstCol ? nextStrokeFirstCol.col - lastCol.col : 999;
    let tLift = t;

    if (nextStrokeFirstCol && gapToNext >= 12 && lx < 680) {
      const tailDx = Math.min(135, (nextStrokeFirstCol.x - lx) * 0.48);
      const tailDir = ly > 60 ? -1 : 1;
      pushNode(0.3, lx + tailDx * 0.08, clamp(ly + tailDir * 14, 24, 114), 0.76);
      pushNode(0.36, lx + tailDx * 0.3, clamp(ly + tailDir * 24, 22, 116), 0.62);
      pushNode(0.52, lx + tailDx * 0.7, clamp(ly + tailDir * 18, 22, 116), 0.23);
      tLift = pushNode(0.45, lx + tailDx, clamp(ly + tailDir * 10, 22, 116), 0);
    } else if (lastCol.items.length >= 2) {
      tLift = pushNode(0.18, clamp(lx + 2, 10, 828), Math.max(15, ly - 6), 0);
    } else {
      tLift = pushNode(0.18, clamp(lx + 3.5, 10, 828), Math.max(15, ly - 4), 0);
    }

    strips.push([tTouch, tLift]);
  }

  const [, xEnd, yEnd] = nodes[nodes.length - 1];
  pushNode(0.38, clamp(xEnd + 4, 12, 826), Math.max(15, yEnd - 2), -0.73);
  const tExitDone = pushNode(0.56, clamp(xEnd + 8, 12, 826), Math.max(15, yEnd - 3), -1);

  const targetMaxPaint = 21.5;
  const tempo = tExitDone > targetMaxPaint ? targetMaxPaint / tExitDone : 1;
  if (tempo < 1) {
    for (const nd of nodes) nd[0] *= tempo;
    for (const ps of pushes) {
      ps[0] *= tempo;
      ps[2] *= tempo;
    }
    for (const hd of holds) {
      hd[0] *= tempo;
      hd[1] *= tempo;
    }
    for (const st of strips) {
      st[0] *= tempo;
      st[1] *= tempo;
    }
  }

  const lastStripEnd = strips[strips.length - 1][1];
  const scaledExitDone = tExitDone * tempo;
  const entryIn = Math.min(0.39, strips[0][0] * 0.72);
  const exitStart = lastStripEnd + 0.22;
  const exitEnd = Math.max(exitStart + 0.55, scaledExitDone);
  const fadeStart = Math.max(lastStripEnd + 1.42, exitEnd + 0.45, 4.2);
  const D = +Math.max(fadeStart + 0.85, 5.2).toFixed(2);
  const lastNode = nodes[nodes.length - 1];
  nodes.push([D, lastNode[1], lastNode[2], -1]);

  const [s0a, s0b] = strips[0];
  const start = +(
    s0b - s0a > 1.2 ? s0a + Math.min(1.33, (s0b - s0a) * 0.35) : s0a + (s0b - s0a) * 0.45
  ).toFixed(2);

  return { nodes, pushes, holds, strips, D, start, entryIn, exitStart, exitEnd, fadeStart, tempo };
}

function penSim(cells) {
  const plan = planChoreography(cells);
  const { D, start, nodes, pushes, holds, strips, entryIn, exitStart, exitEnd, fadeStart, tempo } =
    plan;
  const shift = 87,
    H = 220,
    limit = (x) => Math.max(0, Math.min(1, x)),
    ease = (x) => limit(x) ** 2 * (3 - 2 * limit(x));
  const rampIn = 0.21 * tempo,
    rampOut = 0.18 * tempo;
  const shape = (t) => {
    let m = 0;
    for (const [c, a, w] of pushes) m = Math.max(m, a * Math.exp(-0.5 * ((t - c) / w) ** 2));
    for (const [a, b] of holds) {
      const di = ease((t - a + rampIn) / rampIn) * ease((b + rampOut - t) / rampOut);
      m = Math.max(m, di * (0.989 + 0.011 * Math.cos(((t - a) / tempo) * Math.PI * 9)));
    }
    return m;
  };
  const scene = (t) => {
    let i = 0;
    while (i < nodes.length - 2 && t > nodes[i + 1][0]) i++;
    let a = nodes[i],
      b = nodes[i + 1],
      c = nodes[Math.max(0, i - 1)],
      d = nodes[Math.min(nodes.length - 1, i + 2)],
      dt = b[0] - a[0],
      u = limit((t - a[0]) / dt),
      v = 1 - u;
    function val(k) {
      let m = ((b[k] - c[k]) * dt) / (b[0] - c[0]),
        n = ((d[k] - a[k]) * dt) / (d[0] - a[0]);
      if ((a[k] - c[k]) * (b[k] - a[k]) <= 0) m = 0;
      if ((b[k] - a[k]) * (d[k] - b[k]) <= 0) n = 0;
      return (
        (1 + 2 * u) * v * v * a[k] + u * v * v * m + (1 + 2 * v) * u * u * b[k] - u * u * v * n
      );
    }
    let x = val(1),
      y = val(2) + shift,
      p = val(3),
      contact = limit(p),
      lift = limit(-p);
    let press = limit(Math.max(shape(t), 0.89 * contact));
    if (p <= 0) press = 0;
    else press *= ease(p / 0.122);
    let width = 6 * press ** 0.855;
    return { x, y, p, contact: press, lift, t, width };
  };
  const rad = Math.PI / 180;
  const project = 0.62,
    up = Math.sqrt(1 - project * project),
    fps = 240;
  let vx = 0,
    vy = 0,
    fx = 0,
    fy = 0,
    vp = 0,
    pressure = 0;
  const rows = [];
  for (let i = 0; i <= Math.round(fps * D); i++) {
    const t = i / fps,
      s = scene(t),
      a = scene(t - 0.005),
      b = scene(t + 0.005),
      dx = (b.x - a.x) * 100,
      dy = ((b.y - a.y) * 100) / project,
      vel = Math.hypot(dx, dy);
    const touch = 1 - ease(s.lift / 0.33);
    let drag = touch * (0.24 + 0.74 * Math.pow(s.contact, 0.62)) * (1 - Math.exp(-vel / 21));
    // A wet bundle follows the contact with finite bending stiffness and viscous drag.
    let k = 35 + 11 * (1 - s.contact),
      damping = 1.64 * k;
    vx += (((drag * dx) / (vel || 1) - fx) * k * k - vx * damping) / fps;
    vy += (((drag * dy) / (vel || 1) - fy) * k * k - vy * damping) / fps;
    fx += vx / fps;
    fy += vy / fps;
    vp += ((s.contact - pressure) * 5300 - 125 * vp) / fps;
    pressure = limit(pressure + vp / fps);
    const r = ease((s.x - 574) / 211);
    const ax =
      0.34 + 0.049 * Math.sin(t * 1.73) - 0.077 * Math.sin(t * 0.66) - r * 0.49 + 0.031 * fx;
    const ay = -0.138 + 0.054 * Math.cos(t * 1.3) + 0.026 * fy + r * 0.34 + 0.036 * s.lift;
    const az = Math.sqrt(1 - ax * ax - ay * ay),
      uy = up * az - project * ay;
    const scale = Math.hypot(ax, uy),
      ang = Math.atan2(ax, uy),
      co = Math.cos(ang),
      si = Math.sin(ang);
    const rootZ = 13.5 * s.lift;
    let X = 0,
      Y = 0,
      Z = 0;
    // Integrate the tangent of an inextensible, tapered tuft from tip to socket.
    const N = 50,
      path = [[0, 0, 0]],
      ds = (20.35 - 2.85 * pressure ** 2) / N,
      def = Math.min(1, Math.hypot(fx, fy)),
      apply = limit(def * 1.62);
    for (let j = 1; j <= N; j++) {
      let u = (j - 0.5) / N;
      let b = (1 - ease(Math.pow(u / (0.29 + 0.58 * pressure), 0.79))) * apply;
      let h = (1 - b) ** 1.7;
      let tx = (1 - b) * ax + (b * fx) / (def || 1),
        ty = (1 - b) * ay + (b * fy) / (def || 1),
        tz = az * h + (0.065 + 0.92 * Math.max(0, fy)) * b;
      let n = Math.hypot(tx, ty, tz) || 1;
      X += (ds * tx) / n;
      Y += (ds * ty) / n;
      Z += (ds * tz) / n;
      const v = Y * project - Z * up;
      path.push([co * X + si * v, -si * X + co * v, Z]);
    }
    const [hx, hy] = path[N];
    const y = s.y - rootZ * up,
      x = s.x;
    const reach = 98;
    const end = [x + X + reach * ax, y + Y * project - Z * up - reach * uy];
    const shadow = (z, x, y) => [x + z * 0.41, project * y + z * 0.13];
    const [shX, shY] = shadow(Z + rootZ, X, Y),
      [shTopX, shTopY] = shadow(Z + rootZ + reach * az, X + reach * ax, Y + reach * ay);
    rows.push({
      ...s,
      x,
      y,
      base: s.y,
      ang: ang / rad,
      scale,
      hx,
      hy,
      rootZ,
      pressure,
      vel,
      fx,
      fy,
      path,
      end,
      shX,
      shY,
      shTopX,
      shTopY,
    });
  }
  const at = (t) => rows[Math.max(0, Math.min(rows.length - 1, Math.round(t * fps)))];
  return { D, H, start, at, rows, scene, nodes, shift, strips, entryIn, exitStart, exitEnd, fadeStart, tempo };
}

function geometry(p) {
  const { hx, hy, path, pressure, ang } = p;
  let c = Math.cos((ang * Math.PI) / 180),
    s = Math.sin((ang * Math.PI) / 180);
  const x = p.x + hx * c - hy * s,
    y = p.y + hx * s + hy * c;
  const num = (v) => +v.toFixed(2),
    coord = (pt) => num(pt[0]) + " " + num(pt[1]);
  const side = (j, w) => {
    const u = j / 50,
      a = path[Math.max(0, j - 2)],
      b = path[Math.min(50, j + 2)];
    let dx = b[0] - a[0],
      dy = b[1] - a[1];
    const l = Math.hypot(dx, dy) || 1;
    const width =
      pressure * 0.5 * Math.exp(-((u - 0.145) ** 2) / 0.023) * Math.min(1, 14 * u) +
      2.78 *
        (Math.pow(u, 1.3) * (1 + 0.36 * Math.sin(Math.PI * u) ** 1.7) +
          0.19 * pressure * Math.sin(u * Math.PI) ** 2);
    const W = p.width,
      load = (W / 6) ** 0.86;
    const spread = Math.min(1, W * 0.36);
    const cross = Math.max(0, 1 - u) ** 1.1;
    const fan = (0.953 + 0.105 * Math.sin(Math.min(1, u / 0.51) * Math.PI)) * W * cross;
    const radius = width * (1 - 0.76 * load * cross) + fan;
    const beta = Math.max(0, 1 - 2 * u) ** 2 * spread;
    const norm = 0.19 + 0.74 * load;
    const ux = (-(1 - norm) * dy) / l + norm,
      uy = ((1 - norm) * dx) / l;
    const g = Math.hypot(ux, uy) || 1;
    return [
      path[j][0] * (1 - 0.69 * beta) - hx + (w * radius * ux) / g,
      path[j][1] * (1 - 0.45 * beta) -
        hy +
        (w * radius * uy) / g +
        beta * W * (0.21 - 0.34 * w * w),
    ];
  };
  const arc = (start, end, w) => {
    const a = side(start, w),
      b = side(end, w),
      n = end - start;
    const dot = (k) => side(Math.round(start + (n * k) / 3), w);
    const p1 = dot(1),
      p2 = dot(2);
    const C = a.map((v, i) => (18 * p1[i] - 9 * p2[i] - 5 * v + 2 * b[i]) / 6),
      E = a.map((v, i) => (18 * p2[i] - 9 * p1[i] - 5 * b[i] + 2 * v) / 6);
    return `C${coord(C)} ${coord(E)} ${coord(b)}`;
  };
  const contour = (w1, w2) =>
    `M${coord(side(50, w1))}${arc(50, 17, w1)}${arc(17, 0, w1)}Q${coord(side(0, (w1 + w2) / 2))} ${coord(side(0, w2))}${arc(0, 17, w2)}${arc(17, 50, w2)}Z`;
  const filament = (w, j = 2) => `M${coord(side(50, w))}${arc(50, 17, w)}${arc(17, j, w)}`;
  return { x, y, e: side(0, 0), m: side(15, 0), side, arc, coord, contour, filament };
}

// Compress sampled motion into keyframes within a subpixel error budget.
function mesh(sim, geo) {
  const points = sim.rows.map((p, i) => {
    let g = geo(p);
    return [
      p.t,
      g.x,
      g.y,
      p.ang * 1.42,
      p.scale * 96,
      ...g.e.map((v) => v * 2),
      ...g.m.map((v) => v * 1.65),
      p.shTopX / 3,
      p.shTopY / 3,
      p.rootZ,
      p.width * 1.1,
    ];
  });
  function split(a, b, store, k, acc, maxdt) {
    let score = 0,
      at = 0,
      A = points[a],
      B = points[b];
    for (let i = a + 1; i < b; i++) {
      const w = (i - a) / (b - a),
        sample = points[i];
      let err = 0;
      for (const n of k) err = Math.max(err, Math.abs(sample[n] - (A[n] * (1 - w) + B[n] * w)));
      if (err > score) {
        score = err;
        at = i;
      }
    }
    if (score < acc && b - a > maxdt * 240) at = Math.floor((a + b) / 2);
    if (score > acc || b - a > maxdt * 240) {
      split(a, at, store, k, acc, maxdt);
      split(at, b, store, k, acc, maxdt);
    } else store.push(b);
  }
  const pick = (idx, acc, maxdt) => {
    let seq = [0];
    split(0, points.length - 1, seq, idx, acc, maxdt);
    return seq.map((i) => sim.rows[i]);
  };
  const densityScale = sim.D > 20 ? Math.min(2.2, (sim.D / 19) ** 1.35) : 1;
  return {
    poses: pick([1, 2, 3, 4, 5, 6, 7, 8, 11, 12], 0.095 * densityScale, 0.13 * densityScale),
    furs: pick([5, 6, 7, 8, 12], 0.14 * densityScale, 0.22 * densityScale),
    shades: pick([1, 2, 9, 10, 11], 0.28 * densityScale, 0.15 * densityScale),
    knots: pick([3, 4], 0.24 * densityScale, 0.18 * densityScale),
  };
}

function drawWood() {
  let r = 2246;
  const rand = () => (r = (Math.imul(r, 1664525) + 1013904223) >>> 0) / 4294967296,
    n = (x) => +x.toFixed(2);
  const grad = (id, colors, field = 'x2="1" y2="0"') =>
    `<linearGradient id="${id}" ${field}>${colors
      .split(" ")
      .map((s) => {
        const [l, c, a] = s.split(":");
        return `<stop offset="${l}%" stop-color="#${c}"${a ? ' stop-opacity="' + a + '"' : ""}/>`;
      })
      .join("")}</linearGradient>`;
  const tube = (a, b, x, y, c, l = 0.52) =>
    `<path fill="url(#${c})" d="M-${x} ${-a}Q0 ${n(-a + l * 2)} ${x} ${-a}L${y} ${-b}Q0 ${n(-b + l * 2)} -${y} ${-b}Z"/>`;
  const ring = (y, h, w, c) => tube(y, y + h, w, w, c);
  let grain = "",
    knots = "";
  for (let i = 0; i < 108; i++) {
    const x = rand() * 5 - 2.5,
      y = rand() * 61 + 13,
      z = Math.min(rand() * 28 + 1, 78 - y),
      w = 0.03 + rand() * 0.24;
    grain += `<path d="M${n(x)} ${-n(y)}q${n(w)} ${-n(z * 0.32)} ${n((rand() - 0.5) * 0.25)} ${-n(z)}Z" opacity="${n(rand() * 0.44 + 0.04)}" fill="#${rand() > 0.6 ? "efaf6c" : "170a08"}"/>`;
  }
  for (let i = 0; i < 10; i++)
    knots += `<path d="M-1 ${n(-89 - i * 0.21)}q.9 .4 2 -.12" fill="none" stroke="${i % 2 ? "#642012" : "#f89d72"}" stroke-width=".12"/>`;
  return `${grad("pear", "0:1c110e 5:37231b 13:6c3926 21:8a4c2d 33:a16037 39:854122 50:75331b 65:512317 81:331914 93:170e0d 100:492820")}
${grad("horn", "0:161415 6:433d34 12:191716 24:4c4239 33:635a4d 42:36302b 49:282321 78:100d0c 93:211d19 99:39312b")}
${grad("brass", "0:523518 8:bd8b50 20:fee6b6 27:fff9d8 36:f4d298 45:b78345 65:805329 79:543318 91:ae7943 100:443119")}
${grad("whisk", "0:74614a 13:ceb38d 27:f6eaca 51:e6d5ae 75:c8ac84 97:77634f")}
${grad("silk", "0:63200e 25:c14529 41:e8885a 67:ad341d 90:722212 100:431409")}
${grad("gloss", "0:fff7d8:0 14:fff7d8:.04 21:fff7d8:.28 25:ffe9b4:.09 29:ffe9b4:.04 39:fffdf5:.34 42:ffeae1:.07 58:ffc265:0 100:fce5d6:0")}
<clipPath id="woodZone"><path d="M-2.78 -9h5.56l-.52 -68h-4.52Z"/></clipPath>
<g id="rod">
<g transform="translate(0 -88)">
<g class="tie">
<path d="M.1 -.4C-.7 -4.2 -3 -9.9 -.7 -10.5C2 -11 1.2 -6.8 .33 -1.2" stroke="#652212" fill="none" stroke-width=".92"/>
<path d="M-.08 -.4C-.88 -4.2 -3.12 -10 -.8 -10.55C1.8 -11 1 -6.8 .18 -1.2" stroke="#bc4223" fill="none" stroke-width=".58"/>
<path d="M-.24 -1.5Q-3.7 -11.2 -.56 -10.65" stroke="#f69571" fill="none" stroke-width=".19"/>
</g></g>
${ring(87.9, 3, 1.07, "silk")}${knots}
<ellipse cy="-87.4" rx="2.56" ry="1.68" fill="url(#horn)"/>
${tube(8, 77, 2.83, 2.27, "pear")}<g clip-path="url(#woodZone)">${grain}</g>
${tube(8, 77, 2.83, 2.27, "gloss")}
${ring(70.6, 0.31, 2.46, "brass")}${ring(72, 0.16, 2.48, "brass")}
${tube(73, 87.6, 2.57, 2.56, "horn")}${ring(73.2, 1.11, 2.63, "brass")}${ring(74.8, 0.32, 2.65, "brass")}
${ring(85, 0.41, 2.67, "brass")}${ring(86.1, 0.28, 2.65, "brass")}
<path d="M-1.51 -74.9L-1.12 -75.2L-1.44 -86.2Z" fill="#fae7cd" opacity=".46"/>
<path d="M-3.29 -.17C-3.72 -2.1 -3.31 -3.1 -3.24 -5.2L-3.02 -12.2Q0 -11.6 3.02 -12.2L3.24 -5.2C3.42 -3.18 3.6 -1.75 3.29 -.17Q0 .96 -3.29 -.17" fill="url(#horn)"/>
${ring(11.95, 0.42, 3.04, "brass")}${ring(13.25, 0.2, 2.96, "brass")}
${ring(2.1, 0.44, 3.52, "brass")}${ring(2.85, 0.15, 3.49, "brass")}
${ring(1.62, 0.35, 3.52, "horn")}
<path d="M-2.05 -1.44L-1.98 -10.86L-1.69 -10.38L-1.7 -3.15Z" fill="#fff9e3" opacity=".28"/>
<path d="M-2.88 -.54Q-3.29 .25 -2.81 1.51Q0 2.51 2.79 1.47Q3.21 .42 2.89 -.54Z" fill="url(#whisk)"/>
<path d="M-3.32 -.9Q0 .19 3.34 -.9L3.34 -.14Q0 1.15 -3.32 -.14Z" fill="url(#horn)"/>
<path d="M-3.32 -.14Q0 1.15 3.32 -.14" fill="none" stroke="#1a110f" stroke-width=".16"/>
</g>`;
}

function body(sim, geo, mesh, wood) {
  const { D, at, start } = sim,
    { poses, furs, shades, knots } = mesh,
    g0 = geo(at(start)),
    prec = (v) => +v.toFixed(2),
    q = (v) => +v.toFixed(3),
    pc = (p) => +((p.t * 100) / D).toFixed(4);
  let seed = 83416;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  let css = "";
  const motion = (k, ps, fn) => {
    css += `@keyframes ${k}{${ps.map((p) => `${pc(p)}%{transform:${fn(p, geo(p))}}`).join("")}}\n.${k}{transform:${fn(at(start), g0)};animation-name:${k}}\n`;
  };
  motion(
    "carriage",
    poses,
    (p, g) =>
      "translate(" +
      prec(g.x - p.x) +
      "px," +
      prec(g.y - p.base) +
      "px) rotate(" +
      prec(p.ang) +
      "deg)",
  );
  motion("staff", knots, (p) => `scaleY(${q(p.scale)})`);
  motion(
    "tie",
    knots,
    (p) =>
      `rotate(${prec(1.8 * Math.sin(p.t * 3) + 2.15 * Math.sin(p.t * 6.4) - 5 * p.fx + 6 * p.lift)}deg)`,
  );
  motion("dust", poses, (p) => `translate(${prec(p.x)}px,${prec(p.base)}px)`);
  motion("pole", shades, (p) => {
    const dx = p.shTopX - p.shX,
      dy = p.shTopY - p.shY;
    let a = (Math.atan2(dy, dx) * 180) / Math.PI;
    return `translate(${prec(p.shX)}px,${prec(p.shY)}px) rotate(${prec(a)}deg) scaleX(${q(Math.hypot(dx, dy) / 100)})`;
  });
  motion("dot", furs, (p) => "rotate(" + prec(p.ang) + "deg) scale(" + q(p.width) + ")");
  motion(
    "haze",
    shades,
    (p) =>
      `translate(${prec(p.rootZ * 0.41)}px,${prec(p.rootZ * 0.13)}px) rotate(${prec((Math.atan2(p.shY - p.rootZ * 0.13, p.shX - p.rootZ * 0.41) * 180) / Math.PI)}deg) scaleX(${q(Math.hypot(p.shX - p.rootZ * 0.41, p.shY - p.rootZ * 0.13) / 20)})`,
  );
  const pIn = +((sim.entryIn * 100) / D).toFixed(4);
  const pOut0 = +((sim.exitStart * 100) / D).toFixed(4);
  const pOut1 = +((sim.exitEnd * 100) / D).toFixed(4);
  css += `@keyframes contact{${shades.map((p) => `${pc(p)}%{opacity:${prec((0.63 + 0.35 * p.pressure) * (1 - p.lift) ** 1.65)}}`).join("")}}.contact{animation-name:contact}
@keyframes entry{0%,${pOut1}%,100%{opacity:0}${pIn}%,${pOut0}%{opacity:1}}.entry{animation-name:entry}
`;
  let index = 0;
  const path = (style, ps, fn) => {
    const cls = "hb" + index++;
    css +=
      "@keyframes " +
      cls +
      "{" +
      ps.map((p) => pc(p) + '%{d:path("' + fn(p, geo(p)) + '")}').join("") +
      "}\n";
    return (
      '<path class="wetfur" style="animation-name:' +
      cls +
      '" ' +
      style +
      ' d="' +
      fn(at(start), g0) +
      '"/>'
    );
  };
  let fur = `${path('fill="url(#ink)"', furs, (p, g) => g.contour(-1, 1))}\n`;
  let threads = "";
  for (let i = 0; i < 59; i++) {
    const x = rand() * 5.25 - 2.625,
      y = 2.5 + rand() * 5,
      start = 1.15 + rand() * 0.8,
      k = rand() * 0.2 - 0.1;
    threads += `<path fill="#${rand() > 0.58 ? "f7deb2" : "100a08"}" opacity="${prec(0.17 + 0.5 * rand())}" d="M${prec(x)} ${prec(start)}Q${prec(x * 0.9 + k)} ${prec(y * 0.63)} ${prec(x * 0.76 + k * 0.6)} ${prec(y)}L${prec(x - 0.125 * rand())} ${prec(start)}Z"/>`;
  }
  const reduced = furs.filter((_, i) => !(i % 2) || i === furs.length - 1);
  fur += `<g>${threads}</g>`;
  fur += path('fill="url(#glint)" opacity=".78"', reduced, (p, g) => g.contour(-0.7, -0.4));
  fur += path(
    'fill="none" stroke="url(#hairs)" stroke-width=".068" stroke-linecap="round"',
    furs,
    (p, g) => g.filament(-0.73, 2) + g.filament(0.51, 3),
  );
  fur += path(
    'fill="none" stroke="url(#hairs)" stroke-width=".055" opacity=".78" stroke-linecap="round"',
    reduced,
    (p, g) => g.filament(-0.36, 1) + g.filament(0.33, 7) + g.filament(0.79, 5),
  );
  fur += path(
    'fill="none" stroke="#211915" stroke-width=".064" opacity=".68"',
    reduced,
    (p, g) => g.filament(-1.04, 6) + g.filament(1.013, 2),
  );
  let defs = `${wood}
<linearGradient id="ink" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="11"><stop stop-color="#ab8054"/><stop offset=".12" stop-color="#876340"/><stop offset=".24" stop-color="#39271a"/><stop offset=".4" stop-color="#231c16"/><stop offset=".73" stop-color="#181611"/><stop offset="1" stop-color="#100f0c"/></linearGradient>
<linearGradient id="glint" gradientUnits="userSpaceOnUse" x1="-.25" y1="0" x2="0" y2="18"><stop stop-color="#e2ba7d" stop-opacity="0"/><stop offset=".15" stop-color="#9c8b69" stop-opacity=".31"/><stop offset=".43" stop-color="#aaaca9" stop-opacity=".36"/><stop offset=".72" stop-color="#6e7276" stop-opacity=".12"/><stop offset="1" stop-color="#626971" stop-opacity="0"/></linearGradient>
<linearGradient id="hairs" gradientUnits="userSpaceOnUse" x1="1" y1="1" x2="0" y2="15"><stop stop-color="#ece3c5" stop-opacity=".53"/><stop offset=".15" stop-color="#f7ddbc" stop-opacity=".19"/><stop offset=".47" stop-color="#fffff6" stop-opacity=".83"/><stop offset=".73" stop-color="#ede8dd" stop-opacity=".46"/><stop offset="1" stop-color="#dcdbd8" stop-opacity="0"/></linearGradient>
<filter id="distant" x="-90%" y="-450%" width="300%" height="1000%"><feGaussianBlur stdDeviation="3.6"/></filter>
<filter id="edge" x="-110%" y="-350%" width="330%" height="800%"><feGaussianBlur stdDeviation="1.44"/></filter>
<radialGradient id="dab" cx="48%" cy="44%" r="54%"><stop stop-color="#151711" stop-opacity=".96"/><stop offset=".64" stop-color="#1a1e18" stop-opacity=".86"/><stop offset=".89" stop-color="#21251d" stop-opacity=".51"/><stop offset="1" stop-color="#353829" stop-opacity="0"/></radialGradient>
<radialGradient id="pool"><stop stop-color="#19180f" stop-opacity=".68"/><stop offset=".53" stop-color="#342c1f" stop-opacity=".16"/><stop offset="1" stop-color="#4f4535" stop-opacity="0"/></radialGradient>
<linearGradient id="feather"><stop stop-color="#251f1b" stop-opacity=".18"/><stop offset="1" stop-color="#62594b" stop-opacity=".04"/></linearGradient>
`;
  const shadow = `<g><g class="dot"><ellipse rx="1.045" ry=".733" fill="url(#dab)"/></g>
<g class="pole"><path d="M-3 -3.3L93 -3.8 96 3.8-3 3.3Z" fill="url(#feather)" filter="url(#distant)"/></g>
<g class="haze"><path d="M0 0Q8 -3.2 21 -2.8L22 3Q5 2.4 0 0" filter="url(#edge)" opacity=".12" fill="#211902"/></g>
<g class="contact"><ellipse cx="1.8" cy=".35" rx="6.2" ry="1.86" fill="url(#pool)"/><ellipse rx="2.45" ry=".97" fill="url(#pool)"/></g>
</g>`;
  const stick = `<g class="staff"><use href="#rod"/></g>`;
  const live = `<g class="entry"><g class="dust">${shadow}<g class="carriage">${fur}${stick}</g></g></g>`;
  return { defs, css, live };
}

function paper(sim, { cells, levels, dark }) {
  const { scene, rows, D, shift, strips, fadeStart, tempo } = sim;
  const num = (t) => +t.toFixed(2),
    f = (p) => +p.toFixed(4),
    mix = (a, b, u) => a + (b - a) * u;
  let css = "",
    display = "",
    defs = "",
    ink = "",
    seed = 81;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const square = `<rect id="sq" width="12" height="12" rx="2.7"/><g id="week" fill="${dark ? levels[0] : "#f0ede6"}" stroke="${dark ? "#2e3934" : "#e5e1d7"}" stroke-width=".55">${Array.from({ length: 7 }, (_, i) => `<use href="#sq" y="${num(i * 15.2)}"/>`).join("")}</g>`;
  const grid = `<g transform="translate(18.8 ${18 + shift})">${Array.from({ length: 53 }, (_, i) => `<use href="#week" x="${num(i * 15.2)}"/>`).join("")}</g>`;
  // Every active contribution square is visited by the dynamic brush choreography
  // and reveals only when the wet tip actually reaches its center.
  const wet = rows.filter((p) => p.contact > 0.05);
  const bloom = Math.min(0.183, Math.max(0.06, 0.183 * tempo));
  const fadePct = f((fadeStart * 100) / D);
  for (const [idx, [col, row, level]] of cells.entries()) {
    const px = num(GRID_X0 + col * PITCH),
      py = num(GRID_Y0 + shift + row * PITCH),
      color = levels[level];
    let distance = 6,
      t = null;
    for (const p of wet) {
      const d = Math.hypot(p.x - px, p.base - py);
      if (d < distance) {
        distance = d;
        t = p.t;
      }
    }
    if (t === null) {
      throw new Error(`Brush choreography missed active cell (${col}, ${row})`);
    }
    const t0 = Math.max(0.002, t);
    const t1 = Math.min(fadeStart - 0.05, t0 + bloom);
    css += `@keyframes m${idx}{0%,${f((t0 * 100) / D)}%{opacity:0;transform:scale(.12)}${f((t1 * 100) / D)}%,${fadePct}%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(1)}}\n`;
    display += `<g transform="translate(${num(px)} ${py})"><circle r="1" fill="${dark ? "#799186" : "#a5a79e"}"/><g class="at" style="animation-name:m${idx}"><use href="#sq" fill="${color}" x="-6" y="-6"/></g></g>\n`;
  }

  for (let j = 0; j < strips.length; j++) {
    const [a, b] = strips[j],
      len = Math.ceil((b - a) * 44),
      arr = [];
    let length = 0;
    for (let i = 0; i <= len; i++) {
      const t = mix(a, b, i / len),
        s = scene(t),
        before = scene(t - 0.005),
        after = scene(t + 0.005);
      let dx = after.x - before.x,
        dy = after.y - before.y,
        d = Math.hypot(dx, dy) || 1;
      if (i) length += Math.hypot(s.x - arr.at(-1).x, s.y - arr.at(-1).y);
      arr.push({ x: s.x, y: s.y, t, nx: -dy / d, ny: dx / d, w: s.width, l: length });
    }
    const coord = (p, r = 0) => num(p.x + p.nx * r * p.w) + " " + num(p.y + p.ny * r * p.w);
    const minX = Math.floor(Math.min(...arr.map((p) => p.x)) - 19),
      maxX = Math.ceil(Math.max(...arr.map((p) => p.x)) + 19);
    const minY = Math.floor(Math.min(...arr.map((p) => p.y)) - 19),
      maxY = Math.ceil(Math.max(...arr.map((p) => p.y)) + 19);
    defs +=
      '<filter id="diffusion' +
      j +
      '" filterUnits="userSpaceOnUse" x="' +
      minX +
      '" y="' +
      minY +
      '" width="' +
      (maxX - minX) +
      '" height="' +
      (maxY - minY) +
      '" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="2.75"/></filter>';
    const trace = "M" + arr.map((p) => coord(p)).join(" ");
    const pct = (t) => +((100 * t) / D).toFixed(4);
    const edge = (p, r, rough) =>
      coord(p, r + (rand() - 0.5) * rough + Math.sin(p.l * 0.63 + j) * rough * 0.26);
    const band = (lo, hi, rough) =>
      "M" +
      arr.map((p) => edge(p, lo, rough)).join(" ") +
      " " +
      arr
        .slice()
        .reverse()
        .map((p) => edge(p, hi, rough))
        .join(" ") +
      "Z";
    let smoothCorners = "";
    for (let i = 1; i < arr.length - 1; i++) {
      const u = arr[i - 1],
        v = arr[i + 1],
        p = arr[i];
      if (u.nx * v.nx + u.ny * v.ny < 0.95 && p.w > 0.6)
        smoothCorners +=
          '<circle cx="' + num(p.x) + '" cy="' + num(p.y) + '" r="' + num(p.w * 0.978) + '"/>';
    }
    const outline = band(-0.967, 0.965, 0.058);
    let whisk = "";
    for (const k of [-1.04, -0.994, 0.994, 1.047]) {
      const r = Math.sign(k);
      for (let i = 0; i < len; i += 5) {
        let pick = arr.slice(i, Math.min(i + 6, len + 1));
        if (pick.length < 2 || rand() < (Math.abs(k) > 1 ? 0.26 : 0.08)) continue;
        whisk +=
          "M" +
          pick.map((p) => edge(p, k, 0.07)).join(" ") +
          " " +
          pick
            .slice()
            .reverse()
            .map((p) => edge(p, k - r * 0.024, 0.025))
            .join(" ") +
          "Z";
      }
    }
    defs +=
      '<clipPath id="stroke' +
      j +
      '" clipPathUnits="userSpaceOnUse"><path d="' +
      outline +
      '"/>' +
      smoothCorners +
      '<path d="' +
      whisk +
      '"/></clipPath>\n';
    const dryDur = Math.min(1.34, Math.max(0.6, D - b - 0.1));
    const startTime = pct(a),
      stopTime = pct(b + dryDur);
    const timeline = [
      { t: 0, l: 0 },
      ...arr,
      { t: b + dryDur, l: length + 115 },
      { t: D, l: length + 115 },
    ];
    css +=
      "@keyframes reach" +
      j +
      "{" +
      timeline.map((pt) => pct(pt.t) + "%{stroke-dashoffset:" + -num(pt.l) + "px}").join("") +
      "}\n";
    css +=
      "@keyframes dry" +
      j +
      "{0%," +
      startTime +
      "%{opacity:0}" +
      pct(Math.min(b, a + 0.062 * tempo)) +
      "%," +
      pct(b) +
      "%{opacity:1}" +
      pct(b + dryDur * 0.48) +
      "%{opacity:.56}" +
      stopTime +
      "%,100%{opacity:0}}\n";
    ink +=
      '<g class="wetpass" style="animation-name:dry' +
      j +
      '" clip-path="url(#stroke' +
      j +
      ')" fill="none" stroke="' +
      (dark ? "#d5dbd1" : "#1d2421") +
      '" stroke-linecap="butt"><g filter="url(#diffusion' +
      j +
      ')">\n';
    const period = Math.max(1024, Math.ceil(length + 140));
    let dashes = "";
    for (let k = 0; k < 14; k++) {
      let trail = 7 + 7 * k;
      dashes +=
        '<path class="trace" style="animation-name:reach' +
        j +
        '" d="' +
        trace +
        '" stroke-dasharray="0 ' +
        (period - trail) +
        " " +
        trail +
        ' 0" stroke-width="' +
        num(23 - k * 0.117) +
        '" opacity="' +
        num(0.344 * Math.exp(-k * 0.197) + 0.021) +
        '"/>\n';
    }
    ink += dashes + "</g></g>\n";
  }
  return { defs: defs + square, grid, css, ink, hits: display };
}

function assemble(input) {
  const sim = penSim(input.cells),
    art = body(sim, geometry, mesh(sim, geometry), drawWood());
  const page = paper(sim, input);
  const m =
    ".wetpass,.wetfur,.trace,.dot,.entry,.carriage,.staff,.dust,.pole,.haze,.contact,.at,.tie";
  return `<svg xmlns="http://www.w3.org/2000/svg" width="840" height="${sim.H}" viewBox="0 0 840 ${sim.H}" role="img" aria-label="林间听雨 · 铺毫运笔，贡献格随笔锋显色">
<title>林间听雨 · 铺毫</title>
<defs>
${art.defs}
${page.defs}
<style>
${m}{animation-duration:${sim.D}s;animation-delay:-${sim.start}s;animation-iteration-count:infinite;animation-timing-function:linear;transform-origin:0 0}
.wetpass{opacity:0}
${input.dark ? ".carriage{filter:drop-shadow(0 0 .65px #e9dfcc)}" : ""}
${art.css}
${page.css}
@media(prefers-reduced-motion:reduce){${m}{animation:none!important}.live{display:none}.at{opacity:1}}
</style>
</defs>
${page.grid}
${page.hits}
<g class="live">${page.ink}</g>
<g class="live">${art.live}</g>
</svg>`;
}

process.stdout.write(assemble(JSON.parse(readFileSync(0, "utf8"))));
