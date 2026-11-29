# 2026-11-29 测试记录

## 环境

| 项目 | 结果 |
| --- | --- |
| Python | 3.10.11，现有项目虚拟环境 |
| Qt / OpenCV / NumPy | 5.15.2 / 4.13.0 / 2.2.6 |
| ONNX Runtime | GPU 1.23.2，CUDA、TensorRT、CPU provider 可见 |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU |
| FaceFusion | 本机 3.6.1 副本，commit `5b7d145aa7659a5997f304dc059bce5005270c1d`，有本地修改 |
| 原始目标素材 | 官方 `target-240p.mp4`，426 × 226，25 fps，270 帧，约 10.8 秒 |
| 原始源人脸 | 官方 `source.jpg` |

素材来自 [FaceFusion 官方测试资源](https://github.com/facefusion/facefusion-assets/releases/tag/examples-3.0.0)。下载样例仅用于本地验证，仓库中展示的是实际客户端截图。

## 已完成检查

- 33 项自动回归测试全部通过，耗时 4.271 秒，无失败或跳过。
- 完整 smoke 检查通过：应用语法、Qt 初始化、导出错误提示、窗口关闭、实际 FaceFusion 多源图 CLI 参数解析、Gradio 界面适配和认证启动参数。
- 实际桌面启动、最大化和还原、中文路径素材加载、视频帧缩略图、源人脸缩略图、高级参数展开与滚动正常。
- 点击“单帧预览”后完成真实模型处理，界面显示“预览就绪”，得到非空 PNG，并在左右对比区显示原图和结果。处理期间素材与参数锁定，结束后恢复。
- 桌面默认使用的 RetinaFace、2DFAN4、XSeg、BiSeNet、InSwapper FP16、GFPGAN 六个模型 CRC32 均与各自 hash 文件一致。

截图位于 [assets/screenshots](../assets/screenshots/)，为主界面、素材加载、真实单帧结果和高级参数四种状态。

## 完整视频测试：未通过

使用同一组官方素材，在桌面中选择“完整导出视频”，保持默认 InSwapper FP16、256 × 256 pixel boost、RetinaFace、box/occlusion/region 遮罩、4 个执行线程及 CUDA/CPU provider。源视频无音轨。

处理进度达到 `270/270`，随后客户端显示“处理失败”，最终 MP4 未生成。逐帧处理日志显示约 81 秒；这不是完整导出的耗时或成功结论。运行期间观察到 RTX 4050 的 GPU 利用率为 92%，显存占用约 4653 MiB，该观察值仅证明测试当时存在 GPU 工作负载。

当前错误对话框主要保留逐帧进度尾部，无法据此确定导出失败的根因。需要补充完整子进程退出码和日志，检查视频合成与进程退出阶段。没有将本轮完整视频导出标为通过，也没有修改原始素材或引擎来绕过问题。

## 验证边界

本次样例不能代表全部输入格式、复杂遮挡、多人映射、长视频画质或不同机器上的运行情况。Web 检查验证了适配和启动参数，尚未完成手机或其他设备的局域网访问验收；独立 EXE、干净机器安装及全部备用模型也没有完成验收。

本机备用 `hyperswap_1a_256.onnx` 的 CRC32 与旁侧 hash 不符；桌面预设使用的 InSwapper 模型校验正常。备用模型未纳入本次演示结论。
