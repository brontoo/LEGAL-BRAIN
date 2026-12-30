"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import registry from "@/lib/intelligent-office.json";
import { useWords, useWorkspaceLocale } from "./workspace-locale";

type State = "working" | "waiting" | "blocked" | "stale" | "idle";

type Agent = {
  agent: string;
  active: number;
  state?: State;
  task?: string | null;
  blocked?: number;
  since?: string | null;
};

type Person = {
  key: string;
  name: string;
  role: string;
  state: State;
  active: number;
  x: number;
  z: number;
};

const DESKS: Array<{ key: string; x: number; z: number; rotation: number }> = [
  { key: "library", x: -6.2, z: -1.4, rotation: Math.PI },
  { key: "drafter", x: -2.2, z: -1.4, rotation: Math.PI },
  { key: "inspector", x: 2.2, z: -1.4, rotation: Math.PI },
  { key: "contract_counsel", x: -6.2, z: 2.6, rotation: Math.PI },
  { key: "litigation_strategist", x: -2.2, z: 2.6, rotation: Math.PI },
  { key: "mail_courier", x: 2.2, z: 2.6, rotation: Math.PI },
];

/** لافتة نصية على لوحة: خامة رسم على قماش، بلا أي ملف صورة أو خدمة خارجية. */
function plate(draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void, w = 512, h = 128) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#faf7f1";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#c9bfae";
    ctx.lineWidth = 4;
    ctx.strokeRect(6, 6, w - 12, h - 12);
    draw(ctx, w, h);
  }
  return canvas;
}

