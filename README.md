# FaceChanger · 机甲换脸

基于 PyQt5 和 FaceFusion 的本地图片、视频换脸客户端，提供单帧预览、完整导出及带密码的局域网 Web 界面。

当前处于发布前测试阶段。原 FaceFusion 引擎及模型环境已恢复，自动检查覆盖界面初始化、参数传递、进程取消及错误处理；用户真实素材的完整推理、画质、长视频和其他设备的 Web 访问仍需按 [TESTING.md](TESTING.md) 验证。源码仓库不包含 FaceFusion、模型、Python 环境或测试人脸素材。

## 实际运行截图

以下截图于 2026-11-29 在桌面客户端中直接截取。演示使用 [FaceFusion 官方测试素材](https://github.com/facefusion/facefusion-assets/releases/tag/examples-3.0.0)，原始测试图片和视频保留在本地。

| 主界面 | 素材加载 |
| --- | --- |
| ![FaceChanger 主界面](assets/screenshots/01-workspace.png) | ![目标视频与源人脸加载](assets/screenshots/02-inputs.png) |
| 实际换脸预览 | 高级参数 |
| ![官方样例单帧换脸结果](assets/screenshots/03-preview-result.png) | ![遮罩、修复与特征控制](assets/screenshots/04-advanced-parameters.png) |

本轮重新运行的 33 项回归测试及桌面、FaceFusion CLI、Gradio 适配检查全部通过，官方样例的真实单帧换脸已完成。测试环境、验证范围与结果见 [测试记录](docs/test-report-2026-11-29.md)。

已知问题：同一官方样例的完整视频测试在 270 帧处理完成后导出失败，未生成最终文件，原因待定位。当前截图中的成功结果来自单帧预览。

## 使用前准备

- Windows；现有依赖清单建议使用 Python 3.10 或 3.11。
- FFmpeg：`ffmpeg.exe` 可通过 `PATH` 找到，或放在 `tools/ffmpeg/bin/`、`ffmpeg/bin/` 中。视频处理还需要同目录下的 `ffprobe.exe`。
- FaceFusion 源码及它自己的运行依赖、所选处理器需要的模型。
- NVIDIA GPU 可使用 CUDA；应用按已安装 ONNX Runtime 的 provider 选择 CUDA 或 CPU。provider 可见不代表 GPU 模型推理已经成功，实际运行结果以测试为准。

客户端通过 FaceFusion 的 `headless-run` CLI 调用引擎，Web 界面依赖它的 Gradio UI。本轮参数兼容检查使用本机 FaceFusion 3.6.1（commit `5b7d145aa7659a5997f304dc059bce5005270c1d`，该本机副本存在其他修改）；这还不能代替干净安装和真实素材验收。不要把任意版本、默认分支或最新版视为已经兼容。

## 已有环境启动

在项目目录双击 `启动.bat`，或用 PowerShell 执行：

```powershell
python launch.py
```

启动器会查找具有 GUI 依赖的 Python 解释器。可先只检查候选运行环境：

```powershell
python launch.py --check
```

界面启动成功不代表引擎和模型可用。默认引擎位置为项目中的 `facefusion/`，目录内应有 `facefusion.py`。已有引擎在其他位置时，在同一个 PowerShell 窗口指定源码目录，再启动：

```powershell
$env:FACEFUSION_PATH = 'D:\AI\facefusion'
python launch.py
```

该变量应指向源码根目录，而不是模型文件夹。已有项目环境也可直接执行 `venv\Scripts\python.exe main.py`。不要为客户端源码更新重复下载模型或覆盖现有环境。

## 首次安装源码环境

下面流程创建项目专用的 `venv/`。如果已有可用环境，继续使用它即可。

```powershell
py -3.10 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

接着准备与客户端兼容的 [FaceFusion 源码](https://github.com/facefusion/facefusion)，放到 `facefusion/` 或设置 `FACEFUSION_PATH`。用**同一个 Python 环境**安装该引擎的依赖，例如源码放在默认目录且提供 `requirements.txt` 时：

```powershell
.\venv\Scripts\python.exe -m pip install -r facefusion\requirements.txt
```

`requirements.txt` 是客户端依赖清单，不能替代 FaceFusion 自身的安装步骤。引擎版本可能限制 NumPy、ONNX Runtime、Gradio 等依赖版本，遇到冲突时需按所选引擎的安装说明配置。CUDA 还需要匹配的驱动和运行库；仓库中的安装脚本不代表所有显卡环境都已验证。安装完成后记录引擎标签或 commit，并先运行下方自动检查。

### 模型

首次处理可能下载所选模型，需联网并保留足够磁盘空间。桌面预设使用 RetinaFace、2DFAN4、InSwapper 128 FP16、XSeg 和 BiSeNet；启用人脸增强时默认使用 GFPGAN 1.4，其他选项可能需要额外模型。

`download_models.py` 可下载这组桌面默认模型到 `facefusion/.assets/models/`，使用 `hf-mirror.com` 镜像：

```powershell
.\venv\Scripts\python.exe download_models.py
```

这个脚本不涵盖全部 Web 或高级处理器模型。它按文件大小跳过部分已有 ONNX 文件，不能据此判断文件完整性；不要把“下载完成”当作模型推理验证。引擎运行时仍会按自己的检查规则处理缺失或异常模型。模型版本目录名也不等于 FaceFusion 源码版本。

## 基本操作

1. 添加要处理的目标图片或视频。
2. 添加替换用的人脸图片。多张源图会一起交给 FaceFusion，不是逐张映射到不同目标人物。
3. 先点“单帧预览”，检查人脸选择、遮罩和增强参数。视频预览只验证抽取的单帧。
4. 点导出并选择保存位置，完成后重新打开生成文件检查画面和音频。

处理时素材和参数暂时锁定，点击“取消任务”可结束当前处理；线程退出后恢复操作。换目标或源人脸会清除旧结果预览。图片目标显示“导出图片”，保存位置不能覆盖输入素材。肤色融合尚未接入引擎，相关选项暂不可用。

源图片支持 JPG、JPEG、PNG、BMP、WebP 和 TIFF，单张上限 20 MB。目标视频可选择 MP4、MOV、AVI、MKV、WebM、FLV 和 WMV，但实际解码与输出仍取决于 FFmpeg 和所选编码器。导出时保持目标格式对应的扩展名，不能通过改后缀转换格式。

结果先生成在系统临时目录的 `FaceChanger/` 中，再保存到指定位置。保存失败时，界面会提示仍保留的临时结果位置；不要反复处理同一素材，应先从该位置取回结果。

### 局域网 Web

桌面窗口中的 `LAN Web` 开关会请求启用确认，服务默认使用端口 7860。启动后，窗口显示地址、用户名 `admin` 和本次生成的随机密码；同一局域网的其他设备可使用这些信息登录。停止后再次开启会生成新密码。

其他设备访问还取决于系统防火墙、网卡和路由器设置。在本机先访问 `http://127.0.0.1:7860`，再检查手机等设备。Web 页面使用 FaceFusion 自带处理界面，并应用客户端主题。

## 自动检查

在项目根目录执行：

```powershell
.\venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\venv\Scripts\python.exe -u -B tests\smoke_local.py
```

单元测试覆盖命令参数、进度解析、子进程日志与取消、预览和保存错误等边界情况，不执行真实模型推理。`smoke_local.py` 需要完整客户端环境和 FaceFusion；它检查无界面的 Qt 初始化、实际引擎 CLI 参数解析及 Gradio 启动参数，不会启动 Web 服务或执行模型推理。可加 `--cli-only` 跳过 Qt 界面检查。

完整的手工测试与发布检查见 [TESTING.md](TESTING.md)。提交缺陷时请附操作步骤、错误信息和环境记录，便于区分素材、引擎与客户端问题。

2026-10-12 验证环境：Python 3.10.11、Qt 5.15.2、ONNX Runtime GPU 1.23.2、OpenCV 4.13.0。当前 33 项回归测试及桌面/FaceFusion/Gradio 适配检查通过；尚未宣称推理加速比例或画质改善。

## 打包与发布状态

`build.bat` 是保留的旧 PyInstaller 打包脚本，会安装依赖并准备分发目录；它不作为当前推荐的启动或安装方式。当前先准备发布源码，独立 EXE 的打包、缺少开发环境机器上的运行和 CUDA DLL 分发尚未完成验证。

发布源码时保留客户端、文档和测试；虚拟环境、引擎副本、模型、用户素材、输出、密码、日志和备份不应进入 Git。发布前用 `git status --short` 和 `git diff --cached --stat` 检查实际提交内容，并完成 [TESTING.md](TESTING.md) 中的清单。

项目使用的引擎、运行库及模型各自适用其对应来源的许可；本仓库尚未指定自身的开源许可证。
