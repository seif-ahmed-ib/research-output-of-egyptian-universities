'use client'

import { useRef, useState, type RefObject } from 'react'
import { useFrame, type ThreeEvent } from '@react-three/fiber'
import { Html } from '@react-three/drei'
import type { Group } from 'three'
import type { University } from '@/lib/data/types'
import { CLASS_COLORS } from '@/lib/data/adapter'

const STONE = '#c9b99a'
const STONE_DARK = '#8a7c63'

export function CampusBuilding({
  university,
  position,
  height,
  selected,
  compared,
  dimmed,
  label,
  labels,
  onSelect,
}: {
  university: University
  position: [number, number, number]
  height: number
  selected: boolean
  compared: boolean
  dimmed: boolean
  label: string
  labels: RefObject<HTMLDivElement>
  onSelect: (id: string, additive: boolean) => void
}) {
  const tower = useRef<Group>(null)
  const roof = useRef<Group>(null)
  const current = useRef(height)
  const [hovered, setHovered] = useState(false)
  const color = CLASS_COLORS[university.classification]

  useFrame((_, dt) => {
    current.current += (height - current.current) * Math.min(1, dt * 4)
    if (tower.current) tower.current.scale.y = current.current
    if (roof.current) roof.current.position.y = 0.35 + current.current
  })

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation()
    onSelect(university.id, e.shiftKey)
  }

  const opacity = dimmed ? 0.25 : 1
  const emissive = selected || hovered ? 0.55 : compared ? 0.35 : 0.12
  const columns = university.classification === 'Public' || university.classification === 'Al-Azhar'

  return (
    <group
      position={position}
      onClick={handleClick}
      onPointerOver={(e) => {
        e.stopPropagation()
        setHovered(true)
        document.body.style.cursor = 'pointer'
      }}
      onPointerOut={() => {
        setHovered(false)
        document.body.style.cursor = 'auto'
      }}
    >
      {/* podium */}
      <mesh position={[0, 0.17, 0]} castShadow receiveShadow>
        <boxGeometry args={[2.2, 0.34, 2.2]} />
        <meshStandardMaterial color={STONE} roughness={0.85} transparent opacity={opacity} />
      </mesh>
      <mesh position={[0, 0.36, 1.18]} receiveShadow>
        <boxGeometry args={[0.9, 0.06, 0.3]} />
        <meshStandardMaterial color={STONE_DARK} transparent opacity={opacity} />
      </mesh>

      {/* tower scaled by metric */}
      <group ref={tower} position={[0, 0.34, 0]}>
        <mesh position={[0, 0.5, 0]} castShadow>
          <boxGeometry args={[1.3, 1, 1.3]} />
          <meshStandardMaterial
            color="#14243a"
            emissive={color}
            emissiveIntensity={emissive}
            metalness={0.3}
            roughness={0.4}
            transparent
            opacity={opacity}
          />
        </mesh>
        {[-0.66, 0.66].map((x) => (
          <mesh key={x} position={[x, 0.5, 0]}>
            <boxGeometry args={[0.04, 1, 1.32]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} transparent opacity={opacity} />
          </mesh>
        ))}
      </group>

      {/* colonnade for older public institutions */}
      {columns &&
        [-0.75, -0.25, 0.25, 0.75].map((x) => (
          <mesh key={x} position={[x, 0.75, 0.95]} castShadow>
            <cylinderGeometry args={[0.07, 0.08, 0.8, 10]} />
            <meshStandardMaterial color={STONE} roughness={0.7} transparent opacity={opacity} />
          </mesh>
        ))}
      {columns && (
        <mesh position={[0, 1.2, 0.95]} castShadow>
          <boxGeometry args={[1.9, 0.1, 0.35]} />
          <meshStandardMaterial color={STONE} transparent opacity={opacity} />
        </mesh>
      )}

      {/* roof varies by classification */}
      <group ref={roof}>
        {university.classification === 'Public' && (
          <mesh castShadow>
            <sphereGeometry args={[0.5, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
            <meshStandardMaterial color={STONE} roughness={0.6} transparent opacity={opacity} />
          </mesh>
        )}
        {university.classification === 'Al-Azhar' && (
          <>
            <mesh castShadow>
              <sphereGeometry args={[0.45, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
              <meshStandardMaterial color={color} metalness={0.6} roughness={0.3} transparent opacity={opacity} />
            </mesh>
            <mesh position={[0.55, 0.4, 0.55]} castShadow>
              <cylinderGeometry args={[0.06, 0.08, 1.1, 8]} />
              <meshStandardMaterial color={STONE} transparent opacity={opacity} />
            </mesh>
          </>
        )}
        {university.classification === 'National' && (
          <mesh castShadow position={[0, 0.2, 0]} rotation={[0, Math.PI / 4, 0]}>
            <coneGeometry args={[0.75, 0.75, 4]} />
            <meshStandardMaterial color={color} metalness={0.4} roughness={0.35} transparent opacity={opacity} />
          </mesh>
        )}
        {university.classification === 'Private' && (
          <mesh castShadow position={[0, 0.05, 0]}>
            <torusGeometry args={[0.45, 0.06, 8, 32]} />
            <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} transparent opacity={opacity} />
          </mesh>
        )}
        {university.classification === 'Technological' &&
          [-0.4, 0, 0.4].map((x) => (
            <mesh key={x} position={[x, 0.12, 0]} rotation={[0, 0, Math.PI / 5]} castShadow>
              <boxGeometry args={[0.36, 0.08, 1.2]} />
              <meshStandardMaterial color={color} transparent opacity={opacity} />
            </mesh>
          ))}
      </group>

      {/* selection ring */}
      {(selected || compared) && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
          <ringGeometry args={[1.45, 1.6, 48]} />
          <meshBasicMaterial color={selected ? '#e3b257' : '#2dd4bf'} />
        </mesh>
      )}

      {(hovered || selected || compared) && <Html portal={labels} position={[0, height + 1.4, 0]} center distanceFactor={22} zIndexRange={[20, 0]}>
        <div
          data-campus-label
          className="pointer-events-none whitespace-nowrap rounded-md border border-border bg-popover/95 px-2.5 py-1.5 text-center shadow-lg transition-opacity duration-150"
        >
          <div className="text-xs font-semibold text-foreground">{university.short}</div>
          <div className="font-mono text-[10px] text-muted-foreground">{label}</div>
        </div>
      </Html>}
    </group>
  )
}

