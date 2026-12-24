// Makes this page's share of the pictures: the city, the shade behind a text, and the speaker in front.
import { cameraOf, clamp, ease, mix, rgb, stateOf } from './flight.js';
import { HEIGHT, WIDTH, world } from './world.js';

const TRIES = 7, ENTRANCE = .9, EXIT = .4;
const layer = (width, height) => new OffscreenCanvas(width, height).getContext('2d');

// Under load a single request fails now and then, and a picture without the speaker must not pass.
async function patiently(load) {
  for (let failed = 0; ; failed++)
    try {
      const answer = await load();
      if (!answer.ok) throw Error(`${answer.url}: ${answer.status}`);
      return answer;
    } catch (error) {
      if (failed >= TRIES) throw error;
      await new Promise(done => setTimeout(done, 80 << failed));
    }
}

const shown = (time, start, end) => ease((time - start) / .4) * ease((end - time) / .4);

function shade(pen, dark, time) {
  for (const [start, end, reach] of dark) {
    const strength = shown(time, start, end), low = HEIGHT * reach;
    if (!strength) continue;
    const cover = pen.createLinearGradient(0, 0, 0, low);
    cover.addColorStop(0, `rgba(0,0,0,${.78 * strength})`);
    cover.addColorStop(.6, `rgba(0,0,0,${.6 * strength})`);
    cover.addColorStop(1, 'rgba(0,0,0,0)');
    pen.fillStyle = cover;
    pen.fillRect(0, 0, WIDTH, low);
  }
}

// The thin light of the city on the left edges of *picture*.
function edgeLight(picture, color) {
  const pen = layer(picture.width, picture.height);
  pen.drawImage(picture, 0, 0);
  pen.globalCompositeOperation = 'destination-out';
  pen.filter = 'blur(6px)';
  for (let k = 0; k < 3; k++) pen.drawImage(picture, 11, 5);
  pen.filter = 'none';
  pen.globalCompositeOperation = 'source-in';
  pen.fillStyle = `rgb(${color})`;
  pen.fillRect(0, 0, picture.width, picture.height);
  return pen.canvas;
}

function speaker(pen, { cuts, end, size, zooms, glow }, picture, time, state) {
  const start = cuts[0][0], number = Math.max(0, cuts.findLastIndex(cut => time >= cut[0]));
  const inside = 1 - (1 - clamp((time - start + .25) / ENTRANCE)) ** 4;
  const visible = 1 - ease((time - end + EXIT) / EXIT);
  if (inside <= 0 || visible <= 0) return;
  const scale = size * (zooms[number % zooms.length] + .012 * Math.max(0, time - cuts[number][0]));
  const [wide, high] = [picture.width * scale, picture.height * scale];
  const place = [WIDTH - wide, HEIGHT - high + mix(HEIGHT, 0, inside), wide, high];
  const color = rgb(glow).map((value, k) => mix(value, 255 * state.tint[k] ** (1 / 2.2), state.turn));
  pen.save();
  pen.imageSmoothingQuality = 'high';
  pen.globalAlpha = visible;
  pen.shadowColor = 'rgba(0,0,0,.55)';
  pen.shadowBlur = 46;
  pen.shadowOffsetX = -10;
  pen.drawImage(picture, ...place);
  pen.shadowColor = 'transparent';
  pen.globalCompositeOperation = 'color-dodge';
  pen.globalAlpha = visible * .6;
  pen.drawImage(edgeLight(picture, color), ...place);
  pen.restore();
}

async function make(scene, frames) {
  const picture = await world(scene.areas), state = stateOf(scene), camera = cameraOf(scene.keys);
  const pen = layer(WIDTH, HEIGHT);
  for (const frame of frames) {
    const time = frame / scene.fps, now = state(time);
    pen.drawImage(picture(time, now, camera, scene.quality, .5 / scene.fps), 0, 0);
    shade(pen, scene.dark, time);
    if (scene.speaker) {
      const name = String(scene.speaker.frames[frame]).padStart(4, '0');
      const person = await patiently(() => fetch(`person/${name}`));
      speaker(pen, scene.speaker, await createImageBitmap(await person.blob()), time, now);
    }
    const body = await pen.canvas.convertToBlob({ type: 'image/jpeg', quality: .95 });
    await patiently(() => fetch(`frame/${String(frame).padStart(4, '0')}`, { method: 'POST', body }));
  }
}

const mine = new URLSearchParams(location.search), page = +mine.get('page'), pages = +mine.get('pages');
try {
  const scene = await (await patiently(() => fetch('scene.json'))).json();
  await make(scene, scene.frames.filter((_, number) => number % pages === page));
  await fetch('over', { method: 'POST', body: '' });
} catch (error) {
  await fetch('over', { method: 'POST', body: `${error.stack ?? error}` });
}
