/* ------------------------------------------------------------------
   Pepper 数字孪生（v2）
   · 关节树 / 轴向 / 限位 全部读 pepper.urdf
   · 关节角来自 /api/joints，跟随真机
   · 外壳：URDF 只给骨架，没有 mesh（引用的 package://pepper_meshes 不在仓库里），
     所以按各 link 的实测原点逐段拼几何体。渲染管线参考 casbot_viewer：
     RoomEnvironment 环境反射 + ACES 色调映射 + 三灯 + 假接触阴影 + OrbitControls
   ------------------------------------------------------------------ */
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

const cv = document.getElementById("model3d");
if (cv) start();

function start() {
  const infoEl = document.getElementById("modelInfo");
  const hintEl = document.getElementById("modelHint");
  const say = (t) => { if (infoEl) infoEl.textContent = t; };
  const hint = (t) => { if (hintEl) hintEl.textContent = t; };

  /* ================= 渲染基础 ================= */
  const renderer = new THREE.WebGLRenderer({
    canvas: cv, antialias: false, alpha: true, powerPreference: "high-performance"
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  /* 18° 小 FOV + 走远：近距离广角会把竖直的躯干"掰"成斜的，
     长焦压缩之后透视失真小，看起来才像工程视图里的正 */
  const camera = new THREE.PerspectiveCamera(18, 1, 0.05, 40);

  // 环境反射能让白塑料更有质感，但 PMREM 在集显/软渲染下要同时编译多套带贴图的
  // shader，容易把渲染进程搞崩。默认不开，?env=1 手动打开
  if (/[?&]env=1/.test(location.search)) {
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.55;
  }

  scene.add(new THREE.HemisphereLight(0xcfe2f5, 0x141c25, 1.9));
  const key = new THREE.DirectionalLight(0xffffff, 3.0);
  key.position.set(2.4, 3.6, 2.8);
  scene.add(key);
  const front = new THREE.DirectionalLight(0xffffff, 1.1);
  front.position.set(2.8, 1.2, 1.0);
  scene.add(front);
  const rim = new THREE.DirectionalLight(0x6fd0ff, 2.0);
  rim.position.set(-3.0, 1.9, -2.6);
  scene.add(rim);
  const fill = new THREE.DirectionalLight(0xffd9b8, 0.5);
  fill.position.set(-1.8, 1.1, 2.6);
  scene.add(fill);

  const controls = new OrbitControls(camera, cv);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 0.85;
  controls.maxDistance = 5.5;
  controls.maxPolarAngle = Math.PI * 0.52;
  controls.autoRotateSpeed = 1.2;
  controls.enablePan = false;

  /* ================= 材质 ================= */
  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0xf4f7fa, roughness: 0.40, metalness: 0.04, envMapIntensity: 0.85
  });
  const softMat = new THREE.MeshStandardMaterial({
    color: 0xdfe6ee, roughness: 0.55, metalness: 0.06, envMapIntensity: 0.7
  });
  const jointMat = new THREE.MeshStandardMaterial({
    color: 0xc3ccd6, roughness: 0.38, metalness: 0.42, envMapIntensity: 0.9
  });
  const darkMat = new THREE.MeshStandardMaterial({
    color: 0x11161d, roughness: 0.22, metalness: 0.55, envMapIntensity: 1.0
  });
  const glowMat = new THREE.MeshStandardMaterial({
    color: 0x7ef2d0, emissive: 0x2fd8a8, emissiveIntensity: 1.6, roughness: 0.3
  });
  const tireMat = new THREE.MeshStandardMaterial({
    color: 0x252d36, roughness: 0.9, metalness: 0.02
  });

  /* ================= 地面与假阴影 ================= */
  /* GridHelper 有硬边，远处那个方形边界会让模型看着像站在一块板子上，
     换成画出来的圆形地面：方格向四周渐隐，地面看起来是延伸出去的 */
  const ground = (() => {
    const S = 512;
    const c = document.createElement("canvas");
    c.width = c.height = S;
    const x = c.getContext("2d");
    const cell = S / 12;
    x.strokeStyle = "rgba(150, 180, 210, 0.26)";
    x.lineWidth = 1.2;
    for (let i = 0; i <= 12; i++) {
      const p = Math.round(i * cell) + 0.5;
      x.beginPath(); x.moveTo(p, 0); x.lineTo(p, S); x.stroke();
      x.beginPath(); x.moveTo(0, p); x.lineTo(S, p); x.stroke();
    }
    x.globalCompositeOperation = "destination-in";
    const rg = x.createRadialGradient(S / 2, S / 2, S * 0.06, S / 2, S / 2, S / 2);
    rg.addColorStop(0, "rgba(0,0,0,1)");
    rg.addColorStop(0.5, "rgba(0,0,0,0.85)");
    rg.addColorStop(1, "rgba(0,0,0,0)");
    x.fillStyle = rg;
    x.fillRect(0, 0, S, S);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(4.4, 4.4),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.85 })
    );
    m.rotation.x = -Math.PI / 2;
    m.position.y = 0;
    scene.add(m);
    return m;
  })();

  const shadow = (() => {
    const size = 256;
    const c = document.createElement("canvas");
    c.width = c.height = size;
    const ctx = c.getContext("2d");
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, "rgba(0,0,0,0.92)");
    g.addColorStop(0.42, "rgba(0,0,0,0.5)");
    g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({
        map: tex, transparent: true, opacity: 0.85, depthWrite: false
      })
    );
    m.rotation.x = -Math.PI / 2;
    m.position.y = 0.002;
    scene.add(m);
    return m;
  })();

  /* ================= 场景树 ================= */
  const stand = new THREE.Group();       // 脚底贴地
  const orbit = new THREE.Group();       // URDF 的 z 朝上 → 屏幕 y 朝上
  orbit.rotation.x = -Math.PI / 2;
  stand.add(orbit);
  scene.add(stand);

  const ROT = {};                        // 关节名 → 绕轴的旋转组
  const AXIS = {};
  const target = {}, cur = {};

  /* ================= 几何小工具 ================= */
  /* 圆角梯形柱：沿 z 为高，y 为宽，x 为厚，底/顶各给一组尺寸。
     基础用 RoundedBoxGeometry —— 直棱柱看起来像纸箱，圆角才有塑料外壳的样子 */
  function taperBox(h, wBot, wTop, dBot, dTop) {
    const g = new RoundedBoxGeometry(1, 1, 1, 3, 0.16);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      const t = z + 0.5;                       // 0 = 底，1 = 顶
      p.setXYZ(i,
        x * (dBot + (dTop - dBot) * t),
        y * (wBot + (wTop - wBot) * t),
        z * h);
    }
    g.computeVertexNormals();
    return g;
  }

  /* 沿 z 轴的圆柱 */
  function cylZ(rTop, rBot, h, seg) {
    const g = new THREE.CylinderGeometry(rTop, rBot, h, seg || 20);
    g.rotateX(Math.PI / 2);
    return g;
  }
  /* 沿 y 轴的圆柱 */
  function cylY(rTop, rBot, h, seg) {
    return new THREE.CylinderGeometry(rTop, rBot, h, seg || 20);
  }
  /* 沿 x 轴的圆柱 */
  function cylX(rTop, rBot, h, seg) {
    const g = new THREE.CylinderGeometry(rTop, rBot, h, seg || 20);
    g.rotateZ(Math.PI / 2);
    return g;
  }

  function mesh(geo, mat, x, y, z) {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x || 0, y || 0, z || 0);
    return m;
  }

  /* 两个关节之间的锥形连杆 */
  function limb(parent, to, r1, r2) {
    const v = new THREE.Vector3(to[0], to[1], to[2]);
    const len = v.length();
    if (len < 0.004) return null;
    const g = new THREE.CylinderGeometry(r2, r1, len, 16);
    const m = new THREE.Mesh(g, bodyMat);
    m.position.copy(v).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.clone().normalize());
    parent.add(m);
    return m;
  }

  /* ================= 一个 link 的外壳 ================= */
  /* 尺寸的锚点全部来自 URDF 实测的 link 原点：
       torso    (0, 0, 0)            肩 z=+0.087  髋 z=-0.139
       Head     (0, 0, 0) 挂在上方   头转动中心在 torso 上方 0.170
       Pelvis   (0, 0, -0.218)       膝盖在 -0.486
       Tibia    (0, 0, 0)            轮轴在下方 -0.264                       */
  function decorate(g, link) {
    if (link === "torso") {
      /* 躯干：肩宽腰窄的楔形，不是方块 */
      const h = 0.286;
      const body = mesh(taperBox(h, 0.182, 0.264, 0.180, 0.216), bodyMat, 0, 0, -0.005);
      g.add(body);

      /* 腰部收口 */
      g.add(mesh(cylZ(0.092, 0.086, 0.03, 24), softMat, 0, 0, -0.155));

      /* 胸前触摸屏：内嵌一点，深色镜面 */
      const scr = mesh(new THREE.BoxGeometry(0.012, 0.092, 0.112), darkMat, 0.101, 0, 0.028);
      g.add(scr);
      /* 屏框 */
      g.add(mesh(new THREE.BoxGeometry(0.008, 0.104, 0.124), softMat, 0.096, 0, 0.028));

      /* 肩球：嵌在躯干两侧，手臂从这里长出去 */
      [0.145, -0.145].forEach((y) => {
        g.add(mesh(new THREE.SphereGeometry(0.056, 20, 16), jointMat, -0.057, y, 0.087));
      });

      /* 髋轴 + 两根连接件，把躯干接到大腿根 */
      g.add(mesh(cylY(0.072, 0.072, 0.196, 20), softMat, 0, 0, -0.139));
      [0.09, -0.09].forEach((y) => {
        g.add(mesh(cylZ(0.062, 0.058, 0.082, 18), softMat, 0, y, -0.180));
      });

    } else if (link === "Head") {
      /* 头部外壳建在一个 y 朝上的子组里，再整体转回 URDF 的 z 朝上。
         子组坐标：x = 前，y = 上，z = 右 */
      const hw = new THREE.Group();
      /* 必须是 +90°：Rx(+90°) 把 (x,y,z) 映到 (x,-z,y)，hw 的“上”(+y) 正好落到
         父级的 +z（URDF 朝上）。写成 -90° 会映到 -z，整个头埋进躯干里，
         只剩颈部圆柱露在外面 —— 第一版就是这个症状。 */
      hw.rotation.x = Math.PI / 2;
      g.add(hw);

      const cx = 0.006, cy = 0.074;           // 头球中心（相对头转动中心）

      /* 头壳：前后略长、左右略窄 */
      const skull = new THREE.Mesh(new THREE.SphereGeometry(0.104, 34, 26), bodyMat);
      skull.position.set(cx, cy, 0);
      skull.scale.set(1.09, 0.95, 1.00);
      hw.add(skull);

      /* 面罩：球面朝前的一段弧面。半径必须比头壳大 8mm 以上，
         否则两层面几乎重合，会 Z-fighting 被头壳吃掉（第一版就是这样，
         渲染出来是个纯白球）。真机的面部也是前凸的弧面。 */
      const faceGeo = new THREE.SphereGeometry(
        0.114, 40, 30,
        Math.PI - 0.64, 1.28,          // 绕垂直轴：正前方 ±37°
        1.02, 1.06                     // 竖直方向：眉骨 → 下巴，绝不包到头顶
      );
      const face = new THREE.Mesh(faceGeo, darkMat);
      face.position.set(cx, cy, 0);
      face.scale.set(1.09, 0.95, 1.00);
      hw.add(face);

      /* 眼睛：贴在面罩上的两点发光 */
      [0.037, -0.037].forEach((z) => {
        const dir = new THREE.Vector3(0.104, 0.026, z).normalize();
        const eye = mesh(new THREE.SphereGeometry(0.0135, 14, 12), glowMat);
        eye.position.set(cx + dir.x * 0.116, cy + dir.y * 0.116, dir.z * 0.116);
        eye.scale.set(0.55, 1, 1);            // 压扁贴面
        hw.add(eye);
      });

      /* 两侧耳状凸起 */
      [0.104, -0.104].forEach((z) => {
        const ear = mesh(cylZ(0.030, 0.026, 0.022, 16), softMat, 0.004, cy + 0.006, z);
        hw.add(ear);
      });

      /* 后脑顶部的小拱 */
      hw.add(mesh(new THREE.SphereGeometry(0.042, 16, 12), bodyMat, -0.045, cy + 0.062, 0));

      /* 颈部 */
      g.add(mesh(cylZ(0.048, 0.056, 0.045, 18), softMat, 0, 0, 0.020));

    } else if (link === "Pelvis") {
      /* 两条大腿：Pepper 是单腿链，外观上是两根 */
      [0.09, -0.09].forEach((y) => {
        const th = mesh(cylZ(0.057, 0.051, 0.256, 20), bodyMat, 0, y, -0.128);
        th.scale.set(1.10, 0.86, 1.0);        // x 前后厚、y 左右薄，z 是长度不能动
        g.add(th);
        /* 大腿上端的球，跟髋部连上 */
        g.add(mesh(new THREE.SphereGeometry(0.056, 18, 14), jointMat, 0, y, 0.004));
      });

    } else if (link === "Tibia") {
      /* 膝：横向的轴 + 球，把两条大腿收成一条腿 */
      const knee = mesh(cylY(0.038, 0.038, 0.200, 18), softMat, 0, 0, 0);
      g.add(knee);
      g.add(mesh(new THREE.SphereGeometry(0.047, 20, 16), jointMat, 0, 0, 0));

      /* 小腿柱 */
      g.add(mesh(cylZ(0.056, 0.062, 0.196, 22), bodyMat, 0, 0, -0.108));

      /* 底盘：倒扣的碗 */
      g.add(mesh(cylZ(0.158, 0.132, 0.052, 30), bodyMat, 0, 0, -0.238));
      g.add(mesh(cylZ(0.150, 0.150, 0.014, 30), softMat, 0, 0, -0.266));
      /* 底盘上沿的圆角 */
      const lip = mesh(new THREE.SphereGeometry(0.158, 30, 8, 0, Math.PI * 2, 0, Math.PI / 2), bodyMat, 0, 0, -0.238);
      lip.scale.set(1, 1, 0.22);
      g.add(lip);

    } else if (link.indexOf("Wheel") === 0) {
      const wheel = mesh(cylX(0.086, 0.086, 0.032, 26), tireMat, 0, 0, 0);
      g.add(wheel);
      g.add(mesh(cylX(0.030, 0.030, 0.036, 16), jointMat, 0, 0, 0));

    } else if (link === "l_gripper" || link === "r_gripper") {
      /* 手掌 + 三根指头，方向朝 +x */
      g.add(mesh(new THREE.BoxGeometry(0.056, 0.076, 0.062), bodyMat, 0.026, 0, 0));
      [-0.021, 0, 0.021].forEach((y) => {
        g.add(mesh(cylX(0.0105, 0.009, 0.038, 10), softMat, 0.070, y, 0.008));
      });
      /* 拇指 */
      g.add(mesh(cylX(0.011, 0.0095, 0.034, 10), softMat, 0.054, 0.032, -0.014));
    }
  }

  /* 手臂上是真的连杆，躯干/髋/腿的偏移由外壳自己带过 */
  const LIMB = {
    LElbowYaw: [0.057, 0.049], RElbowYaw: [0.057, 0.049],
    LWristYaw: [0.047, 0.040], RWristYaw: [0.047, 0.040],
    LHand: [0.036, 0.033], RHand: [0.036, 0.033]
  };
  const ELBOW_BALL = { LElbowYaw: 1, RElbowYaw: 1 };

  /* ================= 解析 URDF ================= */
  const num = (s, def) => {
    if (!s) return def;
    const a = s.trim().split(/\s+/).map(parseFloat);
    return a.length >= 3 ? a : def;
  };

  let jointCount = 0;

  /* ---- 外形：Choregraphe 自带的 OGRE 网格（已转 GLB），按关节名挂到 child link ---- */
  const MESH_MAP = {
    base_link_fixedjoint: "Torso",
    HeadYaw: "HeadYaw", HeadPitch: "HeadPitch",
    HipRoll: "HipRoll", HipPitch: "HipPitch", KneePitch: "KneePitch",
    LShoulderPitch: "LShoulderPitch", LShoulderRoll: "LShoulderRoll",
    LElbowYaw: "LElbowYaw", LElbowRoll: "LElbowRoll", LWristYaw: "LWristYaw",
    RShoulderPitch: "RShoulderPitch", RShoulderRoll: "RShoulderRoll",
    RElbowYaw: "RElbowYaw", RElbowRoll: "RElbowRoll", RWristYaw: "RWristYaw",
    WheelB: "Wheel", WheelFL: "Wheel", WheelFR: "Wheel"
  };
  const MESH_CACHE = {};
  let meshLoaded = 0;

  /* ================= 底盘锁定 =================
     urdf 的链是 torso → Hip → Pelvis → KneePitch → Tibia → Wheel[FL/B/FR]，
     也就是「身体是根、底盘是叶子」。照原样转关节，轮子会跟着身体一起甩、
     一起倾斜——真机上三个轮子永远压在地上不动。
     所以每帧先重置到基准，再按 Tibia 当前位姿做一次反向补偿，
     把底盘钉回原位：视觉上底盘贴地纹丝不动，只有上半身动。 */
  let TIBIA = null;
  const WHEELS = [];            /* 三个轮子的节点，用来精确贴地 */
  const LOCK = { on: false, base: new THREE.Matrix4(), ref: new THREE.Matrix4() };
  const _mA = new THREE.Matrix4(), _mB = new THREE.Matrix4();

  /* 材质不再统一：GLB 里带着 juliette.material 的颜色与贴图
     （白壳 / 亮白关节 / 黑轮子 / 蓝 LED / 脸部·耳部·扬声器贴图 / 胸前屏幕）。
     同一种材质在所有零件间共享同一个实例，shader 只编译一次，开销可控 */

  /* 手指没有独立网格：Choregraphe 用 Phalax（指节）/ PhalaxEnd（指尖）复用 */
  const EXTRA_MESH = ["Phalax", "PhalaxEnd"];
  function meshForJoint(name) {
    if (MESH_MAP[name]) return MESH_MAP[name];
    if (/^[LR]Finger\d3$/.test(name)) return "PhalaxEnd";
    if (/^[LR]Finger\d[12]$/.test(name)) return "Phalax";
    if (/^[LR]Thumb2$/.test(name)) return "PhalaxEnd";
    if (/^[LR]Thumb1$/.test(name)) return "Phalax";
    return null;
  }

  /* 未连机器人时的默认站立姿态（urdf 全零位是 T-pose，躯干还会前倾） */
  const STAND = {
    HeadPitch: -0.18,
    LShoulderPitch: 1.40, RShoulderPitch: 1.40,
    LShoulderRoll: 0.10, RShoulderRoll: -0.10,
    LElbowYaw: 0.22, RElbowYaw: -0.22,
    LElbowRoll: -0.42, RElbowRoll: 0.42,
    HipPitch: -0.03, KneePitch: 0.02
  };

  /* 「校直立」：真机 StandInit 自带 -12° 低头和几度前倾，侧面看就显得含胸驼背。
     把这个当前值当成零点减掉，模型立刻笔直；只影响这几节，手臂照旧跟随 */
  const NORM = { on: false, k: {} };
  const NORM_KEYS = ["HipPitch", "HipRoll", "KneePitch", "HeadPitch"];

  function loadMeshes() {
    const gl = new GLTFLoader();
    const files = Array.from(new Set([...Object.values(MESH_MAP), ...EXTRA_MESH]));
    return Promise.all(files.map((f) => new Promise((res) => {
      gl.load("./assets/juliette/" + f + ".glb", (g) => {
        MESH_CACHE[f] = mergeScene(g.scene);
        meshLoaded++;
        res();
      }, undefined, () => res());
    })));
  }

  /* 一个 GLB 里的多个 primitive 合并成单个几何体。
     这是掉帧的主要来源：拆开时全身 89 个 mesh = 89 次 draw call + 89 次状态切换，
     合并后只剩 19 份几何体（手指复用同一份，只多出 Mesh 节点） */
  /* 把 GLB 里同材质的 primitive 合并成一份几何体，不同材质各自成 mesh。
     早先图省事全塞进一个白材质，模型就成了纯石膏像——颜色和贴图都在
     juliette.material 里，转 GLB 时带上就行 */
  function mergeScene(scene) {
    scene.updateMatrixWorld(true);
    const byMat = new Map();
    scene.traverse((o) => {
      if (!o.isMesh) return;
      const src = o.geometry.clone();
      src.applyMatrix4(o.matrixWorld);
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", src.getAttribute("position"));
      const n = src.getAttribute("normal");
      if (n) geo.setAttribute("normal", n);
      const uv = src.getAttribute("uv");
      if (uv) geo.setAttribute("uv", uv);
      const idx = src.getIndex();
      if (idx) geo.setIndex(idx);
      if (!byMat.has(o.material)) byMat.set(o.material, []);
      byMat.get(o.material).push(geo);
    });

    const g = new THREE.Group();
    byMat.forEach((geos, mat) => {
      const geo = geos.length === 1 ? geos[0] : (mergeGeometries(geos, false) || geos[0]);
      const mesh = new THREE.Mesh(geo, mat);
      mesh.frustumCulled = false;
      g.add(mesh);
    });
    return g.children.length ? g : null;
  }

  function build(xmlText) {
    const doc = new DOMParser().parseFromString(xmlText, "text/xml");
    if (doc.getElementsByTagName("parsererror").length) { say("URDF 解析失败"); return; }

    const all = Array.from(doc.getElementsByTagName("joint"));
    const byParent = {}, isChild = {};

    all.forEach((j) => {
      const p = j.getElementsByTagName("parent")[0];
      const c = j.getElementsByTagName("child")[0];
      if (!p || !c) return;
      const o = j.getElementsByTagName("origin")[0];
      const a = j.getElementsByTagName("axis")[0];
      const rec = {
        name: j.getAttribute("name"),
        type: j.getAttribute("type"),
        xyz: num(o && o.getAttribute("xyz"), [0, 0, 0]),
        rpy: num(o && o.getAttribute("rpy"), [0, 0, 0]),
        axis: num(a && a.getAttribute("xyz"), [0, 0, 0]),
        child: c.getAttribute("link")
      };
      const par = p.getAttribute("link");
      (byParent[par] = byParent[par] || []).push(rec);
      isChild[rec.child] = 1;
    });

    let rootLink = null;
    Object.keys(byParent).forEach((l) => { if (!isChild[l]) rootLink = l; });
    if (!rootLink) { say("URDF 里找不到根链接"); return; }

    const robot = new THREE.Group();
    orbit.add(robot);

    (function walk(parentObj, linkName) {
      (byParent[linkName] || []).forEach((j) => {
        /* 固定关节（base_link_fixedjoint）和传感器框架也要走下去，
           否则整棵树从根就断了；只是不接角度 */
        const drivable = j.type !== "fixed" && j.type !== "floating";

        const pivot = new THREE.Group();
        pivot.position.set(j.xyz[0], j.xyz[1], j.xyz[2]);
        if (j.rpy[0] || j.rpy[1] || j.rpy[2]) {
          pivot.quaternion.setFromEuler(new THREE.Euler(j.rpy[0], j.rpy[1], j.rpy[2], "ZYX"));
        }
        parentObj.add(pivot);

        const rot = new THREE.Group();
        pivot.add(rot);

        /* Tibia 就是底盘坐标系（三个轮子都挂在它下面），锁底盘以它为锚点 */
        if (j.child === "Tibia") TIBIA = rot;
        if (/^Wheel/.test(j.child)) WHEELS.push(rot);

        if (drivable) {
          ROT[j.name] = rot;
          const av = new THREE.Vector3(j.axis[0], j.axis[1], j.axis[2]);
          if (av.lengthSq() > 0) AXIS[j.name] = av.normalize();
          jointCount++;
        }

        /* 外壳：Choregraphe 的同款网格，挂在这个关节的 child link 坐标系上。
           一个 GLB 可能含多份材质（白壳/黑橡胶/贴图），所以整体 clone 一个 Group */
        const f = meshForJoint(j.name);
        if (f && MESH_CACHE[f]) {
          rot.add(MESH_CACHE[f].clone(true));
        }

        walk(rot, j.child);
      });
    })(robot, rootLink);

    /* ① 先清零所有关节：这一刻躯干是严格竖直的（urdf 里这几节的 rpy 全是 0），
          用它当底盘基准，才不会把某个人为站姿的倾斜当成"正"。 */
    Object.keys(ROT).forEach((n) => {
      if (AXIS[n]) ROT[n].quaternion.setFromAxisAngle(AXIS[n], 0);
    });
    stand.position.set(0, 0, 0);
    stand.updateMatrixWorld(true);
    const refZero = TIBIA ? TIBIA.matrixWorld.clone() : null;

    /* ② 贴地、居中、取景 */
    const box = new THREE.Box3().setFromObject(stand);
    if (box.isEmpty()) {
      say(meshLoaded === 0
        ? "外壳未安装 · 运行 tools/ogre2glb.py 从 Choregraphe 生成"
        : "模型是空的");
      return;
    }
    const size = box.getSize(new THREE.Vector3());

    /* 贴地要用轮子，不能用全身包围盒——手指、裙板都比轮子低，
       按全身最低点贴，轮子就会悬在半空 */
    const wheelBox = new THREE.Box3();
    WHEELS.forEach((w) => wheelBox.expandByObject(w));
    const groundBox = wheelBox.isEmpty() ? box : wheelBox;
    stand.position.y = -groundBox.min.y;
    stand.position.x = -(groundBox.min.x + groundBox.max.x) / 2;
    stand.position.z = -(groundBox.min.z + groundBox.max.z) / 2;
    stand.updateMatrixWorld(true);

    /* ③ 基准跟着平移（纯平移，方向不变），之后每帧把底盘拉回这里 */
    if (refZero) {
      refZero.elements[12] += stand.position.x;
      refZero.elements[13] += stand.position.y;
      refZero.elements[14] += stand.position.z;
      LOCK.ref.copy(refZero);
      LOCK.base.copy(stand.matrix);
      stand.matrixAutoUpdate = false;
      LOCK.on = true;
      stand.matrixWorldNeedsUpdate = true;
      stand.updateMatrixWorld(true);
    }

    /* 调试用竖直参考线：穿过底盘中心，用来核对躯干到底有没有歪（不是模型的一部分） */
    if (/[?&]debug=1/.test(location.search)) {
      const lg = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(0, size.y * 1.1, 0)
      ]);
      const line = new THREE.Line(lg, new THREE.LineBasicMaterial({
        color: 0x35e0c0, depthTest: false, transparent: true, opacity: 0.9
      }));
      line.renderOrder = 999;
      scene.add(line);
    }

    const h = size.y;
    focus.set(0, h * 0.46, 0);
    /* Pepper 面朝 +x，所以正对镜头 = 相机站在 +x 侧（az 90°）。
       距离按 18° FOV 算：2*3.2h*tan(9°) ≈ 1.26m 刚好装下 1.24m 的模型 */
    const az = (parseFloat((new URLSearchParams(location.search).get("az")) || "90") * Math.PI) / 180;
    const dist = h * 3.2;
    home.set(Math.sin(az) * dist, h * 0.82, Math.cos(az) * dist);
    camera.position.copy(home);
    controls.target.copy(focus);
    controls.update();

    /* 接地阴影压在轮子正下方，是"贴住地面"最直观的线索 */
    shadow.position.set(0, 0.004, 0);
    shadow.scale.set(h * 0.46, h * 0.38, 1);

    const badge = document.getElementById("modelBadge");
    if (badge) badge.textContent = "pepper.urdf";

    say("跟随真机 · " + jointCount + " 关节");
    hint("拖拽旋转 · 滚轮缩放");
    poll();
  }

  /* ================= 视角 ================= */
  const focus = new THREE.Vector3(0, 0.62, 0);
  const home = new THREE.Vector3(1.9, 0.75, 2.1);

  /* ================= 跟随真机 ================= */
  function poll() {
    fetch("/api/joints", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        if (!d || !d.angles) return;
        Object.keys(d.angles).forEach((k) => { target[k] = d.angles[k]; });
        if (!d.connected) { say("机器人未连接"); return; }
        say(Object.keys(d.angles).length + " 关节实时同步");
      })
      .catch(() => { });
  }

  /* ================= 主循环 ================= */
  const DBG = /[?&]debug=1/.test(location.search);
  let lastHud = 0, lastDbg = 0;
  let fpsN = 0, fpsT0 = 0, fpsVal = 0, downgraded = false;
  const deg = (k) => Math.round((cur[k] || 0) * 57.2958);

  function resize() {
    const w = cv.clientWidth || 320;
    const hh = cv.clientHeight || 340;
    const pr = renderer.getPixelRatio();
    if (cv.width !== Math.floor(w * pr) || cv.height !== Math.floor(hh * pr)) {
      renderer.setSize(w, hh, false);
      camera.aspect = w / hh;
      camera.updateProjectionMatrix();
    }
  }

  function tick(t) {
    requestAnimationFrame(tick);
    if (document.hidden && !DBG) return;
    resize();
    controls.update();

    Object.keys(ROT).forEach((name) => {
      const ax = AXIS[name];
      if (!ax) return;
      let tg = typeof target[name] === "number" ? target[name] : (STAND[name] || 0);
      if (NORM.on && typeof NORM.k[name] === "number") tg -= NORM.k[name];
      const c = cur[name];
      cur[name] = c === undefined ? tg : c + (tg - c) * 0.18;
      ROT[name].quaternion.setFromAxisAngle(ax, cur[name]);
    });

    /* 底盘锁：重置到基准 → 量 Tibia 被关节带到哪 → 反向补回来 */
    if (LOCK.on) {
      stand.matrix.copy(LOCK.base);
      stand.matrixWorldNeedsUpdate = true;
      stand.updateMatrixWorld(true);

      _mA.copy(TIBIA.matrixWorld).invert();
      _mB.copy(LOCK.ref).multiply(_mA);
      stand.matrix.premultiply(_mB);
      stand.matrixWorldNeedsUpdate = true;
      stand.updateMatrixWorld(true);
    }

    renderer.render(scene, camera);

    /* 帧率自适应：这台机器可能在 4K 屏上跑集成显卡，pixelRatio 1.5 也扛不住时降到 1 */
    if (!fpsT0) fpsT0 = t;
    fpsN++;
    if (t - fpsT0 >= 1000) {
      fpsVal = Math.round(fpsN * 1000 / (t - fpsT0));
      fpsN = 0; fpsT0 = t;
      if (!downgraded && fpsVal < 45 && renderer.getPixelRatio() > 1) {
        renderer.setPixelRatio(1);
        downgraded = true;
      }
    }

    if (t - lastHud > 260) {
      lastHud = t;
      const hud = document.getElementById("modelHud");
      if (hud) {
        /* 卡片变窄了，HUD 必须短：每组只留「偏/俯」「抬/张」两个角度，不再写汉字标签 */
        hud.innerHTML =
          "<i>头</i><b>" + deg("HeadYaw") + "</b>° / <b>" + deg("HeadPitch") + "</b>°<br>" +
          "<i>左臂</i><b>" + deg("LShoulderPitch") + "</b>° / <b>" + deg("LShoulderRoll") + "</b>°<br>" +
          "<i>右臂</i><b>" + deg("RShoulderPitch") + "</b>° / <b>" + deg("RShoulderRoll") + "</b>°";
      }
    }

    if (DBG && t - lastDbg > 500) {
      lastDbg = t;
      let n = 0;
      scene.traverse((o) => { if (o.isMesh) n++; });
      const b = new THREE.Box3().setFromObject(stand);
      const sz = b.getSize(new THREE.Vector3());
      hint("mesh " + n + " · 高 " + sz.y.toFixed(2) + "m · 关节 " + jointCount +
        " · " + fpsVal + " fps · dpr " + renderer.getPixelRatio() +
        " · css " + cv.clientWidth + "x" + cv.clientHeight);
    }
  }

  /* ================= 控件 ================= */
  const btnReset = document.getElementById("btnModelReset");
  if (btnReset) btnReset.onclick = () => {
    camera.position.copy(home);
    controls.target.copy(focus);
    controls.autoRotate = false;
    controls.update();
    const b = document.getElementById("btnModelSpin");
    if (b) b.classList.remove("on");
  };
  const btnSpin = document.getElementById("btnModelSpin");
  if (btnSpin) btnSpin.onclick = () => {
    controls.autoRotate = !controls.autoRotate;
    btnSpin.classList.toggle("on", controls.autoRotate);
  };

  const btnStand = document.getElementById("btnModelStand");
  if (btnStand) btnStand.onclick = () => {
    NORM.on = !NORM.on;
    NORM_KEYS.forEach((k) => {
      if (NORM.on) NORM.k[k] = typeof target[k] === "number" ? target[k] : (STAND[k] || 0);
      else delete NORM.k[k];
    });
    btnStand.classList.toggle("on", NORM.on);
    hint(NORM.on ? "已按当前姿态校直 · 再点一次还原" : "已还原真机姿态");
  };
  /* 地址栏直接校直：?norm=1（调试与截图用） */
  if (/[?&]norm=1/.test(location.search) && btnStand) btnStand.onclick();

  /* ================= 启动 ================= */
  Promise.all([
    fetch("pepper.urdf", { cache: "no-cache" }).then((r) => {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.text();
    }),
    loadMeshes()
  ])
    .then(([xmlText]) => build(xmlText))
    .catch((e) => say("加载失败：" + e.message));

  setInterval(poll, 400);
  requestAnimationFrame(tick);
}
