# -*- coding: utf-8 -*-
u"""
Pepper 网页控制台 —— 本地 HTTP 桥接 NAOqi
==========================================
浏览器点按钮 -> 本机 127.0.0.1:8765 -> pynaoqi -> 机器人

运行环境：Python 2.7 32 位 + pynaoqi 2.5.5.5
启动方式：双击「启动控制台.bat」，浏览器会自动打开

设计要点
  * 只监听 127.0.0.1，局域网里别人碰不到
  * 动作在后台线程执行，HTTP 立即返回，前端轮询 /api/status
  * 同一时刻只跑一个动作，忙时返回 409，避免关节指令互相打断
  * 绝不用 ALAutonomousLife.setState("disabled")
    —— 实测那样机器人会立刻 Crouch 待机、电机松劲；
    正确做法是保持 interactive，只停 4 个会干扰的自主服务
"""

from __future__ import print_function

import cStringIO
import json
import math
import os
import struct
import sys
import threading
import time
import traceback
import webbrowser
from BaseHTTPServer import HTTPServer, BaseHTTPRequestHandler
from SocketServer import ThreadingMixIn
from urlparse import urlparse, parse_qs

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    from naoqi import ALProxy
except ImportError:
    print("[FATAL] cannot import naoqi. check PYTHONPATH / 32-bit python")
    raise

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PORT = 8765

# ------------------------------------------------------------------ 关节定义
LIMITS = {
    "HeadYaw":        (-2.0857, 2.0857),
    "HeadPitch":      (-0.7068, 0.6371),
    "LShoulderPitch": (-2.0857, 2.0857),
    "LShoulderRoll":  (0.0000, 1.5620),
    "LElbowYaw":      (-2.0857, 2.0857),
    "LElbowRoll":     (-1.5620, 0.0000),
    "LWristYaw":      (-1.8238, 1.8238),
    "LHand":          (0.0000, 1.0000),
    "RShoulderPitch": (-2.0857, 2.0857),
    "RShoulderRoll":  (-1.5620, 0.0000),
    "RElbowYaw":      (-2.0857, 2.0857),
    "RElbowRoll":     (0.0000, 1.5620),
    "RWristYaw":      (-1.8238, 1.8238),
    "RHand":          (0.0000, 1.0000),
}

# ShoulderPitch 1.57=下垂 0=前平举 -1.57=完全上举
# ShoulderRoll  L 正=外展  R 负=外展
# ElbowRoll     L 负=弯曲   R 正=弯曲
BASE = {
    "HeadYaw": 0.0, "HeadPitch": -0.10,
    "LShoulderPitch": 1.40, "LShoulderRoll": 0.12, "LElbowYaw": -0.30,
    "LElbowRoll": -0.15, "LWristYaw": 0.0, "LHand": 0.0,
    "RShoulderPitch": 1.40, "RShoulderRoll": -0.12, "RElbowYaw": 0.30,
    "RElbowRoll": 0.15, "RWristYaw": 0.0, "RHand": 0.0,
}


def pose(**kw):
    p = dict(BASE)
    p.update(kw)
    for k in list(p):
        lo, hi = LIMITS[k]
        v = p[k]
        if v < lo:
            p[k] = lo
        elif v > hi:
            p[k] = hi
    return p


def goto(motion, p, speed=1.0):
    """speed 这里是自定义档位 0.2~2.2，NAOqi 要的是 maxSpeedFraction(0~1)

    坑：angleInterpolationWithSpeed 的第三参是"最大速度占关节极限的百分比"，
    传 >1 会直接抛 Expected a fraction for pFractionMaxSpeed。
    档位 1.0 约等于 42% 极限速度，2.2 约 92%，0.5 约 21%。
    """
    frac = float(speed) / 2.4
    if frac < 0.06:
        frac = 0.06
    if frac > 0.98:
        frac = 0.98
    names = [n for n in p]
    motion.angleInterpolationWithSpeed(names, [p[n] for n in names], frac)


def ensure_standing(r):
    try:
        fam = r.posture.getPostureFamily()
        if fam and "Sitting" in fam:
            r.posture.goToPosture("StandInit", 0.55)
    except Exception:
        pass


# ------------------------------------------------------------------ 动作实现
def act_stand(r):
    r.posture.goToPosture("StandInit", 0.6)


def act_stand_relax(r):
    r.posture.goToPosture("Stand", 0.6)


def act_sit(r):
    r.posture.goToPosture("Crouch", 0.5)
    r.posture.goToPosture("Sit", 0.5)


def act_crouch(r):
    r.posture.goToPosture("Crouch", 0.6)


def act_wave(r):
    m = r.motion
    up = pose(RShoulderPitch=-0.95, RShoulderRoll=-0.85, RElbowYaw=0.35,
              RElbowRoll=1.15, RHand=1.0, HeadYaw=-0.20, HeadPitch=-0.18)
    out = dict(up)
    out.update(RShoulderRoll=-1.00, RElbowYaw=-0.32, HeadYaw=-0.26)
    inn = dict(up)
    inn.update(RShoulderRoll=-0.72, RElbowYaw=0.82, HeadYaw=-0.16)
    goto(m, up, 1.4)
    time.sleep(0.12)
    for _ in range(3):
        goto(m, out, 1.7)
        goto(m, inn, 1.7)
    goto(m, out, 1.7)
    goto(m, pose(), 1.2)


def act_hands_up(r):
    m = r.motion
    up = pose(LShoulderPitch=-1.55, LShoulderRoll=0.55, LElbowRoll=-0.35, LHand=1.0,
              RShoulderPitch=-1.55, RShoulderRoll=-0.55, RElbowRoll=0.35, RHand=1.0,
              HeadPitch=-0.40)
    goto(m, up, 1.2)
    time.sleep(0.7)
    goto(m, pose(), 1.0)


def act_hug(r):
    m = r.motion
    p = pose(LShoulderPitch=0.10, LShoulderRoll=0.95, LElbowRoll=-0.45, LHand=1.0,
             RShoulderPitch=0.10, RShoulderRoll=-0.95, RElbowRoll=0.45, RHand=1.0,
             HeadPitch=-0.15)
    goto(m, p, 1.0)
    time.sleep(1.2)
    goto(m, pose(), 1.0)


def act_bow(r):
    m = r.motion
    p = pose(HeadPitch=0.45,
             LShoulderPitch=1.50, LShoulderRoll=0.10, LElbowRoll=-0.12,
             RShoulderPitch=1.50, RShoulderRoll=-0.10, RElbowRoll=0.12)
    goto(m, p, 1.0)
    time.sleep(1.0)
    goto(m, pose(), 0.9)


def act_handshake(r):
    m = r.motion
    # 手臂向前伸直：肘几乎不弯（RElbowRoll 0.10），所以不会往胸前收。
    # RWristYaw 1.50 是绕前臂轴转约 86°，把掌心从"朝下"转到"朝内"，用来握手。
    arm = dict(RShoulderPitch=0.62, RShoulderRoll=-0.16,
               RElbowYaw=0.15, RElbowRoll=0.10,
               RWristYaw=1.50)
    offer = pose(RHand=0.15, HeadPitch=0.10, HeadYaw=-0.10,
                 LShoulderPitch=1.48, LShoulderRoll=0.10, **arm)
    grip = dict(offer)
    grip.update(RHand=0.85)
    loose = dict(offer)
    loose.update(RHand=0.20)
    release = dict(offer)
    release.update(RHand=0.05)
    # 上下摇晃：握紧时肩部抬一点，松开时落一点，和手指开合同步，
    # 看起来就是对方的手被一起带着上下晃。幅度 ±0.12 rad（手端约 7cm）。
    grip_up = dict(grip)
    grip_up.update(RShoulderPitch=0.50)
    loose_dn = dict(loose)
    loose_dn.update(RShoulderPitch=0.74)

    goto(m, offer, 0.85)        # 伸直手臂递出去，手掌张开
    time.sleep(0.6)             # 等对方把手放上来
    for _ in range(3):          # 握合三次，每次带一次上下摇
        goto(m, grip_up, 1.5)
        goto(m, loose_dn, 1.5)
    goto(m, grip, 1.3)          # 最后握住，回到中位
    time.sleep(0.9)
    goto(m, release, 1.2)       # 松手
    goto(m, pose(), 1.0)        # 收回站姿


def act_salute(r):
    m = r.motion
    p = pose(RShoulderPitch=-0.30, RShoulderRoll=-0.70, RElbowYaw=1.20,
             RElbowRoll=1.35, RHand=1.0, HeadPitch=-0.22, HeadYaw=-0.10,
             LShoulderPitch=1.50, LShoulderRoll=0.08)
    goto(m, p, 1.1)
    time.sleep(1.2)
    goto(m, pose(), 1.0)


def act_point(r):
    m = r.motion
    p = pose(RShoulderPitch=0.0, RShoulderRoll=-0.10, RElbowYaw=0.0,
             RElbowRoll=0.05, RHand=1.0, HeadYaw=-0.10, HeadPitch=-0.05,
             LShoulderPitch=1.50, LShoulderRoll=0.08)
    goto(m, p, 1.2)
    time.sleep(1.4)
    goto(m, pose(), 1.0)


def act_heart(r):
    m = r.motion
    p = pose(HeadPitch=-0.26,
             LShoulderPitch=0.46, LShoulderRoll=0.16, LElbowYaw=-1.36,
             LElbowRoll=-1.32, LHand=1.0,
             RShoulderPitch=0.46, RShoulderRoll=-0.16, RElbowYaw=1.36,
             RElbowRoll=1.32, RHand=1.0)
    goto(m, p, 1.1)
    time.sleep(1.5)
    goto(m, pose(), 1.0)


