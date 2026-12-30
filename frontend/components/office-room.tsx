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
};

const stateWord: Record<State, readonly [string, string]> = {
  working: ["Working now", "يعمل الآن"],
  waiting: ["Waiting for you", "ينتظر موافقتك"],
  blocked: ["Behind", "متأخر"],
  stale: ["State not updated", "بيانات قديمة"],
  idle: ["No open work", "لا عمل مفتوح"],
};

const DESKS: Array<{ key: string; x: number; z: number }> = [
  { key: "library", x: -6.4, z: -4.6 },
  { key: "drafter", x: -2.4, z: -4.6 },
  { key: "inspector", x: 1.6, z: -4.6 },
  { key: "contract_counsel", x: -6.4, z: -1.1 },
  { key: "litigation_strategist", x: -2.4, z: -1.1 },
  { key: "mail_courier", x: 1.6, z: -1.1 },
];

/** خامة مرسومة على قماش: بلا ملفات ولا خدمات، وتُعاد بلا حدود. */
function texture(
  draw: (ctx: CanvasRenderingContext2D, size: number) => void,
  repeat: [number, number] = [1, 1],
  size = 128,
) {
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) draw(ctx, size);
  return { canvas, repeat };
}

function woodDraw(ctx: CanvasRenderingContext2D, size: number) {
  ctx.fillStyle = "#b98a5a";
  ctx.fillRect(0, 0, size, size);
  for (let line = 0; line < 26; line += 1) {
    ctx.strokeStyle = line % 3 === 0 ? "rgba(96,63,36,.35)" : "rgba(139,98,60,.22)";
    ctx.lineWidth = 1 + (line % 2);
    ctx.beginPath();
    const y = (line / 26) * size + Math.sin(line) * 1.6;
    ctx.moveTo(0, y);
    ctx.bezierCurveTo(size * 0.3, y + 2.4, size * 0.6, y - 2.4, size, y + 0.8);
    ctx.stroke();
  }
}

function carpetDraw(ctx: CanvasRenderingContext2D, size: number) {
  ctx.fillStyle = "#d6cec0";
  ctx.fillRect(0, 0, size, size);
  for (let dot = 0; dot < 900; dot += 1) {
    ctx.fillStyle = dot % 3 ? "rgba(255,255,255,.09)" : "rgba(120,110,96,.08)";
    ctx.fillRect((dot * 37) % size, (dot * 61) % size, 2, 2);
  }
}

