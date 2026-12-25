/**
 * The same universe seen at an angle: resources raise the ground, rocks stand out of it and every
 * organism floats above as its own patch of cells.  It draws the server frames the flat view draws.
 */
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber'
import { useEffect, useImperativeHandle, useRef, useState, type RefObject } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { WorldRenderer } from './renderer'
import { Scene3D } from './scene3d'
import type { CanvasProps } from './WorldCanvas'

interface SceneProps {
  renderer: WorldRenderer
  version: RefObject<number>
  size: { width: number; height: number }
  selected: number | null
  brushRadius: number | null
  onAct: CanvasProps['onAct']
}

function Scene({ renderer, version, size, selected, brushRadius, onAct }: SceneProps) {
  const { width, height } = size
  const [buffers] = useState(() => new Scene3D(renderer))
  const terrain = useRef<THREE.Mesh>(null)
  const ring = useRef<THREE.Mesh>(null)
  const brush = useRef<THREE.Mesh>(null)
  const pointer = useRef<THREE.Vector3 | null>(null)
  const seen = useRef(-1)

  useEffect(() => () => buffers.dispose(), [buffers])
  // A new ground mesh starts flat: shape it even if no newer frame arrives (a paused universe).
  useEffect(() => {
    seen.current = -1
  }, [width, height])

  useFrame(() => {
    const mesh = terrain.current
    if (!renderer.latest || !mesh) return
    if (seen.current !== version.current) {
      seen.current = version.current
      buffers.shapeGround(mesh.geometry as THREE.PlaneGeometry, width, height)
    }
    const chosen = buffers.placeBodies(performance.now(), width, height, selected)

    const halo = ring.current
    if (halo) {
      halo.visible = chosen !== null
      if (chosen) {
        halo.position.set(chosen.x, chosen.y + 0.1, chosen.z)
        halo.scale.setScalar(chosen.radius + 1.4)
      }
    }
    const aim = brush.current
    if (aim) {
      const at = pointer.current
      aim.visible = at !== null && brushRadius !== null
      if (at && brushRadius !== null) {
        aim.position.set(at.x, at.y + 0.6, at.z)
        aim.scale.setScalar(brushRadius)
      }
    }
  })

  const aimAt = (event: ThreeEvent<PointerEvent>) => {
    pointer.current = event.point
  }
  const aimAway = () => {
    pointer.current = null
  }

  // Clicks on the ground or a rock block.
  const onGround = (event: ThreeEvent<MouseEvent>) => {
    event.stopPropagation()
    if (event.delta > 5) return // that was a drag to turn the view
    const x = event.point.x + width / 2
    const y = event.point.z + height / 2
    onAct(x, y, renderer.pick(x, y))
  }

  // A click on the floating bodies.  Empty corners of a patch fall through to the ground.
  const onBody = (event: ThreeEvent<MouseEvent>) => {
    const x = event.point.x + width / 2
    const y = event.point.z + height / 2
    const id = renderer.pick(x, y)
    if (id === null) return
    event.stopPropagation()
    if (event.delta <= 5) onAct(x, y, id)
  }

  return (
    <>
      <mesh
        key={`${width}x${height}`}
        ref={terrain}
        rotation-x={-Math.PI / 2}
        onClick={onGround}
        onPointerMove={aimAt}
        onPointerOut={aimAway}
      >
        <planeGeometry args={[width, height, Math.round(width / 2), Math.round(height / 2)]} />
        <meshLambertMaterial map={buffers.ground} emissiveMap={buffers.ground} emissive="white" emissiveIntensity={0.45} />
      </mesh>
      <primitive object={buffers.rocks} onClick={onGround} onPointerMove={aimAt} onPointerOut={aimAway} />
      <points geometry={buffers.glows} frustumCulled={false} raycast={() => null}>
        <pointsMaterial
          map={buffers.glow}
          size={9}
          vertexColors
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </points>
      <mesh geometry={buffers.bodies} frustumCulled={false} onClick={onBody}>
        <meshBasicMaterial map={buffers.atlas} transparent depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={ring} rotation-x={-Math.PI / 2} visible={false} raycast={() => null}>
        <ringGeometry args={[1, 1.14, 48]} />
        <meshBasicMaterial color="#e6e6e3" side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={brush} rotation-x={-Math.PI / 2} visible={false} raycast={() => null}>
        <ringGeometry args={[0.94, 1, 48]} />
        <meshBasicMaterial color="#e9b44c" side={THREE.DoubleSide} />
      </mesh>
    </>
  )
}