function label(text: string, size = 64) {
  return plate((ctx, w, h) => {
    ctx.fillStyle = "#2b2b2b";
    ctx.font = `600 ${size}px system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.direction = "rtl";
    ctx.fillText(text, w / 2, h / 2 + 4);
  });
}

export function OfficeRoom() {
  const t = useWords();
  const locale = useWorkspaceLocale();
  const mount = useRef<HTMLDivElement>(null);
  const [people, setPeople] = useState<Person[]>([]);
  const [selected, setSelected] = useState<Person | null>(null);
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/enterprise/office/status", { cache: "no-store", signal: controller.signal })
      .then(response => (response.ok ? response.json() : null))
      .then((payload: { agents?: Agent[] } | null) => {
        if (!payload?.agents) return;
        const byKey = new Map(payload.agents.map(item => [item.agent, item]));
        setPeople(DESKS.map(desk => {
          const agent = byKey.get(desk.key);
          const entry = registry[desk.key as keyof typeof registry];
          return {
            key: desk.key,
            name: entry?.name?.[locale] ?? desk.key,
            role: entry?.role?.[locale] ?? "",
            state: agent?.state ?? "idle",
            active: agent?.active ?? 0,
            x: desk.x,
            z: desk.z,
          };
        }));
      })
      .catch(() => { /* بلا جلسة: الغرفة تبقى بلا حالات */ });
    return () => controller.abort();
  }, [locale]);

  useEffect(() => {
    const host = mount.current;
    if (!host) return;
    const weak = window.matchMedia("(prefers-reduced-motion: reduce)").matches || window.innerWidth < 760;
    if (weak) {
      const id = setTimeout(() => setFailed(true), 0);
      return () => clearTimeout(id);
    }
    let dispose = () => {};
    let cancelled = false;

    import("three").then(THREE => {
      if (cancelled || !host) return;
      let renderer: import("three").WebGLRenderer;
      try {
        renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
      } catch {
        setFailed(true);
        return;
      }
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(host.clientWidth, host.clientHeight);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      host.appendChild(renderer.domElement);

      const scene = new THREE.Scene();
      scene.background = new THREE.Color("#efece6");
      scene.fog = new THREE.Fog("#efece6", 24, 42);

      const camera = new THREE.PerspectiveCamera(46, host.clientWidth / host.clientHeight, 0.1, 120);
      camera.position.set(1.6, 1.85, 8.6);
      camera.lookAt(0, 1.35, -2);

      scene.add(new THREE.HemisphereLight("#ffffff", "#cfc6b8", 1.15));
      const sun = new THREE.DirectionalLight("#fff4e2", 1.35);
      sun.position.set(6, 12, 8);
      scene.add(sun);
      const warm = new THREE.PointLight("#ffd9a8", 18, 18, 2);
      warm.position.set(-8, 3.4, -6);
      scene.add(warm);

      const mat = (color: string, roughness = 0.85) =>
        new THREE.MeshStandardMaterial({ color, roughness, metalness: 0.04 });
      const wood = mat("#b78b5e");
      const dark = mat("#5d4633");
      const wall = mat("#f6f3ee", 0.95);
      const fabric = mat("#43536b");

      type Material = import("three").Material;
      const box = (w: number, h: number, d: number, material: Material, x: number, y: number, z: number) => {
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
        mesh.position.set(x, y, z);
        scene.add(mesh);
        return mesh;
      };

      // الأرضية والسجاد والجدران
      box(26, 0.2, 20, mat("#e6e0d5", 0.95), 0, -0.1, 0);
      box(20, 0.06, 9, mat("#d9cfc0", 1), -1, 0.02, 0.4);
      box(26, 4.6, 0.3, wall, 0, 2.3, -9.6);
      box(0.3, 4.6, 20, wall, -12.6, 2.3, 0);
      box(0.3, 4.6, 20, wall, 12.6, 2.3, 0);
      box(26, 0.18, 0.12, mat("#cfc6b8"), 0, 0.12, -9.4);
      // إضاءة سقف هادئة: ألواح مضيئة بلا أي خرائط ظلال
      const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(25, 19), mat("#fbf9f5", 1));
      ceiling.rotation.x = Math.PI / 2;
      ceiling.position.y = 4.5;
      scene.add(ceiling);
      const glow = new THREE.MeshBasicMaterial({ color: "#fff6e6" });
      [-6, 0, 6].forEach(x => box(4.2, 0.06, 1.2, glow, x, 4.3, -2));

      const sign = (text: string, x: number, y: number, z: number, w: number, size = 64) => {
        const texture = new THREE.CanvasTexture(label(text, size));
        texture.colorSpace = THREE.SRGBColorSpace;
        const panel = new THREE.Mesh(new THREE.PlaneGeometry(w, w / 4), new THREE.MeshBasicMaterial({ map: texture }));
        panel.position.set(x, y, z);
        scene.add(panel);
        return panel;
      };

      // الاستقبال: مكتب وسكرتيرة ولافتة
      box(3.6, 1.05, 0.9, wood, 7.6, 0.52, 6.4);
      box(3.9, 0.08, 1.1, dark, 7.6, 1.09, 6.4);
      sign("الاستقبال", 7.6, 3.2, -9.35, 4.2, 76);
      // منطقة انتظار
      [-1.4, 1.4].forEach(offset => box(2.2, 0.5, 0.9, fabric, 9.4 + offset * 0.15, 0.32, 2.4 + offset));
      // ركن الشاي والقهوة
      box(3.2, 1.0, 1.1, mat("#8f9b8a"), -9.4, 0.5, 5.2);
      box(3.4, 0.08, 1.2, mat("#f2f0ea"), -9.4, 1.03, 5.2);
      sign("الشاي والقهوة", -9.4, 3.0, -9.35, 4.4, 58);
      // أرفف الملفات
      [-9.6, -8.4].forEach((x, index) => box(1.0, 2.6, 0.5, dark, x, 1.3, -8.4 + index * 0.1));

      // مكاتب الاختصاصيين
      DESKS.forEach(desk => {
        box(2.6, 0.08, 1.3, dark, desk.x, 1.02, desk.z);
        box(2.4, 0.9, 0.1, wood, desk.x, 0.5, desk.z - 0.55);
        const entry = registry[desk.key as keyof typeof registry];
        const name = entry?.name?.[locale] ?? desk.key;
        const plate3d = sign(name, desk.x, 1.08, desk.z + 0.52, 2.1, 50);
        plate3d.rotation.x = -Math.PI / 2;
      });

      // مكتب المدير: حجرة مستقلة بلافتة واضحة
      box(0.2, 3.2, 7.2, mat("#dfe6e2", 0.6), 6.4, 1.6, -3.6);
      box(4.6, 0.09, 2.0, dark, 9.4, 1.02, -4.2);
      box(4.2, 0.95, 0.12, wood, 9.4, 0.5, -5.0);
      box(1.1, 1.5, 1.1, mat("#3f3a34"), 9.4, 0.75, -2.6);
      const directorSign = sign("مكتب المدير / أحمد عيد", 12.42, 2.8, -4.2, 6.4, 54);
      directorSign.rotation.y = -Math.PI / 2;

      type Figure = { group: import("three").Group; base: number; phase: number };
      const figure = (color: string, x: number, z: number, sitting: boolean) => {
        const group = new THREE.Group();
        const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.26, sitting ? 0.5 : 0.72, 6, 12), mat(color, 0.7));
        body.position.y = sitting ? 0.78 : 0.95;
        group.add(body);
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.21, 18, 14), mat("#e8c9a8", 0.75));
        head.position.y = sitting ? 1.36 : 1.66;
        group.add(head);
        group.position.set(x, 0, z);
        scene.add(group);
        return group;
      };

      const staff: Figure[] = [];
      DESKS.forEach((desk, index) => {
        const person = figure(["#43536b", "#6b4f7a", "#8a6a3f"][index % 3], desk.x, desk.z - 0.85, true);
        staff.push({ group: person, base: desk.z - 0.85, phase: index * 1.7 });
      });
      const secretary = figure("#7a5a86", 7.6, 7.3, true);
      const waiter = figure("#8a5a3f", -7.4, 4.6, false);
      waiter.add(new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.05, 0.4), mat("#e7e2d8")));
      const waiterTray = waiter.children[2];
      if (waiterTray) waiterTray.position.set(0, 1.18, 0.24);

      const raycaster = new THREE.Raycaster();
      const pointer = new THREE.Vector2();
      let dragStart: { x: number; y: number } | null = null;
      let yaw = 0.06;
      let pitch = 0.16;
      const radius = 13.5;

      const place = () => {
        camera.position.set(
          Math.sin(yaw) * radius * Math.cos(pitch),
          1.65 + Math.sin(pitch) * radius,
          Math.cos(yaw) * radius * Math.cos(pitch) - 3,
        );
        camera.lookAt(0, 1.35, -2);
      };
      place();

      const onPointerDown = (event: PointerEvent) => {
        dragStart = { x: event.clientX, y: event.clientY };
      };
      const onPointerMove = (event: PointerEvent) => {
        if (!dragStart) return;
        yaw -= (event.clientX - dragStart.x) * 0.005;
        pitch = Math.min(0.85, Math.max(0.12, pitch + (event.clientY - dragStart.y) * 0.004));
        dragStart = { x: event.clientX, y: event.clientY };
        place();
      };
      const onPointerUp = (event: PointerEvent) => {
        const moved = dragStart && (Math.abs(event.clientX - dragStart.x) > 3 || Math.abs(event.clientY - dragStart.y) > 3);
        dragStart = null;
        if (moved) return;
        const rect = renderer.domElement.getBoundingClientRect();
        pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1);
        raycaster.setFromCamera(pointer, camera);
        const hit = raycaster.intersectObjects(staff.map(item => item.group), true)[0];
        if (!hit) return;
        const group = staff.find(item => {
          let node: import("three").Object3D | null = hit.object;
          while (node) {
            if (node === item.group) return true;
            node = node.parent;
          }
          return false;
        });
        const index = group ? staff.indexOf(group) : -1;
        if (index >= 0) setSelected(prev => prev?.key === DESKS[index].key ? null : {
          key: DESKS[index].key,
          name: registry[DESKS[index].key as keyof typeof registry]?.name?.[locale] ?? DESKS[index].key,
          role: registry[DESKS[index].key as keyof typeof registry]?.role?.[locale] ?? "",
          state: "idle",
          active: 0,
          x: DESKS[index].x,
          z: DESKS[index].z,
        });
      };

      renderer.domElement.addEventListener("pointerdown", onPointerDown);
      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", onPointerUp);

      let frame = 0;
      const clock = new THREE.Clock();
      const animate = () => {
        frame = requestAnimationFrame(animate);
        const time = clock.getElapsedTime();
        // حركة محيطة هادئة: السكرتيرة تتنفّس، والقاتل يمشي بمسار ثابت.
        secretary.position.y = Math.sin(time * 1.1) * 0.02;
        const path = time * 0.22;
        waiter.position.set(-7.4 + Math.cos(path) * 1.6, 0, 4.6 + Math.sin(path) * 1.4);
        waiter.rotation.y = -path + Math.PI / 2;
        staff.forEach(item => { item.group.position.y = Math.sin(time * 1.4 + item.phase) * 0.012; });
        renderer.render(scene, camera);
      };
      animate();
      setReady(true);

      const resize = () => {
        if (!host) return;
        renderer.setSize(host.clientWidth, host.clientHeight);
        camera.aspect = host.clientWidth / host.clientHeight;
        camera.updateProjectionMatrix();
      };
      window.addEventListener("resize", resize);

      dispose = () => {
        cancelAnimationFrame(frame);
        window.removeEventListener("resize", resize);
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", onPointerUp);
        renderer.domElement.removeEventListener("pointerdown", onPointerDown);
        renderer.dispose();
        scene.traverse(object => {
          const mesh = object as import("three").Mesh;
          if (mesh.geometry) mesh.geometry.dispose();
          const material = mesh.material as import("three").Material | import("three").Material[] | undefined;
          if (Array.isArray(material)) material.forEach(item => item.dispose());
          else material?.dispose();
        });
        host.replaceChildren();
      };
    }).catch(() => setFailed(true));

    return () => { cancelled = true; dispose(); };
  }, [locale]);

  const member = selected ? people.find(item => item.key === selected.key) ?? selected : null;

  return <div className="lb-room">
    <div className="lb-room-head">
      <div>
        <h1>{t(["The office", "المكتب"])}</h1>
        <p>{t([
          "Reception, the specialists' desks, the tea corner and the director's office. Drag to look around, click a specialist to see their work.",
          "الاستقبال ومكاتب الاختصاصيين وركن الشاي والقهوة ومكتب المدير. اسحب للنظر حولك، واضغط على أي اختصاصي لترى عمله.",
        ])}</p>
      </div>
      <Link href="/office" className="lb-textlink">{t(["Specialist list", "قائمة الاختصاصيين"])}</Link>
    </div>
    {failed
      ? <div className="lb-room-fallback">
        <p>{t([
          "This device does not show the 3D room, so the list is here instead.",
          "جهازك لا يعرض الغرفة ثلاثية الأبعاد، فالقائمة هي البديل.",
        ])}</p>
        <Link className="lb-button lb-button-dark" href="/office">{t(["Open the specialists", "افتح الاختصاصيين"])}</Link>
      </div>
      : <div className="lb-room-canvas" ref={mount} role="img"
        aria-label={t(["Three-dimensional view of the office", "منظر ثلاثي الأبعاد للمكتب"])}/>}
    {!failed && !ready && <p className="lb-room-loading">{t(["Building the room…", "جارٍ بناء الغرفة…"])}</p>}
    {member && <aside className="lb-drawer" role="dialog" aria-label={member.name}>
      <button type="button" className="lb-drawer-close" aria-label={t(["Close", "إغلاق"])} onClick={() => setSelected(null)}>×</button>
      <h2>{member.name}</h2>
      <p>{member.role}</p>
      <dl className="lb-drawer-facts">
        <div><dt>{t(["Open work", "الأعمال المفتوحة"])}</dt><dd>{member.active}</dd></div>
        <div><dt>{t(["State", "الحالة"])}</dt><dd>{member.state}</dd></div>
      </dl>
      <Link className="lb-button lb-button-dark" href={"/office/" + member.key}>
        {t(["Open the workflow", "افتح مسار العمل"])}
      </Link>
    </aside>}
  </div>;
}
