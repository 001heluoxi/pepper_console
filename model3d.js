/* ------------------------------------------------------------------
   Pepper 数字孪生
   读同目录的 pepper.urdf → 按关节树搭出模型 → 用 /api/joints 的
   真机关节角实时驱动。没有网格文件，所以用简单几何体代替外壳，
   kinematics（关节位置/轴向/限位）全部来自 URDF 本身。
   ------------------------------------------------------------------ */
(function () {
  "use strict";

  var cv = document.getElementById("model3d");
  if (!cv) return;
  var infoEl = document.getElementById("modelInfo");
  var hintEl = document.getElementById("modelHint");

  function say(t) { if (infoEl) infoEl.textContent = t; }
  function hint(t) { if (hintEl) hintEl.textContent = t; }

  if (typeof THREE === "undefined") { say("three.js 未加载"); return; }

  /* ---------- 只在 URDF 里取这 20 个会动的关节 ---------- */
  var DRIVEN = {
    HeadYaw: 1, HeadPitch: 1,
    HipRoll: 1, HipPitch: 1, KneePitch: 1,
    LShoulderPitch: 1, LShoulderRoll: 1, LElbowYaw: 1, LElbowRoll: 1,
    LWristYaw: 1, LHand: 1,
    RShoulderPitch: 1, RShoulderRoll: 1, RElbowYaw: 1, RElbowRoll: 1,
    RWristYaw: 1, RHand: 1,
    WheelFL: 1, WheelFR: 1, WheelB: 1
  };
  /* 每根骨头的粗细，按关节名给（单位米） */
  var BONE_R = {
    HeadYaw: 0.046,
    HipRoll: 0.082, HipPitch: 0.074, KneePitch: 0.060,
    LShoulderPitch: 0.052, RShoulderPitch: 0.052,
    LElbowYaw: 0.044, RElbowYaw: 0.044,
    LWristYaw: 0.036, RWristYaw: 0.036,
    LHand: 0.028, RHand: 0.028
  };

  /* ---------- three.js 基础设施 ---------- */
  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(32, 1, 0.05, 40);
  var renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

  var bodyMat = new THREE.MeshStandardMaterial({ color: 0xe9eef4, roughness: 0.62, metalness: 0.06 });
  var jointMat = new THREE.MeshStandardMaterial({ color: 0xb9c6d3, roughness: 0.5, metalness: 0.25 });
  var darkMat = new THREE.MeshStandardMaterial({ color: 0x131d27, roughness: 0.35, metalness: 0.1 });
  var glowMat = new THREE.MeshStandardMaterial({ color: 0x3ddc97, emissive: 0x1c8f5c, roughness: 0.4 });
  var tireMat = new THREE.MeshStandardMaterial({ color: 0x2b3540, roughness: 0.85, metalness: 0.0 });

  scene.add(new THREE.HemisphereLight(0xffffff, 0x1a2431, 1.05));
  var key = new THREE.DirectionalLight(0xffffff, 0.85);
  key.position.set(1.6, 2.4, 1.8);
  scene.add(key);
  var fill = new THREE.DirectionalLight(0x9fd4ff, 0.35);
  fill.position.set(-1.8, 1.2, -1.4);
  scene.add(fill);

  var grid = new THREE.GridHelper(3.2, 16, 0x2a3947, 0x1c2836);
  grid.position.y = 0.001;
  scene.add(grid);

  var orbit = new THREE.Group();      // 只负责把 URDF 的 z 轴朝上转成 y 轴朝上
  orbit.rotation.x = -Math.PI / 2;
  var stand = new THREE.Group();      // 负责把脚底对到地面上
  stand.add(orbit);
  scene.add(stand);

  var ROT = {};                        // 关节名 -> 绕轴的旋转组
  var AXIS = {};                       // 关节名 -> 轴向量

  /* 还没连机器人时先摆个站姿，否则 URDF 的零位是张着手的 T 形 */
  var STAND = {
    HeadYaw: 0, HeadPitch: 0,
    LShoulderPitch: 1.6, LShoulderRoll: 0.1, LElbowYaw: -1.45,
    LElbowRoll: -0.2, LWristYaw: 0, LHand: 0.5,
    RShoulderPitch: 1.6, RShoulderRoll: -0.1, RElbowYaw: 1.45,
    RElbowRoll: 0.2, RWristYaw: 0, RHand: 0.5,
    HipRoll: 0, HipPitch: -0.09, KneePitch: 0.02,
    WheelFL: 0, WheelFR: 0, WheelB: 0
  };
  var target = {}, cur = {};
  Object.keys(STAND).forEach(function (k) { target[k] = STAND[k]; cur[k] = STAND[k]; });

  /* ---------- 造骨头 ---------- */
  function addBone(parent, xyz, r) {
    var v = new THREE.Vector3(xyz[0], xyz[1], xyz[2]);
    var len = v.length();
    if (len < 0.004) {
      var ball0 = new THREE.Mesh(new THREE.SphereGeometry(r * 1.1, 12, 10), jointMat);
      parent.add(ball0);
      return;
    }
    var m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 14, 1, false), bodyMat);
    m.position.copy(v).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.clone().normalize());
    parent.add(m);
    var ball = new THREE.Mesh(new THREE.SphereGeometry(r * 0.98, 12, 10), jointMat);
    ball.position.copy(v);
    parent.add(ball);
  }

  /* ---------- 几个关键部位用体块代替外壳 ---------- */
  function decorate(g, link) {
    if (link === "Head") {
      var head = new THREE.Mesh(new THREE.SphereGeometry(0.098, 24, 18), bodyMat);
      head.scale.set(1.06, 1.2, 1.0);
      head.position.set(0.004, 0, 0.1);
      g.add(head);
      /* 面板要够厚、够靠前，否则头球会从面板中间戳出来 */
      var face = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.10, 0.11), darkMat);
      face.position.set(0.086, 0, 0.095);
      g.add(face);
      [0.033, -0.033].forEach(function (y) {
        var eye = new THREE.Mesh(new THREE.SphereGeometry(0.0125, 10, 8), glowMat);
        eye.position.set(0.108, y, 0.112);
        g.add(eye);
      });
    } else if (link === "torso") {
      var body = new THREE.Mesh(new THREE.BoxGeometry(0.19, 0.30, 0.315), bodyMat);
      body.position.set(0, 0, 0.035);
      g.add(body);
      var tab = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.156, 0.112), darkMat);
      tab.position.set(0.098, 0, 0.0625);
      g.add(tab);
    } else if (link === "Pelvis") {
      /* Pepper 只有一条腿链（两个髋关节机械联动），
         但外观是两条大腿，这里补两个壳子让它看着像 Pepper */
      [-0.092, 0.092].forEach(function (y) {
        var th = new THREE.Mesh(new THREE.CylinderGeometry(0.062, 0.056, 0.27, 14), bodyMat);
        th.rotation.x = Math.PI / 2;
        th.position.set(0, y, -0.135);
        g.add(th);
      });
    } else if (link === "Tibia") {
      /* 轮轴在 Tibia 下方 0.264m，这一段必须补一根柱子，
         否则身体和底盘之间会空出一大截，看起来像断成两半 */
      addBone(g, [0, 0, -0.264], 0.05);
      var plate = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.163, 0.075, 22), bodyMat);
      plate.rotation.x = Math.PI / 2;
      plate.position.set(0.005, 0, -0.252);
      g.add(plate);
    } else if (link === "l_gripper" || link === "r_gripper") {
      var hand = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.065, 0.085), bodyMat);
      hand.position.set(0.03, 0, 0);
      g.add(hand);
    } else if (link.indexOf("Wheel") === 0) {
      var wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.086, 0.086, 0.036, 22), tireMat);
      wheel.rotation.z = Math.PI / 2;
      g.add(wheel);
      var hub = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.04, 14), jointMat);
      hub.rotation.z = Math.PI / 2;
      g.add(hub);
    }
  }

  /* ---------- 解析 URDF ---------- */
  function num(s, def) {
    if (!s) return def;
    var a = s.trim().split(/\s+/).map(parseFloat);
    return a.length >= 3 ? a : def;
  }

  function build(xmlText) {
    var doc = new DOMParser().parseFromString(xmlText, "text/xml");
    if (doc.getElementsByTagName("parsererror").length) { say("URDF 解析失败"); return; }

    var allJoints = [].slice.call(doc.getElementsByTagName("joint"));
    var byParent = {}, isChild = {}, info = {};

    allJoints.forEach(function (j) {
      var name = j.getAttribute("name");
      var p = j.getElementsByTagName("parent")[0];
      var c = j.getElementsByTagName("child")[0];
      if (!p || !c) return;
      var par = p.getAttribute("link"), chi = c.getAttribute("link");
      var o = j.getElementsByTagName("origin")[0];
      var a = j.getElementsByTagName("axis")[0];
      var rec = {
        name: name,
        xyz: num(o && o.getAttribute("xyz"), [0, 0, 0]),
        rpy: num(o && o.getAttribute("rpy"), [0, 0, 0]),
        axis: num(a && a.getAttribute("xyz"), [0, 0, 0]),
        child: chi
      };
      info[name] = rec;
      (byParent[par] = byParent[par] || []).push(rec);
      isChild[chi] = 1;
    });

    var rootLink = null;
    Object.keys(byParent).forEach(function (l) { if (!isChild[l]) rootLink = l; });
    if (!rootLink) { say("URDF 里找不到根链接"); return; }

    var linkGroup = new THREE.Group();
    linkGroup.name = rootLink;
    orbit.add(linkGroup);
    var count = 0;

    (function walk(parentObj, linkName, depth) {
      decorate(parentObj, linkName);
      var kids = byParent[linkName] || [];
      kids.forEach(function (j) {
        /* 非驱动的关节（固定关节、手指、传感器框架）照样要走下去，
           否则 base_link → torso 这一层就把整棵树挡住了；只是不画骨头、不接角度 */
        var driven = !!DRIVEN[j.name];
        if (driven && BONE_R[j.name]) addBone(parentObj, j.xyz, BONE_R[j.name]);

        var pivot = new THREE.Group();
        pivot.position.set(j.xyz[0], j.xyz[1], j.xyz[2]);
        if (j.rpy[0] || j.rpy[1] || j.rpy[2]) {
          pivot.quaternion.setFromEuler(new THREE.Euler(j.rpy[0], j.rpy[1], j.rpy[2], "ZYX"));
        }
        parentObj.add(pivot);

        var rot = new THREE.Group();
        pivot.add(rot);
        if (driven) {
          ROT[j.name] = rot;
          var av = new THREE.Vector3(j.axis[0], j.axis[1], j.axis[2]);
          if (av.lengthSq() > 0) AXIS[j.name] = av.normalize();
          count++;
        }

        walk(rot, j.child, depth + 1);
      });
    })(linkGroup, rootLink, 0);

    /* 脚底贴地 */
    var box = new THREE.Box3().setFromObject(stand);
    if (box.isEmpty()) { say("模型是空的"); return; }
    stand.position.y = -box.min.y;
    var h = box.max.y - box.min.y;
    focus.y = h * 0.50;
    dist = Math.max(1.9, h * 2.0);
    zoom = dist;

    var nameEl = document.getElementById("modelBadge");
    if (nameEl) {
      var rn = doc.documentElement.getAttribute("name") || "pepper";
      nameEl.textContent = rn + " · URDF";
    }
    say("跟随真机 · " + count + " 关节");
    hint("模型来自 pepper.urdf");
    poll();
  }

  /* ---------- 相机与交互 ---------- */
  var focus = { x: 0, y: 0.62, z: 0 };
  var yaw = 1.0, pitch = 0.14, dist = 2.4, zoom = 2.4;
  var drag = false, lx = 0, ly = 0, spin = false;

  function place() {
    var d = zoom;
    camera.position.set(
      focus.x + d * Math.cos(pitch) * Math.sin(yaw),
      focus.y + d * Math.sin(pitch),
      focus.z + d * Math.cos(pitch) * Math.cos(yaw)
    );
    camera.lookAt(focus.x, focus.y, focus.z);
  }

  function resize() {
    var w = cv.clientWidth || 320, hh = cv.clientHeight || 300;
    if (cv.width !== Math.floor(w * renderer.getPixelRatio()) ||
        cv.height !== Math.floor(hh * renderer.getPixelRatio())) {
      renderer.setSize(w, hh, false);
      camera.aspect = w / hh;
      camera.updateProjectionMatrix();
    }
  }

  cv.addEventListener("pointerdown", function (e) {
    drag = true; lx = e.clientX; ly = e.clientY;
    cv.setPointerCapture && cv.setPointerCapture(e.pointerId);
  });
  cv.addEventListener("pointermove", function (e) {
    if (!drag) return;
    yaw -= (e.clientX - lx) * 0.008;
    pitch = Math.max(-0.35, Math.min(1.15, pitch + (e.clientY - ly) * 0.006));
    lx = e.clientX; ly = e.clientY;
  });
  window.addEventListener("pointerup", function () { drag = false; });
  cv.addEventListener("wheel", function (e) {
    e.preventDefault();
    zoom = Math.max(1.1, Math.min(5, zoom + (e.deltaY > 0 ? 0.12 : -0.12)));
  }, { passive: false });

  var btnReset = document.getElementById("btnModelReset");
  if (btnReset) btnReset.onclick = function () {
    yaw = 1.0; pitch = 0.14; zoom = dist; spin = false;
    var b = document.getElementById("btnModelSpin");
    if (b) b.classList.remove("on");
  };
  var btnSpin = document.getElementById("btnModelSpin");
  if (btnSpin) btnSpin.onclick = function () {
    spin = !spin;
    btnSpin.classList.toggle("on", spin);
  };

  /* ---------- 跟随真机 ---------- */
  function poll() {
    fetch("/api/joints", { cache: "no-store" }).then(function (r) {
      return r.json();
    }).then(function (d) {
      if (!d || !d.angles) return;
      Object.keys(d.angles).forEach(function (k) { target[k] = d.angles[k]; });
      var n = Object.keys(d.angles).length;
      if (!d.connected) { say("机器人未连接"); return; }
      say(n + " 关节实时同步");
    }).catch(function () { });
  }

  /* ---------- 主循环 ---------- */
  var last = 0, lastHud = 0;
  var DBG = /[?&]debug=1/.test(location.search);
  function deg(k) { return Math.round((cur[k] || 0) * 57.2958); }
  function tick(t) {
    requestAnimationFrame(tick);
    if (document.hidden && !DBG) return;
    resize();
    if (spin) yaw += 0.006;

    Object.keys(ROT).forEach(function (name) {
      var ax = AXIS[name];
      if (!ax) return;
      var tg = typeof target[name] === "number" ? target[name] : 0;
      var c = cur[name];
      cur[name] = (c === undefined) ? tg : c + (tg - c) * 0.18;
      ROT[name].quaternion.setFromAxisAngle(ax, cur[name]);
    });
    place();
    renderer.render(scene, camera);

    if (t - lastHud > 260) {
      lastHud = t;
      var hud = document.getElementById("modelHud");
      if (hud) {
        hud.innerHTML =
          "<i>头</i> 偏 <b>" + deg("HeadYaw") + "</b>° 俯 <b>" + deg("HeadPitch") + "</b>°<br>" +
          "<i>左臂</i> 抬 <b>" + deg("LShoulderPitch") + "</b>° 张 <b>" + deg("LShoulderRoll") + "</b>°<br>" +
          "<i>右臂</i> 抬 <b>" + deg("RShoulderPitch") + "</b>° 张 <b>" + deg("RShoulderRoll") + "</b>°";
      }
    }

    if (DBG && t - last > 400) {
      last = t;
      var n = 0;
      scene.traverse(function (o) { if (o.isMesh) n++; });
      var b = new THREE.Box3().setFromObject(stand);
      var ctr = b.isEmpty() ? new THREE.Vector3() : b.getCenter(new THREE.Vector3());
      var ndc = ctr.clone().project(camera);
      hint("ndc " + ndc.x.toFixed(2) + "," + ndc.y.toFixed(2) +
          " · css " + cv.clientWidth + "x" + cv.clientHeight +
          " buf " + cv.width + "x" + cv.height +
          " · asp " + camera.aspect.toFixed(2) +
          " · boxC " + ctr.x.toFixed(2) + "," + ctr.y.toFixed(2) + "," + ctr.z.toFixed(2));
    }
  }

  fetch("pepper.urdf", { cache: "no-cache" }).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.text();
  }).then(build).catch(function (e) {
    say("URDF 没读到：" + e.message);
  });

  setInterval(poll, 400);
  requestAnimationFrame(tick);
})();
