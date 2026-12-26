# Melodia · 桌面音乐播放器

一个用 Python 编写的本地音乐播放器，原生 Windows 桌面程序，不依赖浏览器。支持曲目管理、内嵌封面、搜索、拖动进度、随机/循环播放，并可打包成**无需安装 Python 的独立 exe**。

![界面预览](assets/preview.png)

## 功能

- **本地音乐库**：添加文件或整个文件夹，自动扫描子目录；支持拖放导入，自动去重
- **标签与封面**：读取 MP3 / FLAC / M4A / OGG / WAV 等文件的内嵌元数据与封面；没有封面的曲目自动生成渐变封面
- **播放控制**：播放/暂停、上一首/下一首、拖动或点击进度条跳转、音量调节与静音
- **播放模式**：列表循环、单曲循环、不循环、随机播放
- **搜索**：按标题、艺术家、专辑或文件名实时过滤
- **列表操作**：整行选择、双击播放、回车播放、Delete 移除、右键菜单（定位文件、复制信息）
- **状态持久化**：自动记住音乐库、音量、播放模式与上次播放的曲目
- **界面**：深色主题、自绘进度条/音量条、播放中动态音柱、Windows 11 深色标题栏
- **完全离线**：不联网、不上传任何数据

## 直接运行

环境：Windows 10/11 64 位，Python 3.10+（开发时使用 3.14）。

```bat
python -m pip install -r requirements.txt
python main.py
```

也可以双击 `run.bat`（使用 `pythonw` 启动，无控制台窗口）。

## 打包为独立 exe

```bat
python -m pip install -r requirements-dev.txt
python build.py
```

生成 `dist/Melodia/Melodia.exe`，双击即可运行，目标电脑无需安装 Python。

如需单文件版本（启动稍慢）：

```bat
python build.py --onefile
```

也可以直接双击 `build.bat`。

> 首次打包需要 2–5 分钟。若打包后没有声音，请确认目标系统为 64 位 Windows 10/11。

## 快捷键

| 快捷键 | 功能 |
| --- | --- |
| `空格` | 播放 / 暂停 |
| `←` / `→` | 后退 / 前进 5 秒 |
| `Ctrl + ←` / `Ctrl + →` | 上一首 / 下一首 |
| `Ctrl + O` | 添加音乐文件 |
| `Ctrl + Shift + O` | 添加文件夹 |
| `Ctrl + F` | 聚焦搜索框 |
| `Esc` | 清空搜索 |
| `Delete` | 从音乐库移除选中曲目 |
| 多媒体键 | 播放/暂停、上一首、下一首 |

## 支持格式

MP3、FLAC、WAV、M4A/M4B、AAC、OGG/OPUS、WMA、AIFF、APE。实际解码能力由 Qt 6 自带的 FFmpeg 后端提供。

## 数据保存位置

音乐库与设置保存在：

```
%APPDATA%\Melodia\library.json
```

删除该文件即可重置音乐库（不会删除音乐文件本身）。

## 项目结构

```
main.py                 程序入口（含打包自检参数）
player/
  main_window.py        主窗口、快捷键、导入流程、持久化
  widgets.py            侧边栏、播放栏、自绘滑块、表格委托、空状态等
  engine.py             QtMultimedia 播放引擎与播放顺序逻辑
  library.py            元数据读取、封面提取、扫描与 JSON 持久化
  models.py             曲目表格模型与搜索过滤
  theme.py              配色与全局 QSS
  icons.py              内联 SVG 图标与程序 Logo
assets/                 图标与预览图
tools/make_icon.py      生成 .ico
build.py / build.bat    打包脚本
```

## 常见问题

**没有声音？**
先检查系统音量与播放器右下角的音量/静音状态。部分无损或特殊编码文件可能不受系统解码器支持，可以尝试转换为 MP3/FLAC。

**封面不显示？**
目前读取的是文件内嵌封面；同目录下的 `cover.jpg` / `folder.jpg` 不会被自动识别。没有封面时会显示根据曲名生成的渐变封面。

**Windows 提示"已保护你的电脑"？**
这是未签名程序的常见提示，点击"更多信息 → 仍要运行"即可。程序完全在本地运行。

**移动了音乐文件导致列表里的歌曲变灰/消失？**
启动时会自动移除不存在的文件，重新添加即可。

## 技术栈

- [PySide6](https://www.qt.io/qt-for-python)（Qt Widgets / QtMultimedia，FFmpeg 解码后端）
- [mutagen](https://mutagen.readthedocs.io/)（音频标签与封面读取）
- [PyInstaller](https://pyinstaller.org/)（打包为独立 exe）
