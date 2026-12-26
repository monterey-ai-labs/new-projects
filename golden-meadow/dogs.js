import { paintShadow, paintDog, paintBall } from './sprites.js'

const clamp = (a, lo, hi) => Math.min(hi, Math.max(lo, a))
const mix = (a, b, t) => a + (b - a) * t
function pose(t, sequence) {
  for (const [end, index] of sequence) if (t < end) return index
  return sequence.at(-1)[1]
}

function restingPair(t) {
  const sit = pose(t % 14.3, [
    [2.7, 8],
    [4.2, 9],
    [5.4, 11],
    [6.7, 10],
    [9.8, 9],
    [11.5, 8],
    [14.3, 10],
  ])
  const rest = pose(t % 18.6, [
    [1.9, 28],
    [2.5, 29],
    [2.65, 30],
    [3.2, 29],
    [4.2, 31],
    [5.1, 29],
    [8.6, 28],
    [10.3, 12],
    [14.1, 13],
    [16.5, 12],
    [18.6, 28],
  ])
  return [sit, rest]
}

// Two puppies sprint across the back of the meadow. They pause to bow,
// turn at different times and follow separate tracks on each pass.
function puppy(i, t, tall) {
  const period = 9.2 + i * 1.32
  const clock = (t + 1.58 - i * 1.43) % period
  const right = clock < period / 2
  const elapsed = clock % (period / 2)
  const duration = 2.73 + i * 0.39
  const progress = clamp(elapsed / duration, 0, 1)
  const step = progress - (0.31 * Math.sin(progress * 2 * Math.PI)) / (2 * Math.PI)
  const left = tall ? 0.17 : i ? 0.301 : 0.252,
    end = tall ? 0.82 : i ? 0.63 : 0.568
  const x = mix(left, end, right ? step : 1 - step)
  const y = (tall ? 0.555 : 0.581) + i * (tall ? 0.086 : 0.098) + 0.013 * Math.sin(x * 9 + 1.31)
  const running = elapsed < duration
  let index = running ? Math.floor(elapsed * 9) % 4 : i === 1 ? 24 : 15
  if (running && i === 0 && Math.abs(progress - 0.65) < 0.05) index = 25
  if (elapsed > duration + 1.21) index = i === 1 ? 15 : 24
  const face = (right ? 1 : -1) * (elapsed < duration + 0.28 ? 1 : -1)
  return { x, y, face, index, scale: i === 0 ? 0.47 : 0.543 }
}

function explorer(t, tall) {
  const clock = (t + 3.15) % 17
  const back = clock > 8.5
  const age = clock % 8.5
  const u = clamp(age / 2.86, 0, 1)
  const x = tall ? mix(0.6, 0.83, back ? u : 1 - u) : mix(0.747, 0.841, back ? u : 1 - u)
  const y = (tall ? 0.71 : 0.657) + 0.013 * Math.sin(t * 0.58)
  const index =
    age < 2.86
      ? 20 + (Math.floor(age * 6) % 4)
      : pose(age, [
          [4.75, 14],
          [5.9, 15],
          [7.4, 27],
          [8.5, 15],
        ])
  return { x, y, index, face: back ? 1 : -1, scale: 0.556 }
}

