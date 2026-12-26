// Each entry gives the crop on a sheet, the point between the dog's feet,
// and a scale correction. The anchors keep paws planted as frames change.
const frames = [
  // Gallop in profile, then toward the camera
  [9, 76, 296, 143, 151, 173, 1.29],
  [324, 77, 289, 168, 151, 168, 1.26],
  [640, 82, 286, 161, 149, 162, 1.24],
  [949, 82, 295, 166, 152, 166, 1.28],
  [23, 340, 268, 232, 145, 250, 1],
  [346, 341, 244, 253, 127, 253, 1],
  [667, 346, 244, 228, 127, 236, 1],
  [971, 346, 256, 237, 132, 243, 1],
  // Sitting with a tilt, resting, sniffing and standing
  [27, 638, 233, 287, 144, 287, 0.9],
  [325, 635, 244, 290, 148, 290, 0.9],
  [641, 631, 239, 294, 146, 294, 0.9],
  [953, 639, 238, 285, 144, 285, 0.9],
  [7, 999, 301, 212, 148, 212, 1.04],
  [316, 1069, 303, 135, 151, 135, 1.04],
  [630, 986, 300, 223, 148, 223, 1.09],
  [943, 974, 296, 237, 151, 237, 1.09],
  // Running away from us, then walking
  [37, 55, 267, 237, 129, 237, 1],
  [352, 54, 258, 215, 125, 232, 1],
  [654, 40, 265, 231, 126, 249, 1],
  [968, 34, 252, 259, 123, 259, 1],
  [13, 378, 292, 178, 150, 178, 1.23],
  [326, 378, 288, 178, 147, 178, 1.23],
  [641, 381, 290, 173, 149, 173, 1.23],
  [952, 380, 291, 176, 146, 176, 1.23],
  // Play bow, leap, rear up, nose down
  [13, 682, 285, 224, 136, 224, 1.12],
  [320, 643, 306, 248, 142, 279, 1.08],
  [646, 632, 243, 289, 108, 289, 1.03],
  [950, 693, 278, 215, 135, 215, 1.1],
  // Resting with head up
  [7, 1017, 300, 181, 143, 181, 1.055],
  [320, 1011, 300, 189, 143, 189, 1.055],
  [631, 1009, 302, 191, 143, 191, 1.055],
  [946, 1001, 300, 202, 143, 202, 1.055],
]

// Muzzle positions within the frames used to carry the ball.
const mouths = {
  0: [272, 55],
  1: [266, 54],
  2: [259, 55],
  3: [271, 57],
  4: [209, 73],
  5: [207, 76],
  6: [201, 73],
  7: [204, 69],
  14: [272, 210],
  15: [243, 73],
  27: [260, 201],
}

// Remap small, downsampled sprites to a common pixel palette. The lightest
// values are warm ivory and the shadow colors pick up blue from the sky.
const ramp = [
  [29, 24, 39],
  [55, 37, 46],
  [84, 58, 66],
  [115, 82, 87],
  [144, 112, 114],
  [163, 136, 130],
  [191, 159, 138],
  [211, 182, 151],
  [231, 204, 168],
  [245, 222, 186],
  [255, 236, 202],
  [255, 246, 218],
  [255, 255, 244],
]

export function sprites(sheets) {
  const cache = new Map()
  function sprite(index, size) {
    const key = size * 32 + index
    if (cache.has(key)) return cache.get(key)
    const [x, y, w, h, ax, ay, scale] = frames[index]
    const s = (size * scale) / 260
    const img = document.createElement('canvas')
    img.width = Math.round(w * s)
    img.height = Math.round(h * s)
    const ctx = img.getContext('2d')
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(sheets[index >> 4], x, y, w, h, 0, 0, img.width, img.height)
    const pixels = ctx.getImageData(0, 0, img.width, img.height)
    const colors = pixels.data
    const shadow = document.createElement('canvas')
    shadow.width = img.width
    shadow.height = img.height
    const mask = shadow.getContext('2d')
    const silhouette = mask.createImageData(img.width, img.height)
    for (let i = 0; i < colors.length; i += 4) {
      if (colors[i + 3] < 133) {
        colors[i + 3] = 0
        continue
      }
      const r = colors[i],
        g = colors[i + 1],
        b = colors[i + 2]
      const light = 0.27 * r + 0.61 * g + 0.12 * b
      const tone = Math.max(0, Math.min(12, Math.round((light - 37) / 18.35)))
      const color = r > g + 44 && b > g && g < 160 ? [224, 110, 120] : ramp[tone]
      colors.set(color, i)
      colors[i + 3] = 255
      silhouette.data.set([17, 66, 60, 255], i)
    }
    ctx.putImageData(pixels, 0, 0)
    mask.putImageData(silhouette, 0, 0)
    const mouth = mouths[index] || [ax, ay]
    const result = {
      img,
      shadow,
      ax: Math.round(ax * s),
      ay: Math.round(ay * s),
      mx: Math.round((mouth[0] - ax) * s),
      my: Math.round((mouth[1] - ay) * s),
    }
    cache.set(key, result)
    return result
  }
  return sprite
}

export function paintShadow(ctx, dog, sun) {
  const { img, shadow, ax, ay } = dog.sprite
  const dx = (dog.x - sun.x) / ctx.canvas.width
  ctx.save()
  ctx.translate(dog.x, dog.y)
  ctx.fillStyle = '#203f37'
  ctx.globalAlpha = 0.24
  ctx.beginPath()
  ctx.ellipse(0, 0, img.width * 0.37, dog.size * 0.052, 0, 0, 2 * Math.PI)
  ctx.fill()
  ctx.transform(dog.face, 0, -dx * 0.99, -0.37, 0, 0)
  ctx.globalAlpha = 0.48
  ctx.drawImage(shadow, -ax, -ay)
  ctx.restore()
}

export function paintDog(ctx, dog) {
  const { img, ax, ay } = dog.sprite
  ctx.save()
  ctx.translate(dog.x, dog.y)
  ctx.scale(dog.face, 1)
  ctx.drawImage(img, -ax, -ay)
  ctx.restore()
}

const pattern = [
  '   oooo   ',
  '  ohhroo  ',
  ' ohhrrrro ',
  ' orrrrroo ',
  'orrrryyyyd',
  'oryyyooood',
  'oyrooooodd',
  ' dooooodd ',
  '  ddddd   ',
]
const colors = { o: '#dc391c', h: '#ffe8b7', r: '#ff6537', d: '#8c2934', y: '#ffca47' }
export function paintBall(ctx, x, y, r) {
  for (let j = 0; j < pattern.length; j++) {
    for (let i = 0; i < 10; i++) {
      const color = colors[pattern[j][i]]
      if (!color) continue
      ctx.fillStyle = color
      const left = Math.round(x + ((i - 5) * r) / 5),
        top = Math.round(y + ((j - 4.5) * r) / 5)
      ctx.fillRect(
        left,
        top,
        Math.round(x + ((i - 4) * r) / 5) - left,
        Math.round(y + ((j - 3.5) * r) / 5) - top,
      )
    }
  }
}
