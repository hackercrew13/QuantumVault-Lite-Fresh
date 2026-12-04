import { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import type { Group, PointLight } from "three";

function makeSpherePoints(count: number, radius: number) {
  const positions = new Float32Array(count * 3);
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));

  for (let index = 0; index < count; index += 1) {
    const y = 1 - (index / (count - 1)) * 2;
    const ringRadius = Math.sqrt(1 - y * y);
    const angle = goldenAngle * index;
    positions[index * 3] = Math.cos(angle) * ringRadius * radius;
    positions[index * 3 + 1] = y * radius;
    positions[index * 3 + 2] = Math.sin(angle) * ringRadius * radius;
  }

  return positions;
}

function makeConnections(points: Float32Array, count: number) {
  const segments: number[] = [];
  const maxDistanceSquared = 0.2;

  for (let first = 0; first < count; first += 1) {
    const firstOffset = first * 3;
    for (let second = first + 1; second < count; second += 1) {
      const secondOffset = second * 3;
      const dx = points[firstOffset] - points[secondOffset];
      const dy = points[firstOffset + 1] - points[secondOffset + 1];
      const dz = points[firstOffset + 2] - points[secondOffset + 2];
      if (dx * dx + dy * dy + dz * dz < maxDistanceSquared) {
        segments.push(
          points[firstOffset],
          points[firstOffset + 1],
          points[firstOffset + 2],
          points[secondOffset],
          points[secondOffset + 1],
          points[secondOffset + 2],
        );
      }
    }
  }

  return new Float32Array(segments);
}

function QuantumCore({ reducedMotion }: { reducedMotion: boolean }) {
  const group = useRef<Group>(null);
  const light = useRef<PointLight>(null);
  const pointCount = 180;
  const points = useMemo(() => makeSpherePoints(pointCount, 1.45), []);
  const connections = useMemo(() => makeConnections(points, pointCount), [points]);

  useFrame((state, delta) => {
    if (group.current && !reducedMotion) {
      group.current.rotation.y += delta * 0.09;
      group.current.rotation.x = Math.sin(state.clock.elapsedTime * 0.16) * 0.08;
    }
    if (light.current) {
      light.current.position.set(
        state.pointer.x * 2.5,
        state.pointer.y * 2.5,
        2.7,
      );
    }
    state.camera.position.x += (state.pointer.x * 0.28 - state.camera.position.x) * 0.025;
    state.camera.position.y += (state.pointer.y * 0.2 - state.camera.position.y) * 0.025;
    state.camera.lookAt(0, 0, 0);
  });

  return (
    <>
      <ambientLight intensity={0.55} />
      <pointLight ref={light} color="#63d9ff" intensity={20} distance={7} />
      <pointLight color="#6a70ff" intensity={8} position={[-3, -2, -2]} distance={6} />
      <group ref={group}>
        <mesh>
          <icosahedronGeometry args={[0.78, 4]} />
          <meshPhysicalMaterial
            color="#1c4e9a"
            emissive="#153b8d"
            emissiveIntensity={0.8}
            metalness={0.7}
            roughness={0.24}
            transparent
            opacity={0.72}
          />
        </mesh>
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[points, 3]} count={pointCount} />
          </bufferGeometry>
          <pointsMaterial
            color="#a8efff"
            size={0.035}
            sizeAttenuation
            transparent
            opacity={0.95}
          />
        </points>
        <lineSegments>
          <bufferGeometry>
            <bufferAttribute
              attach="attributes-position"
              args={[connections, 3]}
              count={connections.length / 3}
            />
          </bufferGeometry>
          <lineBasicMaterial color="#4d9dff" transparent opacity={0.24} />
        </lineSegments>
      </group>
    </>
  );
}

export default function QuantumScene({
  reducedMotion,
}: {
  reducedMotion: boolean;
}) {
  return (
    <div className="absolute inset-0" aria-hidden="true">
      <Canvas
        camera={{ position: [0, 0, 5], fov: 42 }}
        dpr={[1, 1.4]}
        gl={{ alpha: true, antialias: false, powerPreference: "low-power" }}
        frameloop={reducedMotion ? "demand" : "always"}
      >
        <QuantumCore reducedMotion={reducedMotion} />
      </Canvas>
    </div>
  );
}