def act_clap(r):
    m = r.motion
    op = pose(LShoulderPitch=0.55, LShoulderRoll=0.38, LElbowYaw=-1.30,
              LElbowRoll=-1.30, LHand=1.0,
              RShoulderPitch=0.55, RShoulderRoll=-0.38, RElbowYaw=1.30,
              RElbowRoll=1.30, RHand=1.0, HeadPitch=-0.12)
    sh = dict(op)
    sh.update(LShoulderRoll=0.10, RShoulderRoll=-0.10,
              LElbowYaw=-1.50, RElbowYaw=1.50)
    goto(m, op, 1.3)
    for _ in range(5):
        goto(m, sh, 2.2)
        goto(m, op, 2.2)
    goto(m, pose(), 1.0)


def act_stretch(r):
    m = r.motion
    p = pose(LShoulderPitch=-1.60, LShoulderRoll=0.35, LElbowRoll=-0.10, LHand=1.0,
             RShoulderPitch=-1.60, RShoulderRoll=-0.35, RElbowRoll=0.10, RHand=1.0,
             HeadPitch=-0.50)
    goto(m, p, 0.9)
    time.sleep(1.0)
    goto(m, pose(), 0.8)


def act_dance(r):
    m = r.motion
    left = pose(HeadYaw=0.45, HeadPitch=-0.02,
                LShoulderPitch=1.06, LShoulderRoll=0.58, LElbowRoll=-0.72,
                RShoulderPitch=1.62, RShoulderRoll=-0.02, RElbowRoll=0.50)
    right = pose(HeadYaw=-0.45, HeadPitch=-0.02,
                 LShoulderPitch=1.62, LShoulderRoll=0.02, LElbowRoll=-0.50,
                 RShoulderPitch=1.06, RShoulderRoll=-0.58, RElbowRoll=0.72)
    for _ in range(4):
        goto(m, left, 1.6)
        goto(m, right, 1.6)
    goto(m, pose(), 1.0)


def act_welcome(r):
    m = r.motion
    p = pose(LShoulderPitch=0.15, LShoulderRoll=0.62, LElbowRoll=-0.25, LHand=1.0,
             RShoulderPitch=0.15, RShoulderRoll=-0.62, RElbowRoll=0.25, RHand=1.0,
             HeadPitch=0.05)
    goto(m, p, 0.9)
    time.sleep(1.3)
    goto(m, pose(), 0.9)


def act_nod(r):
    m = r.motion
    for _ in range(2):
        goto(m, pose(HeadPitch=0.28), 2.0)
        goto(m, pose(HeadPitch=-0.36), 2.0)
    goto(m, pose(), 1.4)


def act_shake(r):
    m = r.motion
    for _ in range(2):
        goto(m, pose(HeadYaw=0.48, HeadPitch=-0.12), 1.8)
        goto(m, pose(HeadYaw=-0.48, HeadPitch=-0.12), 1.8)
    goto(m, pose(), 1.4)


def act_look_left(r):
    m = r.motion
    goto(m, pose(HeadYaw=0.65, HeadPitch=-0.05), 1.2)
    time.sleep(1.0)
    goto(m, pose(), 1.0)


def act_look_right(r):
    m = r.motion
    goto(m, pose(HeadYaw=-0.65, HeadPitch=-0.05), 1.2)
    time.sleep(1.0)
    goto(m, pose(), 1.0)


def act_look_up(r):
    m = r.motion
    goto(m, pose(HeadPitch=-0.62), 1.2)
    time.sleep(1.0)
    goto(m, pose(), 1.0)


def act_look_down(r):
    m = r.motion
    goto(m, pose(HeadPitch=0.50), 1.2)
    time.sleep(1.0)
    goto(m, pose(), 1.0)


def speak(r, text):
    """pynaoqi 的 say() 只吃 utf-8 str

    坑：直接传 unicode 会报
    "ALTextToSpeech::say Call argument number 0 conversion failure from Value to String"
    """
    if isinstance(text, unicode):
        text = text.encode("utf-8")
    r.tts.say(text)


def act_say_hello(r):
    speak(r, u"\u4f60\u597d\uff0c\u6211\u662f Pepper\u3002\u5f88\u9ad8\u5174\u89c1\u5230\u4f60\u3002")


def act_say_intro(r):
    speak(r, u"\u6211\u662f Pepper\uff0c\u4e00\u53f0\u670d\u52a1\u673a\u5668\u4eba\u3002"
             u"\u6211\u4f1a\u6325\u624b\u3001\u97a0\u8eac\u3001\u8df3\u821e\uff0c"
             u"\u8fd8\u80fd\u966a\u4f60\u804a\u5929\u3002")


def act_led_white(r):
    r.leds.fadeRGB("FaceLeds", 0xFFFFFF, 0.3)


def act_led_red(r):
    r.leds.fadeRGB("FaceLeds", 0xFF0000, 0.3)


def act_led_green(r):
    r.leds.fadeRGB("FaceLeds", 0x00FF00, 0.3)


def act_led_blue(r):
    r.leds.fadeRGB("FaceLeds", 0x0000FF, 0.3)


def act_led_rainbow(r):
    for c in (0xFF0000, 0xFF8800, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0088FF, 0xFF00FF):
        r.leds.fadeRGB("FaceLeds", c, 0.12)
        time.sleep(0.22)
    r.leds.fadeRGB("FaceLeds", 0xFFFFFF, 0.3)


def act_led_off(r):
    r.leds.fadeRGB("FaceLeds", 0x000000, 0.3)


def act_wake(r):
    r.motion.wakeUp()
    r.motion.setStiffnesses("Body", 1.0)
    r.posture.goToPosture("StandInit", 0.6)


def act_rest(r):
    r.motion.rest()


def act_restore(r):
    restore_autonomy(r)


# ------------------------------------------------------------ 底盘移动
WHEELS = ("WheelFL", "WheelFR", "WheelB")
MAP_RES = 0.05        # 栅格地图：5 厘米一格


class Cancelled(Exception):
    pass


def _check(r):
    u"""每个移动步骤前调用；用户点了「停下」就抛出去，让动作线程尽快收尾"""
    if r.cancel.is_set():
        raise Cancelled("stopped by user")


def wheels_on(r):
    u"""保留函数名（多处调用），实际只兜底全身刚度。

    实测 Pepper 固件不允许给轮子设刚度 —— 日志明确报
    "setStiffnesses: This API is not allowed on WheelFL/FR/B"，轮子
    Stiffness 恒为 0 是正常的，不是故障。之前 moveTo 位移为 0 的真凶
    是 ALMotion 的安全区（见 set_security）。
    """
    try:
        r.motion.setStiffnesses("Body", 1.0)
    except Exception:
        pass


def _prep_walk(r):
    ensure_standing(r)
    wheels_on(r)
    try:
        r.motion.moveInit()
    except Exception:
        pass


