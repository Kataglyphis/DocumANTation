// The chip city in WebGL: three drawings and the light on them become one picture.
import { CORNERS, FINISHED, LARGER, SMALLER, glowing, seen } from './shaders.js';

export const WIDTH = 1920, HEIGHT = 1080, BOARD = [160, 90];
const canvas = new OffscreenCanvas(WIDTH, HEIGHT);
const gl = canvas.getContext('webgl2', { antialias: false, powerPreference: 'high-performance' });
if (!gl) throw Error('this Chrome has no WebGL 2');
for (const name of ['EXT_color_buffer_float', 'EXT_float_blend', 'OES_texture_float_linear'])
  if (!gl.getExtension(name)) throw Error(`the graphics card lacks ${name}`);
const sharp = gl.getExtension('EXT_texture_filter_anisotropic');
const MIPMAPS = gl.LINEAR_MIPMAP_LINEAR;

function program(fragment) {
  const linked = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, CORNERS], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(linked, shader);
  }
  gl.linkProgram(linked);
  if (!gl.getProgramParameter(linked, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(linked));
  const places = {};
  for (let i = 0; i < gl.getProgramParameter(linked, gl.ACTIVE_UNIFORMS); i++) {
    const { name, type } = gl.getActiveUniform(linked, i);
    places[name.replace('[0]', '')] = { at: gl.getUniformLocation(linked, name), type };
  }
  return { linked, places };
}

const SETTERS = new Map([
  [gl.FLOAT, 'uniform1fv'], [gl.FLOAT_VEC2, 'uniform2fv'],
  [gl.FLOAT_VEC3, 'uniform3fv'], [gl.FLOAT_VEC4, 'uniform4fv'],
]);

function use({ linked, places }, values) {
  gl.useProgram(linked);
  let unit = 0;
  for (const [name, { at, type }] of Object.entries(places)) {
    const value = values[name];
    if (value === undefined) throw Error(`no value for ${name}`);
    if (type === gl.SAMPLER_2D) {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, value);
      gl.uniform1i(at, unit++);
    } else gl[SETTERS.get(type)](at, typeof value === 'number' ? [value] : value);
  }
}

function texture(width, height, format, filter) {
  const made = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, made);
  const levels = filter === MIPMAPS ? Math.floor(Math.log2(Math.max(width, height))) + 1 : 1;
  gl.texStorage2D(gl.TEXTURE_2D, levels, format, width, height);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  return made;
}

function target(width, height, filter = gl.LINEAR) {
  const picture = texture(width, height, gl.RGBA16F, filter);
  const frame = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, picture, 0);
  return { picture, frame, width, height };
}

function draw(into) {
  gl.bindFramebuffer(gl.FRAMEBUFFER, into?.frame ?? null);
  gl.viewport(0, 0, into?.width ?? WIDTH, into?.height ?? HEIGHT);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

async function sheet(name) {
  // Chrome makes no bitmap of an SVG file directly, only of an image that shows it.
  const image = new Image();
  image.src = `${name}.svg`;
  await image.decode();
  const flat = new OffscreenCanvas(image.naturalWidth, image.naturalHeight);
  flat.getContext('2d').drawImage(image, 0, 0);
  const made = texture(flat.width, flat.height, gl.RGBA8, MIPMAPS);
  gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, flat);
  gl.generateMipmap(gl.TEXTURE_2D);
  if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
  return made;
}

// The n-th of evenly spread numbers between 0 and 1.
function spread(n, base) {
  let step = 1, out = 0;
  for (; n > 0; n = Math.floor(n / base)) {
    step /= base;
    out += step * (n % base);
  }
  return out;
}

const across = (a, b, x, y) => a.map((value, k) => value * x + b[k] * y);

