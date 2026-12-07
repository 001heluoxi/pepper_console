# Pepper Console

Pepper 机器人的网页遥控台。一个 Python 2.7 脚本 + 一张单页 HTML，不依赖任何前端框架，打开浏览器就能开机器人。

在 Pepper 2.5（NAOqi 2.5.5.5）上实测可用。

## 功能

| 模块 | 说明 |
|---|---|
| 3D 模型 | 读 `pepper.urdf` 搭出机器人，用真机 20 个关节角实时驱动，可拖拽旋转 / 滚轮缩放 / 自动旋转 |
| 摄像头 | MJPEG 实时流（头部 / 嘴部两路切换）+ 单帧截图下载 |
| 雷达 | 额头深度相机转极坐标实时绘制，显示障碍距离 |
| 地图 | 走动时自动建图，5cm 一格，绿=空地 / 红=障碍，可一键清空 |
| 运行模式 | 手动 / 示教 / 自主三档。手动关掉基础感知与三个动作服务；示教更进一步，连呼吸都停、双臂松劲可用手摆姿势；自主恢复感知与互动，只做头部跟随，不抢底盘 |
| 手动驾驶 | W/A/S/D 前后左右，Q/E 转向，支持横移；松手即停 |
| 动作 | 43 条指令，分姿态 / 手势 / 头部 / 语音 / 灯光 / 移动 / 系统七组，点一下执行；「停下」任何时候都能按 |
| 说话与音量 | TTS 中文/英文播报；语音音量 0~100% 滑杆 + 静音，连上后读真机当前音量 |
| 状态 | 电量、姿态、连接状态、运行模式、实时日志 |

### 界面布局

顶部一行四块并排：**机器人模型 / 实时雷达 / 摄像头 / 地图**，四块画面框等高，模型列略窄。
下面一行是**运行模式**和**手动控制**两个常驻操作区，再往下才是动作按钮区（按内容多少自动分列，不分页）。

窗口宽度小于 1240px 时顶部自动折成两列，小于 820px 折成一列。

### 示教模式（用手摆姿势）

「运行模式」里点 **示教模式**，机器人会：

1. 停掉自主感知、背景动作、聆听/说话动作（和手动模式一样）
2. 额外关掉呼吸 —— 躯干不再自己起伏，这是"看着像它自己在动"最明显的来源
3. 把双臂 `stiffness` 设成 0，电机不再出力，可以用手扶着胳膊摆姿势

进模式后卡片底部会多出一行「手臂松劲 / 手臂上劲」：

- **手臂松劲**：胳膊是软的，扶着它摆到想要的角度
- **手臂上劲**：关节锁死在当前角度，手松开也保持住

两个注意点：

- 松劲后手臂只受重力、没有任何重力补偿，**摆的时候手别离开**，摆好马上点上劲
- 点任何动作按钮时，服务端会先给双臂上劲再执行，避免软着胳膊去跑动作

腿、躯干、三个轮子在任何模式下都保持上劲，不会软倒。
另外**不能**用 `ALAutonomousLife.setState("disabled")` 来"彻底关掉自主"——实测那样机器人会
立刻蹲下待机、电机松劲，所以这里是把会动起来的几个服务逐个关掉，而不是关掉自主生命。


## 文件说明

```
server.py                    主服务，约 1700 行，Python 2.7 + pynaoqi
index.html                   前端单页，原生 JS，无构建步骤
model3d.js                   3D 数字孪生：解析 URDF + 跟随关节角
pepper.urdf                  Pepper 关节树（84 link / 83 joint，来自 ros-naoqi/pepper_robot）
assets/                      转换好的 19 个 GLB + skeleton.json（由 建模文件/ 生成）
vendor/three169/             three.js r169 ESM + 控件/加载器，本地存放，断网也能渲染
tools/                       OGRE 网格与 URDF 转换脚本（ogre2glb / parse_urdf / check_tilt）
启动控制台.bat                双击启动（设好 PYTHONPATH 后拉起 server.py）
README.md                    本文件
调试问题记录.md               真机调试踩到的 12 个坑，强烈建议先读
```

服务端只放行 `/`、`pepper.urdf`、`model3d.js`、`vendor/`、`assets/` 这几类静态文件，
路径限制在程序目录内。

## 环境要求

- Pepper 2.x，NAOqi 2.5.x，机器人已接入局域网
- **32 位 Python 2.7**（`C:\Python27\python.exe`）
- pynaoqi SDK

> pynaoqi 只提供 32 位绑定。用 64 位 Python 会在 `ALProxy` 处报
> `Wrong number or type of arguments for overloaded function 'new_proxy'`，
> 或者干脆连不上 9559。

### SDK 路径

本机使用的 SDK 解压在：

```
D:\pynaoqi-python2.7-2.5.5.5-win32-vs2013\lib
```

