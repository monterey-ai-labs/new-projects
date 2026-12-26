function randomStream(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
}

function bird(ctx, x, y, t) {
  const flap = Math.round(Math.sin(t * 6) * 2)
  ctx.fillStyle = '#41445c'
  ctx.fillRect(x - 1, y, 3, 1)
  for (const s of [-1, 1]) {
    ctx.fillRect(x + 2 * s, y - 1, 1, 1)
    ctx.fillRect(x + 3 * s, y - 1 + Math.round(flap / 2), 1, 1)
    ctx.fillRect(x + 4 * s, y - 1 + flap, 1, 1)
  }
}

function butterfly(ctx, x, y, t, i) {
  const flap = Math.round(1.36 * Math.sin(t * 14))
  ctx.fillStyle = '#513239'
  ctx.fillRect(x, y - 1, 1, 3)
  for (const side of [-1, 1]) {
    ctx.fillStyle = '#58394a'
    ctx.fillRect(x + side, -2 + y, side * (2 + flap), 3)
    ctx.fillRect(x + side * (2 + flap), y - 3, side * 2, 3)
    ctx.fillStyle = ['#ff913e', '#8cedff', '#fffba5'][i % 3]
    ctx.fillRect(x + side, y - 2, side * (2 + flap), 2)
    ctx.fillRect(x + side, y + 1, side * (1 + flap), 1)
  }
}

// The distant windmill turns more slowly than the grass and flowers move.
function windmill(base, X, Y, tall) {
  const x = X(tall ? 0.198 : 0.288),
    y = Y(tall ? 0.345 : 0.303)
  const r = Math.round((X(1) - X(0)) * (tall ? 0.029 : 0.022))
  const reach = Math.ceil(0.81 * r)
  // Continue the bands of distant hills behind the turning sails.
  for (let row = -reach; row <= reach; row++) {
    const edge = Math.max(0, Math.round(row * 0.55))
    for (const side of [-1, 1]) {
      const left = side === 1 ? x + edge : x - reach
      const sample = side === 1 ? x + reach + 1 : x - reach - 4
      if (edge < reach) base.drawImage(base.canvas, sample, y + row, 3, 1, left, y + row, reach - edge, 1)
    }
  }
  base.fillStyle = '#94473f'
  for (let row = 0; row < r * 0.32; row++) base.fillRect(x - row, y + row, 1 + 2 * row, 1)
  return (ctx, t) => {
    for (let i = 0; i < 4; i++) {
      const angle = t * 0.43 + (Math.PI * (i + 0.45)) / 2
      const c = Math.cos(angle),
        s = Math.sin(angle)
      for (let j = 1; j <= r; j += 0.5) {
        for (let k = -1; k <= (j < r * 0.29 ? 0 : 1); k++) {
          ctx.fillStyle = k === -1 ? '#ac6550' : k === 0 ? '#ffe9b6' : '#d79b74'
          ctx.fillRect(x + Math.round(c * j - s * k), y + Math.round(s * j + c * k), 1, 1)
        }
      }
    }
    ctx.fillStyle = '#71404c'
    ctx.fillRect(x - 1, y - 1, 3, 3)
    ctx.fillStyle = '#ffdd95'
    ctx.fillRect(x, y, 1, 1)
  }
}

