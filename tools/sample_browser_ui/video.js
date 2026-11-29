"use strict";

// Original Windows CD motion in its 640×480 coordinate system. Canvas handles
// clipping and scaling; the model has no browser dependencies.
class VideoRandom {
  constructor(seed) {
    this.seed = seed;
  }

  draw(size, center = 0, slack = 100) {
    const next = () => {
      this.seed = this.seed * 16807 % 2147483647;
      return (this.seed << 16) >> 16;
    };
    let spread;
    if (slack === 100) spread = next();
    else {
      let sum = 0;
      for (let i = 0; i < 4; i++) {
        const word = next();
        sum += word === -32768 ? 0 : word;
      }
      spread = Math.trunc(sum / 4) * {25: 128, 50: 256, 75: 512}[slack] >> 8;
      spread = (spread << 16) >> 16;
    }
    const offset = (spread * size + 32768) >> 16;
    return ((center + offset) % size + size) % size;
  }
}

const videoClamp = (value, max) => Math.max(0, Math.min(max, value));
const videoApproach = (current, target, rate) => {
  const difference = target - current;
  return current + Math.sign(difference) * Math.ceil(Math.abs(difference) / rate);
};

class SwarmEffect {
  constructor(seed, x, y) {
    this.rng = new VideoRandom(seed);
    this.x = x << 8;
    this.y = y << 8;
    this.oldX = x;
    this.oldY = y;
    this.trail = Array.from({length: 4}, () => [this.x, this.y]);
    this.tick = this.perturb = 0;
    this.dots = Array.from({length: 48}, () => this.makeDot(x, y));
  }

  makeDot(x, y) { // DLL 14dc–1680
    const rng = this.rng;
    const position = [rng.draw(640, x, 25) << 8, rng.draw(480, y, 25) << 8, rng.draw(256) << 8];
    const mass = rng.draw(512, 256, 25);
    const velocity = [128, 128, 64].map(n => (rng.draw(n * 2) - n) << 12);
    const a = rng.draw(256), b = rng.draw(256);
    const color = [[255, b, a], [a, b, 255], [a, 255, b]][rng.draw(3)];
    return {position, velocity, mass, color, lag: rng.draw(4)};
  }

  advance(x, y) { // DLL 16a8–1ac5
    this.x = videoClamp(videoApproach(this.x + ((x - this.oldX) << 8), x << 8, 128), 638 * 256 - 1);
    this.y = videoClamp(videoApproach(this.y + ((y - this.oldY) << 8), y << 8, 128), 478 * 256 - 1);
    this.oldX = x;
    this.oldY = y;
    this.trail[++this.tick & 3] = [this.x, this.y];

    const dot = this.dots[this.perturb];
    this.perturb = (this.perturb + 1) % this.dots.length;
    [128, 128, 64].forEach((n, i) => { dot.velocity[i] += (this.rng.draw(n * 2) - n) << 10; });
    dot.lag = this.rng.draw(4);

    return this.dots.map(({position, velocity, mass, color, lag}) => {
      const target = [...this.trail[(this.tick - lag) & 3], 0x8000];
      const limits = [638 * 256, 478 * 256, 65536];
      for (let i = 0; i < 3; i++) {
        position[i] += Math.trunc(velocity[i] / mass);
        velocity[i] += target[i] - position[i];
        if (position[i] >= limits[i] || position[i] < 0) {
          position[i] = position[i] < 0 ? -position[i] : 2 * limits[i] - position[i] - 1;
          velocity[i] = i === 2 ? -velocity[i] : (-velocity[i] >> 1);
        }
      }
      const intensity = (position[2] >> 8) & 255;
      return [position[0] >> 8, position[1] >> 8, 3, 3, ...color.map(c => c * intensity >> 8)];
    });
  }
}

class WarpEffect {
  constructor(seed, x, y) {
    this.rng = new VideoRandom(seed);
    this.x = this.oldX = x;
    this.y = this.oldY = y;
    this.front = this.colorPhase = 0;
    this.tiles = Array.from({length: 12}, (_, i) => this.makeTile(i));
  }

  makeTile(depth, rgb = [0, 0, 0]) { // DLL 1c50–1e12
    const rng = this.rng;
    const z = rng.draw(341) + 341 * depth;
    let x, y, width, height;
    if (rng.draw(2)) {
      y = rng.draw(960, 0, 50) - 480;
      x = rng.draw(1280) - 640;
      height = rng.draw(240, 120, 75) + 10;
      width = Math.trunc(9600 / height) + 10;
    } else {
      x = rng.draw(1280, 0, 50) - 640;
      y = rng.draw(960) - 480;
      width = rng.draw(320, 160, 75) + 10;
      height = Math.trunc(9600 / width) + 10;
    }
    const a = rng.draw(64), b = rng.draw(128);
    this.colorPhase = (this.colorPhase + 1) % 6;
    const color = [
      [255, a, 63 - a], [255 - b, 128 + b, a], [a, 255, 63 - a],
      [a, 255 - b, 128 + b], [63 - a, a, 255], [128 + b, a, 255 - b],
    ][this.colorPhase];
    return {x: x << 4, y: y << 4, width: width << 4, height: height << 4, z, color, rgb};
  }

  advance(x, y) { // DLL 1e14–2037
    this.x = videoApproach(videoClamp(this.x + x - this.oldX, 640), x, 16);
    this.y = videoApproach(videoClamp(this.y + y - this.oldY, 480), y, 16);
    this.oldX = x;
    this.oldY = y;
    const speed = 341;
    if (this.tiles[this.front].z <= speed) {
      this.tiles[this.front] = this.makeTile(12, this.tiles[this.front].rgb);
      this.front = (this.front + 1) % this.tiles.length;
    }
    const rects = [];
    for (let i = this.tiles.length - 1; i >= 0; i--) {
      const tile = this.tiles[(this.front + i) % this.tiles.length];
      tile.z -= speed;
      if (tile.z >= 4096) continue;
      const scale = (tile.z >> 5) + 16;
      const w = Math.trunc(tile.width / scale) + 1;
      const h = Math.trunc(tile.height / scale) + 1;
      const right = 320 + Math.trunc(tile.x / scale) + (w >> 1) + ((this.x - x) * 3 * tile.z >> 14);
      const bottom = 240 + Math.trunc(tile.y / scale) + (h >> 1) + ((y - this.y) * 3 * tile.z >> 14);
      rects.push([right - w, bottom - h, w, h, ...tile.rgb]);
      const intensity = (255 - (tile.z >> 4)) & 255;
      tile.rgb = tile.color.map(c => c * intensity >> 8);
    }
    return rects;
  }
}
