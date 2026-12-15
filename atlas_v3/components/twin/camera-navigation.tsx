'use client'

import { useRef, type ComponentRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import type { OrbitControls } from '@react-three/drei'
import { MathUtils, PerspectiveCamera, Vector3 } from 'three'

export const HOME_POSITION = [47, 43, 54] as const
export const HOME_TARGET = [0, 0, -1] as const
export type CameraRequest = { action: 'reset' | 'fit'; id: number }

export function CameraNavigation({ controls, request, positions, onApplied }: {
  controls: RefObject<ComponentRef<typeof OrbitControls> | null>
  request: CameraRequest | null
  onApplied: (action: CameraRequest['action']) => void
  positions: [number, number, number][]
}) {
  const handled = useRef<number | null>(null)

  useFrame(({ camera }) => {
    const orbit = controls.current
    if (!request || request.id === handled.current || !orbit || !(camera instanceof PerspectiveCamera)) return
    handled.current = request.id

    const position = new Vector3(...HOME_POSITION)
    const target = new Vector3(...HOME_TARGET)
    if (request.action === 'fit' && positions.length) {
      const xs = positions.map(([x]) => x)
      const zs = positions.map(([, , z]) => z)
      target.set((Math.min(...xs) + Math.max(...xs)) / 2, 3, (Math.min(...zs) + Math.max(...zs)) / 2)
      const radius = Math.max(5, ...positions.map(([x, , z]) => Math.hypot(x - target.x, z - target.z, 6))) + 2
      const vertical = MathUtils.degToRad(camera.fov / 2)
      const halfAngle = Math.min(vertical, Math.atan(Math.tan(vertical) * camera.aspect))
      const distance = 1.08 * radius / Math.sin(halfAngle)
      position.sub(new Vector3(...HOME_TARGET)).normalize().multiplyScalar(distance).add(target)
    }

    orbit.target.copy(target)
    camera.position.copy(position)
    orbit.update()
    onApplied(request.action)
  })
  return null
}

