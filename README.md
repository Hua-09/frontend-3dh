# frontend-3dh

**前端 3D 开发 H · v1.2.0**

用自然语言描述场景，让编程助手从镜头设计、几何建模和着色开始，完成浏览器实时 3D 开发，并在交付前检查画质、体积和性能。

适合风景、文化实景、产品展示与交互体验。可以交付双击即开的单文件 HTML，也可以集成到已有的 WebGL 或 WebGPU 前端项目中。

[安装](#安装) · [示例](#示例) · [制作指南](#制作指南) · [验证工具](#验证工具) · [Skill 入口](SKILL.md)

## 安装

仓库根目录就是完整的 Skill。使用 Codex 时，选择以下一种安装方式即可。

### 使用 Git

macOS 或 Linux

```sh
git clone https://github.com/Hua-09/frontend-3dh.git "$HOME/.agents/skills/frontend-3dh"
```

Windows PowerShell

```powershell
git clone https://github.com/Hua-09/frontend-3dh.git "$HOME\.agents\skills\frontend-3dh"
```

### 手动安装

1. [下载 ZIP](https://github.com/Hua-09/frontend-3dh/archive/refs/heads/main.zip)，解压后把包含 `SKILL.md` 的目录改名为 `frontend-3dh`。
2. 将整个目录放到用户主目录的 `.agents/skills/` 下。确认入口路径是 `~/.agents/skills/frontend-3dh/SKILL.md`，并保留 `agents/`、`references/` 与 `scripts/`。

新开会话，输入 `$frontend-3dh` 并描述目标。如果没有识别到技能，重启客户端后检查安装路径和目录层级。

如果此前已安装，请先保留自己的修改。通过 Git 安装的版本可在仓库目录运行 `git pull --ff-only` 更新。其他支持 `SKILL.md` 的助手可按各自的技能目录约定安装，调用方式以宿主为准。

## 示例

### 制作离线风景

> 用 $frontend-3dh 做一座秋雨后的山间茶园。第一眼能看到沿坡延伸的茶垄和薄雾，切换近景能看清木廊接头、叶片上的水珠和石阶积水。交付一个可离线打开的 HTML，目标 2 MiB，验证桌面和竖屏效果。

### 接入现有项目

> 用 $frontend-3dh 在现有商品详情页加入可旋转的陶瓷展品。沿用当前框架和加载方式，保留釉面与粗陶底足的质感差异。检查触摸操作、路由切换和再次进入后的资源占用。

### 诊断画质和性能

> 用 $frontend-3dh 评估现有场景。保留原版，分别检查主镜头和最近可达机位。先找出物体悬浮、材质像塑料和转镜闪烁的具体原因，再按影响排序修复。给出相同条件下的截图和帧时间，标明无法实测的项目。

可以只提供主题，也可以指定参考风格、目标设备、包体上限、交互范围或验收路线。角色、漫游和游戏逻辑按需求加入。

## 制作指南

| 目标 | 使用指南 |
| --- | --- |
| 根据镜头距离决定几何细节，检查支撑、接缝与材质变化 | [镜头、结构与材质打磨](references/scene-craft.md) |
| 排查阴影、雾、深度、色彩和抗锯齿问题 | [视觉制作与管线检查](references/visual-pipeline.md) |
| 定位内联资产、重复载荷和体积增长 | [单页资产与包体检查](references/single-html-audit.md) |
| 实现移动、角色、输入与状态反馈 | [移动、角色与场景交互](references/world-interaction.md) |
| 集成到前端项目并验证性能、生命周期和打包结果 | [制作、集成与验收](references/build-playbook.md) |

## 验证工具

两个工具均可独立使用，无需安装第三方库。仅在运行对应工具时需要 Python 3 或支持 ES 模块的 JavaScript 环境。以下命令从仓库根目录执行。

### HTML 体积与内联资产

将文件名替换成待测产物。示例以 2 MiB 为预算。

```sh
python scripts/audit_html.py scene.html --baseline before.html --max-bytes 2097152 --json
```

[检查脚本](scripts/audit_html.py)只读取文件，输出原始字节数、可识别的编码载荷、解码大小和重复项。可按系统使用 `python3` 或 `py -3`。超过预算时返回退出码 2。动态加载和离线可用性仍需在浏览器中验证。

### 几何接触与屏幕尺度

将下面的例子保存到仓库根目录的临时 `.mjs` 文件中，用 Node.js 运行。这里故意让斜面在一角高过平台，检查工具能否定位穿插。

```js
import { probeFootprint, projectedPixels } from './scripts/surface-probe.mjs'

const platform = [[0, 1, 0], [2, 1, 0], [2, 1, 1], [0, 1, 1]]
const groundY = (x, z) => 1 + 0.04 * x * z
const result = probeFootprint(platform, groundY, { min: -0.02, max: 0.03, steps: 4 })

console.log(result.ok, result.low.gap.toFixed(2))  // false -0.08
console.log(projectedPixels(0.05, 10, 50, 900).toFixed(1))  // 4.8
```

[几何检查模块](scripts/surface-probe.mjs)使用 Y 轴向上的世界坐标。实际工程中把 `groundY` 替换为对目标表面的采样，未命中时返回 `null`。差值为被测点高度减去地表高度。有限采样可能漏掉局部凸起，坡折和长边需要加密。

## 验收建议

保存同机位的全景、近景和运动画面，核对真实绘制分辨率、画质档位及设备。浏览器帧间隔和 GPU 绘制耗时分别记录。静态检查无法替代实机运行，缺少测试条件时请明确标注。

场景开发中请使用原创或获得授权的素材，并保留第三方依赖要求的许可声明。
