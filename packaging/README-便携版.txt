ENDFIELD HUD 2.0.0  |  Windows 10 / 11 x64

完整解压 ZIP 后，双击 EndfieldHUD.exe。请保留旁边的 _internal 文件夹。
默认优先选择副屏，单屏电脑会使用主屏。右上角 ? 打开教程，EXIT 退出。
不需要安装 Python、Chrome、MSI Afterburner 或 RTSS。

界面优先使用 Microsoft Edge WebView2。缺失时会询问是否联网安装。
也可以使用已安装的 Edge 或 Chrome。若要离线使用，请事先准备好其中一种运行环境。
公开版未使用个人测试证书签名。请从仓库 Releases 获取文件并按 SHA256SUMS.txt 核对。

首次启动生成 data 文件夹。需要保留日程时备份 data\agenda.json。
默认联网获取城市、天气和网络延迟。若要首次启动即关闭这些请求，
可先在程序旁创建 data 文件夹，在其中新建 UTF-8 格式的 config.json，填入以下内容。

{"weather":{"enabled":false},"network":{"latency_probe":false}}

温度、功耗和游戏帧率取决于驱动及可用数据源。缺少传感器时显示 --。
没有可用帧率时显示刷新率 Hz。软件不会安装驱动或常驻传感器任务。
详见 PRIVACY.md 与 THIRD-PARTY-NOTICES.md。

项目主页 https://github.com/T-Announcement/endfield-hud
问题反馈 https://github.com/T-Announcement/endfield-hud/issues
非官方粉丝作品，与 Hypergryph、GRYPHLINE 无隶属关系。
