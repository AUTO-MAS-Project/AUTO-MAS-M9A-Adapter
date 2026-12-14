<!-- auto-mas:i18n
{"display_name_i18n":{"de_DE":"M9A-Adapter","sv_SE":"M9A-adapter","zh_TW":"M9A 專項","zh_CN":"M9A 专项","en":"M9A Adapter","ja":"M9A アダプター"},"description_i18n":{"de_DE":"Tägliche Aufgaben in Reverse: 1999 mit M9A ausführen.","sv_SE":"Kör dagliga uppgifter i Reverse: 1999 med M9A.","zh_TW":"用 M9A 跑《重返未來：1999》日常。","zh_CN":"用 M9A 跑《重返未来：1999》日常。","en":"Run Reverse: 1999 daily tasks with M9A.","ja":"M9A で『リバース：1999』のデイリーを実行します。"},"tags_i18n":{"de_DE":["Reverse: 1999", "Skriptadapter"],"sv_SE":["Reverse: 1999", "Skriptadapter"],"zh_TW":["重返未來：1999","腳本轉接"],"zh_CN":["重返未来：1999","脚本适配"],"en":["Reverse: 1999","Script adapter"],"ja":["リバース：1999","スクリプト"]}}
-->

# AUTO-MAS M9A Adapter

从 AUTO-MAS 插件中心安装并启用 M9A 专项。新建托管时导入 M9A 项目目录，在账号页编辑任务队列。启动游戏、切换账号、关闭游戏这三项由 MAS 按固定顺序补进队列；B 服可以选「由 MAS 登录」。

本插件依赖 MFW 的三块服务插件（agent 环境、运行、项目更新）和三个库（interface 解析、原生库识别、专项共用库 `auto-mas-maafw-adapter-kit`），启用时会先启用上游插件。执行入口沿用原来的脚本级管理器，对三块服务插件只经服务调（`services.SLOT`：插件启用时绑宿主给的解析器、停用时解；`requires` 列出所需服务），源码里不 import 它们的任何模块（含函数体内）：运行环境自检与运行池路由走 agent 环境服务；打开项目、运行前 / 后更新、环境确认、收尾项目、发现更新、账号预约、资源包修复、复制 / 删除托管、外壳看项目在不在更新走项目服务；账号运行开运行服务的账号句柄，桌面游戏、设备配置、运行前设置、跑计划走运行服务。启用成功后，宿主登记声明的属主服务，停用时自动撤销。项目就绪通知由 `auto-mas-maafw-adapter-kit>=0.4.0,<0.5` 和 `auto-mas-maafw-project-update>=0.4.0,<0.5` 配合提供。已知问题见积木仓库的 `docs/known-issues-0.1.0.md`。

L2 将托管 handle 显式交给 L3。管理器逐账号解析未选择、`@parent` 或独立绑定，等待账号完整收尾后只释放本层申请的订阅。运行后更新等可选工作放在可取消的主流程，必要停止、保存与恢复归收尾。通知任务基类和统计格式复用 SDK 的公开出口。

0.4.0 需要支持配置集合信号的配套宿主，SDK 固定为 `auto-mas-core==5.10.0b2.dev2`。新增账号、加载旧托管或导入项目后会补齐空队列。保存账号时由 `M9AUserConfig.update()` 整理受管任务并加密，再调用基类提交。托管复制和删除提交后由项目服务维护对应的视图。启用失败时会注销属主并断开信号。外壳导入返回实际保存的队列，隐藏密码和遗留密文，面板再次编辑时保留本账号已有的密码。

配套宿主需要不再内置 MFW、M9A、MSS；仍内置时加载本插件会报错并提示换分支。由内置 M9A 升级的托管继续使用已有账号：旧配置里的 `UserData` 在加载时改名为 `users`，UID 与顺序不变。

开发时把本仓库目录联接到配套宿主的 `plugins/m9a_adapter`，通过插件中心加载。测试时设置 `AUTO_MAS_HOST_SOURCE` 指向宿主源码目录，在装好本插件依赖（积木、共用库、SDK）的 Python 3.12 环境里运行 `python -m pytest tests`。

发布由 AUTO-MAS-Project 的 `publish.yml` 使用 `pypi` 环境与同组织的 PyPI Trusted Publisher 完成。只有匹配包版本的发布标签会上传分发包。