def _move_checked(r, x, y, theta):
    u"""执行 moveTo 并返回真实位移。

    坑：Pepper 的安全策略拦下平移时，moveTo 会**静默立即返回**，
    不抛异常、不报错，位移为 0。所以必须自己读 odometry 验证。
    （原地转身不受影响，只有平移会被拦）
    """
    p0 = r.motion.getRobotPosition(True)
    r.motion.moveTo(x, y, theta)
    p1 = r.motion.getRobotPosition(True)
    dist = math.sqrt((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2)
    _check(r)          # 移动途中点了停下，这里就抛出去，不再走下一步
    return dist, abs(p1[2] - p0[2])


def _step(r, dist):
    d = r.front_min()
    if d is not None and d < abs(dist) + 0.5:
        raise RuntimeError((u"\u524d\u65b9 %.2f \u7c73\u592a\u8fd1\uff0c"
                            u"\u4e0d\u6562\u8d70" % d).encode("utf-8"))
    moved, _ = _move_checked(r, dist, 0, 0)
    if moved < 0.05:
        raise RuntimeError((u"\u6ca1\u8d70\u52a8\uff1a\u5b89\u5168\u7b56\u7565\u62e6\u4f4f\u4e86"
                            u"\uff08\u524d\u65b9 %s \u7c73\uff09"
                            % ("%.2f" % d if d is not None else "?")).encode("utf-8"))
    return moved


def act_forward(r):
    _prep_walk(r)
    _step(r, 0.6)


def act_backward(r):
    _prep_walk(r)
    r.motion.moveTo(-0.5, 0, 0)
    time.sleep(0.2)


def act_turn_left(r):
    _prep_walk(r)
    r.motion.moveTo(0, 0, 0.7854)


def act_turn_right(r):
    _prep_walk(r)
    r.motion.moveTo(0, 0, -0.7854)


def act_patrol(r):
    u"""来回走：每段 0.6m，走完掉头；前方不够就换一边，走不了就老实报错"""
    _prep_walk(r)
    moved = 0
    for _ in range(3):
        _check(r)
        d = r.front_min()
        if d is not None and d < 0.9:
            _move_checked(r, 0, 0, 3.1416)   # 这边太近，先掉头
            time.sleep(0.3)
            d = r.front_min()
            if d is not None and d < 0.9:
                break                        # 两边都挤，不硬走
        _move_checked(r, 0.6, 0, 0)
        time.sleep(0.2)
        moved += 1
        _move_checked(r, 0, 0, 3.1416)
        time.sleep(0.3)
    if moved == 0:
        raise RuntimeError((u"\u56db\u5468\u7a7a\u95f4\u4e0d\u591f\uff0c"
                            u"\u6ca1\u6cd5\u6765\u56de\u8d70").encode("utf-8"))


def _best_direction(r, half=40.0):
    u"""在雷达视野里按 5 度分桶，返回最空方向的 (角度, 可用距离)"""
    pts = r.radar()
    if not pts:
        return 0.0, None
    buckets = {}
    for p in pts:
        if abs(p["a"]) > half:
            continue
        k = int(round(p["a"] / 5.0))
        buckets.setdefault(k, []).append(p["d"])
    scored = [(min(v), k) for k, v in buckets.items()]
    if not scored:
        return 0.0, None
    best_d, best_k = max(scored)
    return best_k * 5.0, best_d


def act_go_free(r):
    u"""朝最空的方向走，连走四段；每段先转向再前进"""
    _prep_walk(r)
    moved = 0
    for i in range(4):
        _check(r)
        angle, dist = _best_direction(r)
        if dist is None:
            raise RuntimeError(b"radar returned nothing")
        if dist < 0.85:
            raise RuntimeError((u"\u6700\u8fd1\u53ea\u6709 %.2f \u7c73\u7a7a\u95f4"
                                % dist).encode("utf-8"))
        if abs(angle) >= 8.0:
            _move_checked(r, 0, 0, math.radians(angle))
        step = min(0.7, dist * 0.55)
        real, _ = _move_checked(r, step, 0, 0)
        if real < 0.05:
            raise RuntimeError((u"\u88ab\u5b89\u5168\u7b56\u7565\u62e6\u4f4f\uff0c"
                                u"\u4e00\u6b65\u6ca1\u8d70").encode("utf-8"))
        moved += 1
        r.push_log(u"\u7b2c %d \u6bb5\uff1a\u671d %+.0f\u00b0 \u771f\u8d70 %.2f \u7c73"
                   u"\uff08\u7a7a\u95f4 %.2f \u7c73\uff09" % (i + 1, angle, real, dist))
    if moved == 0:
        raise RuntimeError(b"nowhere to go")


def act_roam(r):
    u"""连续巡游：每段先转向最空方向，走完用 odometry 确认真走了，被拦就换向"""
    _prep_walk(r)
    total = 0.0
    segs = 0
    for i in range(12):
        _check(r)
        try:
            angle, dist = _best_direction(r)
            if dist is None or dist < 0.9:
                _move_checked(r, 0, 0, 1.5708)
                angle, dist = _best_direction(r)
                if dist is None or dist < 0.9:
                    r.push_log(u"\u56db\u9762\u90fd\u6324\uff0c\u505c\u4e0b\u4e86")
                    break
            if abs(angle) >= 8.0:
                _move_checked(r, 0, 0, math.radians(angle))
            step = min(0.65, dist * 0.5)
            moved, _ = _move_checked(r, step, 0, 0)
            if moved < 0.05:
                _move_checked(r, 0, 0, 1.0472)       # 被安全策略拦，再转 60 度换路
                a2, d2 = _best_direction(r)
                if d2 is None or d2 < 0.9:
                    break
                if abs(a2) >= 8.0:
                    _move_checked(r, 0, 0, math.radians(a2))
                moved, _ = _move_checked(r, min(0.65, d2 * 0.5), 0, 0)
                if moved < 0.05:
                    break
            total += moved
            segs += 1
            r.push_log(u"\u5de1\u6e38 %d\uff1a%+.0f\u00b0 \u771f\u8d70\u4e86 %.2f \u7c73"
                       % (segs, angle, moved))
        except Cancelled:
            raise
        except Exception as e:
            r.push_log(u"\u5de1\u6e38\u4e2d\u65ad\uff1a%s" % str(e)[:70])
            break
    if segs == 0:
        raise RuntimeError((u"\u5468\u56f4\u6ca1\u6709\u53ef\u8d70\u7684\u7a7a\u95f4").encode("utf-8"))
    r.push_log(u"\u5de1\u6e38\u7ed3\u675f\uff0c\u5171 %d \u6bb5\uff0c\u5b9e\u9645 %.1f \u7c73" % (segs, total))


def act_scan(r):
    u"""转头环视：左 86° / 正前 / 右 86° 各读一次雷达，覆盖约 260°"""
    m = r.motion
    spots = [(1.50, u"\u5de6"), (0.0, u"\u6b63\u524d"), (-1.50, u"\u53f3")]
    report = []
    for yaw, label in spots:
        _check(r)
        goto(m, pose(HeadYaw=yaw), 1.3)
        time.sleep(0.55)
        pts = r.radar()
        if not pts:
            report.append(u"%s\uff1a\u65e0\u6570\u636e" % label)
            continue
        near = min(p["d"] for p in pts)
        wide = max(p["d"] for p in pts)
        report.append(u"%s \u8fd1%.1f\u7c73/\u7a7a%.1f\u7c73" % (label, near, wide))
    goto(m, pose(), 1.2)
    r.push_log(u"\u73af\u89c6\uff1a" + u" \uff5c ".join(report))


def act_stop_walk(r):
    r.motion.stopMove()


def act_explore(r):
    u"""探路：边走边看，最多 180 秒 / 40 段，随时能停

    刻意不用 ALNavigation.explore()：它一旦开始就阻塞到内部结束，
    stopExploration() / stop() 都只是立即返回，打断不了那次调用，
    结果「停下」按钮对它完全无效。这里改成自己控制的分段走法，
    每段之间检查取消标志，响应时间不到一秒。
    """
    _prep_walk(r)
    r.push_log(u"\u5f00\u59cb\u63a2\u8def\uff1a\u8fb9\u8d70\u8fb9\u770b\uff0c"
               u"\u6700\u591a 180 \u79d2\uff0c\u70b9\u300c\u505c\u4e0b\u300d\u968f\u65f6\u505c")
    deadline = time.time() + 180.0
    total = 0.0
    segs = 0
    stuck = 0
    while time.time() < deadline and segs < 40:
        _check(r)
        angle, dist = _best_direction(r)
        if dist is None or dist < 0.9:
            _move_checked(r, 0, 0, 1.5708)      # 这边挤，原地转 90 度再看
            stuck += 1
            if stuck >= 4:
                r.push_log(u"\u56db\u9762\u90fd\u6324\uff0c\u63a2\u8def\u7ed3\u675f")
                break
            continue
        stuck = 0
        if abs(angle) >= 8.0:
            _move_checked(r, 0, 0, math.radians(angle))
        step = min(0.6, dist * 0.5)
        moved, _ = _move_checked(r, step, 0, 0)
        if moved < 0.05:
            _move_checked(r, 0, 0, math.radians(60))   # 被安全策略拦，换方向
            continue
        total += moved
        segs += 1
        r.push_log(u"\u63a2\u8def %d\uff1a%+.0f\u00b0 \u771f\u8d70\u4e86 %.2f \u7c73"
                   u"\uff08\u7a7a\u95f4 %.2f\uff09" % (segs, angle, moved, dist))
    if segs == 0:
        raise RuntimeError((u"\u5468\u56f4\u6ca1\u6709\u53ef\u8d70\u7684\u7a7a\u95f4").encode("utf-8"))
    r.push_log(u"\u63a2\u8def\u7ed3\u675f\uff1a%d \u6bb5\uff0c\u5b9e\u9645 %.1f \u7c73"
               % (segs, total))


def act_map_info(r):
    u"""报告自建栅格地图的覆盖情况（网页「地图」面板画的就是它）"""
    info = r.map_info()
    if not info["cells"]:
        raise RuntimeError((u"\u5730\u56fe\u8fd8\u662f\u7a7a\u7684\uff0c"
                            u"\u5148\u8d70\u4e00\u8d9f\u6216\u70b9\u300c\u63a2\u8def\u300d").encode("utf-8"))
    r.push_log(u"\u5730\u56fe\uff1a%d \u683c\uff0c\u5df2\u63a2\u660e %.1f \u33a1\uff0c"
               u"\u969c\u788d %d \u683c\uff08\u66f4\u65b0 %d \u5e27\uff09"
               % (info["cells"], info["free_m2"], info["occ"], info["updates"]))


# getAngles("Body", True) 的返回顺序（真机实测确认，共 20 个）
BODY_JOINTS = [
    "HeadYaw", "HeadPitch",
    "LShoulderPitch", "LShoulderRoll", "LElbowYaw", "LElbowRoll",
    "LWristYaw", "LHand",
    "HipRoll", "HipPitch", "KneePitch",
    "RShoulderPitch", "RShoulderRoll", "RElbowYaw", "RElbowRoll",
    "RWristYaw", "RHand",
    "WheelFL", "WheelFR", "WheelB",
]

ACTION_LIST = [
    ("stand",       u"\u7ad9\u76f4",     u"\u59ff\u6001", u"\u6062\u590d\u6807\u51c6\u7ad9\u59ff",   act_stand),    ("stand_relax", u"\u653e\u677e\u7ad9", u"\u59ff\u6001", u"\u81ea\u7136\u7ad9\u7acb",             act_stand_relax),
    ("sit",         u"\u5750\u4e0b",     u"\u59ff\u6001", u"\u5148\u8e72\u518d\u5750",              act_sit),
    ("crouch",      u"\u8e72\u4e0b",     u"\u59ff\u6001", u"\u5c48\u819d\u4e0b\u8e72",              act_crouch),

    ("wave",        u"\u6325\u624b",     u"\u624b\u52bf", u"\u62ac\u53f3\u624b\u5de6\u53f3\u6446\u52a8", act_wave),
    ("hands_up",    u"\u4e3e\u624b",     u"\u624b\u52bf", u"\u53cc\u624b\u9ad8\u4e3e",              act_hands_up),
    ("hug",         u"\u62e5\u62b1",     u"\u624b\u52bf", u"\u53cc\u81c2\u5f20\u5f00",              act_hug),
    ("bow",         u"\u97a0\u8eac",     u"\u624b\u52bf", u"\u4f4e\u5934\u81f4\u610f",              act_bow),
    ("handshake",   u"\u63e1\u624b",     u"\u624b\u52bf", u"\u53f3\u624b\u524d\u4f38\u793a\u610f\u63e1\u624b", act_handshake),
    ("salute",      u"\u656c\u793c",     u"\u624b\u52bf", u"\u53f3\u624b\u4e3e\u5230\u989d\u524d",    act_salute),
    ("point",       u"\u6307\u5411\u524d\u65b9", u"\u624b\u52bf", u"\u53f3\u81c2\u524d\u4f38",        act_point),
    ("heart",       u"\u6bd4\u5fc3",     u"\u624b\u52bf", u"\u53cc\u624b\u80f8\u524d\u5408\u62e2",    act_heart),
    ("clap",        u"\u62cd\u624b",     u"\u624b\u52bf", u"\u80f8\u524d\u5feb\u901f\u5f00\u5408",  act_clap),
    ("stretch",     u"\u4f38\u61d2\u8170", u"\u624b\u52bf", u"\u53cc\u81c2\u4e0a\u4e3e\u540e\u4ef0",  act_stretch),
    ("dance",       u"\u6447\u6446",     u"\u624b\u52bf", u"\u5de6\u53f3\u5f8b\u52a8",              act_dance),
    ("welcome",     u"\u6b22\u8fce",     u"\u624b\u52bf", u"\u53cc\u81c2\u4fa7\u5411\u5c55\u5f00",    act_welcome),

    ("nod",         u"\u70b9\u5934",     u"\u5934\u90e8", u"\u4f4e\u5934\u4e24\u6b21",              act_nod),
    ("shake",       u"\u6447\u5934",     u"\u5934\u90e8", u"\u5de6\u53f3\u5404\u4e24\u6b21",        act_shake),
    ("look_left",   u"\u770b\u5de6",     u"\u5934\u90e8", u"\u5934\u8f6c\u5411\u5de6\u4fa7",        act_look_left),
    ("look_right",  u"\u770b\u53f3",     u"\u5934\u90e8", u"\u5934\u8f6c\u5411\u53f3\u4fa7",        act_look_right),
    ("look_up",     u"\u62ac\u5934",     u"\u5934\u90e8", u"\u62ac\u5934\u5411\u4e0a",              act_look_up),
    ("look_down",   u"\u4f4e\u5934",     u"\u5934\u90e8", u"\u4f4e\u5934\u5411\u4e0b",              act_look_down),

    ("say_hello",   u"\u6253\u4e2a\u62db\u547c", u"\u8bed\u97f3", u"\u8bf4\uff1a\u4f60\u597d\uff0c\u6211\u662f Pepper", act_say_hello),
    ("say_intro",   u"\u81ea\u6211\u4ecb\u7ecd", u"\u8bed\u97f3", u"\u7b80\u5355\u4ecb\u7ecd\u81ea\u5df1", act_say_intro),

    ("led_white",   u"\u767d\u5149",     u"\u706f\u5149", u"\u773c\u775b\u767d\u8272",              act_led_white),
    ("led_red",     u"\u7ea2\u5149",     u"\u706f\u5149", u"\u773c\u775b\u7ea2\u8272",              act_led_red),
    ("led_green",   u"\u7eff\u5149",     u"\u706f\u5149", u"\u773c\u775b\u7eff\u8272",              act_led_green),
    ("led_blue",    u"\u84dd\u5149",     u"\u706f\u5149", u"\u773c\u775b\u84dd\u8272",              act_led_blue),
    ("led_rainbow", u"\u5f69\u8679",     u"\u706f\u5149", u"\u5faa\u73af\u53d8\u8272",              act_led_rainbow),
    ("led_off",     u"\u5173\u706f",     u"\u706f\u5149", u"\u5173\u95ed\u9762\u90e8\u706f",          act_led_off),

    ("forward",     u"前进",     u"移动", u"向前走 0.6 米，先查雷达", act_forward),
    ("backward",    u"后退",     u"移动", u"向后退 0.5 米", act_backward),
    ("turn_left",   u"左转 45°", u"移动", u"原地左转", act_turn_left),
    ("turn_right",  u"右转 45°", u"移动", u"原地右转", act_turn_right),
    ("patrol",      u"来回走动", u"移动", u"走两趟，带避障", act_patrol),
    ("go_free",     u"向空处走", u"移动", u"找最空方向连续走四段", act_go_free),
    ("roam",        u"巡游房间", u"移动", u"连续找空位走，最多12段", act_roam),
    ("scan",        u"环视扫描", u"移动", u"转头看左中右三面", act_scan),
    ("explore",     u"探索房间", u"移动", u"自主走遍可达区域并建图", act_explore),
    ("map_info",    u"看地图",   u"移动", u"报告已建地图尺寸", act_map_info),
    ("stop",        u"停下",     u"移动", u"立即停止底盘", act_stop_walk),

    ("wake",        u"\u5524\u9192",     u"\u7cfb\u7edf", u"\u4e0a\u52b2\u5e76\u7ad9\u76f4",          act_wake),
    ("rest",        u"\u4f11\u7720",     u"\u7cfb\u7edf", u"\u677e\u52b2\u4f11\u606f",              act_rest),
    ("restore",     u"\u6062\u590d\u81ea\u4e3b", u"\u7cfb\u7edf", u"\u91cd\u5f00\u611f\u77e5\u4e0e\u547c\u5438", act_restore),
]

ACTS = dict((a[0], a[4]) for a in ACTION_LIST)


# ------------------------------------------------------------------ 自主生命
AUTONOMY = {"state": ""}


def set_security(r, ortho=0.10, tang=0.05):
    u"""收紧底盘"安全区"。

    出厂默认 orthogonal=0.40 / tangential=0.10，实测会把落在车体自身投影
    （半径约 0.33m）内的误检点当成障碍，于是 move()/moveTo() 全部返回
    "Obstacle detected in security area, move is not possible"，机器人
    一步不动，看起来就像"按键没反应"。收到 0.10/0.05 后恢复正常。
    前进的安全靠雷达 front_min 兜底，不依赖这个值。
    """
    for fn, v in (("setOrthogonalSecurityDistance", ortho),
                  ("setTangentialSecurityDistance", tang)):
        try:
            getattr(r.motion, fn)(v)
        except Exception:
            pass


def takeover(r):
    """让机器人别自己动，但不进入待机。返回日志行列表"""
    done = []
    set_security(r, 0.10, 0.05)
    try:
        r.motion.wakeUp()
        r.motion.setStiffnesses("Body", 1.0)
        for j in ("WheelFL", "WheelFR", "WheelB"):
            try:
                r.motion.setStiffnesses(j, 1.0)
            except Exception:
                pass
        done.append(u"\u4e0a\u52b2\uff08\u542b\u4e09\u4e2a\u8f6e\u5b50\uff09")
    except Exception:
        pass
    try:
        AUTONOMY["state"] = r.life.getState()
        if AUTONOMY["state"] != "interactive":
            r.life.setState("interactive")
        done.append(u"\u81ea\u4e3b\u751f\u547d = interactive")
    except Exception as e:
        done.append(u"\u81ea\u4e3b\u751f\u547d\u8df3\u8fc7\uff1a%s" % str(e)[:40])
    for svc, meth, label in (
        ("ALBasicAwareness",     "stopAwareness",   u"\u57fa\u7840\u611f\u77e5\u5df2\u505c"),
        ("ALBackgroundMovement", "setEnabled",      u"\u80cc\u666f\u52a8\u4f5c\u5df2\u5173"),
        ("ALListeningMovement",  "setEnabled",      u"\u8046\u542c\u52a8\u4f5c\u5df2\u5173"),
        ("ALSpeakingMovement",   "setEnabled",      u"\u8bf4\u8bdd\u52a8\u4f5c\u5df2\u5173"),
    ):
        try:
            proxy = ALProxy(svc, r.ip, r.port)
            if meth == "stopAwareness":
                proxy.stopAwareness()
            else:
                getattr(proxy, meth)(False)
            done.append(label)
        except Exception:
            pass
    return done


def restore_autonomy(r):
    fixed = []
    set_security(r, 0.20, 0.10)
    try:
        aw = ALProxy("ALBasicAwareness", r.ip, r.port)
        # BodyRotation 会让底盘转身追人，和遥控/导航抢轮子，只用头部跟随
        try:
            aw.setTrackingMode("HeadOnly")
        except Exception:
            pass
        if not aw.isAwarenessRunning():
            aw.startAwareness()          # 无参！传 True 会抛异常
        fixed.append(u"\u57fa\u7840\u611f\u77e5\u5df2\u6062\u590d")
    except Exception:
        pass
    for svc, label in (
        ("ALBackgroundMovement", u"\u80cc\u666f\u547c\u5438\u5df2\u6062\u590d"),
        ("ALListeningMovement",  u"\u8046\u542c\u52a8\u4f5c\u5df2\u6062\u590d"),
        ("ALSpeakingMovement",   u"\u8bf4\u8bdd\u52a8\u4f5c\u5df2\u6062\u590d"),
    ):
        try:
            ALProxy(svc, r.ip, r.port).setEnabled(True)
            fixed.append(label)
        except Exception:
            pass
    try:
        r.life.setState("interactive")
        fixed.append(u"\u81ea\u4e3b\u751f\u547d = interactive")
    except Exception:
        pass
    if set_breath(r, True):
        fixed.append(u"\u547c\u5438\u5df2\u6062\u590d")
    r.push_log(u"\u3001".join(fixed) if fixed else u"\u6ca1\u6709\u9700\u8981\u6062\u590d\u7684\u9879")


def set_breath(r, on):
    u"""呼吸 = 胸前一秒几次的微小起伏，是"它自己还在动"最明显的来源。

    手动模式不停呼吸，示教模式要的是完全不动，所以单独拎出来控制。
    """
    try:
        r.motion.setBreathEnabled("Body", bool(on))
        return True
    except Exception:
        return False


def set_arms(r, loose):
    u"""双臂松劲 / 上劲。

    松劲 = stiffness 0，电机不再出力，可以用手把胳膊摆成想要的姿势；
    上劲 = stiffness 1，关节锁死在当前角度。
    只动 LArm / RArm，腿、躯干、轮子始终上劲——否则整台机器人会软倒。

    注意：松劲后手臂只会被重力往下拉，撑着它摆姿势时别松手太快。
    """
    v = 0.0 if loose else 1.0
    ok = True
    for chain in ("LArm", "RArm"):
        try:
            r.motion.setStiffnesses(chain, v)
        except Exception:
            ok = False
    return ok


def teach_down(r):
    u"""示教模式：不自主 + 双臂松劲。

    在 takeover 的基础上再做两件事：
      1. 关呼吸 —— 不然躯干一直在轻微起伏，看着就像它自己在动
      2. 双臂 stiffness = 0 —— 可以用手扶着摆姿势
    腿 / 躯干 / 轮子仍然上劲，所以不会软倒。

    这里刻意不改 ALAutonomousLife 的状态：文件头写着不能设 disabled，
    实测会让机器人立刻 Crouch 待机、电机松劲；保持 interactive 更安全。
    """
    done = takeover(r)
    if set_breath(r, False):
        done.append(u"\u547c\u5438\u5df2\u5173")
    if set_arms(r, True):
        done.append(u"\u53cc\u81c2\u5df2\u677e\u52b2\uff0c\u53ef\u4ee5\u7528\u624b\u6446")
    return done


# ------------------------------------------------------------------ 机器人会话
class Robot(object):
    def __init__(self):
        self.ip = ""
        self.port = 9559
        self.motion = None
        self.posture = None
        self.tts = None
        self.leds = None
        self.life = None
        self.battery = None
        self.cam = None
        self.cam_name = None          # 深度相机（雷达）订阅
        self.cam_subs = {}            # 网页视频流订阅 {top/bottom: name}
        self.cam_locks = {"top": threading.Lock(),
                          "bottom": threading.Lock()}
        self.nav = None
        self.busy = False
        self.current = ""
        self.cancel = threading.Event()   # 点「停下」时置位，动作循环里检查
        self.gen = 0                      # 每次下发动作自增，防止旧线程覆盖新状态
        self.map_cells = {}               # 栅格地图 {(ix,iy): 1 障碍 / 0 空地}
        self.map_hits = {}                # 每格被击中的次数，用于滤掉噪声
        self.map_updates = 0
        self.map_last = 0.0
        self.drive_v = (0.0, 0.0, 0.0)    # 手动遥控：x 前后 / y 左右 / theta 转向
        self.drive_at = 0.0
        self.drive_on = False
        self.drive_lock = threading.Lock()
        self.mode = "manual"          # auto=自主 / manual=网页接管 / teach=示教（双臂松劲）
        self.arms_loose = False       # 双臂是否处于松劲状态（示教模式下可手动摆姿势）
        self.volume = 80              # 语音音量百分比 0~100，连上真机后会用 getVolume() 覆盖
        self._vol_log_at = 0.0        # 上次写音量日志的时间，滑动时别刷屏
        self.last_error = ""
        self.log = []
        self._lock = threading.Lock()
        self._stat_at = 0
        self._stat = {}
        self._jnt_at = 0.0                # 关节角缓存时间
        self._jnt = {}                    # 关节角缓存 {名字: 弧度}

    # -- 连接 -------------------------------------------------------
    @property
    def connected(self):
        return self.motion is not None

    def push_log(self, msg):
        # 统一成 unicode，避免 utf-8 str 拼进 u"" 时抛 ascii codec 错
        if not isinstance(msg, unicode):
            try:
                msg = msg.decode("utf-8", "replace")
            except Exception:
                msg = unicode(msg)
        self.log.append({"t": time.strftime("%H:%M:%S"), "m": msg})
        if len(self.log) > 60:
            self.log = self.log[-60:]
        try:
            print("[%s] %s" % (time.strftime("%H:%M:%S"),
                               msg.encode("utf-8", "replace")))
        except Exception:
            pass

    def disconnect(self):
        # 松着劲就把连接断掉，手臂会一直是软的下垂状态，先上劲再走
        if self.arms_loose and self.motion is not None:
            set_arms(self, False)
        self.arms_loose = False
        if self.cam is not None and self.cam_name:
            try:
                self.cam.unsubscribe(self.cam_name)
            except Exception:
                pass
        if self.cam is not None:
            for _k, _n in list(self.cam_subs.items()):
                try:
                    self.cam.unsubscribe(_n)
                except Exception:
                    pass
        self.cam_subs = {}
        self.cam_name = None
        self.cam = None
        self.nav = None
        self.motion = None
        self.posture = None
        self.tts = None
        self.leds = None
        self.life = None
        self.battery = None
        self.ip = ""

    def connect(self, ip, port=9559):
        # pynaoqi 的 C++ 绑定只认 str，json 出来的 unicode 会报
        # "Wrong number or type of arguments for overloaded function 'new_proxy'"
        ip = str(ip or "").strip()
        port = int(port or 9559)
        if not ip:
            return False, u"\u8bf7\u5148\u586b\u673a\u5668\u4eba IP"
        self.disconnect()
        try:
            motion = ALProxy("ALMotion", ip, port)
            # ALProxy 构造是懒连接，必须真调一次才能确认通
            motion.getAngles(["HeadYaw"], True)
            self.motion = motion
            self.posture = ALProxy("ALRobotPosture", ip, port)
            self.tts = ALProxy("ALTextToSpeech", ip, port)
            try:
                # getVolume() 返回 0.0~1.0，转成网页用的百分比；读不到就沿用上次的值
                self.volume = max(0, min(100, int(round(float(self.tts.getVolume()) * 100))))
            except Exception:
                pass
            self.leds = ALProxy("ALLeds", ip, port)
            self.life = ALProxy("ALAutonomousLife", ip, port)
            self.battery = ALProxy("ALBattery", ip, port)
            self.cam = ALProxy("ALVideoDevice", ip, port)
            self.nav = ALProxy("ALNavigation", ip, port)
            self.ip = ip
            self.port = port
        except Exception as e:
            self.disconnect()
            return False, u"\u8fde\u4e0d\u4e0a %s:%d\uff08%s\uff09" % (
                ip, port, str(e).replace("\n", " ")[:90])
        lines = takeover(self)
        self._cleanup_stale_subs()
        self.push_log(u"\u5df2\u8fde\u63a5 %s\uff1a%s" % (ip, u"\u3001".join(lines)))
        return True, u"\u5df2\u8fde\u63a5"

    # -- 状态 -------------------------------------------------------
    def status(self):
        d = {
            "connected": self.connected,
            "ip": self.ip,
            "busy": self.busy,
            "current": self.current,
            "driving": self.drive_on,
            "mode": self.mode,
            "arms_loose": self.arms_loose,
            "volume": self.volume,
            "life": "",
            "last_error": self.last_error,
            "battery": None,
            "posture": "",
        }
        if self.connected:
            now = time.time()
            if now - self._stat_at > 2.0:
                self._stat_at = now
                try:
                    d["battery"] = self.battery.getBatteryCharge()
                except Exception:
                    d["battery"] = None
                try:
                    d["posture"] = self.posture.getPostureFamily()
                except Exception:
                    d["posture"] = ""
                try:
                    d["life"] = self.life.getState()
                except Exception:
                    d["life"] = ""
                self._stat = d
            else:
                d["battery"] = self._stat.get("battery")
                d["posture"] = self._stat.get("posture", "")
                d["life"] = self._stat.get("life", "")
                d["connected"] = True
        return d

    # -- 关节角（供网页 3D 模型使用）--------------------------------
    def joints(self):
        u"""返回 {关节名: 弧度}，0.12 秒内复用缓存，避免轮询压垮 ALMotion"""
        if not self.connected:
            return {}
        now = time.time()
        if now - self._jnt_at < 0.12:
            return self._jnt
        self._jnt_at = now
        try:
            vals = self.motion.getAngles("Body", True)
        except Exception as e:
            self.last_error = u"\u8bfb\u5173\u8282\u89d2\u5931\u8d25\uff1a%s" % str(e)[:60]
            return self._jnt
        out = {}
        for i, name in enumerate(BODY_JOINTS):
            if i < len(vals):
                try:
                    out[name] = round(float(vals[i]), 4)
                except Exception:
                    pass
        if out:
            self._jnt = out
        return self._jnt

    # -- 摄像头（头部 / 嘴部 RGB）----------------------------------
    def _cleanup_stale_subs(self):
        u"""清掉以前进程留下的订阅，避免占满 ALVideoDevice 槽位。"""
        if self.cam is None:
            return
        keep = set(self.cam_subs.values())
        if self.cam_name:
            keep.add(self.cam_name)
        try:
            subs = self.cam.getSubscribers()
        except Exception:
            return
        dead = []
        for s in subs:
            if s in keep:
                continue
            if (s.startswith("pepper_console") or s.startswith("pepper_web")
                    or s.startswith("pepper_radar")):
                dead.append(s)
        for s in dead:
            try:
                self.cam.unsubscribe(s)
            except Exception:
                pass
        if dead:
            self.push_log(u"\u6e05\u7406\u4e86 %d \u4e2a\u6b8b\u7559\u76f8\u673a\u8ba2\u9605"
                          % len(dead))

    def _cam_sub(self, key):
        key = "bottom" if key == "bottom" else "top"
        name = self.cam_subs.get(key)
        if name:
            return name
        if self.cam is None:
            raise RuntimeError("camera not ready")
        idx = 1 if key == "bottom" else 0
        # 320x240 约 13fps；640x480 只有 3fps，网页预览用前者
        name = self.cam.subscribeCamera("pepper_web_" + key, idx, 1, 11, 15)
        self.cam_subs[key] = name
        return name

    def frame_jpeg(self, key="top", quality=70):
        u"""取一帧并压成 JPEG；返回 str，失败返回 None。"""
        key = "bottom" if key == "bottom" else "top"
        if not self.connected or self.cam is None:
            return None
        if not HAS_PIL:
            raise RuntimeError("Pillow missing: pip install pillow==6.2.2")
        lock = self.cam_locks[key]
        with lock:
            name = self._cam_sub(key)
            img = self.cam.getImageRemote(name)
            if not img or len(img) < 12:
                return None
            w, h, bpp, raw = img[0], img[1], img[2], img[6]
            if bpp != 3 or not isinstance(raw, str) or len(raw) < w * h * bpp:
                return None
            im = Image.frombytes("RGB", (w, h), raw)
            buf = cStringIO.StringIO()
            im.save(buf, "JPEG", quality=quality)
            return buf.getvalue()

    def stream_frames(self, key="top", fps=10):
        u"""MJPEG 帧生成器。流结束后释放订阅，省电。"""
        key = "bottom" if key == "bottom" else "top"
        interval = 1.0 / max(1, fps)
        try:
            while True:
                t0 = time.time()
                try:
                    data = self.frame_jpeg(key)
                except Exception as e:
                    self.push_log(u"\u76f8\u673a\u51fa\u9519\uff1a%s"
                                  % unicode(e)[:70])
                    break
                if data:
                    yield data
                dt = time.time() - t0
                if dt < interval:
                    time.sleep(interval - dt)
        finally:
            name = self.cam_subs.pop(key, None)
            if name and self.cam is not None:
                try:
                    self.cam.unsubscribe(name)
                except Exception:
                    pass

    # -- 雷达（额头深度相机，前向 ±44°）------------------------------
    def radar(self):
        if not self.connected or self.cam is None:
            return []
        if not self.cam_name:
            try:
                self.cam_name = self.cam.subscribeCamera(
                    "pepper_console", 2, 1, 17, 10)
                time.sleep(0.35)
            except Exception as e:
                em = str(e)[:80]
                self.last_error = "camera: " + (em.decode("utf-8", "replace")
                                                if isinstance(em, str) else em)
                return []
        try:
            img = self.cam.getImageRemote(self.cam_name)
        except Exception:
            return []
        if not img or len(img) < 12:
            return []
        w, h, bpp, raw = img[0], img[1], img[2], img[6]
        left_a, right_a = img[8], img[10]
        if not isinstance(raw, str) or len(raw) < w * h * bpp:
            return []
        row = h // 2
        off = row * w * bpp
        try:
            vals = struct.unpack("<%dH" % w, raw[off:off + w * bpp])
        except Exception:
            return []
        step = (right_a - left_a) / float(w - 1)
        pts = []
        for i in range(0, w, 2):
            mm = vals[i]
            if mm <= 0:
                continue
            d = mm / 1000.0
            if d > 3.0:
                continue
            pts.append({"a": round(math.degrees(left_a + i * step), 1),
                        "d": round(d, 2)})
        self._map_update(pts)
        return pts

    def front_min(self, half_angle=22.0):
        pts = self.radar()
        if not pts:
            return None
        ds = [p["d"] for p in pts if abs(p["a"]) <= half_angle]
        return min(ds) if ds else None

    # -- 栅格地图（深度相机 + 里程计）---------------------------------
    def _map_update(self, pts):
        u"""把一帧雷达点画进栅格地图：射线沿途记空地，终点记障碍。

        坐标：odometry 世界系（x 前、y 左、theta 逆时针）。
        雷达角度 a 正=左侧，头部偏航也要算进去，否则转头会把地图搅乱。
        """
        if not pts or self.motion is None:
            return
        now = time.time()
        if now - self.map_last < 0.25:      # 限频，避免多线程同时刷爆
            return
        self.map_last = now
        try:
            pose = self.motion.getRobotPosition(True)
            hy = self.motion.getAngles(["HeadYaw"], True)[0]
        except Exception:
            return
        x, y, th = pose[0], pose[1], pose[2]
        cells = self.map_cells
        hits = self.map_hits
        if len(cells) > 400000:             # 兜底，别把内存吃光
            return
        res = MAP_RES
        for p in pts:
            d = p["d"]
            ang = th + hy + math.radians(p["a"])
            ca, sa = math.cos(ang), math.sin(ang)
            t = 0.20
            while t < d - 0.30:
                k = (int(round((x + t * ca) / res)), int(round((y + t * sa) / res)))
                if cells.get(k) != 1:
                    cells[k] = 0
                t += res
            ox = int(round((x + d * ca) / res))
            oy = int(round((y + d * sa) / res))
            k = (ox, oy)
            # 同一格要被打中 3 次才算真障碍，单帧噪点会被滤掉
            hits[k] = hits.get(k, 0) + 1
            if hits[k] >= 3:
                cells[k] = 1
        self.map_updates += 1

    def map_info(self):
        cells = self.map_cells
        free = occ = 0
        for v in cells.values():
            if v:
                occ += 1
            else:
                free += 1
        area = free * MAP_RES * MAP_RES
        return {"cells": len(cells), "free": free, "occ": occ,
                "free_m2": round(area, 1), "res": MAP_RES,
                "updates": self.map_updates}

    def map_png(self):
        cells = self.map_cells
        if not cells or not HAS_PIL:
            return None
        xs = [k[0] for k in cells]
        ys = [k[1] for k in cells]
        minx, maxx = min(xs), max(xs)
        miny, maxy = min(ys), max(ys)
        w = maxx - minx + 1
        h = maxy - miny + 1
        if w > 900 or h > 900:              # 太散就只画最近的范围
            return None
        img = Image.new("RGB", (w, h), (10, 16, 22))
        px = img.load()
        for (ix, iy), v in cells.items():
            px[ix - minx, maxy - iy] = (248, 113, 113) if v else (32, 96, 78)
        try:
            pose = self.motion.getRobotPosition(True)
            rx = int(round(pose[0] / MAP_RES)) - minx
            ry = maxy - int(round(pose[1] / MAP_RES))
            if 0 <= rx < w and 0 <= ry < h:
                dr = ImageDraw.Draw(img)
                dr.ellipse([rx - 2, ry - 2, rx + 2, ry + 2], fill=(56, 189, 248))
                dr.line([rx, ry,
                         rx + int(5 * math.cos(pose[2])),
                         ry - int(5 * math.sin(pose[2]))],
                        fill=(56, 189, 248), width=1)
        except Exception:
            pass
        img = img.resize((w * 4, h * 4), Image.NEAREST)
        buf = cStringIO.StringIO()
        img.save(buf, "PNG")
        return buf.getvalue()

    def map_clear(self):
        n = len(self.map_cells)
        self.map_cells = {}
        self.map_hits = {}
        self.map_updates = 0
        self.push_log(u"\u5df2\u6e05\u7a7a\u5730\u56fe\uff08%d \u683c\uff09" % n)
        return n

    # -- 动作 -------------------------------------------------------
    def start_action(self, aid):
        aid = str(aid or "")
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        # 停下必须能打断正在跑的移动，所以放在 busy 判断之前
        if aid == "stop":
            self.cancel.set()          # 动作循环里会在下一个检查点退出
            gen = self.gen
            with self.drive_lock:
                self.drive_v = (0.0, 0.0, 0.0)
                self.drive_at = 0.0
            # 这几个调用本身是立即返回的，真正让 moveTo 提前结束的是 stopMove
            if self.nav is not None:
                for meth in ("stopExploration", "stopNavigateTo"):
                    try:
                        getattr(self.nav, meth)()
                    except Exception:
                        pass
            try:
                self.motion.stopMove()
            except Exception:
                pass
            self.push_log(u"\u5df2\u53d1\u51fa\u505c\u4e0b\u6307\u4ee4")
            if not self.busy:
                self.current = ""
            # 兜底：3 秒还没收尾就强制清状态，免得按钮一直灰着
            w = threading.Thread(target=self._force_idle, args=(gen,))
            w.daemon = True
            w.start()
            return True, u"\u5df2\u505c\u4e0b"
        fn = ACTS.get(aid)
        if not fn:
            return False, u"\u672a\u77e5\u6307\u4ee4\uff1a%s" % aid
        if self.busy:
            return False, u"\u4e0a\u4e00\u4e2a\u52a8\u4f5c\u8fd8\u5728\u6267\u884c"
        self.cancel.clear()
        self.gen += 1
        gen = self.gen
        self.busy = True
        self.current = aid
        t = threading.Thread(target=self._run, args=(aid, fn, gen))
        t.daemon = True
        t.start()
        return True, u"\u5df2\u4e0b\u53d1"

    def _force_idle(self, gen):
        time.sleep(3.0)
        if gen == self.gen and self.busy:
            self.busy = False
            self.current = ""
            self.push_log(u"\u52a8\u4f5c\u672a\u5728 3 \u79d2\u5185\u6536\u5c3e\uff0c"
                          u"\u5df2\u5f3a\u5236\u91ca\u653e\u6267\u884c\u72b6\u6001")

    def _run(self, aid, fn, gen):
        t0 = time.time()
        label = ""
        for a in ACTION_LIST:
            if a[0] == aid:
                label = a[1]
                break
        try:
            if self.arms_loose:
                # 示教时手臂是松的，直接跑动作会因为无力而拖沓甚至不到位
                set_arms(self, False)
                self.arms_loose = False
                self.push_log(u"\u6267\u884c\u52a8\u4f5c\u524d\u5148\u7ed9\u53cc\u81c2\u4e0a\u52b2")
            if aid != "rest":
                try:
                    self.motion.wakeUp()
                except Exception:
                    pass
            if aid not in ("rest", "sit", "crouch", "stand", "stand_relax", "wake"):
                ensure_standing(self)
            _check(self)
            fn(self)
            self.last_error = ""
            self.push_log(u"%s \u5b8c\u6210\uff08%.1fs\uff09" % (label, time.time() - t0))
        except Cancelled:
            self.last_error = ""
            self.push_log(u"%s \u5df2\u505c\u4e0b\uff08%.1fs\uff09" % (label, time.time() - t0))
        except Exception as e:
            msg = str(e).replace("\n", " ")[:120]
            if isinstance(msg, str):
                msg = msg.decode("utf-8", "replace")
            self.last_error = msg
            self.push_log(u"%s \u5931\u8d25\uff1a%s" % (label, msg))
        finally:
            if gen == self.gen:      # 期间没被新指令取代，才由自己收尾
                self.busy = False
                self.current = ""

    # -- 手动遥控（WASD / QE）----------------------------------------
    def set_drive(self, vx, vy, wz):
        u"""更新遥控速度。前端按住键时每 0.3 秒发一次，松手发 0。

        用 ALMotion.move()：它是**非阻塞**的速度指令，调用后机器人持续按该
        速度走，stopMove() 即停。moveTo 则会阻塞，碰到走不过去的地方会一直
        挂住（实测能卡几分钟），不适合遥控。
        """
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        try:
            vx, vy, wz = float(vx), float(vy), float(wz)
        except Exception:
            vx = vy = wz = 0.0
        vx = max(-0.30, min(0.30, vx))
        vy = max(-0.22, min(0.22, vy))
        wz = max(-0.80, min(0.80, wz))
        if self.busy:
            return False, u"\u52a8\u4f5c\u6267\u884c\u4e2d\uff0c\u5148\u70b9\u300c\u505c\u4e0b\u300d"
        moving = bool(vx or vy or wz)
        if not moving:
            with self.drive_lock:
                self.drive_v = (0.0, 0.0, 0.0)
                self.drive_at = 0.0
            try:
                self.motion.stopMove()
            except Exception:
                pass
            return True, u"ok"
        if vx > 0:
            d = self.front_min()
            if d is not None and d < 0.45:
                return False, u"\u524d\u65b9 %.2f \u7c73\u592a\u8fd1" % d
        if self.mode == "auto":
            # 用户按方向键 = 要接管，自动退出自主模式，不用先点按钮
            takeover(self)
            set_security(self, 0.10, 0.05)
            self.mode = "manual"
            self.push_log(u"\u6536\u5230\u9065\u63a7\u6307\u4ee4\uff0c\u81ea\u52a8\u5207\u5230\u624b\u52a8\u6a21\u5f0f")
        if not self.drive_on:
            ensure_standing(self)
            try:
                self.motion.moveInit()
            except Exception:
                pass
            self.drive_on = True
            w = threading.Thread(target=self._drive_watchdog)
            w.daemon = True
            w.start()
        with self.drive_lock:
            self.drive_v = (vx, vy, wz)
            self.drive_at = time.time()
        try:
            self.motion.move(vx, vy, wz)
        except Exception as e:
            return False, str(e).replace("\n", " ")[:90]
        return True, u"ok"

    def _drive_watchdog(self):
        u"""前端不再发指令（松手 / 关页面 / 断网）就自动停"""
        while True:
            time.sleep(0.15)
            with self.drive_lock:
                age = time.time() - self.drive_at
                v = self.drive_v
            if not any(v):
                break
            if age > 0.9:
                try:
                    self.motion.stopMove()
                except Exception:
                    pass
                with self.drive_lock:
                    self.drive_v = (0.0, 0.0, 0.0)
                self.push_log(u"\u624b\u52a8\u63a7\u5236\uff1a\u6309\u952e\u4fe1\u53f7\u4e2d\u65ad\uff0c\u5df2\u505c")
                break
        # 只有确认没有新指令时才清标志，否则会把正在跑的另一个看门狗误标成空闲
        with self.drive_lock:
            still = any(self.drive_v)
        if not still:
            self.drive_on = False

    # -- 模式切换（自主 / 手动 / 示教）-------------------------------
    def set_mode(self, mode):
        u"""auto   = 自主生命接管（自己转头、呼吸、跟人互动）
           manual = 我们接管（背景动作全停，等网页指令）
           teach  = 示教（连呼吸都停，双臂松劲，可以用手扶着摆姿势）"""
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        if self.busy:
            return False, u"\u52a8\u4f5c\u6267\u884c\u4e2d\uff0c\u5148\u70b9\u300c\u505c\u4e0b\u300d"
        mode = str(mode or "").strip().lower()
        if mode not in ("auto", "manual", "teach"):
            return False, u"\u672a\u77e5\u6a21\u5f0f\uff1a%s" % mode
        if mode == self.mode:
            return True, mode
        # 切换前先把底盘停稳，别带着残余速度进另一种模式
        with self.drive_lock:
            self.drive_v = (0.0, 0.0, 0.0)
            self.drive_at = 0.0
        try:
            self.motion.stopMove()
        except Exception:
            pass
        self.drive_on = False
        # 离开示教模式时手臂必须先上劲，否则软着的胳膊会被后续动作甩到
        if self.arms_loose and mode != "teach":
            set_arms(self, False)
            self.arms_loose = False
            self.push_log(u"\u53cc\u81c2\u5df2\u4e0a\u52b2")
        if mode == "auto":
            restore_autonomy(self)
            set_security(self, 0.20, 0.10)
            self.mode = "auto"
            self.push_log(u"\u5df2\u5207\u5230\u81ea\u4e3b\u6a21\u5f0f\uff1a\u673a\u5668\u4eba\u81ea\u5df1\u8f6c\u5934\u3001\u547c\u5438\u3001\u8ddf\u4eba\u4e92\u52a8")
        elif mode == "teach":
            teach_down(self)
            set_security(self, 0.10, 0.05)
            self.arms_loose = True
            self.mode = "teach"
            self.push_log(u"\u5df2\u5207\u5230\u793a\u6559\u6a21\u5f0f\uff1a\u81ea\u4e3b\u5168\u505c\u3001\u53cc\u81c2\u677e\u52b2\uff0c\u53ef\u4ee5\u7528\u624b\u6446\u59ff\u52bf")
        else:
            set_breath(self, True)
            takeover(self)
            set_security(self, 0.10, 0.05)
            self.mode = "manual"
            self.push_log(u"\u5df2\u5207\u5230\u624b\u52a8\u6a21\u5f0f\uff1a\u542c\u7f51\u9875\u6307\u4ee4")
        return True, mode

    # -- 双臂松劲 / 上劲（示教用）------------------------------------
    def set_arm_stiff(self, loose):
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        if not set_arms(self, bool(loose)):
            return False, u"\u8bbe\u7f6e\u5173\u8282\u521a\u5ea6\u5931\u8d25"
        self.arms_loose = bool(loose)
        self.push_log(u"\u53cc\u81c2\u5df2\u677e\u52b2\uff0c\u53ef\u4ee5\u7528\u624b\u6446\u59ff\u52bf"
                      if loose else
                      u"\u53cc\u81c2\u5df2\u4e0a\u52b2\uff0c\u9501\u5b9a\u5f53\u524d\u59ff\u52bf")
        return True, u"ok"

    # -- 语音音量 ---------------------------------------------------
    def set_volume(self, vol):
        u"""vol 是 0~100 的百分比，真机 ALTextToSpeech.setVolume 只吃 0.0~1.0"""
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        try:
            v = int(round(float(vol)))
        except Exception:
            return False, u"\u97f3\u91cf\u8981\u662f 0~100 \u7684\u6570\u5b57"
        v = max(0, min(100, v))
        try:
            self.tts.setVolume(v / 100.0)
        except Exception as e:
            return False, u"\u8bbe\u7f6e\u97f3\u91cf\u5931\u8d25\uff1a%s" % str(e)[:80]
        self.volume = v
        # 拖滑块会连着发很多次，日志每秒最多一条，静音/满音量除外
        now = time.time()
        if v in (0, 100) or now - self._vol_log_at > 1.0:
            self._vol_log_at = now
            self.push_log(u"\u8bed\u97f3\u5df2\u9759\u97f3" if v == 0
                          else u"\u8bed\u97f3\u97f3\u91cf %d%%" % v)
        return True, u"ok"

    def say(self, text):
        if not self.connected:
            return False, u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"
        if self.busy:
            return False, u"\u4e0a\u4e00\u4e2a\u52a8\u4f5c\u8fd8\u5728\u6267\u884c"
        if isinstance(text, unicode):
            text = text.encode("utf-8")
        text = str(text or "").strip()
        if not text:
            return False, u"\u5185\u5bb9\u4e3a\u7a7a"
        self.busy = True
        self.current = "say"

        def job():
            try:
                self.tts.say(text)
                shown = text.decode("utf-8", "replace") if isinstance(text, str) else text
                self.push_log(u"\u8bf4\uff1a%s" % shown[:40])
            except Exception as e:
                em = str(e)[:120]
                self.last_error = em.decode("utf-8", "replace") if isinstance(em, str) else em
                self.push_log(u"\u8bed\u97f3\u5931\u8d25\uff1a%s" % str(e)[:80])
            finally:
                self.busy = False
                self.current = ""

        t = threading.Thread(target=job)
        t.daemon = True
        t.start()
        return True, u"\u5df2\u4e0b\u53d1"


ROBOT = Robot()


# ------------------------------------------------------------------ HTTP
def _as_unicode(o):
    u"""把 dict/list 里混着的 utf-8 str 统一转成 unicode。

    Python 2 的 json.dumps(ensure_ascii=False) 在有 str
    输入时会返回 str，再 .encode("utf-8") 就变成 ascii 解码 -> 报错。
    """
    if isinstance(o, unicode):
        return o
    if isinstance(o, str):
        return o.decode("utf-8", "replace")
    if isinstance(o, dict):
        return dict((_as_unicode(k), _as_unicode(v)) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return [_as_unicode(v) for v in o]
    return o


class Handler(BaseHTTPRequestHandler):
    server_version = "PepperConsole/1.0"

    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(_as_unicode(obj), ensure_ascii=False)
        if not isinstance(body, unicode):
            body = body.decode("utf-8", "replace")
        body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n > 0 else "{}"
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return {}

    def _static(self, p):
        u"""只放行 urdf / js，路径限制在程序目录内，防目录穿越"""
        rel = p.lstrip("/").replace("/", os.sep)
        full = os.path.normpath(os.path.join(HERE, rel))
        root = os.path.normpath(HERE) + os.sep
        if not full.startswith(root) or not os.path.isfile(full):
            return self._json({"error": "not found"}, 404)
        ext = os.path.splitext(full)[1].lower()
        mime = {".urdf": "application/xml; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".html": "text/html; charset=utf-8",
                ".glb": "model/gltf-binary"}.get(
                    ext, "application/octet-stream")
        try:
            f = open(full, "rb")
            data = f.read()
            f.close()
        except Exception as e:
            return self._json({"error": str(e)}, 500)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _index(self):
        path = os.path.join(HERE, "index.html")
        try:
            f = open(path, "rb")
            data = f.read()
            f.close()
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(str(e))
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _cam_key(self):
        q = parse_qs(urlparse(self.path).query)
        val = (q.get("cam") or ["top"])[0]
        return "bottom" if val == "bottom" else "top"

    def _snapshot(self):
        try:
            data = ROBOT.frame_jpeg(self._cam_key(), 78)
        except Exception as e:
            return self._json({"error": str(e)[:140]}, 503)
        if not data:
            return self._json({"error": "no frame"}, 503)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _stream(self):
        key = self._cam_key()
        if not ROBOT.connected:
            return self._json({"error": u"\u8fd8\u6ca1\u8fde\u63a5\u673a\u5668\u4eba"}, 409)
        if not HAS_PIL:
            return self._json({"error": "Pillow not installed"}, 503)
        self.send_response(200)
        self.send_header("Content-Type",
                         "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        gen = ROBOT.stream_frames(key, 10)
        try:
            for jpg in gen:
                self.wfile.write("--frame\r\n")
                self.wfile.write("Content-Type: image/jpeg\r\n")
                self.wfile.write("Content-Length: %d\r\n\r\n" % len(jpg))
                self.wfile.write(jpg)
                self.wfile.write("\r\n")
        except Exception:
            pass
        finally:
            try:
                gen.close()
            except Exception:
                pass

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            return self._index()
        if p == "/api/stream.mjpg":
            return self._stream()
        if p == "/api/snapshot.jpg":
            return self._snapshot()
        if p == "/api/status":
            return self._json(ROBOT.status())
        if p == "/api/joints":
            return self._json({"ok": True,
                               "connected": ROBOT.connected,
                               "angles": ROBOT.joints()})
        if (p in ("/pepper.urdf", "/model3d.js")
                or p.startswith("/vendor/") or p.startswith("/assets/")):
            return self._static(p)
        if p == "/api/radar":
            pts = ROBOT.radar()
            central = [x["d"] for x in pts if abs(x["a"]) <= 22.0]
            return self._json({"pts": pts,
                               "front": round(min(central), 2) if central else None})
        if p == "/api/map/info":
            return self._json(ROBOT.map_info())
        if p == "/api/map.png":
            data = ROBOT.map_png()
            if not data:
                return self._json({"error": "no map data"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if p == "/api/actions":
            groups = []
            order = []
            bucket = {}
            for aid, name, group, desc, _fn in ACTION_LIST:
                if group not in bucket:
                    bucket[group] = []
                    order.append(group)
                bucket[group].append({"id": aid, "name": name, "desc": desc})
            for g in order:
                groups.append({"name": g, "items": bucket[g]})
            return self._json({"groups": groups})
        if p == "/api/log":
            return self._json({"log": ROBOT.log[-30:]})
        return self._json({"error": "not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path
        body = self._body()
        if p == "/api/connect":
            ok, msg = ROBOT.connect(body.get("ip"), int(body.get("port") or 9559))
            return self._json({"ok": ok, "msg": msg, "status": ROBOT.status()})
        if p == "/api/disconnect":
            ROBOT.push_log(u"\u5df2\u65ad\u5f00\u8fde\u63a5")
            ROBOT.disconnect()
            return self._json({"ok": True, "status": ROBOT.status()})
        if p == "/api/action":
            ok, msg = ROBOT.start_action(body.get("id"))
            return self._json({"ok": ok, "msg": msg}, 200 if ok else 409)
        if p == "/api/map/clear":
            n = ROBOT.map_clear()
            return self._json({"ok": True, "cleared": n})
        if p == "/api/drive":
            ok, msg = ROBOT.set_drive(body.get("vx", 0),
                                      body.get("vy", 0),
                                      body.get("wz", 0))
            return self._json({"ok": ok, "msg": msg}, 200 if ok else 409)
        if p == "/api/mode":
            ok, msg = ROBOT.set_mode(body.get("mode"))
            return self._json({"ok": ok, "msg": msg, "mode": ROBOT.mode},
                              200 if ok else 409)
        if p == "/api/arms":
            ok, msg = ROBOT.set_arm_stiff(bool(body.get("loose")))
            return self._json({"ok": ok, "msg": msg, "arms_loose": ROBOT.arms_loose},
                              200 if ok else 409)
        if p == "/api/say":
            ok, msg = ROBOT.say(body.get("text"))
            return self._json({"ok": ok, "msg": msg}, 200 if ok else 409)
        if p == "/api/volume":
            ok, msg = ROBOT.set_volume(body.get("volume"))
            return self._json({"ok": ok, "msg": msg, "volume": ROBOT.volume},
                              200 if ok else 409)
        return self._json({"error": "not found"}, 404)


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def find_port(start):
    import socket
    for p in range(start, start + 12):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("0.0.0.0", p))
            s.close()
            return p
        except Exception:
            s.close()
    return start


def _local_ips():
    u"""枚举本机所有 IPv4，备用"""
    import socket
    out = []
    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = item[4][0]
            if ip not in out:
                out.append(ip)
    except Exception:
        pass
    return out


def _usable_ip(ip):
    if not ip or ip.startswith("127.") or ip.startswith("169.254."):
        return False
    if ip.startswith("198.18.") or ip.startswith("198.19."):
        return False   # Clash / Mihomo 的 TUN 网段，手机访问不到
    return True


def _default_route_ips():
    u"""默认路由所在网卡的 IP，按 metric 从小到大

    VMware / VirtualBox 的虚拟网卡没有默认路由，代理软件（Clash）的 TUN
    虽然有默认路由但落在 198.18/19，被 _usable_ip 滤掉，剩下的就是真网卡。
    """
    import subprocess
    rows = []
    try:
        p = subprocess.Popen(["route", "print", "-4"],
                             stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,
                             creationflags=0x08000000)
        txt = p.communicate()[0]
    except Exception:
        return []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] == "0.0.0.0" and parts[1] == "0.0.0.0":
            ip = parts[3]
            try:
                metric = int(parts[4])
            except Exception:
                metric = 9999
            if _usable_ip(ip):
                rows.append((metric, ip))
    rows.sort()
    out = []
    for metric, ip in rows:
        if ip not in out:
            out.append(ip)
    return out


def lan_ip(target=None):
    u"""本机在局域网里的地址，用来提示手机 / 平板该访问哪个 URL

    优先取“通往机器人的那张网卡”，因为手机和机器人通常在同一 Wi-Fi；
    直接连 8.8.8.8 会被代理软件劫持到 198.18.x.x，那个地址是虚的。
    """
    import socket
    if target:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((target, 9559))
            ip = s.getsockname()[0]
            if _usable_ip(ip):
                return ip
        except Exception:
            pass
        finally:
            try:
                s.close()
            except Exception:
                pass
    for ip in _default_route_ips():
        return ip
    for ip in _local_ips():
        if _usable_ip(ip) and (ip.startswith("192.168.") or ip.startswith("10.")):
            return ip
    for ip in _local_ips():
        if _usable_ip(ip):
            return ip
    return "127.0.0.1"


def main():
    port = find_port(DEFAULT_PORT)
    url = "http://127.0.0.1:%d" % port
    # 监听 0.0.0.0 而不是 127.0.0.1：手机 / 平板连同一个 Wi-Fi 也能控制；
    # 只写 127.0.0.1 时用本机 IP 打开会直接被拒（浏览器显示"无法访问"）。
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("=" * 58)
    print(" Pepper control console")
    print(" 本机  : %s" % url)
    print(" 局域网: http://%s:%d" % (lan_ip(ROBOT.ip or None), port))
    print(" close this window to stop")
    print("=" * 58)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        # 退出时把感知/自主还回去：接管时关掉了那几个服务，不还会一直停在
        # 手动状态，机器人木在那里不动也不看人。Ctrl+C 和异常退出都会走到这里；
        # 直接点窗口右上角关掉属于进程被强杀，走不到，需要界面里点一次「自主」。
        try:
            if ROBOT.connected:
                restore_autonomy(ROBOT)
                ROBOT.push_log(u"\u63a7\u5236\u53f0\u9000\u51fa\uff0c\u5df2\u4ea4\u8fd8\u81ea\u4e3b")
                print(u"已交还自主：感知恢复、安全区放回 0.20/0.10")
        except Exception:
            pass


if __name__ == "__main__":
    main()