/** لافتة نصية على لوحة، بخط النظام — لا ملفات صور ولا خطوط تُرخَّص. */
function signTexture(text: string, size = 72) {
  const canvas = document.createElement("canvas");
  canvas.width = 640;
  canvas.height = 160;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#fbf8f2";
    ctx.fillRect(0, 0, 640, 160);
    ctx.strokeStyle = "#c2b6a2";
    ctx.lineWidth = 5;
    ctx.strokeRect(8, 8, 624, 144);
    ctx.fillStyle = "#2a2a2a";
    ctx.font = `600 ${size}px "Noto Kufi Arabic", "Amiri", system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.direction = "rtl";
    ctx.fillText(text, 320, 84);
  }
  return canvas;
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

    const fonts = document.fonts ? document.fonts.ready.catch(() => undefined) : Promise.resolve(undefined);
    fonts.then(() => import("three")).then(THREE => {
      if (cancelled || !host) return;
      let renderer: import("three").WebGLRenderer;
      try {
        renderer = new THREE.WebGLRenderer({ antialias: true });
      } catch {
        setFailed(true);
        return;
      }
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(host.clientWidth, host.clientHeight);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      // الظل ونطاق الألوان السينمائي: أكبر فرق بصري بأقل تكلفة.
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 0.88;
      host.appendChild(renderer.domElement);

      const scene = new THREE.Scene();
      scene.background = new THREE.Color("#e9e5dd");
      scene.fog = new THREE.Fog("#e9e5dd", 26, 44);

      const camera = new THREE.PerspectiveCamera(48, host.clientWidth / host.clientHeight, 0.1, 140);

      scene.add(new THREE.HemisphereLight("#ffffff", "#a89a86", 0.34));
      const sun = new THREE.DirectionalLight("#ffe9c8", 2.0);
      sun.position.set(6, 12, 8);
      sun.castShadow = true;
      sun.shadow.mapSize.set(2048, 2048);
      sun.shadow.camera.left = -14;
      sun.shadow.camera.right = 14;
      sun.shadow.camera.top = 14;
      sun.shadow.camera.bottom = -14;
      sun.shadow.camera.near = 1;
      sun.shadow.camera.far = 40;
      sun.shadow.bias = -0.0004;
      sun.shadow.normalBias = 0.02;
      scene.add(sun);
      const fill = new THREE.DirectionalLight("#e6eefc", 0.22);
      fill.position.set(-7, 6, -6);
      scene.add(fill);
      // انعكاس محيطي حقيقي (غرفة استوديو مبنية داخل three نفسه): يعطي الخامات لمعاناً وحياة.
      void (async () => {
        try {
          const { RoomEnvironment } = await import("three/examples/jsm/environments/RoomEnvironment.js");
          const pmrem = new THREE.PMREMGenerator(renderer);
          scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
          scene.environmentIntensity = 0.32;
        } catch {
          // البيئة تحسين لا شرط: الغرفة تُرسم بدونها.
        }
      })();

      const plain = (color: string, roughness = 0.9) =>
        new THREE.MeshStandardMaterial({ color, roughness, metalness: 0.03 });
      const grain = texture(woodDraw, [1, 1]);
      const woodTexture = new THREE.CanvasTexture(grain.canvas);
      woodTexture.wrapS = woodTexture.wrapT = THREE.RepeatWrapping;
      woodTexture.colorSpace = THREE.SRGBColorSpace;
      const wood = new THREE.MeshStandardMaterial({ map: woodTexture, roughness: 0.62, metalness: 0.04 });
      const carpetMap = texture(carpetDraw, [1, 1]);
      const carpetTexture = new THREE.CanvasTexture(carpetMap.canvas);
      carpetTexture.wrapS = carpetTexture.wrapT = THREE.RepeatWrapping;
      carpetTexture.repeat.set(7, 5);
      carpetTexture.colorSpace = THREE.SRGBColorSpace;
      const carpet = new THREE.MeshStandardMaterial({ map: carpetTexture, roughness: 1 });
      const wall = plain("#e7e0d3", 0.95);
      const dark = plain("#4b3a2c");
      const metal = new THREE.MeshStandardMaterial({ color: "#8d9096", roughness: 0.45, metalness: 0.35 });
      const glass = new THREE.MeshStandardMaterial({
        color: "#cfdcd8", roughness: 0.12, metalness: 0.05, transparent: true, opacity: 0.28,
      });
      const leaf = plain("#4f7350", 0.95);
      const skin = plain("#e6c3a0", 0.8);

      const add = (mesh: import("three").Mesh, x: number, y: number, z: number, rotY = 0) => {
        mesh.position.set(x, y, z);
        mesh.rotation.y = rotY;
        scene.add(mesh);
        return mesh;
      };
      const box = (w: number, h: number, d: number, material: import("three").Material, x: number, y: number, z: number, rotY = 0) =>
        add(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material), x, y, z, rotY);

      // ── الغرفة: أرضية وسجاد وجدران وسقف ──────────────────────────────────
      add(new THREE.Mesh(new THREE.PlaneGeometry(24, 18), carpet), 0, 0, 0).rotation.x = -Math.PI / 2;
      add(new THREE.Mesh(new THREE.PlaneGeometry(13, 8.6), plain("#bdb2a1", 1)), -2.4, 0.02, -2.9).rotation.x = -Math.PI / 2;
      box(24, 4.8, 0.3, wall, 0, 2.4, -9);
      box(0.3, 4.8, 18, wall, -12, 2.4, 0);
      box(0.3, 4.8, 18, wall, 12, 2.4, 0);
      box(24, 0.14, 0.1, dark, 0, 0.07, -8.82);
      const lamp = new THREE.MeshBasicMaterial({ color: "#fff4e0" });
      [-7.5, -2.5, 2.5, 7.5].forEach(x => box(3.4, 0.07, 0.9, lamp, x, 4.3, -2));

      const label = (text: string, x: number, y: number, z: number, w: number, rotY = 0, size = 72) => {
        const map = new THREE.CanvasTexture(signTexture(text, size));
        map.colorSpace = THREE.SRGBColorSpace;
        const panel = new THREE.Mesh(new THREE.PlaneGeometry(w, w / 4), new THREE.MeshBasicMaterial({ map }));
        return add(panel, x, y, z, rotY);
      };

      const plant = (x: number, z: number, scale = 1) => {
        box(0.5 * scale, 0.42 * scale, 0.5 * scale, plain("#8d8577", 0.95), x, 0.21 * scale, z);
        for (let leafIndex = 0; leafIndex < 5; leafIndex += 1) {
          const blob = new THREE.Mesh(new THREE.SphereGeometry(0.3 * scale, 12, 10), leaf);
          add(blob, x + Math.cos(leafIndex * 1.3) * 0.16 * scale, (0.6 + (leafIndex % 3) * 0.18) * scale,
            z + Math.sin(leafIndex * 1.3) * 0.16 * scale);
        }
      };

      const chair = (x: number, z: number, rotY = 0) => {
        box(0.62, 0.09, 0.62, dark, x, 0.46, z, rotY);
        box(0.62, 0.62, 0.09, dark, x, 0.78, z - 0.26, rotY);
        box(0.08, 0.46, 0.08, metal, x - 0.24, 0.23, z, rotY);
        box(0.08, 0.46, 0.08, metal, x + 0.24, 0.23, z, rotY);
      };

      type Figure = { group: import("three").Group; phase: number; home: { x: number; z: number } };
      const person = (suit: string, x: number, z: number, seated: boolean) => {
        const group = new THREE.Group();
        const cloth = plain(suit, 0.85);
        const legs = new THREE.Mesh(new THREE.BoxGeometry(0.42, seated ? 0.34 : 0.78, 0.34), plain("#3a3630", 0.9));
        legs.position.y = seated ? 0.34 : 0.39;
        group.add(legs);
        const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.23, seated ? 0.34 : 0.5, 4, 12), cloth);
        torso.position.y = seated ? 0.82 : 1.06;
        group.add(torso);
        const shirt = new THREE.Mesh(new THREE.BoxGeometry(0.16, seated ? 0.34 : 0.46, 0.06), plain("#f4f2ee", 0.85));
        shirt.position.set(0, seated ? 0.86 : 1.1, 0.19);
        group.add(shirt);
        const tie = new THREE.Mesh(new THREE.BoxGeometry(0.06, seated ? 0.26 : 0.34, 0.03), plain("#7b2c2c", 0.8));
        tie.position.set(0, seated ? 0.84 : 1.08, 0.23);
        group.add(tie);
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.19, 18, 14), skin);
        head.position.y = seated ? 1.24 : 1.52;
        group.add(head);
        const hair = new THREE.Mesh(new THREE.SphereGeometry(0.195, 18, 12, 0, Math.PI * 2, 0, Math.PI / 2.1), plain("#2c2622", 0.9));
        hair.position.y = seated ? 1.25 : 1.53;
        group.add(hair);
        // وجه كامل: عينان وحاجبان وأنف وفم، لا كرة صمّاء
        const headY = seated ? 1.24 : 1.52;
        const eyeWhite = plain("#fbfaf7", 0.5);
        const pupil = plain("#2b2622", 0.4);
        [-1, 1].forEach(side => {
          const white = new THREE.Mesh(new THREE.SphereGeometry(0.035, 10, 8), eyeWhite);
          white.position.set(side * 0.07, headY + 0.03, 0.165);
          group.add(white);
          const dot = new THREE.Mesh(new THREE.SphereGeometry(0.019, 8, 6), pupil);
          dot.position.set(side * 0.07, headY + 0.03, 0.19);
          group.add(dot);
          const brow = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.014, 0.02), plain("#3a2f28", 0.9));
          brow.position.set(side * 0.072, headY + 0.085, 0.175);
          group.add(brow);
          const ear = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 6), skin);
          ear.position.set(side * 0.185, headY + 0.01, 0);
          group.add(ear);
        });
        const nose = new THREE.Mesh(new THREE.ConeGeometry(0.028, 0.07, 8), skin);
        nose.rotation.x = Math.PI / 2;
        nose.position.set(0, headY - 0.01, 0.19);
        group.add(nose);
        const mouth = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.016, 0.02), plain("#8a4b45", 0.85));
        mouth.position.set(0, headY - 0.085, 0.175);
        group.add(mouth);
        group.position.set(x, 0, z);
        scene.add(group);
        return group;
      };

      // ── الاستقبال: مكتب وكرسي وسكرتيرة ولافتة ────────────────────────────
      add(new THREE.Mesh(new THREE.PlaneGeometry(5, 4), plain("#b3a893", 1)), 8.4, 0.015, 2.6).rotation.x = -Math.PI / 2;
      box(3.4, 0.09, 1.0, wood, 8.4, 1.0, 2.2);
      box(3.4, 0.95, 0.14, wood, 8.4, 0.5, 2.75);
      box(0.5, 0.62, 0.06, plain("#2f3a44"), 7.6, 1.34, 2.3);
      box(0.5, 0.06, 0.5, plain("#7d6a52", 0.9), 9.3, 1.06, 2.3);
      chair(8.4, 1.35);
      const secretary = person("#5c4a6b", 8.4, 1.3, true);
      // لافتة الاستقبال على وجه المكتب نفسه: اللافتة المعلّقة كانت تحجب حجرة المدير في العمق.
      label("الاستقبال", 8.4, 0.62, 2.83, 2.4, 0, 60);
      plant(11.2, 4.6, 1.15);
      box(0.5, 1.3, 0.5, plain("#dfe3e6", 0.6), 11.2, 0.65, 0.4);
      box(0.34, 0.5, 0.34, plain("#8fa9bd", 0.4), 11.2, 1.4, 0.4);

      // ── الانتظار: كنبتان وطاولة ──────────────────────────────────────────
      const sofa = (x: number, z: number, rotY: number) => {
        box(2.2, 0.42, 0.9, plain("#4c5a70", 0.95), x, 0.34, z, rotY);
        box(2.2, 0.5, 0.18, plain("#43506a", 0.95), x, 0.66, z - 0.36, rotY);
      };
      sofa(-9.4, 4.6, 0);
      sofa(-9.4, 2.2, 0);
      box(1.2, 0.34, 0.6, wood, -7.6, 0.34, 3.4);
      plant(-11.3, 6.4, 1.2);
      // طاولة اجتماعات صغيرة وكؤوس، حتى لا تبقى الأرض فراغاً
      box(2.6, 0.09, 1.4, wood, 3.4, 0.78, 2.6);
      box(0.14, 0.78, 0.14, metal, 2.5, 0.39, 2.2);
      box(0.14, 0.78, 0.14, metal, 4.3, 0.39, 3.0);
      [-0.9, 0.9].forEach(offset => chair(3.4 + offset, 1.6));
      [-0.9, 0.9].forEach(offset => chair(3.4 + offset, 3.6));
      plant(5.6, 5.8, 1.0);

      // ── ركن الشاي والقهوة ────────────────────────────────────────────────
      box(0.9, 1.0, 3.4, plain("#8a938a", 0.9), -11.4, 0.5, -1.6);
      box(1.0, 0.08, 3.6, plain("#f1efe8", 0.85), -11.4, 1.04, -1.6);
      box(0.5, 0.5, 0.4, plain("#33383a", 0.6), -11.4, 1.3, -2.4);
      [-0.8, -1.1, -1.4].forEach(z => {
        const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.05, 0.09, 10), plain("#f7f5f0", 0.7));
        add(cup, -11.3, 1.12, z);
      });
      label("الشاي والقهوة", -11.85, 2.5, -1.6, 3.6, Math.PI / 2, 58);
      const runner = person("#4b5468", -4.0, 0.2, false);
      const waiter = person("#6d5340", -10.2, -0.6, false);
      const tray = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.04, 0.34), plain("#e9e4d8", 0.8));
      tray.position.set(0, 1.18, 0.26);
      waiter.add(tray);

      // ── أرفف الملفات على الجدار الخلفي ───────────────────────────────────
      const fileColors = ["#8c3f3f", "#3f5c8c", "#4d7a52", "#8a6b34", "#5b4a7a"];
      [-8.6, -5.6, -2.6].forEach((x, unit) => {
        box(2.6, 2.7, 0.42, dark, x, 1.35, -8.6);
        for (let row = 0; row < 4; row += 1) {
          box(2.4, 0.05, 0.4, wood, x, 0.45 + row * 0.62, -8.6);
          for (let file = 0; file < 9; file += 1) {
            box(0.2, 0.4, 0.28, plain(fileColors[(row + file + unit) % 5], 0.95),
              x - 1.05 + file * 0.26, 0.72 + row * 0.62, -8.6);
          }
        }
      });
      label("الأرشيف", -5.6, 3.1, -8.75, 3.2, 0, 60);

      // ── مكاتب الاختصاصيين ────────────────────────────────────────────────
      const staff: Figure[] = [];
      DESKS.forEach((desk, index) => {
        box(2.5, 0.09, 1.25, wood, desk.x, 1.0, desk.z);
        box(2.56, 0.05, 1.31, dark, desk.x, 1.05, desk.z);
        box(0.1, 0.95, 1.15, wood, desk.x - 1.15, 0.5, desk.z);
        box(0.1, 0.95, 1.15, wood, desk.x + 1.15, 0.5, desk.z);
        box(2.3, 0.62, 0.1, wood, desk.x, 0.68, desk.z + 0.55);
        box(0.9, 0.2, 0.04, plain("#a87c4e", 0.7), desk.x + 0.4, 0.78, desk.z + 0.61);
        box(0.28, 0.035, 0.05, metal, desk.x + 0.4, 0.78, desk.z + 0.64);
        box(0.9, 0.2, 0.04, plain("#a87c4e", 0.7), desk.x + 0.4, 0.52, desk.z + 0.61);
        box(0.28, 0.035, 0.05, metal, desk.x + 0.4, 0.52, desk.z + 0.64);
        box(0.62, 0.4, 0.05, plain("#2f3a44", 0.5), desk.x - 0.85, 1.24, desk.z - 0.28);
        box(0.06, 0.2, 0.06, metal, desk.x - 0.85, 1.12, desk.z - 0.28);
        box(0.44, 0.03, 0.16, plain("#d9d5cc", 0.9), desk.x + 0.55, 1.05, desk.z + 0.18);
        const paper = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.3), plain("#fbfaf6", 1));
        add(paper, desk.x - 0.62, 1.05, desk.z + 0.24).rotation.x = -Math.PI / 2;
        const entry = registry[desk.key as keyof typeof registry];
        const map = new THREE.CanvasTexture(signTexture(entry?.name?.[locale] ?? desk.key, 64));
        map.colorSpace = THREE.SRGBColorSpace;
        const plate = new THREE.Mesh(new THREE.PlaneGeometry(1.25, 0.31), new THREE.MeshBasicMaterial({ map }));
        add(plate, desk.x - 0.35, 0.7, desk.z + 0.665);
        chair(desk.x, desk.z - 0.95);
        const worker = person(["#39465c", "#4a3a5c", "#5c4a32"][index % 3], desk.x + 0.35, desk.z - 0.95, true);
        worker.rotation.y = 0.42;
        staff.push({ group: worker, phase: index * 1.7, home: { x: desk.x, z: desk.z - 0.95 } });
      });

      // ── مكتب المدير: حجرة مستقلة بزجاج ولافتة فوق الباب ──────────────────
      box(0.12, 3.4, 4.8, glass, 5.2, 1.7, -6.4);
      box(0.14, 3.4, 0.5, dark, 5.2, 1.7, -3.85);
      box(0.14, 3.4, 1.4, dark, 5.2, 1.7, -8.7);
      box(6.6, 0.16, 0.16, dark, 8.6, 3.4, -4.05);
      box(6.6, 0.16, 0.16, dark, 8.6, 0.16, -4.05);
      box(0.14, 3.2, 0.14, dark, 5.3, 1.6, -4.05);
      box(0.14, 3.2, 0.14, dark, 11.9, 1.6, -4.05);
      label("مكتب المدير / أحمد عيد", 8.6, 3.62, -3.98, 4.4, 0, 54);
      const directorZone = new THREE.Group();
      scene.add(directorZone);
      const dbox = (w: number, h: number, d: number, material: import("three").Material, x: number, y: number, z: number) =>
        directorZone.add(box(w, h, d, material, x, y, z));
      // مكتب حقيقي: سطح وسمك وجانبان ودرج أمامي، لا بلاطة معلّقة.
      dbox(3.6, 0.1, 1.6, wood, 9.4, 1.0, -6.5);
      dbox(3.66, 0.05, 1.66, dark, 9.4, 1.06, -6.5);
      dbox(0.12, 0.92, 1.5, wood, 7.66, 0.46, -6.5);
      dbox(0.12, 0.92, 1.5, wood, 11.14, 0.46, -6.5);
      dbox(3.3, 0.72, 0.1, wood, 9.4, 0.62, -5.75);
      dbox(0.9, 0.2, 0.04, plain("#a87c4e", 0.7), 10.2, 0.72, -5.69);
      dbox(0.28, 0.035, 0.05, metal, 10.2, 0.72, -5.66);
      dbox(0.9, 0.2, 0.04, plain("#a87c4e", 0.7), 10.2, 0.46, -5.69);
      dbox(0.28, 0.035, 0.05, metal, 10.2, 0.46, -5.66);
      dbox(0.7, 0.44, 0.06, plain("#2f3a44", 0.5), 8.05, 1.3, -6.8);
      dbox(0.06, 0.22, 0.06, metal, 8.05, 1.1, -6.8);
      dbox(0.44, 0.03, 0.18, plain("#d9d5cc", 0.9), 10.4, 1.07, -6.6);
      chair(9.9, -7.6);
      const director = person("#2f3a44", 9.9, -7.4, true);
      director.rotation.y = 0.18;
      director.position.y = 0.14;
      directorZone.add(director);
      const directorPlate = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 0.37),
        new THREE.MeshBasicMaterial({ map: (() => {
          const map = new THREE.CanvasTexture(signTexture("أحمد عيد", 66));
          map.colorSpace = THREE.SRGBColorSpace;
          return map;
        })() }));
      add(directorPlate, 9.4, 0.66, -5.69);
      plant(11.3, -5.2, 1.3);
      add(new THREE.Mesh(new THREE.PlaneGeometry(4.2, 3), plain("#6f5f4a", 1)), 9.4, 0.02, -6.6).rotation.x = -Math.PI / 2;

      // ── الظلال: كل جسم صلب يلقي ظلاً ويستقبله، واللوحات المسطحة لا ──────────
      scene.traverse(node => {
        const mesh = node as import("three").Mesh;
        if (!mesh.isMesh) return;
        const material = mesh.material as import("three").Material;
        if ((material as import("three").MeshBasicMaterial).isMeshBasicMaterial) return;
        mesh.castShadow = !(material as import("three").MeshStandardMaterial).transparent;
        mesh.receiveShadow = true;
      });

      // ── الكاميرا: من المدخل، ونظرة تدور بالسحب ────────────────────────────
      let yaw = 0.04;
      let pitch = 0.3;
      let radius = 15.5;
      const target = new THREE.Vector3(0.4, 1.15, -2.4);
      // رابط مباشر لحجرة المدير: /office-3d?focus=director
      if (new URLSearchParams(window.location.search).get("focus") === "director") {
        target.set(9.4, 1.3, -6.1);
        radius = 5.6;
        pitch = 0.12;
        yaw = 0.02;
      }
      const place = () => {
        camera.position.set(
          target.x + Math.sin(yaw) * radius * Math.cos(pitch),
          1.1 + Math.sin(pitch) * radius,
          target.z + Math.cos(yaw) * radius * Math.cos(pitch),
        );
        // حدود الغرفة: الكاميرا تبقى داخلها، فلا تدخل جداراً ولا تمرّ خارجه
        camera.position.x = Math.min(10.6, Math.max(-10.6, camera.position.x));
        camera.position.z = Math.min(11.2, Math.max(-6.6, camera.position.z));
        camera.position.y = Math.min(4.2, Math.max(1.1, camera.position.y));
        camera.lookAt(target);
      };
      place();

      const onWheel = (event: WheelEvent) => {
        event.preventDefault();
        radius = Math.min(18, Math.max(4.6, radius + Math.sign(event.deltaY) * 1.1));
        place();
      };
      renderer.domElement.addEventListener("wheel", onWheel, { passive: false });

      const raycaster = new THREE.Raycaster();
      const pointer = new THREE.Vector2();
      let dragStart: { x: number; y: number } | null = null;

      const onPointerDown = (event: PointerEvent) => {
        dragStart = { x: event.clientX, y: event.clientY };
      };
      const onPointerMove = (event: PointerEvent) => {
        if (!dragStart) return;
        yaw = Math.min(0.95, Math.max(-0.95, yaw - (event.clientX - dragStart.x) * 0.004));
        pitch = Math.min(0.42, Math.max(0.1, pitch + (event.clientY - dragStart.y) * 0.003));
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
        if (!hit) {
          // الضغط على مكتب المدير يقرّب من الحجرة، بلا لوحة: هو ليس اختصاصياً.
          const deskHit = raycaster.intersectObjects([directorZone], true)[0];
          if (!deskHit) return;
          target.set(9.4, 1.3, -6.1);
          radius = 5.6;
          pitch = Math.min(pitch, 0.18);
          place();
          return;
        }
        const owner = staff.find(item => {
          let node: import("three").Object3D | null = hit.object;
          while (node) {
            if (node === item.group) return true;
            node = node.parent;
          }
          return false;
        });
        const index = owner ? staff.indexOf(owner) : -1;
        if (index < 0) return;
        const key = DESKS[index].key;
        // الضغط يقرّب من المكتب صاحبه: تقرأ الوجه واللوحة بلا ما تدوّر.
        const desk = DESKS[index];
        target.set(desk.x + 0.2, 1.3, desk.z - 0.35);
        radius = 8.6;
        pitch = Math.min(pitch, 0.24);
        place();
        setSelected(previous => (previous?.key === key ? null : {
          key,
          name: registry[key as keyof typeof registry]?.name?.[locale] ?? key,
          role: registry[key as keyof typeof registry]?.role?.[locale] ?? "",
          state: "idle",
          active: 0,
        }));
      };

      renderer.domElement.addEventListener("pointerdown", onPointerDown);
      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", onPointerUp);

      let frame = 0;
      const clock = new THREE.Clock();
      const animate = () => {
        frame = requestAnimationFrame(animate);
        const time = clock.getElapsedTime();
        // الحركة المحيطة هادئة ولا تدّعي عملاً: تنفّس السكرتيرة ومسار الخدمة.
        secretary.position.y = Math.sin(time * 1.05) * 0.02;
        const path = time * 0.28;
        waiter.position.set(-9.8 + Math.cos(path) * 1.5, 0, -1.2 + Math.sin(path) * 2.2);
        waiter.rotation.y = -path + Math.PI;
        waiter.position.y = Math.abs(Math.sin(time * 2.4)) * 0.03;
        const errand = time * 0.17;
        runner.position.set(1.2 + Math.cos(errand) * 4.2, Math.abs(Math.sin(time * 2.1)) * 0.03, -6.4 + Math.sin(errand) * 2.2);
        runner.rotation.y = -errand + Math.PI / 2;
        staff.forEach(item => { item.group.position.y = Math.sin(time * 1.6 + item.phase) * 0.02; });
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
        renderer.domElement.removeEventListener("wheel", onWheel);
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
          "Reception, the specialists' desks, the archive, the tea corner and the director's office. Drag to look around, click a specialist to see their work.",
          "الاستقبال ومكاتب الاختصاصيين والأرشيف وركن الشاي والقهوة ومكتب المدير. اسحب للنظر حولك، واضغط على أي اختصاصي لترى عمله.",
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
        <div><dt>{t(["State", "الحالة"])}</dt><dd>{t(stateWord[member.state])}</dd></div>
      </dl>
      <Link className="lb-button lb-button-dark" href={"/office/" + member.key}>
        {t(["Open the workflow", "افتح مسار العمل"])}
      </Link>
    </aside>}
  </div>;
}
