'use client'

import { useMemo, useRef, useState, type ComponentRef, type ReactNode } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { ContactShadows, Html, Line, OrbitControls } from '@react-three/drei'
import { QuadraticBezierCurve3, Vector3 } from 'three'
import type { University } from '@/lib/data/types'
import { COLLABORATION_EDGES } from '@/lib/data/adapter'
import { CameraNavigation, HOME_POSITION, HOME_TARGET, type CameraRequest } from './camera-navigation'
import { CampusBuilding } from './campus-building'
import { heightFor, layoutUniversities, type TwinMetric } from './layout'

export function TwinScene({
  universities,
  metric,
  selectedId,
  compareIds,
  visibleIds,
  quality,
  cameraRequest,
  onCameraApplied,
  onCameraReady,
  fallback,
  formatMetric,
  onSelect,
  onClear,
}: {
  universities: University[]
  metric: TwinMetric
  selectedId: string | null
  compareIds: string[]
  visibleIds: string[]
  quality: string
  cameraRequest: CameraRequest | null
  onCameraApplied: (action: CameraRequest['action']) => void
  onCameraReady: () => void
  fallback: ReactNode
  formatMetric: (u: University) => string
  onSelect: (id: string, additive: boolean) => void
  onClear: () => void
}) {
  const { positions, areas } = useMemo(() => layoutUniversities(universities), [universities])
  const controls = useRef<ComponentRef<typeof OrbitControls>>(null)
  const max = Math.max(...universities.map((u) => u[metric] ?? 0)) || 1
  const labels = useRef<HTMLDivElement>(null!)
  const [reduced, setReduced] = useState(false)
  const low = quality === 'Low' || (quality === 'Auto' && reduced)

  const arcs = useMemo(() => {
    if (!selectedId) return []
    return COLLABORATION_EDGES.filter((e) => e.source === selectedId || e.target === selectedId)
      .filter((e) => positions[e.source] && positions[e.target] && visibleIds.includes(e.source) && visibleIds.includes(e.target))
      .sort((a, b) => b.shared - a.shared)
      .slice(0, 8)
      .map((e) => {
        const a = new Vector3(...positions[e.source])
        const b = new Vector3(...positions[e.target])
        const mid = a.clone().add(b).multiplyScalar(0.5)
        mid.y = 6 + a.distanceTo(b) * 0.35
        const pts = new QuadraticBezierCurve3(a.setY(0.4), mid, b.setY(0.4)).getPoints(40)
        return { key: `${e.source}-${e.target}`, pts, width: 1 + Math.min(e.shared / 80, 3) }
      })
  }, [selectedId, positions, visibleIds])

  return (
    <div className="relative h-full">
      <Canvas shadows={!low} camera={{ position: [...HOME_POSITION], fov: 42 }} onCreated={onCameraReady} dpr={low ? 1 : [1, quality === 'High' ? 2 : 1.4]} onPointerMissed={onClear} fallback={fallback}>
        {quality === 'Auto' && !reduced && <FrameBudget onSlow={() => setReduced(true)} />}
        <color attach="background" args={['#07101d']} />
        <fog attach="fog" args={['#07101d', 78, 145]} />
        <ambientLight intensity={0.45} />
        <hemisphereLight args={['#bfe9ff', '#1a1408', 0.5]} />
        <directionalLight
          position={[18, 30, 12]}
          intensity={1.6}
          color="#ffe7c2"
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-35}
          shadow-camera-right={35}
          shadow-camera-top={35}
          shadow-camera-bottom={-35}
        />

        {/* ground and Nile */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, 0]} receiveShadow>
          <planeGeometry args={[120, 120]} />
          <meshStandardMaterial color="#0b1626" roughness={1} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0.08]} position={[8.5, -0.02, 0]}>
          <planeGeometry args={[1.6, 60]} />
          <meshStandardMaterial color="#1b5c78" emissive="#1b5c78" emissiveIntensity={0.35} roughness={0.2} />
        </mesh>
        <gridHelper args={[120, 60, '#13233a', '#0f1d30']} position={[0, -0.01, 0]} />

        {/* districts with roads */}
        {areas.map(({ name, ...d }) => (
          <group key={name} position={[d.x, 0, d.z]}>
            <mesh position={[0, 0.02, 0]} receiveShadow>
              <boxGeometry args={[d.w + 1.2, 0.08, d.d + 1.2]} />
              <meshStandardMaterial color="#1a2a3f" roughness={0.9} />
            </mesh>
            <mesh position={[0, 0.07, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[d.w + 1.2, 0.35]} />
              <meshStandardMaterial color="#2a3a50" />
            </mesh>
            <mesh position={[0, 0.07, 0]} rotation={[-Math.PI / 2, 0, Math.PI / 2]}>
              <planeGeometry args={[d.d + 1.2, 0.35]} />
              <meshStandardMaterial color="#2a3a50" />
            </mesh>
            {[-1, 1].flatMap((sx) =>
              [-1, 1].map((sz) => (
                <mesh key={`${sx}${sz}`} position={[(sx * (d.w + 0.6)) / 2, 0.5, (sz * (d.d + 0.6)) / 2]}>
                  <cylinderGeometry args={[0.05, 0.05, 0.9, 6]} />
                  <meshStandardMaterial color="#e3b257" emissive="#e3b257" emissiveIntensity={0.9} />
                </mesh>
              )),
            )}
            <Html portal={labels} position={[-d.w / 2, 0.2, d.d / 2 + 1.2]} distanceFactor={30} zIndexRange={[10, 0]}>
              <span className="pointer-events-none whitespace-nowrap font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
                {name}
              </span>
            </Html>
          </group>
        ))}

        {universities.filter((u) => visibleIds.includes(u.id)).map((u) => (
          <CampusBuilding
            key={u.id}
            university={u}
            position={positions[u.id]}
            height={heightFor(u, metric, max)}
            selected={u.id === selectedId}
            compared={compareIds.includes(u.id)}
            dimmed={false}
            label={formatMetric(u)}
            labels={labels}
            onSelect={onSelect}
          />
        ))}

        {arcs.map((a) => (
          <Line key={a.key} points={a.pts} color="#e3b257" lineWidth={a.width} transparent opacity={0.75} />
        ))}

        {!low && <ContactShadows position={[0, 0.01, 0]} opacity={0.4} scale={80} blur={2.4} far={20} frames={1} />}
        <CameraNavigation controls={controls} request={cameraRequest} onApplied={onCameraApplied} positions={visibleIds.map((id) => positions[id])} />
        <OrbitControls
          ref={controls}
          makeDefault
          enableDamping
          maxPolarAngle={Math.PI / 2.15}
          minDistance={14}
          maxDistance={220}
          target={[...HOME_TARGET]}
        />
      </Canvas>
      <div ref={labels} className="pointer-events-none absolute inset-0" />
    </div>
  )
}

function FrameBudget({ onSlow }: { onSlow: () => void }) {
  const sample = useRef({ frames: 0, seconds: 0 })
  useFrame((_, delta) => {
    sample.current.frames += 1
    sample.current.seconds += Math.min(delta, 0.15)
    if (sample.current.frames < 90) return
    if (sample.current.seconds / sample.current.frames > 0.028) onSlow()
    sample.current = { frames: 0, seconds: 0 }
  })
  return null
}