/** Drag to turn, scroll to zoom, right-drag to move.  Starts far enough back to see the whole world. */
function Orbit({ controlsRef, extent }: { controlsRef: RefObject<OrbitControls | null>; extent: number }) {
  const camera = useThree((state) => state.camera)
  const element = useThree((state) => state.gl.domElement)
  useEffect(() => {
    const controls = new OrbitControls(camera, element)
    // Look slightly toward the near edge so that the whole world sits inside the panel.
    controls.target.set(0, 0, extent * 0.08)
    controls.object.position.set(0, extent * 0.93, extent * 1.11)
    controls.enableDamping = true
    controls.maxPolarAngle = Math.PI * 0.44
    controls.minDistance = 20
    controls.maxDistance = extent * 2.5
    controls.update()
    controls.saveState()
    controlsRef.current = controls
    return () => {
      controls.dispose()
      controlsRef.current = null
    }
  }, [camera, element, controlsRef, extent])
  useFrame(() => {
    controlsRef.current?.update()
  })
  return null
}

export default function World3D({ ref, subscribe, selected, brushRadius, crosshair, label, onAct }: CanvasProps) {
  const [renderer] = useState(() => new WorldRenderer())
  const [supported] = useState(() => Boolean(document.createElement('canvas').getContext('webgl2')))
  const [size, setSize] = useState({ width: 96, height: 96 })
  const version = useRef(0)
  const controls = useRef<OrbitControls | null>(null)

  useEffect(
    () =>
      subscribe((frame) => {
        renderer.accept(frame, performance.now())
        version.current += 1
        const world = renderer.world
        setSize((current) => (current.width === world.width && current.height === world.height ? current : world))
      }),
    [subscribe, renderer],
  )

  const shift = (dx: number, dz: number) => {
    const orbit = controls.current
    if (!orbit) return
    const move = new THREE.Vector3(dx, 0, dz)
    orbit.target.add(move)
    orbit.object.position.add(move)
  }

  const approach = (factor: number) => {
    const orbit = controls.current
    if (!orbit) return
    orbit.object.position.sub(orbit.target).multiplyScalar(factor).add(orbit.target)
  }

  useImperativeHandle(ref, () => ({
    zoomBy: (factor) => approach(1 / factor),
    resetView: () => controls.current?.reset(),
    focusOn: (x, y) => {
      const orbit = controls.current
      if (!orbit) return
      shift(x - size.width / 2 - orbit.target.x, y - size.height / 2 - orbit.target.z)
      const distance = orbit.object.position.distanceTo(orbit.target)
      if (distance > 60) approach(60 / distance)
    },
    pan: (dx, dy) => shift(dx * (size.width / 12), dy * (size.height / 12)),
  }))

  if (!supported) {
    return (
      <div className="absolute inset-0 grid place-items-center p-8 text-center text-[13px] text-ink-2">
        This browser cannot draw the 3D view (WebGL 2 is unavailable). Switch back to the flat map.
      </div>
    )
  }

  return (
    <div
      className="absolute inset-0"
      role="application"
      tabIndex={0}
      aria-label={label}
      style={{ cursor: crosshair ? 'crosshair' : 'grab' }}
    >
      <Canvas flat dpr={[1, 1.5]} camera={{ fov: 40, near: 1, far: 2000 }}>
        <color attach="background" args={['#0b0c0c']} />
        <ambientLight intensity={1.1} />
        <directionalLight position={[-50, 70, 20]} intensity={1.6} />
        <Orbit controlsRef={controls} extent={Math.max(size.width, size.height)} />
        <Scene
          renderer={renderer}
          version={version}
          size={size}
          selected={selected}
          brushRadius={brushRadius}
          onAct={onAct}
        />
      </Canvas>
    </div>
  )
}
