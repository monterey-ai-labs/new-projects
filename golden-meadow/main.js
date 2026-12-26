import { sprites } from './sprites.js'
import { pack } from './dogs.js'
import { scenery } from './scenery.js'
import { ambience } from './sounds.js'

const canvas = document.querySelector('#meadow')
const ctx = canvas.getContext('2d', { alpha: false })
const sound = document.querySelector('#sound')
const pause = document.querySelector('#pause')
const expand = document.querySelector('#expand')
const tallView = () => innerWidth / innerHeight < 0.94

async function load(file) {
  const image = new Image()
  image.src = file + '.png'
  await image.decode()
  return image
}

const backgrounds = new Map()
function landscape(tall) {
  if (!backgrounds.has(tall)) backgrounds.set(tall, load(tall ? 'meadow-tall' : 'meadow'))
  return backgrounds.get(tall)
}
const [goldens, play] = await Promise.all([load('goldens'), load('play'), landscape(tallView())])
const sprite = sprites([goldens, play])
let farm,
  dogs,
  last = 0,
  time = 0,
  paused = false,
  sounds,
  enabled = false,
  idleTimer
async function resize() {
  const tall = tallView()
  const field = await landscape(tall)
  if (tall !== tallView() || !innerHeight || !innerWidth) return
  const aspect = innerWidth / innerHeight
  const h = Math.round(tall ? Math.min(597, 298 / aspect) : Math.min(350, 645 / aspect))
  const w = Math.round(h * aspect)
  if (farm && canvas.width === w && canvas.height === h) return
  canvas.width = w
  canvas.height = h
  ctx.imageSmoothingEnabled = false
  farm = scenery(field, w, h, tall)
  if (dogs) dogs.resize(w, h, tall)
  else dogs = pack(w, h, tall, sprite)
  draw()
}

function draw() {
  farm.field(ctx, time)
  dogs.render(ctx, time, farm.sun, farm.grass)
  farm.atmosphere(ctx, time)
}
function frame(now) {
  if (farm && !paused && now - last >= 32) {
    const dt = Math.min((now - last) / 1000, 0.08)
    last = now
    time += dt
    dogs.update(dt)
    draw()
    if (enabled) sounds.update()
  }
  requestAnimationFrame(frame)
}

function wake() {
  document.body.classList.remove('idle')
  clearTimeout(idleTimer)
  if (!paused)
    idleTimer = setTimeout(() => {
      if (!document.querySelector('button:focus-visible')) document.body.classList.add('idle')
    }, 4700)
}
function label(button, active, description, key) {
  button.classList.toggle('active', active)
  button.setAttribute('aria-label', description)
  button.title = description + ' (' + key + ')'
}
function syncSound() {
  if (!sounds) return
  if (enabled && !paused && !document.hidden) sounds.start()
  else sounds.stop()
}
function togglePause() {
  paused = !paused
  label(pause, paused, paused ? 'Resume' : 'Pause', 'Space')
  syncSound()
  wake()
}
function toggleSound() {
  if (!sounds) sounds = ambience()
  enabled = !enabled
  label(sound, enabled, enabled ? 'Mute nature sounds' : 'Turn on nature sounds', 'M')
  syncSound()
}
async function fullscreen() {
  if (!document.fullscreenEnabled) return
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  } catch {
    // Some embedded browsers disallow full screen after advertising support.
    expand.hidden = true
  }
}
function toss(x, y) {
  if (paused) togglePause()
  document.body.classList.add('played')
  dogs.toss(x, y)
}
await resize()
expand.hidden = !document.fullscreenEnabled
sound.hidden = !window.AudioContext
window.addEventListener('resize', resize)
window.addEventListener('pointermove', wake)
window.addEventListener('pointerdown', wake)
window.addEventListener('focusin', wake)
document.addEventListener('visibilitychange', syncSound)
document.addEventListener('fullscreenchange', () => {
  const full = Boolean(document.fullscreenElement)
  label(expand, full, full ? 'Exit full screen' : 'Full screen', 'F')
  wake()
})
sound.addEventListener('click', toggleSound)
pause.addEventListener('click', togglePause)
expand.addEventListener('click', fullscreen)
canvas.addEventListener('click', (e) => toss(e.clientX / innerWidth, e.clientY / innerHeight))
window.addEventListener('keydown', (e) => {
  if (e.altKey || e.metaKey || e.ctrlKey || e.repeat) return
  wake()
  if (e.target.matches('button:focus-visible') && (e.key === ' ' || e.key === 'Enter')) return
  switch (e.key.toLowerCase()) {
    case ' ':
      e.preventDefault()
      togglePause()
      break
    case 'enter':
      toss(0.22 + 0.56 * Math.random(), 0.62)
      break
    case 'f':
      fullscreen()
      break
    case 'm':
      if (!sound.hidden) toggleSound()
      break
  }
})
wake()
requestAnimationFrame(frame)