// Where the lens is and which way it looks, from what it looks at.
function lens({ x, y, z, dist, yaw, elev, roll, right, up, zoom, focus, blur }) {
  const [sin, cos] = [Math.sin(yaw), Math.cos(yaw)], [down, flat] = [Math.sin(elev), Math.cos(elev)];
  const ahead = [sin * flat, -cos * flat, -down];
  const side = [cos, sin, 0], above = [sin * down, -cos * down, flat];
  return {
    uCam: [x, y, z].map((value, k) => value - ahead[k] * dist), uZ: ahead,
    uX: across(side, above, Math.cos(roll), Math.sin(roll)),
    uY: across(above, side, Math.cos(roll), -Math.sin(roll)),
    uShift: [right, up], uFov: 1 / zoom, uFocus: dist * focus, uAp: blur, uExp: 1,
  };
}

export async function world(areas) {
  const boxes = Object.values(areas), names = Object.keys(areas);
  const [height, colour, light] = await Promise.all(['height', 'colour', 'light'].map(sheet));
  const passes = {
    glow: program(glowing(boxes.length)), look: program(seen(boxes.length)),
    smaller: program(SMALLER), larger: program(LARGER), finish: program(FINISHED),
  };
  gl.bindVertexArray(gl.createVertexArray());
  const moving = new OffscreenCanvas(4096, 2304), pen = moving.getContext('2d');
  const lights = texture(moving.width, moving.height, gl.RGBA8, gl.LINEAR);
  const around = target(2048, 1152, MIPMAPS), sum = target(WIDTH, HEIGHT);
  const steps = Array.from({ length: 7 }, (_, k) => target(WIDTH >> (k + 1), HEIGHT >> (k + 1)));

  function movingLights(paint) {
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.globalCompositeOperation = 'source-over';
    pen.fillStyle = 'black';
    pen.fillRect(0, 0, moving.width, moving.height);
    pen.scale(moving.width / BOARD[0], moving.height / BOARD[1]);
    pen.globalCompositeOperation = 'lighter';
    paint(pen);
    gl.bindTexture(gl.TEXTURE_2D, lights);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, moving);
  }

  function bloom(samples) {
    let from = sum;
    steps.forEach((step, k) => {
      const pixel = [1 / from.width, 1 / from.height];
      use(passes.smaller, { uA: from.picture, uP: pixel, uG: k ? 0 : 1 / samples });
      draw(step);
      from = step;
    });
    gl.enable(gl.BLEND);
    for (let k = steps.length - 1; k > 0; k--) {
      const { picture, width, height } = steps[k];
      use(passes.larger, { uA: picture, uP: [1 / width, 1 / height], uK: .82 });
      draw(steps[k - 1]);
    }
    gl.disable(gl.BLEND);
  }

  // *cameraAt* gives the camera at any time, so that several looks blur what moves.
  return function picture(time, state, cameraAt, samples, shutter) {
    movingLights(state.paint);
    const shared = {
      uH: height, uC: colour, uL: light, uD: lights, uE: around.picture, uT: time,
      uB: boxes.flat(), uOn: names.map(name => state.on[name]), uAm: names.map(name => state.glow[name]),
      uTurn: state.turn, uTint: state.tint,
    };
    gl.disable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    use(passes.glow, shared);
    draw(around);
    gl.bindTexture(gl.TEXTURE_2D, around.picture);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.bindFramebuffer(gl.FRAMEBUFFER, sum.frame);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND);
    for (let k = 0; k < samples; k++) {
      const radius = Math.sqrt(spread(k + 1, 5)), angle = 2 * Math.PI * spread(k + 1, 7);
      const jitter = [spread(k + 1, 2) - .5, spread(k + 1, 3) - .5];
      jitter.push(radius * Math.cos(angle), radius * Math.sin(angle));
      const camera = lens(cameraAt(time + shutter * ((k + .5) / samples - .5)));
      use(passes.look, { ...shared, ...camera, uJ: jitter, uRing: state.ring });
      draw(sum);
      // One long list of looks would make Windows restart the graphics driver.
      gl.flush();
    }
    gl.disable(gl.BLEND);
    bloom(samples);
    const bright = { uM: steps[0].picture, uBl: .15 };
    use(passes.finish, { ...bright, uA: sum.picture, uN: samples, uT: time * 7.13, uFade: state.fade });
    draw(null);
    return canvas;
  };
}
