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
调试问题记录.md         真机调试踩到的 12 个坑，强烈建议先读
```

运行时只有 `server.py`、`index.html`、`启动控制台.bat` 三个文件，其余都是文档。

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

## 常见问题

真机调试中踩到的 12 个坑 —— 底盘不动、bat 启动失败、音量假 mute、开机跳向导、Python 2.7 中文崩溃等 —— 都记在 **[调试问题记录.md](调试问题记录.md)**。

遇到“指令发了没反应”，先看那份。

## 安全提醒

- 手动驾驶时机器人会**真的走**，`vx` 0.3 m/s 已经能撞翻椅子。第一次用请清空周围 2 米，手放在"停"上。
- 网页没有鉴权，监听 `0.0.0.0` 意味着同一网段任何人都能开你的机器人。只在可信网络里用，别映射到公网。
- 机器人摔倒、卡死时先 `motion.stopMove()` 再 `rest()`，别直接断电。

## License

代码可自由使用与修改。pynaoqi SDK 的授权归 SoftBank Robotics，不在本仓库内。
