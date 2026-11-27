# 搬砖计薪器 SalaryTicker

一个挂在桌面角落的小工具：上班打卡后，实时显示**这个月已经赚了多少钱**，金额每秒都在涨。下班打卡就停止计费。

专为 **flex（弹性工时）制度**设计：按「月薪 ÷ 本月所定工时」算出每秒工资，自动扣除周末和日本祝日。

<p>
  <img src="docs/main-dark.png" alt="深色主题" width="370">
  <img src="docs/main-light.png" alt="浅色主题" width="370">
</p>

## 下载

**[⬇ 下载 SalaryTicker.exe（Windows）](https://github.com/Matsulen/salary-ticker/releases/latest/download/SalaryTicker.exe)**

单个 exe，双击即用，不需要安装 Python。也可以在 [Releases 页面](https://github.com/Matsulen/salary-ticker/releases) 查看所有版本。

> 首次运行时 Windows SmartScreen 可能提示「未知发布者」（exe 没有代码签名），点「更多信息 → 仍要运行」即可。

### 网页版（电脑不能装软件时用）

公司电脑只能用白名单软件、不能运行 exe 时，可以用网页版，功能和桌面版基本一致：

- **在线打开**：<https://matsulen.github.io/salary-ticker/>
- **离线使用**：[⬇ 下载 SalaryTicker.html](https://github.com/Matsulen/salary-ticker/releases/latest/download/SalaryTicker.html)，保存到电脑后双击用浏览器打开（单个文件，不联网也能用）

网页版的不同之处：

| | 桌面版 | 网页版 |
|---|---|---|
| 置顶小窗 | 悬浮窗始终置顶 | 菜单 →「悬浮小窗」（Chrome / Edge 116+ 的画中画窗口，始终置顶） |
| 托盘图标 | 右下角托盘 | 浏览器标签页标题实时显示本月已赚 |
| 数据保存 | `%APPDATA%\SalaryTicker\data.json` | 只保存在当前浏览器（localStorage） |

菜单里的「导出数据 / 导入数据」使用和桌面版 `data.json` 相同的格式，两个版本之间可以互相导入。清除浏览器数据会丢失记录，建议定期导出备份。

## 功能

- **实时计薪**：本月已赚金额大字显示，小数位每秒跳动；同时显示今日工时、今日收入、每秒收入
- **手动打卡**：▶ 上班 / ■ 下班，一天可多次打卡；忘记打卡可「修改上班时间」，忘记下班第二天启动时会提示补记
- **flex 工时**：每月所定工时 = 工作日 × 标准工时（自动扣除周末和日本祝日，含振替休日），也可按月手动指定；进度条显示本月工时完成度，超出会变色提示
- **午休不计薪**：可设置午休时段，期间暂停计薪
- **补录**：月中开始使用时，可补录本月此前已工作的工时
- **多币种**：日元、人民币、美元、欧元、英镑、韩元、港币、新台币（只切换单位，不做汇率换算）
- **主题**：采用 Microsoft Teams 的浅色 / 深色配色，也可以跟随 Windows 系统主题，切换时有渐变动画
- **托盘图标**：右下角通知区域显示图标，悬停查看本月/今日收入，右键打开菜单，左键显示/隐藏悬浮窗
- **悬浮窗**：始终置顶、可拖动，位置会被记住（支持多显示器）

<p>
  <img src="docs/menu.png" alt="菜单" width="370">
</p>

<p>
  <img src="docs/settings-dark.png" alt="设置（深色）" width="370">
  <img src="docs/settings-light.png" alt="设置（浅色）" width="370">
</p>

## 使用

1. 打开后先在设置里填写月薪（首次启动会自动弹出设置）
2. 上班时点 ▶ 打卡，下班时点 ■ 打卡
3. 右上角按钮：主题切换 / 设置 / 更多菜单 / 退出；在悬浮窗或托盘图标上右键也能打开菜单
4. 鼠标停在图标或数字上会显示说明

计薪公式：

```
每秒工资 = 月薪 ÷ 本月所定工时 ÷ 3600
本月所定工时 = 本月工作日数 × 每日标准工时（可手动覆盖）
```

数据保存在 `%APPDATA%\SalaryTicker\data.json`（菜单 →「数据文件夹」可直接打开）。

## 从源码运行 / 打包

需要 Windows 10/11 和 Python 3.10+（自带 tkinter），不依赖第三方库。

```powershell
# 直接运行
python salary_ticker.pyw

# 打包成 dist\SalaryTicker.exe
python -m pip install pyinstaller
.\build.ps1
```

| 文件 | 说明 |
|---|---|
| `salary_ticker.pyw` | 全部源码（界面、计薪、托盘） |
| `build.ps1` | 打包脚本（PyInstaller，单文件 exe） |
| `tools/make_icon.py` | 生成应用图标 `assets/icon.ico` |
| `docs/index.html` | 网页版（单个 HTML 文件，无外部依赖；也是 GitHub Pages 页面） |
| `docs/*.png` | README 截图 |

## 配色来源

浅色 / 深色主题的颜色取自 Microsoft Fluent UI（Teams 使用的设计系统）开源代码中 `teamsLightTheme` / `teamsDarkTheme` 的设计令牌：[microsoft/fluentui · packages/tokens](https://github.com/microsoft/fluentui/tree/master/packages/tokens/src)。