// The fetcher navigates in screen coordinates. Depth affects the size of the
// dog and the length of each stride. Ball height is independent of its ground track.
export function pack(w, h, tall, sprite) {
  const height = () => Math.round(tall ? Math.min(w * 0.295, h * 0.181) : Math.min(h * 0.232, w * 0.16))
  let unit = height()
  const home = { x: w * (tall ? 0.684 : 0.522), y: h * (tall ? 0.882 : 0.884) }
  const runner = { x: home.x + unit * 0.32, y: home.y - unit * 0.47, face: -1, index: 4 }
  let radius = Math.max(3, Math.round(unit * 0.082))
  const ball = { x: home.x - unit * 0.61, y: home.y + unit * 0.04, height: 0 }
  const target = { ...ball }
  let state = 'chase',
    age = 0,
    trips = 0,
    carried = false,
    arc
  let destination = { ...home }
  let stride = 0

  function setState(next) {
    state = next
    age = 0
  }

  function toss(px, py) {
    const margin = unit * 0.56
    const minY = tall ? 0.525 : 0.561 + Math.abs(px - 0.5) * 0.31
    target.x = clamp(px * w, margin, w - margin)
    target.y = clamp(py, minY, tall ? 0.92 : 0.89) * h
    // Avoid dropping the ball on a napping dog.
    if (target.y > h * 0.72 && (target.x < w * 0.32 || target.x > (tall ? 0.84 : 0.69))) {
      target.y = h * 0.696
    }
    if (tall && target.y > h * 0.74 && target.x < w * 0.45) target.y = h * 0.712
    const face = target.x > runner.x ? 1 : -1
    const size = scaleAt(target.y)
    const nose = sprite(14, size)
    destination = { x: target.x - face * nose.mx, y: target.y }
    const distance = Math.hypot(target.x - home.x, target.y - home.y)
    arc = { duration: 0.58 + (distance / unit) * 0.119, x: home.x, y: h * 0.97 }
    carried = false
    setState('throw')
  }

  function scaleAt(y) {
    return Math.round(unit * clamp(1 - ((home.y - y) / h) * 0.98, 0.6, 1))
  }

  function travel(dt, to, returning) {
    const dx = to.x - runner.x,
      dy = to.y - runner.y
    const distance = Math.hypot(dx, dy)
    const speed = scaleAt(runner.y) * (returning ? 1.46 : 1.8)
    const step = Math.min(speed * dt, distance)
    if (distance < 1) {
      Object.assign(runner, to)
      return true
    }
    if (Math.abs(dx) > 2) runner.face = Math.sign(dx)
    runner.x += (step * dx) / distance
    runner.y += (step * dy) / distance
    stride += ((step * 6.2) / speed) * (Math.abs(dy) > Math.abs(dx) * 0.44 ? 1.42 : 1.61)
    const row = Math.abs(dy) < Math.abs(dx) * 0.44 ? 0 : returning || dy > 0 ? 4 : 16
    runner.index = row + (Math.floor(stride) % 4)
    return distance - step < 0.5
  }

  function update(dt) {
    age += dt
    if (state === 'throw') {
      const u = clamp(age / arc.duration, 0, 1)
      ball.x = mix(arc.x, target.x, u)
      ball.y = mix(arc.y, target.y, u)
      const bounce = Math.max(0, age - arc.duration)
      ball.height =
        (0.42 * (1 - u) +
          2.06 * u * (1 - u) +
          Math.abs(Math.sin(bounce * 10)) * 0.25 * Math.exp(-4.5 * bounce)) *
        unit
      if (bounce > 0.31) {
        ball.height = 0
        setState('chase')
      }
    }
    if (state === 'throw' || state === 'chase') {
      if (!trips && !arc && age < 0.728) {
        travel(dt * 0.392, destination, false)
        runner.index = 4 + (Math.floor(age * 7.4) % 4)
        return
      }
      if (travel(dt, destination, false)) {
        if (state === 'chase') {
          runner.face = ball.x > runner.x ? 1 : -1
          runner.index = 14
          setState('pickup')
        } else runner.index = 24
      }
    } else if (state === 'pickup' && age > 0.31) {
      carried = true
      runner.index = 15
      setState('return')
    } else if (state === 'return' && age > 0.23) {
      if (travel(dt, home, true)) {
        runner.face = -1
        runner.index = 15
        setState('show')
      }
    } else if (state === 'show' && age > 1.98) {
      runner.index = 14
      setState('drop')
    } else if (state === 'drop' && age > 0.35) {
      carried = false
      ball.y = home.y + 1
      ball.x = home.x - sprite(14, unit).mx
      setState('wait')
    } else if (state === 'wait') {
      ball.x = home.x - sprite(14, unit).mx - unit * 0.11 * clamp(age * 2, 0, 1)
      runner.index = pose(age, [
        [0.18, 14],
        [1.93, 24],
        [3.8, 15],
        [4.75, 24],
        [6.3, 15],
      ])
      if (age > 5.34 + 1.3 * Math.sin(trips)) {
        trips++
        toss(0.5 + 0.32 * Math.cos(trips * 2.63), 0.621 + 0.064 * Math.sin(trips * 4.13))
      }
    }
  }

  function render(ctx, t, sun, grass) {
    const [sit, rest] = restingPair(t)
    const dogs = [
      { x: tall ? 0.229 : 0.183, y: tall ? 0.815 : 0.812, face: 1, index: sit, scale: 1.02 },
      {
        x: tall ? 0.316 : 0.793,
        y: tall ? 0.937 : 0.866,
        face: -1,
        index: rest,
        scale: tall ? 0.733 : 0.947,
      },
      puppy(0, t, tall),
      puppy(1, t, tall),
      explorer(t, tall),
    ].map((dog) => ({
      ...dog,
      x: Math.round(dog.x * w),
      y: Math.round(dog.y * h),
      size: Math.round(unit * dog.scale),
    }))
    const hero = { ...runner, x: Math.round(runner.x), y: Math.round(runner.y), size: scaleAt(runner.y) }
    dogs.push(hero)
    dogs.sort((a, b) => a.y - b.y)
    for (const dog of dogs) {
      dog.sprite = sprite(dog.index, dog.size)
      paintShadow(ctx, dog, sun)
    }
    for (const dog of dogs) {
      paintDog(ctx, dog)
      grass(ctx, dog)
      if (carried && dog === hero) {
        paintBall(ctx, dog.x + dog.face * dog.sprite.mx, dog.y + dog.sprite.my, (radius * dog.size) / unit)
      }
    }
    if (!carried) {
      ctx.fillStyle = 'rgba(22,56,46,.47)'
      ctx.beginPath()
      ctx.ellipse(Math.round(ball.x), Math.round(ball.y), radius * 1.18, radius * 0.46, 0, 0, 2 * Math.PI)
      ctx.fill()
      paintBall(ctx, ball.x, ball.y - radius - ball.height, radius)
    }
  }
  function resize(width, rows, portrait) {
    for (const pt of [runner, ball, target, destination, arc]) {
      if (!pt) continue
      pt.x *= width / w
      pt.y *= rows / h
    }
    w = width
    h = rows
    tall = portrait
    home.x = w * (tall ? 0.684 : 0.522)
    home.y = h * (tall ? 0.882 : 0.884)
    unit = height()
    radius = Math.max(3, Math.round(unit * 0.082))
    if (state === 'show' || state === 'wait' || state === 'drop') Object.assign(runner, home)
  }
  return { toss, update, render, resize }
}
