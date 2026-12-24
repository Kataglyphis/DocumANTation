// What the flight shows at a second: the camera, which districts are lit, and what moves in the streets.

export const clamp = value => Math.min(1, Math.max(0, value));
export const mix = (a, b, share) => a + (b - a) * share;
export const ease = value => (share => share * share * (3 - 2 * share))(clamp(value));
export const rgb = color => [1, 3, 5].map(at => parseInt(color.slice(at, at + 2), 16));

// The same number for the same place every time, or the film would flicker.
const chance = (thing, what) => {
  const value = Math.sin(thing * 91.7 + what * 37.3) * 43758.5;
  return value - Math.floor(value);
};
const PULSES = 46, ANTS = 12, FADE = .7;

export function cameraOf(keys) {
  const numbers = Object.keys(keys[0]).filter(name => name !== 'at' && name !== 'travel');
  return time => {
    const camera = Object.fromEntries(numbers.map(name => [name, keys[0][name]]));
    let arrived = keys[0].at;
    for (const key of keys.slice(1)) {
      const share = ease((time - (key.at - key.travel)) / key.travel);
      if (share <= 0) break;
      for (const name of numbers) camera[name] = mix(camera[name], key[name], share);
      arrived = key.at;
    }
    // A camera that rests looks like a stopped film.
    camera.dist *= 1 - .012 * Math.min(6, Math.max(0, time - arrived));
    camera.yaw += .012 * Math.sin(time * .55);
    camera.elev += .008 * Math.sin(time * .41 + 1);
    camera.roll = .006 * Math.sin(time * .33);
    return camera;
  };
}

function lamp(pen, x, y, radius, color, alpha) {
  const light = pen.createRadialGradient(x, y, 0, x, y, radius);
  light.addColorStop(0, `rgba(${color},${alpha})`);
  light.addColorStop(.35, `rgba(${color},${alpha * .32})`);
  light.addColorStop(1, `rgba(${color},0)`);
  pen.fillStyle = light;
  pen.fillRect(x - radius, y - radius, 2 * radius, 2 * radius);
}

// A bright head with a tail on one wire of a street.
function pulse(pen, street, number, time, color) {
  const [x, y, wide, high] = street, flat = wide > high, span = (flat ? wide : high) + 20;
  const speed = (chance(number, 2) < .5 ? -1 : 1) * (16 + 34 * chance(number, 3));
  const along = (((chance(number, 4) * 300 + speed * time) % span) + span) % span - 10;
  const tail = along - Math.sign(speed) * (3 + 7 * chance(number, 5));
  const wire = (flat ? y + high / 2 : x + wide / 2) - .8 + .42 * Math.floor(chance(number, 1) * 4);
  const point = place => (flat ? [x + place, wire] : [wire, y + place]);
  const alpha = .75 * (.35 + .65 * chance(number, 6)), line = pen.createLinearGradient(...point(tail), ...point(along));
  line.addColorStop(0, `rgba(${color},0)`);
  line.addColorStop(1, `rgba(${color},${alpha})`);
  pen.strokeStyle = line;
  pen.lineWidth = .24;
  pen.beginPath();
  pen.moveTo(...point(tail));
  pen.lineTo(...point(along));
  pen.stroke();
  lamp(pen, ...point(along), 1.3, color, alpha * .8);
}

function antLegs(pen, step) {
  for (const side of [-1, 1])
    for (let leg = 0; leg < 3; leg++) {
      // Three legs stand while the other three walk.
      const swing = Math.sin(step + (leg % 2 ? Math.PI : 0) + (side > 0 ? Math.PI : 0));
      const hip = .9 - leg * .8, foot = 2.9 - leg * 2.9 + swing * 1.05;
      pen.beginPath();
      pen.moveTo(hip, side * .5);
      pen.lineTo((hip + foot) / 2 + .2, side * 2.1);
      pen.lineTo(foot, side * 3.5);
      pen.stroke();
    }
}

function ant(pen, x, y, size, way, step, color) {
  pen.save();
  pen.translate(x, y);
  pen.scale(way * size / 10, size / 10);
  pen.fillStyle = pen.strokeStyle = color;
  pen.lineCap = pen.lineJoin = 'round';
  pen.lineWidth = .42;
  antLegs(pen, step);
  for (const side of [-1, 1]) {
    pen.beginPath();
    pen.moveTo(4.1, side * .4);
    pen.lineTo(5.2, side * 1.5);
    pen.lineTo(6.7, side * 1.2 + Math.sin(step * .7 + side) * .3);
    pen.stroke();
  }
  for (const [at, long, wide] of [[-3.1, 2, 1.35], [.2, 1.5, .75], [3.2, 1.25, 1.05]]) {
    pen.beginPath();
    pen.ellipse(at, 0, long, wide, 0, 0, 7);
    pen.fill();
  }
  pen.restore();
}

function walker(pen, streets, number, time, color) {
  const [x, y, wide, high] = streets[number % streets.length];
  const way = number % 2 ? 1 : -1, gone = chance(number, 8) * wide + time * (5 + 4 * chance(number, 9));
  const along = way > 0 ? gone % wide : wide - gone % wide, row = y + high / 2 + (number % 3 - 1) * .6;
  lamp(pen, x + along, row, 3.4, color, .3);
  pen.globalCompositeOperation = 'source-over';
  ant(pen, x + along, row, 4.7, way, gone * 3, 'black');
  ant(pen, x + along, row, 4.2, way, gone * 3, `rgb(${color})`);
  pen.globalCompositeOperation = 'lighter';
}

export function stateOf(scene) {
  const { areas, streets, lit, allLit, turned, rings, seconds } = scene;
  const names = Object.keys(areas), all = [...streets.across, ...streets.down];
  const turnedTo = turned ? rgb(turned.color) : [255, 255, 255];
  return time => {
    const on = {}, glow = {}, everything = allLit === null ? 0 : ease((time - allLit) / 1.4);
    for (const name of names) {
      const own = lit[name] === undefined ? 0 : clamp((time - lit[name] + .12) / .62);
      // The district that is spoken of shines, and stays visible after it.
      const spoken = own ? mix(1.05, .42, ease((time - lit[name] - 2.1) / 1.6)) : 0;
      on[name] = Math.max(own, everything);
      glow[name] = Math.max(spoken, .8 * everything);
    }
    const turn = turned ? ease((time - turned.at) / 1.6) : 0;
    const color = rgb(scene.pulse).map((value, k) => Math.round(mix(value, turnedTo[k], turn)));
    const [at, x, y] = rings.findLast(ring => time > ring[0] && time < ring[0] + 3) ?? [time, 0, 0];
    return {
      on, glow, turn, tint: turnedTo.map(value => (value / 255) ** 2.2), ring: [x, y, (time - at) * 46],
      fade: ease((time + .1) / FADE) * ease((seconds - time) / FADE),
      paint(pen) {
        for (let k = 0; k < PULSES; k++) pulse(pen, all[k % all.length], k, time, color);
        for (let k = 0; k < ANTS; k++) walker(pen, streets.across, k, time, color);
      },
    };
  };
}