即 `naoqi.py`、`_inaoqi.pyd` 等文件所在目录。启动脚本里就是把它塞进 `PYTHONPATH`：

```bat
set "PYTHONPATH=D:\pynaoqi-python2.7-2.5.5.5-win32-vs2013\lib"
set "PYTHONIOENCODING=utf-8"
"C:\Python27\python.exe" server.py
```

**SDK 不在本仓库里**：体积大，且受 SoftBank Robotics 的许可约束，请自行从官方渠道获取
`pynaoqi-python2.7-2.5.5.5-win32-vs2013` 后解压到任意目录，再把该目录下的 `lib` 配进 `PYTHONPATH`。

## 3D 模型

`pepper.urdf` 是 ros-naoqi 那套 xacro 生成的完整关节树，页面直接读它来搭模型：

- **关节位置、轴向、限位、父子关系全部来自 URDF**，不是手写常量，所以模型和真机运动学一致
- 只有 20 个驱动的关节会被接角度（2 头 + 10 臂 + 3 腿 + 2 手 + 3 轮），手指和传感器框架照常走树但不画
- 外壳用圆柱 / 球 / 盒体近似——URDF 里的 `package://pepper_meshes/...dae` 网格文件不在本仓库，
  没有它们只能看到骨架，所以这里补了一层简化外壳
- 数据来自 `/api/joints`，0.4 秒轮询一次，前端对角度做插值，所以画面是平滑的
- Pepper 只有**一条腿链**（两个髋关节机械联动），外观的两条大腿是画上去的壳子，不影响运动学

未连接时摆的是 StandInit 附近的手写姿态，不是 URDF 的零位（零位是张着手的 T 形）。

调试：地址后面加 `?debug=1`，卡片右上角会显示相机位置、模型包围盒、画布尺寸和投影坐标。

## 运行

方式一，双击 `启动控制台.bat`。

方式二，命令行：

```bat
set PYTHONPATH=D:\pynaoqi-python2.7-2.5.5.5-win32-vs2013\lib
set PYTHONIOENCODING=utf-8
C:\Python27\python.exe server.py
```

启动后：

- 本机：`http://127.0.0.1:8765`
- 同 Wi-Fi 的手机 / 平板：`http://<本机局域网IP>:8765`

服务监听 `0.0.0.0`，默认端口 8765，被占用时自动往后顺延（最多试 12 个）。
页面顶部填机器人 IP，点「连接」即可。

## HTTP 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 前端页面 |
| GET | `/api/status` | 电量、姿态、模式、连接状态、当前动作、最近错误 |
| GET | `/api/stream.mjpg` | MJPEG 视频流 |
| GET | `/api/snapshot.jpg` | 单帧 JPEG |
| GET | `/api/radar` | 激光点云（极坐标） |
| GET | `/api/map/info` | 地图尺寸与位姿 |
| GET | `/api/map.png` | 地图 PNG |
| GET | `/api/actions` | 已安装行为列表 |
| GET | `/api/joints` | 20 个关节角（弧度），0.12 秒缓存 |
| GET | `/api/log` | 最近 30 条日志 |
| GET | `/pepper.urdf`、`/model3d.js`、`/vendor/*.js` | 静态文件 |
| POST | `/api/connect` | `{"ip": "...", "port": 9559}` 连接机器人 |
| POST | `/api/disconnect` | 断开 |
| POST | `/api/drive` | `{"vx":0,"vy":0,"wz":0}` 速度指令，松手发全 0 |
| POST | `/api/mode` | `{"mode":"manual"｜"auto"}` |
| POST | `/api/action` | `{"id": "行为名"}` 触发行为 |
| POST | `/api/say` | `{"text": "..."}` TTS 播报 |
| POST | `/api/map/clear` | 清空地图 |

`/api/status` 返回示例：

```json
{"life":"solitary","busy":false,"driving":false,"battery":91,
 "current":"","connected":true,"mode":"manual","ip":"192.168.0.93",
 "posture":"Standing","last_error":""}
```

## 常见问题

真机调试中踩到的 12 个坑 —— 底盘不动、bat 启动失败、音量假 mute、开机跳向导、Python 2.7 中文崩溃等 —— 都记在 **[调试问题记录.md](调试问题记录.md)**。

遇到“指令发了没反应”，先看那份。

## 安全提醒

- 手动驾驶时机器人会**真的走**，`vx` 0.3 m/s 已经能撞翻椅子。第一次用请清空周围 2 米，手放在"停"上。
- 网页没有鉴权，监听 `0.0.0.0` 意味着同一网段任何人都能开你的机器人。只在可信网络里用，别映射到公网。
- 机器人摔倒、卡死时先 `motion.stopMove()` 再 `rest()`，别直接断电。

## License

代码可自由使用与修改。pynaoqi SDK 的授权归 SoftBank Robotics，不在本仓库内。
