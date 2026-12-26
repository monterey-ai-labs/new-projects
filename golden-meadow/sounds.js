// Optional ambient wind and short bird calls. No audio runs on page load.
export function ambience() {
  const audio = new AudioContext()
  const wind = audio.createBuffer(1, 4 * audio.sampleRate, audio.sampleRate)
  const samples = wind.getChannelData(0)
  for (let i = 0; i < samples.length; i++) samples[i] = 2 * Math.random() - 1

  function breeze(frequency, volume, rate) {
    const noise = audio.createBufferSource()
    noise.buffer = wind
    noise.loop = true
    const leaves = audio.createBiquadFilter()
    leaves.type = 'lowpass'
    leaves.frequency.value = frequency
    const gain = audio.createGain()
    gain.gain.value = volume
    const drift = audio.createOscillator()
    drift.frequency.value = rate
    const depth = audio.createGain()
    depth.gain.value = volume * 0.37
    drift.connect(depth).connect(gain.gain)
    noise.connect(leaves).connect(gain).connect(audio.destination)
    noise.start()
    drift.start()
  }
  breeze(370, 0.076, 0.09)
  breeze(3100, 0.006, 0.16)

  function chirp(t, hz, pan, length) {
    const bird = audio.createOscillator()
    const gain = audio.createGain()
    const position = audio.createStereoPanner()
    position.pan.value = pan
    bird.frequency.setValueAtTime(hz, t)
    bird.frequency.exponentialRampToValueAtTime(hz * 1.32, t + length * 0.37)
    bird.frequency.exponentialRampToValueAtTime(hz * 0.94, t + length)
    gain.gain.setValueAtTime(0.00001, t)
    gain.gain.linearRampToValueAtTime(0.012, t + 0.016)
    gain.gain.exponentialRampToValueAtTime(0.00001, t + length)
    bird.connect(gain).connect(position).connect(audio.destination)
    bird.start(t)
    bird.stop(t + length)
  }
  let next = 0
  function update() {
    const now = audio.currentTime
    if (now < next || audio.state !== 'running') return
    const pan = Math.random() * 1.4 - 0.7,
      hz = 1940 + Math.random() * 1080
    for (let i = 0; i < 2 + Math.random() * 3; i++)
      chirp(now + i * 0.158, hz * (0.9 + Math.random() * 0.24), pan, 0.09 + 0.11 * Math.random())
    next = now + 4 + Math.random() * 9
  }
  return { update, start: () => audio.resume(), stop: () => audio.suspend() }
}