export function scenery(background, w, h, tall) {
  const rng = randomStream(131)
  // Leave room for both the sun and the fence even on ultrawide displays.
  const aspect = w / h
  const width = tall ? Math.max(w, h * 0.54) : Math.max(w, h * 1.56)
  const height = Math.min(h * 1.16, tall ? Math.max(h, w * 1.39) : Math.max(h, w * 0.475))
  const dx = (w - width) * 0.5,
    dy = (h - height) * 0.51
  const X = (u) => Math.round(dx + width * u),
    Y = (v) => Math.round(dy + height * v)
  const sun = { x: X(tall ? 0.447 : 0.43), y: Y(tall ? 0.222 : 0.152) }
  const layer = document.createElement('canvas')
  layer.width = w
  layer.height = h
  const base = layer.getContext('2d')
  base.imageSmoothingQuality = 'low'
  base.drawImage(background, dx, dy, width, height)
  const turnSails = windmill(base, X, Y, tall)
  const raw = base.getImageData(0, 0, w, h).data
  const grassColors = new Array(w * h)
  function sample(x, y) {
    const n = y * w + x,
      j = n * 4
    return (grassColors[n] ??= `rgb(${raw[j]},${raw[j + 1]},${raw[j + 2]})`)
  }
  // Save a scatter of grass tips to draw in front of paws.
  const blades = Array.from({ length: 291 }, () => [rng() - 0.5, rng(), rng()])
  function grass(ctx, dog) {
    const n = Math.floor(dog.size * 0.72)
    for (let j = 0; j < n; j++) {
      const [u, v, z] = blades[j]
      const x = dog.x + Math.round(u * dog.sprite.img.width)
      const y = dog.y + Math.round(3 * v)
      if (x < 0 || x >= w || y >= h) continue
      ctx.fillStyle = sample(x, y)
      if (raw[4 * (y * w + x) + 1] < 118) continue
      ctx.fillRect(x, y, 1, -Math.ceil(z * dog.size * 0.04))
    }
  }
  const sparks = Array.from({ length: tall ? 53 : 97 }, () => [rng(), rng(), rng() * 8, rng()])
  const grassTips = Array.from({ length: Math.floor(w * 1.8) }, () => {
    const x = Math.floor(w * rng()),
      y = Math.floor(h * (0.66 + 0.339 * rng()))
    return { x, y, color: sample(x, y), phase: rng() * 6.28 }
  })
  const glints = []
  for (let x = X(0.29); x < X(0.55); x++) {
    for (let y = Y(tall ? 0.33 : 0.27); y < Y(tall ? 0.42 : 0.43); y++) {
      const i = 4 * (y * w + x)
      if (raw[i] > 240 && raw[i + 1] > 201 && raw[i + 2] > 123 && rng() < 0.083)
        glints.push([x, y, rng() * 6.28])
    }
  }
  function field(ctx, t) {
    ctx.drawImage(layer, 0, 0)
    turnSails(ctx, t)
    for (const { x, y, color, phase } of grassTips) {
      const lean = Math.round(Math.sin(t * 2.74 + phase * 0.39 + x * 0.041 + y * 0.17))
      ctx.fillStyle = color
      ctx.fillRect(x, y - 2, 1, 2)
      ctx.fillRect(x + lean, y - 3, 1, 1)
    }

    for (const [x, y, a] of glints) {
      const intensity = Math.cos(a + t * 2.5 + y * 0.89)
      if (intensity < 0.55) continue
      ctx.fillStyle = intensity > 0.83 ? '#fffef2' : '#ffdb89'
      ctx.fillRect(x + Math.round(1.81 * Math.sin(a + t)), y, intensity > 0.9 ? 4 : 2, 1)
      if (intensity > 0.997) ctx.fillRect(x + 1, y - 1, 1, 3)
    }
    for (let i = 0; i < 7; i++) {
      const x = Math.round(w * (1.09 - ((t / 39 + 0.056) % 1.62))) + i * 14
      const y =
        sun.y +
        Math.round(0.064 * h - 5 * Math.abs(i - 4) + 0.9 * Math.sin(t + i) + 6 * Math.sin((x / w) * 4))
      bird(ctx, x, y, t + i * 1.34)
    }
  }

  function atmosphere(ctx, t) {
    const scale = tall ? h * 0.53 : h
    ctx.save()
    ctx.globalCompositeOperation = 'screen'
    const heat = ctx.createRadialGradient(sun.x, sun.y, 0, sun.x, sun.y, 0.52 * scale)
    heat.addColorStop(0, '#ffdf96')
    heat.addColorStop(0.24, '#ffb64270')
    heat.addColorStop(1, '#ff912000')
    ctx.globalAlpha = 0.43 + 0.1 * Math.sin(t * 0.67)
    ctx.fillStyle = heat
    ctx.fillRect(0, 0, w, h)
    const glow = ctx.createLinearGradient(0, h * 0.14, 0, h * 0.98)
    glow.addColorStop(0, '#ffda8100')
    glow.addColorStop(0.6, '#ffd45e6b')
    glow.addColorStop(1, '#ffc23a00')
    ctx.fillStyle = glow
    for (let i = 0; i < 6; i++) {
      const drift = Math.sin(t * 0.35 + i * 1.62)
      const x = w * (0.067 + i * 0.065) + drift * 5
      ctx.globalAlpha = 0.18 + 0.1 * drift
      ctx.beginPath()
      ctx.moveTo(x, h * 0.135)
      ctx.lineTo(x + w * (0.13 + drift * 0.025), h * 0.95)
      ctx.lineTo(x + w * (0.137 + i * 0.006 + drift * 0.025), h * 0.95)
      ctx.lineTo(x + 4, h * 0.135)
      ctx.fill()
    }
    ctx.restore()
    for (const [a, b, c, d] of sparks) {
      const light = 0.5 + 0.5 * Math.sin(c + t * (0.56 + d))
      const x = Math.round(w * ((a + t * 0.012 * d) % 1) + 7 * Math.sin(t * 0.74 + c))
      const y = Math.round(h * (0.28 + b * 0.69) + 10 * Math.sin(t * 0.52 + c))
      const size = light > 0.81 && d > 0.52 ? 2 : 1
      ctx.fillStyle = 'rgba(255,253,185,' + light + ')'
      ctx.fillRect(x, y, size, size)
      if (light > 0.996 && d > 0.63) {
        ctx.fillRect(x - 1, y, 4, 1)
        ctx.fillRect(x, y - 1, 1, 4)
      }
    }
    for (let i = 0; i < (tall ? 3 : 5); i++) {
      const a = t * (0.63 + 0.077 * i) + i * 5.1
      const x = w * (0.14 + i * (tall ? 0.33 : 0.175) + 0.054 * Math.sin(a))
      const y =
        h * (0.668 + 0.061 * Math.sin(a * 0.96 + i) + 0.059 * Math.cos(a * 1.3) + 0.017 * Math.sin(a * 4))
      butterfly(ctx, Math.round(x), Math.round(y), t + 0.61 * i, i)
    }
  }
  return { field, atmosphere, sun, grass }
}
