# 踩踩头像

在 QQ 群里输入 **踩**，再从成员列表里 **@ 一位群友**。小家伙一脚踩下，群友头像随脚步压扁再弹回。

![橘猫示例头像被踩扁后回弹](preview.gif)

[安装与排查](INSTALL.md) · [下载 ZIP](https://github.com/2132223011/astrbot_plugin_stomp/archive/refs/heads/main.zip)

## 安装

在 AstrBot 管理面板打开「插件 → 已安装 → ＋ 安装插件 → 从链接安装」，粘贴仓库地址。

```text
https://github.com/2132223011/astrbot_plugin_stomp
```

适用于通过 NapCat 等 OneBot v11 实现接入的 QQ 群。声明支持 AstrBot 4.16 至 4.x，已在 4.30.5 环境中做本地测试。无需大模型或密钥。

## 群聊用法

- `踩@群成员` 和 `踩 @群成员` 都可以。请使用 QQ 的成员选择功能，无需斜杠或额外 @机器人。
- 手打昵称、@全体成员、多人提及、私聊和带有其他文字的消息均会被忽略。
- 当被 @ 的成员是 [`main.py`](main.py) 中的 `PROTECTED_QQ` 时，插件不下载头像，也不回复。该账号仍可对其他成员使用指令。
- 可与 [熊猫撞撞](https://github.com/2132223011/astrbot_plugin_panda_bump) 同时启用。发「撞」加一个真实提及即可触发另一个插件。

## 动图与头像

保留原图 6 帧、每帧 30 毫秒的动作。为了完整显示头像，画面放大三倍并向下扩展到 366 × 318 像素。脚和震动线始终盖在头像前面。

橘猫只用于预览。插件根据提及中的 QQ 号从腾讯头像服务 `q1.qlogo.cn` 获取头像，使用 Pillow 在内存中合成循环 GIF，通过 OneBot 返回一张图片。插件不把头像或成品写入磁盘。

`template.gif` 为用户提供的表情素材，相关权利归原权利人所有。本项目为非官方插件，请尊重群友意愿。

## 开发测试

在已安装 AstrBot 和 [插件依赖](requirements.txt) 的 Python 环境中，从仓库根目录运行以下命令。测试使用模拟群消息和本地生成的头像，无需连接 QQ。

```shell
python -m unittest discover -s tests -v
```
