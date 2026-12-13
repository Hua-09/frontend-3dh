// Optional development helper. Right-handed or left-handed world, Y up.
// The host chooses the receiving surface. sampleY(x,z) returns world Y or null.
export function probeFootprint(corners, sampleY, {min, max, steps = 2} = {}) {
  if (!Array.isArray(corners) || corners.length !== 4 ||
      !corners.every(p => Array.isArray(p) && p.length === 3 && p.every(Number.isFinite))) {
    throw new TypeError('Expected four [x,y,z] world points in perimeter order')
  }
  if (typeof sampleY !== 'function' || !Number.isFinite(min) || !Number.isFinite(max) || min > max ||
      !Number.isInteger(steps) || steps < 1 || steps > 128) {
    throw new RangeError('Pass sampleY, finite min <= max and 1..128 integer steps')
  }
  const [a,b,c,d] = corners
  const lerp = (u,v,t) => u.map((n,i) => n + (v[i] - n) * t)
  const samples = []
  let low = null, high = null
  for (let row = 0; row <= steps; row++) {
    const left = lerp(a,d,row / steps), right = lerp(b,c,row / steps)
    for (let col = 0; col <= steps; col++) {
      const [x,y,z] = lerp(left,right,col / steps)
      const surface = sampleY(x,z)
      if (surface != null && !Number.isFinite(surface)) throw new TypeError('Expected finite height or null')
      const gap = surface == null ? null : y - surface
      // Allow arithmetic roundoff at an inclusive boundary, not mesh tolerances.
      const eps = Number.EPSILON * 4 * Math.max(Math.abs(y), Math.abs(surface ?? 0), Math.abs(gap ?? 0))
      const state = gap === null ? 'missing' : gap < min-eps ? 'below' : gap > max+eps ? 'above' : 'ok'
      const entry = {x,y,z,surface:surface ?? null,gap,state}
      samples.push(entry)
      if (gap === null) continue
      if (!low || gap < low.gap) low = entry
      if (!high || gap > high.gap) high = entry
    }
  }
  return {ok:samples.every(s => s.state === 'ok'), low, high, samples}
}

// Approximate size of a transverse detail in a standard perspective view.
export function projectedPixels(span, viewDepth, verticalFovDegrees, bufferHeight) {
  if (![span,viewDepth,verticalFovDegrees,bufferHeight].every(Number.isFinite) ||
      span < 0 || viewDepth <= 0 || verticalFovDegrees <= 0 || verticalFovDegrees >= 180 ||
      bufferHeight <= 0) throw new RangeError('Check perspective camera arguments')
  return span * bufferHeight / (2 * viewDepth * Math.tan(verticalFovDegrees * Math.PI / 360))
}
