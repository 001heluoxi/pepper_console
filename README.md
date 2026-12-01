# Pepper Console

Pepper 机器人的网页遥控台。一个 Python 2.7 脚本 + 一张单页 HTML，不依赖任何前端框架，打开浏览器就能开机器人。

在 Pepper 2.5（NAOqi 2.5.5.5）上实测可用。

## 功能

| 模块 | 说明 |
|---|---|
| 视频 | MJPEG 实时流 + 单帧截图下载 |
| 手动驾驶 | W/A/S/D 前后左右，Q/E 转向，支持横移；松手即停 |
| 运行模式 | 手动 / 自主一键切换。手动会关掉基础感知与三个动作服务；自主恢复感知、只做头部跟随，不抢底盘 |
| 头部 | Yaw / Pitch 滑杆，带角度回读 |
| 嘴部 | LED 颜色与亮度 |
| 雷达 | 激光点云转极坐标实时绘制，显示障碍距离 |
| 地图 | 里程计轨迹绘制、导出 PNG、一键清空 |
| 状态 | 电量、姿态、连接状态、运行模式、实时日志 |
| 动作 | 机器人已安装行为的列表与触发 |
| 说话 | TTS 中文/英文播报 |

## 文件说明

```
server.py              主服务，约 1700 行，Python 2.7 + pynaoqi
index.html             前端单页，原生 JS，无构建步骤
启动控制台.bat          双击启动（设好 PYTHONPATH 后拉起 server.py）
README.md              本文件
作废调试_*.py           一次性排查脚本，已作废，不参与运行（见文末）
作废_server.pyc         Python 2.7 编译产物，已作废，可删
```

命名约定：**带 `作废` / `作废调试_` 前缀的文件都不是运行时的一部分**，留着只为查历史问题。
真正跑起来的只有 `server.py`、`index.html`、`启动控制台.bat` 三个。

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
| GET | `/api/log` | 最近 30 条日志 |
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

## 踩过的坑

这些是实际调试出来的，不是理论推测，遇到"指令发了却没反应"先看这里。

**1. 底盘完全不动，但指令返回成功**

`ALMotion` 的安全区默认 `orthogonal 0.40m / tangential 0.10m`。地面反光、桌腿、甚至自己的影子被误判成障碍时，**所有底盘指令会被静默拒绝，不抛异常**：`move()` 返回正常，`moveTo()` 返回 `False` 且位移为 0。排查时用 `getRobotPosition()` 对比前后位移，别信返回值。

```python
motion.setOrthogonalSecurityDistance(0.10)   # 手动模式
motion.setTangentialSecurityDistance(0.05)
```

固件下限是 0.10 / 0.05，再小无效。**机器人重启后会恢复到 0.40 / 0.10**，所以每次开控前设一次。

**2. `setStiffnesses("WheelFL", 1.0)` 一定失败**

固件直接拒绝：`This API is not allowed on WheelFL/FR/B`。Pepper 的轮子刚度恒为 0 是正常现象，不用管，也别指望给轮子上劲。

**3. 遥控用 `move()`，不要用 `moveTo()`**

`move(vx, vy, wz)` 是非阻塞的，发一次持续走，靠 `stopMove()` 停。`moveTo()` 会一直阻塞到目标点，中途想停很难，网络一抖就挂住。

**4. 启动脚本的编码**

`.bat` 里混用 UTF-8 中文 + `chcp 65001` + LF 换行，会让 cmd 的批处理文件指针按"字符数"漂移，下一行被从中间截断执行，报出莫名其妙的 `'xxx' 不是内部或外部命令`。现在的 `启动控制台.bat` 是**纯 ASCII + CRLF**，中文全部交给 Python 输出。

**5. 局域网地址可能是假的**

用 `socket.connect(("8.8.8.8", 80))` 取本机 IP 的做法，在开了 Clash / Mihomo 这类代理的机器上会拿到 TUN 网卡的 `198.18.x.x`，手机根本连不上。现在改为解析 `route print -4` 的默认路由，并排除 `198.18/19` 与 VMware 网段，拿到的才是真网卡。

**6. 平板显示 `mute` 不代表真的是 0**

平板"我的机器人"页的音量读的是 `ALAudioDevice.getOutputVolume()`，但**只在打开页面时读一次，不轮询**。重启后 ALSA 回到默认 50，页面可能还停在重启前的 0，显示 `mute` 却其实有声。以 `getOutputVolume()` 的回读为准。

用 `qicli` 改（不依赖 SDK）：

```bash
qicli call ALAudioDevice.getOutputVolume
qicli call ALAudioDevice.setOutputVolume 70
```

注意 `qicli` 的布尔参数要传 `1` / `0`，传 `true` 会报 `conversion failure from String to Bool`。

**7. 平板卡在开机向导页**

如果浏览器打开机器人 IP 后跳到 `/#/wizard/network/` 而不是 `/#`，是偏好被写坏了：

```python
p = ALProxy("ALPreferenceManager", ip, 9559)
p.setValue("com.aldebaran.robotwebpage", "CurrentPage", "menu.root.myrobot")
p.setValue("com.aldebaran.robotwebpage", "MainState", "menu")
p.setValue("com.aldebaran.wizard", "state", "finished")
p.update()
```

`wizard.state` 缺失时，开机日志会写 `Wizard seems to be not finished, start interactive config`，每次开机都进向导。

## `作废调试_*.py` 是什么

`作废调试_p1.py` ~ `作废调试_p10.py`、`作废调试_w1.py` ~ `作废调试_w10.py`、`作废调试_fixpref.py`、`作废调试_repair88.py` 这些，是修两台机器（192.168.0.88 / .93）平板跳向导问题时的一次性排查脚本，走 SSH + `qicli` 直接读改机器人偏好，和本控制台的运行无关。

已经统一加了 `作废调试_` 前缀，一眼能看出不是运行时文件。保留在仓库里只作排查参考，可以直接删。它们里面硬编码了实验室的内网 IP，换环境要自己改。

`p1` / `p2` 这类编号是当时排查的先后顺序，不是版本迭代，互相之间没有依赖。

## 安全提醒

- 手动驾驶时机器人会**真的走**，`vx` 0.3 m/s 已经能撞翻椅子。第一次用请清空周围 2 米，手放在"停"上。
- 网页没有鉴权，监听 `0.0.0.0` 意味着同一网段任何人都能开你的机器人。只在可信网络里用，别映射到公网。
- 机器人摔倒、卡死时先 `motion.stopMove()` 再 `rest()`，别直接断电。

## License

代码可自由使用与修改。pynaoqi SDK 的授权归 SoftBank Robotics，不在本仓库内。
